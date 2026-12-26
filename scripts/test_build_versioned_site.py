from pathlib import Path
import tempfile
import unittest

from build_versioned_site import stage


class VersionedSiteTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "output"

    def site(self, version, demo=True, base=True):
        root = self.root / version
        paths = ["index.html", "book/chapter.html", "book/print.html"]
        if demo:
            paths.append("demos/example/index.html")
        for page in paths:
            path = root / page
            path.parent.mkdir(parents=True, exist_ok=True)
            base_tag = f'<base href="/consumer/{version}/">' if base and not page.startswith("book/") else ""
            path.write_text(
                '<!doctype html><html><head>' + base_tag + '</head>'
                '<body class="dark"><div id="main"><h1 id="chapter">Page</h1></div></body></html>',
                encoding="utf-8",
            )
        (root / "demo.wasm").write_bytes(b"demo")
        return root

    def test_full_site_numeric_order_and_legacy_routes(self):
        stage(
            self.site("master"),
            [("1.9.0", self.site("v1.9.0", demo=False)), ("1.10.0", self.site("v1.10.0"))],
            self.output,
        )
        self.assertIn("v1.10.0/", (self.output / "index.html").read_text())
        self.assertIn("../../v1.10.0/demos/example/", (
            self.output / "demos/example/index.html").read_text())
        self.assertIn("../v1.10.0/book/chapter.html", (self.output / "book/chapter.html").read_text())
        demo = (self.output / "master/demos/example/index.html").read_text()
        self.assertLess(demo.index("<nav"), demo.index('<div id="main">'))
        self.assertIn('src="../shared-site-versions.js"', demo)
        self.assertIn('href="../v1.9.0/"', demo)
        chapter = (self.output / "master/book/chapter.html").read_text()
        self.assertIn('src="../../shared-site-versions.js"', chapter)
        self.assertIn('href="../../v1.9.0/book/chapter.html"', chapter)
        self.assertNotIn("shared-site-version", (self.output / "master/book/print.html").read_text())
        self.assertEqual((self.output / "v1.10.0/demo.wasm").read_bytes(), b"demo")

    def test_allows_a_relocatable_trunk_demo_base(self):
        master = self.site("master")
        demo = master / "bevy-demo/index.html"
        demo.parent.mkdir()
        demo.write_text('<html><head><base href="./"></head><body>Trunk demo</body></html>')
        stage(master, [], self.output)
        staged = (self.output / "master/bevy-demo/index.html").read_text()
        self.assertIn('<base href="./">', staged)
        self.assertIn('src="../../shared-site-versions.js"', staged)

    def test_loads_picker_before_paint_without_rewriting_snapshot_assets(self):
        master = self.site("master")
        stable = self.site("v1.2.3")
        for site in (master, stable):
            (site / "index.html").write_text(
                '<html><HEAD>\n<script>const text = "</head>";</script>\n'
                f'<base href="/owner/project/{site.name}/">\n</HEAD>\n'
                '<body class="dark"><div id="main"></div>'
                f'<script type="module" src="assets/{site.name}-dxhabc.js"></script></body></html>'
            )
        stage(master, [("1.2.3", stable)], self.output)
        for site in (master, stable):
            source = (site / "index.html").read_text()
            page = (self.output / site.name / "index.html").read_text()
            self.assertEqual(page.count("shared-site-versions.css"), 1)
            self.assertEqual(page.count("shared-site-versions.js"), 1)
            self.assertLess(page.index("<base"), page.index("shared-site-versions.css"))
            self.assertLess(page.index("shared-site-versions.js"), page.index("</HEAD>"))
            self.assertIn(f'blocking="render" src="../shared-site-versions.js" data-version="{site.name}"', page)
            self.assertIn('<body class="dark"><nav id="shared-site-versions"', page)
            self.assertIn('<select id="shared-site-version" autocomplete="off">', page)
            self.assertTrue(page.endswith(source[source.index('<div id="main">'):]))

    def test_implicit_head_and_script_free_deep_links(self):
        master = self.site("master")
        stable = self.site("v1.0.0")
        for site in (master, stable):
            (site / "book/chapter.html").write_text(
                '<html><title>Chapter</title><body><h1 id="chapter">Title</h1></body></html>'
            )
        stage(master, [("1.0.0", stable)], self.output)
        page = (self.output / "master/book/chapter.html").read_text()
        self.assertLess(page.index("shared-site-versions.js"), page.index("<body>"))
        self.assertIn('<details id="shared-site-version-links" name="shared-site-menu">', page)
        self.assertIn('<a href="../../v1.0.0/book/chapter.html">v1.0.0</a>', page)
        self.assertIn('<a href="../../master/book/chapter.html" aria-current="true">', page)
        alias = (self.output / "book/chapter.html").read_text()
        self.assertNotIn("shared-site-versions", alias)
        self.assertIn('<meta http-equiv="refresh" content="0; url=../v1.0.0/book/chapter.html">', alias)
        self.assertIn('<a href="../v1.0.0/book/chapter.html">Open the site</a>', alias)

    def test_unicode_line_separators_do_not_move_the_picker_into_page_content(self):
        master = self.site("master")
        title = "<title>Docs\u2028overview</title>"
        (master / "index.html").write_text(
            f"<html><head>{title}\n</head>\n<body>Chapter</body></html>", encoding="utf-8"
        )
        stage(master, [], self.output)
        page = (self.output / "master/index.html").read_text(encoding="utf-8")
        self.assertIn(f"{title}\n<link", page)
        self.assertIn('</head>\n<body><nav id="shared-site-versions"', page)
        self.assertTrue(page.endswith("</nav>Chapter</body></html>"))

    def write_llms(self, site, version):
        mirror = site / "llms"
        mirror.mkdir()
        index = f"- [Page](https://example.test/consumer/{version}/llms/chapter.md)\n"
        (site / "llms.txt").write_text(index, encoding="utf-8")
        (site / "llms-full.txt").write_text(f"# Full {version}\n", encoding="utf-8")
        (mirror / "chapter.md").write_text(f"# Chapter {version}\n", encoding="utf-8")

    def test_root_llms_files_come_from_the_latest_stable_site(self):
        inputs = {slug: self.site(slug) for slug in ("master", "v1.9.0", "v1.10.0")}
        for slug, site in inputs.items():
            self.write_llms(site, slug)
        stage(inputs["master"], [("1.9.0", inputs["v1.9.0"]), ("1.10.0", inputs["v1.10.0"])], self.output)
        for path in ("llms.txt", "llms-full.txt", "llms/chapter.md"):
            with self.subTest(path=path):
                self.assertEqual((self.output / path).read_bytes(), (inputs["v1.10.0"] / path).read_bytes())
                for slug, site in inputs.items():
                    self.assertEqual((self.output / slug / path).read_bytes(), (site / path).read_bytes())
        self.assertIn("/v1.10.0/llms/chapter.md", (self.output / "llms.txt").read_text(encoding="utf-8"))

    def test_root_llms_never_falls_back_to_unreleased_or_older_docs(self):
        master = self.site("master")
        self.write_llms(master, "master")
        older = self.site("v1.9.0")
        self.write_llms(older, "v1.9.0")
        for releases, output in (
            ([], self.output),
            ([("1.9.0", older), ("1.10.0", self.site("v1.10.0"))], self.root / "missing-llms"),
        ):
            with self.subTest(output=output):
                stage(master, releases, output)
                self.assertFalse((output / "llms.txt").exists())
                self.assertFalse((output / "llms-full.txt").exists())
                self.assertFalse((output / "llms").exists())
                self.assertTrue((output / "master/llms.txt").is_file())

    def test_release_skill_pin_and_no_master_install(self):
        stage(
            self.site("master"),
            [("1.2.3", self.site("v1.2.3"))],
            self.output,
            skill_repo="owner/repo",
            master_revision="a" * 40,
            release_revisions=[("1.2.3", "b" * 40)],
        )
        release = (self.output / "v1.2.3/index.html").read_text()
        self.assertIn("owner/repo@" + "b" * 40, release)
        # Both panels occupy the same space. Without JavaScript, opening either
        # disclosure must close the other so its links remain clickable.
        self.assertIn('<details id="shared-site-version-links" name="shared-site-menu">', release)
        self.assertIn('<details data-shared-skill-fallback name="shared-site-menu">', release)
        master = (self.output / "master/index.html").read_text()
        self.assertIn("data-versioned-skills", master)
        self.assertNotIn("data-shared-skill-copy", master)

    def test_reject_wrong_base_missing_pin_and_unsafe_version(self):
        master = self.site("master")
        with self.assertRaises(ValueError):
            stage(master, [("", master)], self.output)
        with self.assertRaises(ValueError):
            stage(master, [], self.output, skill_repo="owner/repo")
        with self.assertRaises(ValueError):
            stage(master, [("1.0.0", self.site("unversioned"))], self.output)
        self.assertFalse(self.output.exists())

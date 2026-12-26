import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_consumer import (
    AuditError,
    SHARED_PACKAGES,
    check_dist,
    check_justfile,
    check_web_source_contract,
    check_workflows,
    project_slug,
    workspace_shared_revision,
)


class SharedRevisionTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.revision = "a" * 40
        self.origin = "https://github.com/stayhydated/shared"
        self.core = "stayhydated-dioxus-core"
        self.pins = {
            name: {"git": self.origin, "rev": self.revision}
            for name in (*SHARED_PACKAGES, self.core)
        }
        self.manifest = {"workspace": {"dependencies": self.pins}}
        self.sources = {
            name: f"git+{self.origin}?rev={self.revision}#{self.revision}"
            for name in self.pins
        }

    def audit(self):
        lock = "".join(
            f'[[package]]\nname = "{name}"\nsource = "{source}"\n'
            for name, source in self.sources.items()
        )
        (self.root / "Cargo.lock").write_text(lock, encoding="utf-8")
        return workspace_shared_revision(self.root, self.manifest)

    def test_core_may_be_declared_or_transitive(self):
        self.assertEqual(self.audit(), self.revision)
        del self.pins[self.core]
        self.assertEqual(self.audit(), self.revision)

    def test_direct_core_manifest_pin_must_match(self):
        self.pins[self.core]["rev"] = "b" * 40
        with self.assertRaises(AuditError):
            self.audit()

    def test_direct_core_lock_revision_must_match(self):
        self.sources[self.core] = f"git+{self.origin}#{'b' * 40}"
        with self.assertRaisesRegex(AuditError, self.core):
            self.audit()

    def test_lock_source_must_identify_the_shared_repository(self):
        name = "stayhydated-site"
        self.sources[name] = f"git+{self.origin}-fork#{self.revision}"
        with self.assertRaisesRegex(AuditError, name):
            self.audit()


class ProjectSlugTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "web").mkdir()
        (self.root / "web/Dioxus.toml").write_text(
            '[application]\nname = "example"\n[web.app]\nbase_path = "/example/"\n',
            encoding="utf-8",
        )
        self.cargo = {
            "workspace": {"package": {"repository": "https://github.com/org/example"}},
            "package": {"repository": {"workspace": True}},
        }

    def test_root_package_can_inherit_workspace_repository(self):
        self.assertEqual(project_slug(self.root, self.cargo), "example")

    def test_inherited_repository_must_be_defined(self):
        del self.cargo["workspace"]["package"]["repository"]
        with self.assertRaisesRegex(AuditError, "workspace.package.repository"):
            project_slug(self.root, self.cargo)

    def test_explicit_root_repository_must_still_match(self):
        self.cargo["package"]["repository"] = "https://github.com/org/other"
        with self.assertRaisesRegex(AuditError, "repository slug"):
            project_slug(self.root, self.cargo)


class WebPackageTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "web/src").mkdir(parents=True)
        (self.root / "xtask/src/commands").mkdir(parents=True)
        (self.root / "web/src/main.rs").write_text(
            "fn main() { stayhydated_site::launch(acme_web::App); }", encoding="utf-8"
        )
        (self.root / "web/src/lib.rs").write_text("pub fn route_manifest() {}", encoding="utf-8")
        (self.root / "web/Cargo.toml").write_text(
            '[package]\nname = "acme-web"\n'
            '[dependencies]\ndioxus = { features = ["web"] }\n',
            encoding="utf-8",
        )

    def check_routes(self, crate):
        (self.root / "xtask/src/commands/build_web.rs").write_text(
            f'config.package("acme-web").route_manifest({crate}::route_manifest())',
            encoding="utf-8",
        )
        check_web_source_contract(self.root)

    def check_serve(self, package):
        (self.root / "justfile").write_text(
            "web-build:\n    cargo xtask build web\n"
            f"web: web-build\n    dx serve --package {package}\n"
            "web-preview: web-build\n    cargo xtask preview web\n",
            encoding="utf-8",
        )
        check_justfile(self.root)

    def test_serve_uses_cargo_package_name(self):
        self.check_serve("acme-web")
        for package in ("web", "acme_web"):
            with self.subTest(package=package), self.assertRaisesRegex(AuditError, "acme-web"):
                self.check_serve(package)

    def test_route_manifest_uses_library_name_or_web_alias(self):
        self.check_routes("acme_web")
        self.check_routes("web")
        with self.assertRaisesRegex(AuditError, "route manifest"):
            self.check_routes("other")

    def test_explicit_library_name(self):
        with (self.root / "web/Cargo.toml").open("a", encoding="utf-8") as manifest:
            manifest.write('[lib]\nname = "portal"\n')
        self.check_routes("portal")


class SitemapOutputTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.dist = self.root / "web/dist"
        (self.dist / "assets").mkdir(parents=True)
        for path in (".nojekyll", "index.html", "404.html", "assets/dx-components-theme.css"):
            (self.dist / path).touch()
        self.site = "https://example.com/project/"

    def audit(self, entries):
        (self.dist / "sitemap.xml").write_text(
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f"<url><loc>{self.site}</loc></url>{entries}</urlset>",
            encoding="utf-8",
        )
        check_dist(self.root, "project", self.site, None)

    def test_directory_index_with_or_without_trailing_slash_and_direct_file(self):
        (self.dist / "guide").mkdir()
        (self.dist / "guide/index.html").touch()
        (self.dist / "llms.txt").touch()
        for path in ("guide", "guide/", "llms.txt"):
            with self.subTest(path=path):
                self.audit(f"<url><loc>{self.site}{path}</loc></url>")

    def test_directory_without_index_is_not_a_page(self):
        (self.dist / "guide").mkdir()
        with self.assertRaisesRegex(AuditError, "guide/index.html"):
            self.audit(f"<url><loc>{self.site}guide</loc></url>")

    def test_sitemap_keeps_semicolons_in_filenames(self):
        entry = f"<url><loc>{self.site}guide;part.md?lang=fr#intro</loc></url>"
        (self.dist / "guide").touch()
        with self.assertRaisesRegex(AuditError, "guide;part.md"):
            self.audit(entry)
        (self.dist / "guide;part.md").touch()
        self.audit(entry)

    def test_encoded_sitemap_paths_match_preview_filenames(self):
        directory = self.dist / "docs mirror"
        directory.mkdir()
        (directory / "index.html").touch()
        (directory / "École #1 (50%).md").touch()
        (self.dist / "C++ 100%20.md").touch()
        for path in (
            "docs%20mirror/",
            "docs%20mirror/%C3%89cole%20%231%20%2850%25%29.md?lang=fr#intro",
            "C++%20100%2520.md",
        ):
            with self.subTest(path=path):
                self.audit(f"<url><loc>{self.site}{path}</loc></url>")

    def test_missing_encoded_output_reports_original_url_and_decoded_file(self):
        url = f"{self.site}Missing%20chapter.md"
        with self.assertRaises(AuditError) as error:
            self.audit(f"<url><loc>{url}</loc></url>")
        self.assertIn(url, str(error.exception))
        self.assertIn("web/dist/Missing chapter.md", str(error.exception))

    def test_invalid_filename_encoding_does_not_match_a_different_file(self):
        (self.dist / "50%.md").touch()
        (self.dist / "\ufffdcole.md").touch()
        for path in ("50%.md", "%C9cole.md", "assets%2Fdx-components-theme.css"):
            with self.subTest(path=path), self.assertRaises(AuditError):
                self.audit(f"<url><loc>{self.site}{path}</loc></url>")

    def test_each_url_needs_one_location_even_when_other_entries_are_valid(self):
        for body in ("", f"<loc>{self.site}</loc><loc>{self.site}</loc>"):
            with self.subTest(body=body), self.assertRaisesRegex(AuditError, "one location"):
                self.audit(f"<url>{body}</url>")


class PagesWorkflowTests(unittest.TestCase):
    def test_deployment_callers(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            pages = root / ".github/workflows/gh-pages.yml"
            pages.parent.mkdir(parents=True)
            prefix = "stayhydated/shared/.github/workflows/"
            for workflow in ("deploy-pages", "deploy-pages-compat"):
                with self.subTest(workflow=workflow):
                    call = f"uses: {prefix}{workflow}.yml@{'a' * 40}"
                    pages.write_text(f"jobs:\n  deploy:\n    {call}\n")
                    check_workflows(root)
                    pages.write_text(f"# {call}\n")
                    with self.assertRaises(AuditError):
                        check_workflows(root)
            pages.write_text(f"uses: {prefix}check-pages.yml@main\n")
            with self.assertRaises(AuditError):
                check_workflows(root)

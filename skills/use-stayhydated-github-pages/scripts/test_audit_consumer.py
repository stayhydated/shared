import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_consumer import (
    AuditError,
    SHARED_PACKAGES,
    check_dist,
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

    def test_each_url_needs_one_location_even_when_other_entries_are_valid(self):
        for body in ("", f"<loc>{self.site}</loc><loc>{self.site}</loc>"):
            with self.subTest(body=body), self.assertRaisesRegex(AuditError, "one location"):
                self.audit(f"<url>{body}</url>")

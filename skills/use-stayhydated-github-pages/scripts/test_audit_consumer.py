import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_consumer import (
    AuditError,
    SHARED_PACKAGES,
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

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_consumer import AuditError, SHARED_PACKAGES, workspace_shared_revision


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

"""Exercise the exception against the real workspace lock and strict policy."""

from pathlib import Path
import tomllib
import unittest

from prepare import policy


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.config = Path("deny.toml").read_text(encoding="utf-8")
        self.packages = tomllib.loads(Path("Cargo.lock").read_text(encoding="utf-8"))["package"]

    def test_only_reviewed_advisory_changes(self):
        result = tomllib.loads(policy(self.config, self.packages))
        if not any(p["name"] == "zbus" and p["version"] == "5.19.0" for p in self.packages):
            self.assertEqual(result, tomllib.loads(self.config))
            return
        (exception,) = result["advisories"].pop("ignore")
        self.assertEqual(result, tomllib.loads(self.config))
        self.assertEqual(exception["id"], "RUSTSEC-2026-0724")
        self.assertEqual(exception["expiry"], "2027-01-26")
        self.assertEqual(set(exception["allow"]), {
            "accesskit_unix@0.22.1", "ashpd@0.13.13",
            "atspi-common@0.13.0", "atspi-proxies@0.13.0",
        })

    def test_strict_on_removal_or_downgrade(self):
        for version in ("5.19.0", "6.9.0"):
            without = [p for p in self.packages if (p["name"], p["version"]) != ("zbus", version)]
            self.assertEqual(policy(self.config, without), self.config)
        for package in self.packages:
            if package["name"] == "zbus" and package["version"] == "6.9.0":
                package["version"] = "6.6.0"
        self.assertEqual(policy(self.config, self.packages), self.config)

    def test_strict_on_new_paths(self):
        for dependency in ("zbus 5.19.0", "atspi-proxies", "ashpd 0.13.13", "accesskit_unix 0.22.1"):
            extra = {"name": "new-parent", "version": "1.0.0", "dependencies": [dependency]}
            self.assertEqual(policy(self.config, [*self.packages, extra]), self.config)

    def test_strict_on_changed_inputs(self):
        for name, key in (("zbus", "checksum"), ("ashpd", "version"), ("atspi-common", "source")):
            changed = [dict(p, **{key: "changed"}) if p["name"] == name else p for p in self.packages]
            self.assertEqual(policy(self.config, changed), self.config)

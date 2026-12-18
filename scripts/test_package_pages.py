import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
import unittest
from zipfile import ZipFile

from package_pages import package, SKILL


class PagesBundleTests(unittest.TestCase):
    def test_release_matches_checkout(self):
        version = tomllib.loads(Path("Cargo.toml").read_text())["workspace"]["package"]["version"]
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        tag = f"pages-v{version}"
        with TemporaryDirectory() as directory:
            root = Path(directory)
            archive = package(root, tag)
            checksum = archive.with_suffix(".zip.sha256").read_text()
            self.assertEqual(checksum, f"{hashlib.sha256(archive.read_bytes()).hexdigest()}  {archive.name}\n")
            with ZipFile(archive) as bundle:
                bundle.extractall(root)
            skill = root / SKILL
            self.assertEqual(json.loads((skill / "shared.json").read_text()), {
                "version": version, "revision": revision, "tag": tag,
            })
            entry = (skill / "SKILL.md").read_text()
            self.assertIn(f'version: "{version}"', entry)
            self.assertIn("(references/guide/introduction.md)", entry)
            intro = (skill / "references/guide/introduction.md").read_text()
            self.assertIn(f"/tree/{revision}/dummy", intro)
            patterns = (skill / "references/adoption-patterns.md").read_text()
            self.assertIn(f"check-pages@{revision}", patterns)
            self.assertIn(f"deploy-pages.yml@{revision}", patterns)
            index = (root / "docs/index.html").read_text()
            self.assertIn(f"Shared Pages {version}", index)
            self.assertIn("application.html", index)
            for path in list(root.rglob("*.md")) + list(root.rglob("*.html")):
                with self.subTest(path=path.name):
                    text = path.read_text()
                    self.assertNotRegex(text, r"stayhydated/shared/(?:tree|blob)/master/")
                    self.assertNotIn("<40-character-sha>", text)

            # Even an explicit override cannot silently mix API revisions.
            other = "0" * 40
            packages = ["stayhydated-dioxus", "stayhydated-site", "stayhydated-xtask"]
            url = "https://github.com/stayhydated/shared"
            (root / "Cargo.toml").write_text("".join(
                f'[workspace.dependencies.{name}]\ngit="{url}"\nrev="{other}"\n'
                for name in packages
            ))
            (root / "Cargo.lock").write_text("".join(
                f'[[package]]\nname="{name}"\nsource="git+{url}#{other}"\n'
                for name in packages
            ))
            result = subprocess.run(
                [sys.executable, "-B", skill / "scripts/audit_consumer.py", root,
                 "--expected-shared-revision", other],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn(f"installed guide requires {revision}", result.stderr)

    def test_reject_wrong_tag(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "expected tag"):
                package(Path(directory), "pages-vwrong")
            self.assertEqual(list(Path(directory).iterdir()), [])

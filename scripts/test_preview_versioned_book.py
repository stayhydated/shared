import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from preview_versioned_book import SKILL, unpack_book


class PreviewBundleTests(unittest.TestCase):
    def test_requires_matching_digest_and_manifest_and_only_extracts_docs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = root / "shared-pages-v1.2.3.zip"
            stamp = bundle.with_suffix(".zip.sha256")
            manifest = {"version": "1.2.3", "tag": "pages-v1.2.3", "revision": "0" * 40}

            def bundle_with(path):
                with ZipFile(bundle, "w") as archive:
                    archive.writestr((SKILL / "shared.json").as_posix(), json.dumps(manifest))
                    archive.writestr(path, "chapter")
                    archive.writestr((SKILL / "SKILL.md").as_posix(), "not a page")
                stamp.write_text(f"{hashlib.sha256(bundle.read_bytes()).hexdigest()}  {bundle.name}\n")

            bundle_with("docs/introduction.html")
            self.assertEqual(unpack_book(bundle, root / "book", verify_release=True), "1.2.3")
            self.assertEqual(list((root / "book").iterdir()), [root / "book/introduction.html"])

            stamp.write_text(f"{'0' * 64}  {bundle.name}\n")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                unpack_book(bundle, root / "bad-checksum", verify_release=True)

            manifest["tag"] = "pages-v1.0.0"
            bundle_with("docs/introduction.html")
            with self.assertRaisesRegex(ValueError, "invalid manifest"):
                unpack_book(bundle, root / "bad-tag", verify_release=True)

            manifest["tag"] = "pages-v1.2.3"
            bundle_with("docs/../outside")
            with self.assertRaisesRegex(ValueError, "unsafe document path"):
                unpack_book(bundle, root / "bad-path", verify_release=True)
            self.assertFalse((root / "outside").exists())

import tempfile
import unittest
from pathlib import Path

from build_versioned_book import stage


class VersionedBookTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.source = self.root / "rendered"
        self.source.mkdir()
        (self.source / "introduction.html").write_text('<main><h1 id="guide">Guide</h1></main>')
        (self.source / "chapter").mkdir()
        (self.source / "chapter" / "one.html").write_text('<main><a id="a space"></a></main>')
        self.output = self.root / "guide"

    def test_master_only(self):
        stage(self.source, [], self.output)
        self.assertIn("master/introduction.html", (self.output / "index.html").read_text())
        self.assertIn('value="master" selected', (self.output / "master/introduction.html").read_text())
        self.assertFalse((self.output / "v0.0.0").exists())

    def test_numeric_sort_nested_links_and_missing_chapter(self):
        old = self.root / "old"
        old.mkdir()
        (old / "introduction.html").write_text("<main>Old guide</main>")
        stage(self.source, [("1.9.0", old), ("1.10.0", self.source)], self.output)
        self.assertIn("v1.10.0/introduction.html", (self.output / "index.html").read_text())
        nested = (self.output / "master/chapter/one.html").read_text()
        self.assertIn("../../v1.9.0/introduction.html", nested)
        self.assertIn("../../v1.10.0/chapter/one.html", nested)
        self.assertIn("../../shared-book-versions.js", nested)
        self.assertIn('"a space"', (self.output / "shared-book-versions.js").read_text())

    def test_invalid_or_repeated_versions_and_output_inside_book(self):
        for releases in (
            [("../path", self.source)],
            [("1.0.0", self.source), ("1.0.0", self.source)],
        ):
            with self.assertRaises(ValueError):
                stage(self.source, releases, self.output)
        with self.assertRaises(ValueError):
            stage(self.source, [], self.source / "nested")
        self.assertFalse(self.output.exists())

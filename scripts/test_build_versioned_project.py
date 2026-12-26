import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from build_versioned_project import site_overlay_path, stable_tags, validate_url


SCRIPT = Path(__file__).parent / "build_versioned_project.py"
BUILD = r"""
from pathlib import Path
import os
import tomllib
site = Path("web/dist")
site.mkdir()
app = tomllib.loads(Path("web/Dioxus.toml").read_text())["web"]["app"]
base = os.environ["STAYHYDATED_SITE_BASE_PATH"]
assert app["base_path"] == base
assert os.environ["MDBOOK_OUTPUT__HTML__SITE_URL"] == f"/{base}/book/"
assert "GH_TOKEN" not in os.environ
assert "CARGO_TARGET_DIR" not in os.environ
label = Path("web/src/label.rs").read_text()
(site / "index.html").write_text(f'<html><head><base href="/{base}/"></head><body>{label}</body></html>')
(site / "llms.txt").write_text(
    "- [Guide](https://example.test/project/llms/guide.md)\n"
    "- [External](https://elsewhere.test/project/llms/guide.md)\n"
)
(site / "llms").mkdir()
(site / "llms" / "guide.md").write_text(label)
(site / "sitemap.xml").write_text("<urlset><url><loc>https://example.test/project/llms.txt</loc></url></urlset>")
"""


class BuildProjectTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.output = self.root / "output"
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.test")
        self.git("config", "user.name", "Tests")
        web = self.repo / "web"
        (web / "src").mkdir(parents=True)
        (self.repo / "book").mkdir()
        (self.repo / "book/book.toml").write_text('[output.html]\nsite-url = "/project/book/"\n')
        (web / "Dioxus.toml").write_text('[web.app]\nbase_path = "project"\n')
        (web / "src" / "label.rs").write_text("published\n")
        (self.repo / "build.py").write_text(BUILD)
        (self.repo / "Cargo.toml").write_text('[package]\nname = "project"\nversion = "1.2.0"\n')
        self.git("add", ".")
        self.git("commit", "-qm", "published")
        self.release = self.git("rev-parse", "HEAD").strip()
        self.git("tag", "-am", "stable", "project-v1.2.0")
        self.git("clone", "-q", "--bare", ".", str(self.root / "origin.git"))
        self.git("remote", "add", "origin", str(self.root / "origin.git"))
        (web / "src" / "label.rs").write_text("unreleased\n")
        self.git("add", ".")
        self.git("commit", "-qm", "unreleased")
        self.bin = self.root / "bin"
        self.bin.mkdir()
        gh = self.bin / "gh"
        gh.write_text("#!/bin/sh\nprintf '%s\\n' project-addon-v4.5.0 project-v1.2.0 project-v2.0.0-beta\n")
        gh.chmod(0o755)

    def git(self, *args):
        return subprocess.check_output(("git", *args), cwd=self.repo, text=True)

    def run_builder(self, prefix, *extra, succeed=True):
        env = os.environ | {"PATH": f"{self.bin}:{os.environ['PATH']}", "GH_TOKEN": "fixture", "CARGO_TARGET_DIR": "/fake"}
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--repository", "owner/project",
             "--site-url", "https://example.test/project", "--release-prefix", prefix,
             "--output", str(self.output), "--build-command", f"{sys.executable} build.py",
             "--skill-repo", "owner/project", *extra],
            cwd=self.repo, env=env, text=True, capture_output=True, check=False,
        )
        if succeed:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stderr)
        return result

    def test_stable_keys_sort_numerically(self):
        self.assertEqual(
            stable_tags(["p-v1.9.0", "p-v1.10.0", "p-v1.10.0", "other-v2.0.0", "p-v2.0.0-rc.1"], "p-v", 2),
            [("1.10.0", "p-v1.10.0"), ("1.9.0", "p-v1.9.0")],
        )

    def test_overlay_allows_fluent_resources_but_not_unrelated_assets(self):
        self.assertTrue(site_overlay_path("web/assets/locales/fr-FR/web.ftl"))
        self.assertTrue(site_overlay_path("web/i18n/fr-FR/site.ftl"))
        self.assertFalse(site_overlay_path("web/assets/static/unreviewed.ftl"))
        self.assertFalse(site_overlay_path("web/assets/locales/fr-FR/override.js"))

    def test_rejects_noncanonical_site_urls(self):
        for value in ["http://example.test/owner", "https://user@example.test/project",
                      "https://example.test/project/", "https://example.test/../project",
                      "https://example.test/project?mode=unsafe"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_url(value)

    def test_runs_immutable_snapshots_and_pins_latest_stable(self):
        self.run_builder("project-v")
        stable = self.output / "v1.2.0"
        self.assertIn("published", (stable / "index.html").read_text())
        self.assertIn(f"owner/project@{self.release}", (stable / "index.html").read_text())
        self.assertIn("/project/v1.2.0/llms/guide.md", (self.output / "llms.txt").read_text())
        self.assertIn("https://elsewhere.test/project/llms/guide.md", (stable / "llms.txt").read_text())
        self.assertIn("/v1.2.0/llms.txt", (stable / "sitemap.xml").read_text())
        master = (self.output / "master" / "index.html").read_text()
        self.assertIn("unreleased", master)
        self.assertNotIn("data-shared-skill-copy", master)
        self.assertTrue((self.output / "index.html").is_file())
        self.assertEqual(self.git("status", "--short"), "")
        self.assertEqual(self.git("worktree", "list", "--porcelain").count("worktree "), 1)
        self.assertEqual(self.git("for-each-ref", "refs/shared-pages"), "")

    def test_master_only_does_not_publish_unreleased_llm_mirror_at_root(self):
        self.run_builder("none")
        self.assertTrue((self.output / "master/llms.txt").is_file())
        self.assertFalse((self.output / "llms.txt").exists())
        self.assertFalse((self.output / "v1.2.0").exists())

    def test_snapshot_normalizes_surrounding_slashes_in_dioxus_base(self):
        (self.repo / "web/Dioxus.toml").write_text('[web.app]\nbase_path = "/project/"\n')
        self.git("commit", "-qam", "use a rooted Dioxus base")
        self.run_builder("none")
        page = (self.output / "master/index.html").read_text()
        self.assertIn('<base href="/project/master/">', page)

    def test_snapshot_at_domain_root_uses_the_slug_as_its_base(self):
        (self.repo / "web/Dioxus.toml").write_text('[web.app]\nbase_path = "/"\n')
        (self.repo / "book/book.toml").write_text('[output.html]\nsite-url = "/book/"\n')
        self.git("commit", "-qam", "use a root site")
        self.run_builder("none", "--site-url", "https://example.test")
        page = (self.output / "master/index.html").read_text()
        self.assertIn('<base href="/master/">', page)

    def test_snapshot_rejects_an_unrelated_dioxus_base(self):
        (self.repo / "web/Dioxus.toml").write_text('[web.app]\nbase_path = "/other/"\n')
        self.git("commit", "-qam", "use a different Dioxus base")
        result = self.run_builder("none", succeed=False)
        self.assertIn("expected the existing unversioned Dioxus base", result.stderr)
        self.assertFalse(self.output.exists())

    def write_overlay(self, path, before, after, commit=None):
        overlay = self.repo / ".github/pages-overlays"
        overlay.mkdir(parents=True)
        (overlay / "release.patch").write_text(
            f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n-{before}\n+{after}\n"
        )
        (overlay.parent / "pages-release-overlay.json").write_text(
            '{"v1.2.0":{"commit":"' + (commit or self.release)
            + '","patch":".github/pages-overlays/release.patch"}}'
        )
        self.git("add", ".github")
        self.git("commit", "-qm", "review overlay")
        return "--release-overlay", ".github/pages-release-overlay.json"

    def test_reviewed_overlay_only_changes_released_ui(self):
        self.run_builder("project-v", *self.write_overlay("web/src/label.rs", "published", "overlaid"))
        self.assertIn("overlaid", (self.output / "v1.2.0/index.html").read_text())
        self.assertIn("unreleased", (self.output / "master/index.html").read_text())
        self.assertEqual(self.git("show", "project-v1.2.0:web/src/label.rs"), "published\n")

    def test_rejects_patch_on_non_site_files(self):
        result = self.run_builder("project-v", *self.write_overlay("build.py", "", "pass"), succeed=False)
        self.assertIn("overlay may only edit site files", result.stderr)
        self.assertFalse(self.output.exists())

    def test_rejects_overlay_edits_to_release_package_metadata(self):
        args = self.write_overlay("Cargo.toml", 'version = "1.2.0"', 'version = "2.0.0"')
        patch = self.repo / ".github/pages-overlays/release.patch"
        patch.write_text(
            patch.read_text().replace(
                '@@ -1 +1 @@\n-version', '@@ -1,3 +1,3 @@\n [package]\n name = "project"\n-version',
            )
        )
        self.git("add", str(patch))
        self.git("commit", "-qm", "package metadata edit")
        result = self.run_builder("project-v", *args, succeed=False)
        self.assertIn("root Cargo overlay must only update Shared or localization dependency entries", result.stderr)
        self.assertFalse(self.output.exists())

    def test_rejects_patch_on_different_tag_commit(self):
        result = self.run_builder(
            "project-v", *self.write_overlay("web/src/label.rs", "published", "overlaid", "a" * 40), succeed=False,
        )
        self.assertIn("overlay doesn't match the published release commit", result.stderr)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()

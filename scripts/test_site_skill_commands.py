import unittest

from site_skill_commands import skill_command, skill_markup


class SiteSkillCommandsTest(unittest.TestCase):
    def test_releases_are_immutable_and_master_has_no_install_command(self):
        sha = "1" * 40
        self.assertEqual(
            skill_command("stayhydated/es-fluent", sha),
            f"npx skills add stayhydated/es-fluent@{sha}",
        )
        self.assertIsNone(skill_command("stayhydated/es-fluent", sha, unreleased=True))
        self.assertNotIn("data-shared-skill-copy", skill_markup(None))
        self.assertNotIn("npx", skill_markup(None))

    def test_incomplete_or_executable_shell_pins_are_rejected(self):
        for source, revision in [
            ("stayhydated/es-fluent", "master"),
            ("stayhydated/es-fluent", "123"),
            ("stayhydated/;x", "1" * 40),
            ("stayhydated/repo", "1" * 40 + "\n"),
        ]:
            with self.subTest(source=source, revision=revision):
                with self.assertRaises(ValueError):
                    skill_command(source, revision)

    def test_markup_escapes_command_and_has_manual_fallback(self):
        markup = skill_markup("<skill>&")
        self.assertIn("&lt;skill&gt;&amp;", markup)
        self.assertIn('data-shared-skill-copy hidden', markup)
        self.assertIn('role="status"', markup)
        self.assertLess(markup.index("</button>"), markup.index("<details"))
        self.assertIn('aria-label="Copy skills command"', markup)
        self.assertIn('<summary aria-label="Skills command">Skills</summary>', markup)

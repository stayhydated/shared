"""Render a copyable skill command for a published project snapshot."""

import html
import re

REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9_.-]*")
REVISION = re.compile(r"[0-9a-f]{40}")


def skill_command(repository, revision, *, unreleased=False):
    if not REPOSITORY.fullmatch(repository) or not REVISION.fullmatch(revision):
        raise ValueError("expected a GitHub owner/repo and full lowercase commit SHA")
    if unreleased:
        return None
    return f"npx skills add {repository}@{revision}"


def skill_markup(command):
    if command is None:
        return '<span class="shared-site-skill-unreleased">Choose a release to install skills.</span>'
    return (
        '<details class="shared-site-skill">'
        '<summary aria-label="Install skills">Skills</summary>'
        '<div class="shared-site-skill-panel">'
        f'<code data-shared-skill-command>{html.escape(command)}</code> '
        '<button type="button" data-shared-skill-copy hidden>Copy command</button> '
        '<span data-shared-skill-status role="status"></span>'
        '</div></details>'
    )

"""Render a copyable skill command for a published project snapshot."""

import html
import re

REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9_.-]*")
REVISION = re.compile(r"[0-9a-f]{40}")
MENU_GROUP = "shared-site-menu"


def skill_command(repository, revision, *, unreleased=False):
    if not REPOSITORY.fullmatch(repository) or not REVISION.fullmatch(revision):
        raise ValueError("expected a GitHub owner/repo and full lowercase commit SHA")
    if unreleased:
        return None
    return f"npx skills add {repository}@{revision}"


def skill_markup(command):
    if command is None:
        return '<span class="shared-site-skill-unreleased">Choose a release to install skills.</span>'
    escaped = html.escape(command, quote=True)
    return (
        '<div class="shared-site-skill">'
        '<button type="button" data-shared-skill-copy hidden '
        f'aria-label="Copy skills command" title="{escaped}">'
        'Skills '
        '<svg aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round"><rect x="8" y="8" width="12" height="12" rx="2"/>'
        '<path d="M16 4H6a2 2 0 0 0-2 2v10"/></svg>'
        '</button>'
        f'<details data-shared-skill-fallback name="{MENU_GROUP}">'
        '<summary aria-label="Skills command">Skills</summary>'
        '<div class="shared-site-skill-panel">'
        f'<code data-shared-skill-command>{escaped}</code>'
        '</div></details>'
        '<span class="shared-site-sr-only" data-shared-skill-status role="status"></span>'
        '</div>'
    )

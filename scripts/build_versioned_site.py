"""Assemble already-built full consumer sites with a static version picker."""

import argparse
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import sys
from urllib.parse import quote, urlsplit

from site_skill_commands import skill_command, skill_markup


STABLE = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
ASSETS = ("shared-site-versions.js", "shared-site-versions.css")
INTERNAL_PAGES = {"404.html", "print.html", "toc.html"}


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.anchors = set()
        self.head_end = None
        self.body = None
        self.base = None
        self.lines = source.splitlines(keepends=True)
        self.feed(source)

    def source_offset(self):
        line, column = self.getpos()
        return sum(map(len, self.lines[: line - 1])) + column

    def handle_endtag(self, tag):
        if tag == "head" and self.head_end is None:
            self.head_end = self.source_offset()

    def handle_starttag(self, tag, attrs):
        self.anchors.update(value for key, value in attrs if value and key == "id")
        if tag == "base" and self.base is None:
            self.base = dict(attrs).get("href")
        if tag == "body" and self.body is None:
            if self.head_end is None:
                self.head_end = self.source_offset()
            self.body = self.source_offset() + len(self.get_starttag_text())


def route(page):
    return page.removesuffix("index.html") if Path(page).name == "index.html" else page


def picker_prefix(slug, page, document):
    # Trunk's explicit current-directory base keeps independent demo assets relocatable.
    if not document.base or document.base == "./":
        return "../" * (page.count("/") + 1)
    base = urlsplit(document.base)
    if base.scheme or base.netloc or not base.path.endswith(f"/{slug}/"):
        raise ValueError(f"{slug}/{page}: build the site with its versioned base path")
    return "../"


def redirect(destination):
    url = html.escape(destination, quote=True)
    # Only one redirect should run. A static refresh can't carry the incoming
    # query or fragment, so reserve it for visitors without scripting.
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<title>Open the site</title>'
        f'<noscript><meta http-equiv="refresh" content="0; url={url}"></noscript>'
        f'<a href="{url}">Open the site</a>'
        '<script>location.replace(document.links[0].href + location.search + location.hash)</script></html>\n'
    )


def stage(master, releases, output, *, skill_repo=None, master_revision=None, release_revisions=()):
    versions = {}
    for version, source in releases:
        if not STABLE.fullmatch(version) or version in versions:
            raise ValueError(f"invalid or repeated stable version: {version}")
        versions[version] = Path(source).resolve()
    order = sorted(versions, key=lambda s: tuple(map(int, s.split("."))), reverse=True)
    sites = {f"v{v}": versions[v] for v in order} | {"master": master.resolve()}
    labels = {f"v{v}": f"v{v}" for v in order} | {"master": "Unreleased"}
    revisions = dict(release_revisions)
    if skill_repo:
        if not master_revision or set(revisions) != set(versions) or len(revisions) != len(release_revisions):
            raise ValueError("skill controls require the master revision and exactly one revision per release")
        commands = {
            slug: skill_command(
                skill_repo,
                master_revision if slug == "master" else revisions[slug[1:]],
                unreleased=slug == "master",
            )
            for slug in sites
        }
    elif master_revision or release_revisions:
        raise ValueError("revision flags require --skill-repo")
    else:
        commands = {}
    output = output.resolve()
    if output.exists():
        raise ValueError("output must not already exist")

    pages = {}
    for slug, source in sites.items():
        if output.is_relative_to(source) or not (source / "index.html").is_file():
            raise ValueError(f"{slug}: expected a separate built site with index.html")
        if any(path.is_symlink() for path in source.rglob("*")):
            raise ValueError(f"{slug}: built site must not contain symlinks")
        candidates = sorted(source.rglob("*.html"))
        pages[slug] = {
            path.relative_to(source).as_posix(): read
            for path in candidates
            if path.name not in INTERNAL_PAGES
            and (read := Page(path.read_text(encoding="utf-8"))).body is not None
        }
        if "index.html" not in pages[slug]:
            raise ValueError(f"{slug}: home page needs an HTML body")

    prefixes = {
        slug: {path: picker_prefix(slug, path, page) for path, page in entries.items()}
        for slug, entries in pages.items()
    }
    output.mkdir(parents=True)
    routes = {slug: {route(path): sorted(page.anchors) for path, page in entries.items()}
              for slug, entries in pages.items()}
    for slug, source in sites.items():
        dest = output / slug
        shutil.copytree(source, dest)
        for page, document in pages[slug].items():
            path = dest / page
            prefix = prefixes[slug][page]
            options = "".join(
                f'<option value="{key}"{" selected" if key == slug else ""}>{label}</option>'
                for key, label in labels.items()
            )
            links = "".join(
                f'<li><a href="{prefix}{key}/{quote(route(page) if page in pages[key] else "")}"'
                f'{" aria-current=\"true\"" if key == slug else ""}>{label}</a></li>'
                for key, label in labels.items()
            )
            # Resolve against the snapshot's base and install the transition
            # handlers before first paint. Defer still lets the body parse.
            head = (
                f'<link rel="stylesheet" href="{prefix}{ASSETS[1]}">'
                f'<script defer blocking="render" src="{prefix}{ASSETS[0]}" data-version="{slug}"></script>'
            )
            picker = (
                '<nav id="shared-site-versions" aria-label="Site versions"'
                + (' data-versioned-skills' if skill_repo else "")
                + ">"
                f'<label id="shared-site-version-control" hidden><span class="shared-site-sr-only">Site version</span>'
                f'<select id="shared-site-version" autocomplete="off">{options}</select><span class="shared-site-version-arrow" aria-hidden="true">▾</span></label>'
                f'<details id="shared-site-version-links"><summary>Version: {labels[slug]}</summary>'
                f'<ul>{links}</ul></details>'
                + (skill_markup(commands[slug]) if skill_repo else "")
                + '</nav>'
            )
            content = path.read_text(encoding="utf-8")
            path.write_text(
                content[:document.head_end] + head + content[document.head_end:document.body]
                + picker + content[document.body:], encoding="utf-8",
            )

    assets = Path(__file__).parent
    code = (assets / ASSETS[0]).read_text(encoding="utf-8")
    if skill_repo:
        code += "\n" + (assets / "site_skill_copy.js").read_text(encoding="utf-8")
    (output / ASSETS[0]).write_text(
        f"const sharedSiteRoutes = {json.dumps(routes)};\n{code}", encoding="utf-8"
    )
    shutil.copyfile(assets / ASSETS[1], output / ASSETS[1])
    (output / ".nojekyll").touch()
    default = next(iter(sites))
    if order:
        # Root LLM URLs serve plain files from the same stable snapshot as the
        # landing page. Keep the Markdown mirror for indexes with root URLs.
        for name in ("llms.txt", "llms-full.txt"):
            source = output / default / name
            if source.is_file():
                shutil.copyfile(source, output / name)
        mirror = output / default / "llms"
        if mirror.is_dir():
            shutil.copytree(mirror, output / "llms")
    for page in pages[default]:
        parts = Path(page).parts
        if len(parts) > 1 and (parts[0] in sites or parts[0] in ASSETS):
            continue
        path = output / page
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            prefix = "../" * page.count("/")
            destination = f"{prefix}{default}/{quote(route(page))}"
            path.write_text(redirect(destination), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--master", type=Path, required=True, help="Full site built for /master/")
    parser.add_argument("--release", action="append", default=[], metavar="VERSION=SITE_DIR")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--skill-repo", metavar="OWNER/REPO")
    parser.add_argument("--master-revision", metavar="SHA")
    parser.add_argument("--release-revision", action="append", default=[], metavar="VERSION=SHA")
    args = parser.parse_args()
    try:
        stage(
            args.master,
            [value.split("=", 1) for value in args.release],
            args.output,
            skill_repo=args.skill_repo,
            master_revision=args.master_revision,
            release_revisions=[value.split("=", 1) for value in args.release_revision],
        )
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

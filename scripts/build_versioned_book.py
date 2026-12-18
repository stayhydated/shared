"""Assemble independently built mdBook outputs into a static versioned guide."""

import argparse
import html
import json
from pathlib import Path
import re
import shutil
import sys
from html.parser import HTMLParser
from urllib.parse import quote


STABLE = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
SPECIAL = {"404.html", "print.html", "toc.html"}


class Anchors(HTMLParser):
    def __init__(self, content):
        super().__init__()
        self.ids = set()
        self.feed(content)

    def handle_starttag(self, tag, attrs):
        self.ids.update(value for name, value in attrs if value and name == "id")


def stage(master, releases, output):
    versions = {}
    for version, source in releases:
        if not STABLE.fullmatch(version) or version in versions:
            raise ValueError(f"invalid or repeated stable version: {version}")
        versions[version] = Path(source).resolve()
    order = sorted(versions, key=lambda s: tuple(map(int, s.split("."))), reverse=True)
    books = {f"v{v}": versions[v] for v in order} | {"master": master.resolve()}
    output = output.resolve()
    if output.exists():
        raise ValueError("output must not already exist")

    routes = {}
    for slug, source in books.items():
        if output.is_relative_to(source) or not (source / "introduction.html").is_file():
            raise ValueError(f"{slug}: expected a separate rendered book with introduction.html")
        if any(p.is_symlink() for p in source.rglob("*")):
            raise ValueError(f"{slug}: rendered book must not contain symlinks")
        routes[slug] = {}
        for path in sorted(source.rglob("*.html")):
            page = path.relative_to(source).as_posix()
            content = path.read_text(encoding="utf-8")
            if page not in SPECIAL and "<main>" in content:
                routes[slug][page] = sorted(Anchors(content).ids)
        if "introduction.html" not in routes[slug]:
            raise ValueError(f"{slug}: introduction does not have an mdBook article")

    output.mkdir(parents=True)
    choices = {"master": "Unreleased (master)"} | {f"v{v}": v for v in order}
    for slug, source in books.items():
        dest = output / slug
        shutil.copytree(source, dest)
        for page in routes[slug]:
            path = dest / page
            prefix = "../" * (page.count("/") + 1)
            options = "".join(
                f'<option value="{key}"{" selected" if key == slug else ""}>{label}</option>'
                for key, label in choices.items()
            )
            links = " · ".join(
                f'<a href="{prefix}{key}/{quote(page if page in routes[key] else "introduction.html")}"'
                f'{" aria-current=\"true\"" if key == slug else ""}>{label}</a>'
                for key, label in choices.items()
            )
            picker = (
                '<div class="shared-book-version">'
                f'<label>Version <select id="shared-book-version" hidden>{options}</select></label>'
                f'<p id="shared-book-version-links">{links}</p></div>'
                f'<script defer src="{prefix}shared-book-versions.js"'
                f' data-page="{html.escape(page, quote=True)}"></script>'
            )
            content = path.read_text(encoding="utf-8")
            path.write_text(content.replace("<main>", "<main>\n" + picker, 1), encoding="utf-8")

    code = Path(__file__).with_name("book_version_picker.js").read_text(encoding="utf-8")
    (output / "shared-book-versions.js").write_text(
        f"const sharedBookRoutes = {json.dumps(routes)};\n{code}", encoding="utf-8"
    )
    default = next(iter(books))
    (output / "index.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<title>Shared site user guide</title>'
        f'<meta http-equiv="refresh" content="0; url={default}/introduction.html">'
        f'<a href="{default}/introduction.html">Open the Shared guide</a></html>\n',
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--master", type=Path, required=True, help="Rendered master book")
    parser.add_argument("--release", action="append", default=[], metavar="VERSION=BOOK_DIR")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        stage(args.master, [value.split("=", 1) for value in args.release], args.output)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

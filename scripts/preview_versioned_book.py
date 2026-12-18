"""Build the static version picker from HEAD and verified release bundles."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile
from zipfile import ZipFile

from build_versioned_book import stage
from package_pages import SKILL, package

RELEASE_NAME = re.compile(r"shared-pages-v([0-9]+\.[0-9]+\.[0-9]+)\.zip")


def unpack_book(bundle, destination, verify_release):
    match = RELEASE_NAME.fullmatch(bundle.name)
    if not match:
        raise ValueError(f"unexpected Pages bundle name: {bundle.name}")
    version = match[1]
    if verify_release:
        text = bundle.with_suffix(".zip.sha256").read_text().split()
        with bundle.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if text != [checksum, bundle.name]:
            raise ValueError(f"checksum mismatch for {bundle.name}")

    destination.mkdir()
    with ZipFile(bundle) as archive:
        manifest = json.loads(archive.read((SKILL / "shared.json").as_posix()))
        if (
            manifest.get("version") != version
            or manifest.get("tag") != f"pages-v{version}"
            or not re.fullmatch(r"[0-9a-f]{40}", str(manifest.get("revision")))
        ):
            raise ValueError(f"invalid manifest in {bundle.name}")
        for entry in archive.infolist():
            if not entry.filename.startswith("docs/") or entry.is_dir():
                continue
            relative = PurePosixPath(entry.filename.removeprefix("docs/"))
            if not relative.parts or relative.is_absolute() or ".." in relative.parts or "\\" in entry.filename:
                raise ValueError(f"unsafe document path in {bundle.name}")
            target = destination.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, target.open("xb") as output:
                shutil.copyfileobj(source, output)
    return version


def preview(output, release_bundles):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        current = package(root / "current")
        master = root / "master"
        unpack_book(current, master, verify_release=False)
        releases = {}
        for index, bundle in enumerate(release_bundles):
            book = root / f"release-{index}"
            version = unpack_book(bundle, book, verify_release=True)
            if version in releases:
                raise ValueError(f"duplicate release {version}")
            releases[version] = book
        stage(master, releases.items(), output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--release-bundle", type=Path, action="append", default=[])
    args = parser.parse_args()
    preview(args.output, args.release_bundle)

"""Package the current Shared Pages skill and guide at one Git revision."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SKILL = Path("skills/use-stayhydated-github-pages")
REPO = "https://github.com/stayhydated/shared"


def render(source, revision, expected_tag):
    cargo = tomllib.loads((source / "Cargo.toml").read_text(encoding="utf-8"))
    version = cargo["workspace"]["package"]["version"]
    tag = f"pages-v{version}"
    if expected_tag is not None and expected_tag != tag:
        raise ValueError(f"expected tag {tag}, got {expected_tag}")

    book = source / "book"
    skill = source / SKILL
    entry = skill / "SKILL.md"
    for root in (book / "src", skill):
        for path in root.rglob("*.md"):
            text = path.read_text(encoding="utf-8")
            if path == entry:
                text = text.replace("../../book/src/", "references/guide/")
                header, body = text.split("\n---\n", 1)
                text = f'{header}\nmetadata:\n  version: "{version}"\n---\n{body}'
            for kind in ("tree", "blob"):
                text = text.replace(f"{REPO}/{kind}/master/", f"{REPO}/{kind}/{revision}/")
            path.write_text(text.replace("<40-character-sha>", revision), encoding="utf-8")

    shutil.copytree(book / "src", skill / "references/guide")
    manifest = {"version": version, "revision": revision, "tag": tag}
    (skill / "shared.json").write_text(json.dumps(manifest, indent=2) + "\n")
    title = f"Shared Pages {version} · {revision[:12]}"
    subprocess.run(
        ["mdbook", "build", str(book), "--dest-dir", str(source / "docs")],
        env={**os.environ, "MDBOOK_BUILD__CREATE_MISSING": "false", "MDBOOK_BOOK__TITLE": title},
        check=True,
    )
    if not (source / "docs/index.html").is_file():
        raise ValueError("missing rendered guide")
    return tag


def package(output, expected_tag=None):
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    # Keep edits, caches and untracked files out of a release with this SHA.
    snapshot = subprocess.check_output(
        ["git", "archive", "--format=zip", revision, "Cargo.toml", "book", str(SKILL)]
    )
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)
        with ZipFile(io.BytesIO(snapshot)) as inputs:
            inputs.extractall(source)
        tag = render(source, revision, expected_tag)
        output.mkdir(parents=True, exist_ok=True)
        archive = output / f"shared-{tag}.zip"
        with ZipFile(archive, "w") as target:
            for root in (source / SKILL, source / "docs"):
                for path in sorted(root.rglob("*")):
                    if path.is_file():
                        info = ZipInfo(path.relative_to(source).as_posix())
                        target.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n")
    print(f"{tag} for {revision}\n{digest}  {archive}")
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="Reject a release tag that differs from Cargo.toml")
    package(Path("target/pages"), parser.parse_args().tag)

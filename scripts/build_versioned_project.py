"""Build GitHub Pages snapshots at their actual versioned base paths."""

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from urllib.parse import urlsplit

from build_versioned_site import STABLE, stage
from site_skill_commands import REPOSITORY, REVISION


def command(*args, cwd=None, capture=False, env=None):
    return subprocess.run(
        args, cwd=cwd, check=True, text=True,
        stdout=subprocess.PIPE if capture else None, env=env,
    ).stdout


def stable_tags(tags, prefix, limit):
    versions = {
        tag.removeprefix(prefix): tag
        for tag in tags
        if tag.startswith(prefix) and STABLE.fullmatch(tag.removeprefix(prefix))
    }
    return sorted(versions.items(), key=lambda item: tuple(map(int, item[0].split("."))), reverse=True)[:limit]


def release_tags(repository, prefix, limit, root):
    if prefix == "none":
        return []
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", prefix):
        raise ValueError("expected a primary tag prefix such as koruma-v, or none")
    tags = command(
        "gh", "api", "--paginate", f"repos/{repository}/releases?per_page=100",
        "--jq", ".[] | select(.draft == false and .prerelease == false) | .tag_name",
        cwd=root, capture=True,
    )
    return stable_tags(tags.splitlines(), prefix, limit)


def checkout(stack, root, path, revision):
    command("git", "worktree", "add", "--quiet", "--detach", str(path), revision, cwd=root)
    stack.callback(command, "git", "worktree", "remove", "--force", str(path), cwd=root)


def validate_url(site_url):
    parts = urlsplit(site_url)
    if (parts.scheme != "https" or parts.netloc != parts.hostname or not parts.hostname
            or parts.query or parts.fragment or not re.fullmatch(r"(?:/[A-Za-z0-9_.-]+)*", parts.path)
            or any(segment in {".", ".."} for segment in parts.path.split("/"))):
        raise ValueError("expected an HTTPS site URL with no trailing slash, credentials, query, or fragment")
    return parts.path.lstrip("/")


def update_dioxus_base(worktree, base, slug):
    # Older tags don't have WebBuildConfig::dioxus_base_path. Rewrite their
    # checked-in CLI config in the disposable worktree, not their Cargo lock.
    path = worktree / "web/Dioxus.toml"
    if not path.is_file():
        return
    source = path.read_text(encoding="utf-8")
    app = tomllib.loads(source).get("web", {}).get("app", {})
    configured = app.get("base_path")
    if not isinstance(configured, str) or configured.strip("/") != base:
        raise ValueError(f"{path}: expected the existing unversioned Dioxus base {base!r}")
    versioned = f"{base}/{slug}".lstrip("/")
    sections = re.split(r"(?m)(?=^\[)", source)
    for i, section in enumerate(sections):
        if re.match(r"^\[web\.app\][^\S\n]*(?:#.*)?\n", section):
            sections[i], count = re.subn(
                r"(?m)^([ \t]*base_path[ \t]*=[ \t]*)(?:\"[^\"\n]*\"|'[^'\n]*')",
                lambda match: f'{match[1]}"{versioned}"', section,
            )
            if count == 1:
                path.write_text("".join(sections), encoding="utf-8")
                return
            break
    raise ValueError(f"{path}: unable to set the versioned Dioxus base")


def version_indexes(artifact, site_url, slug):
    # Rewrite only first-party generated link targets. Tag-era builders often
    # embed the unversioned URL in Rust even when Dioxus honors its config.
    unversioned = re.escape(site_url)
    prefix = rf"({unversioned})(?=/(?!v[0-9]+\.[0-9]+\.[0-9]+(?:/|$)|master(?:/|$)))"
    for name, pattern in (
        ("llms.txt", r"(\]\()" + prefix),
        ("sitemap.xml", r"(<loc>)" + prefix),
    ):
        file = artifact / name
        if file.is_file() and not file.is_symlink():
            before = file.read_text(encoding="utf-8")
            after = re.sub(pattern, lambda match: f"{match[1]}{match[2]}/{slug}", before)
            if after != before:
                file.write_text(after, encoding="utf-8")


def site_overlay_path(name):
    path = PurePosixPath(name)
    return (path.as_posix() == name and ".." not in path.parts and (
        name in {"Cargo.toml", "Cargo.lock", "web/Cargo.toml", "web/build.rs", "web/i18n.toml"}
        or (path.parts[:2] == ("web", "src") and path.suffix == ".rs")
        or (path.suffix == ".ftl" and (
            path.parts[:2] == ("web", "i18n") or path.parts[:3] == ("web", "assets", "locales")
        ))
    ))


def without_site_dependencies(manifest):
    deps = manifest.get("workspace", {}).get("dependencies", {})
    for name in tuple(deps):
        if name.startswith(("stayhydated-", "iso-types", "es-fluent")):
            del deps[name]
    return manifest


def overlay_files(root, master_sha, release, manifest, slug):
    if slug not in manifest:
        return
    entry = manifest[slug]
    if not isinstance(entry, dict) or set(entry) != {"commit", "patch"}:
        raise ValueError(f"{slug}: overlay requires exactly commit and patch")
    revision, name = entry["commit"], entry["patch"]
    if (not isinstance(revision, str) or not REVISION.fullmatch(revision)
            or revision != command("git", "rev-parse", "HEAD", cwd=release, capture=True).strip()):
        raise ValueError(f"{slug}: overlay doesn't match the published release commit")
    if not isinstance(name, str) or not re.fullmatch(r"\.github/pages-overlays/[A-Za-z0-9_.-]+\.patch", name):
        raise ValueError(f"{slug}: overlay patch must be under .github/pages-overlays/")
    listing = command("git", "ls-tree", master_sha, "--", name, cwd=root, capture=True)
    if not listing.startswith("100644 blob "):
        raise ValueError(f"{slug}: expected a regular tracked overlay patch")
    patch = command("git", "show", f"{master_sha}:{name}", cwd=root, capture=True)
    if not patch or len(patch) > 1_000_000:
        raise ValueError(f"{slug}: invalid overlay patch size")

    def apply(*flags, capture=False):
        return subprocess.run(
            ("git", "apply", *flags, "-"), cwd=release, check=True, text=True, input=patch,
            stdout=subprocess.PIPE if capture else None,
        ).stdout

    stats = apply("--numstat", "-z", capture=True).split("\0")
    paths = set()
    for item in stats[:-1]:
        fields = item.split("\t", 2)
        if len(fields) != 3 or not all(number.isascii() and number.isdecimal() for number in fields[:2]):
            raise ValueError(f"{slug}: overlay contains a non-text or malformed diff")
        _, _, name = fields
        if not site_overlay_path(name):
            raise ValueError(f"{slug}: release overlay may only edit site files, not {name!r}")
        paths.add(name)
    modes = apply("--summary", capture=True)
    if not paths or any(not item.lstrip().startswith(("create mode 100644 ", "delete mode 100644 "))
                        for item in modes.splitlines()):
        raise ValueError(f"{slug}: overlay contains a rename, mode change, or symlink")
    root_manifest = release / "Cargo.toml"
    before = None
    if "Cargo.toml" in paths:
        before = without_site_dependencies(tomllib.loads(root_manifest.read_text(encoding="utf-8")))
    apply("--check")
    apply()
    if before is not None:
        after = without_site_dependencies(tomllib.loads(root_manifest.read_text(encoding="utf-8")))
        if before != after:
            raise ValueError(f"{slug}: root Cargo overlay must only update Shared or localization dependency entries")


def build_snapshot(worktree, artifact_path, site_url, base, slug, build_command):
    update_dioxus_base(worktree, base, slug)
    env = os.environ.copy()
    # A pre-existing target override changes Dioxus' output directory layout.
    for key in ("CARGO_TARGET_DIR", "GH_TOKEN", "GITHUB_TOKEN"):
        env.pop(key, None)
    env["STAYHYDATED_SITE_BASE_PATH"] = f"{base}/{slug}".lstrip("/")
    env["STAYHYDATED_SITE_URL"] = f"{site_url}/{slug}"
    env["MDBOOK_BUILD__CREATE_MISSING"] = "false"
    book = worktree / "book" / "book.toml"
    if book.is_file():
        configured = tomllib.loads(book.read_text(encoding="utf-8")).get("output", {}).get("html", {}).get("site-url")
        if isinstance(configured, str):
            unversioned = f"/{base}" if base else ""
            if configured.startswith(f"{unversioned}/"):
                env["MDBOOK_OUTPUT__HTML__SITE_URL"] = (
                    f"{unversioned}/{slug}/" + configured.removeprefix(f"{unversioned}/")
                )
    print(f"Building {slug} at {env['STAYHYDATED_SITE_URL']}", flush=True)
    command("bash", "-euo", "pipefail", "-c", build_command, cwd=worktree, env=env)
    artifact = worktree / artifact_path
    if not (artifact / "index.html").is_file() or not artifact.resolve().is_relative_to(worktree.resolve()):
        raise ValueError(f"{slug}: no built site index at {artifact_path}")
    version_indexes(artifact, site_url, slug)
    return artifact


def build_clean_snapshot(root, snapshots, revision, master_sha, args, base, slug, overlay):
    worktree = snapshots / "checkouts" / slug
    worktree.parent.mkdir(exist_ok=True)
    artifact = snapshots / "artifacts" / slug
    with ExitStack() as stack:
        checkout(stack, root, worktree, revision)
        if slug != "master":
            overlay_files(root, master_sha, worktree, overlay, slug)
        generated = build_snapshot(worktree, args.artifact_path, args.site_url, base, slug, args.build_command)
        shutil.copytree(generated, artifact, symlinks=True)
    return artifact


def build(args):
    root = args.repo_root.resolve()
    output = args.output.resolve()
    if output.exists():
        raise ValueError("output must not already exist")
    for value in (args.repository, args.skill_repo):
        if value and not REPOSITORY.fullmatch(value):
            raise ValueError("expected GitHub owner/repo")
    if args.max_releases < 1:
        raise ValueError("max releases must be positive")
    if args.artifact_path.is_absolute() or ".." in args.artifact_path.parts:
        raise ValueError("artifact path must be relative to the workspace")
    base = validate_url(args.site_url)
    master_sha = command("git", "rev-parse", "HEAD^{commit}", cwd=root, capture=True).strip()
    if not REVISION.fullmatch(master_sha):
        raise ValueError("unable to determine immutable master revision")
    overlay = {}
    if args.release_overlay:
        if args.release_overlay.is_absolute() or ".." in args.release_overlay.parts:
            raise ValueError("release overlay must be a project-relative manifest path")
        path = args.release_overlay.as_posix()
        overlay = json.loads(command("git", "show", f"{master_sha}:{path}", cwd=root, capture=True))
        if not isinstance(overlay, dict) or any(not slug.startswith("v") or not STABLE.fullmatch(slug[1:]) for slug in overlay):
            raise ValueError("overlay manifest keys must be stable versions, such as v0.15.0")
    tags = release_tags(args.repository, args.release_prefix, args.max_releases, root)
    if not tags:
        print("No published stable release selected; assembling master only.", flush=True)
    with tempfile.TemporaryDirectory(prefix="shared-project-pages-") as temp:
        snapshots = Path(temp).resolve()
        master_artifact = build_clean_snapshot(root, snapshots, master_sha, master_sha, args, base, "master", overlay)
        releases = []
        revisions = []
        for version, tag in tags:
            slug = f"v{version}"
            # A namespace per invocation avoids relying on mutable FETCH_HEAD
            # or changing the source checkout's public tag refs.
            ref = f"refs/shared-pages/{snapshots.name}/{slug}"
            with ExitStack() as refs:
                command("git", "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--depth=1",
                        "origin", f"refs/tags/{tag}:{ref}", cwd=root)
                refs.callback(command, "git", "update-ref", "-d", ref, cwd=root)
                sha = command("git", "rev-parse", ref + "^{commit}", cwd=root, capture=True).strip()
                artifacts = build_clean_snapshot(root, snapshots, sha, master_sha, args, base, slug, overlay)
            releases.append((version, artifacts))
            revisions.append((version, sha))
        stage(
            master_artifact, releases, output,
            skill_repo=args.skill_repo,
            master_revision=master_sha if args.skill_repo else None,
            release_revisions=revisions if args.skill_repo else (),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--repository", required=True, metavar="OWNER/REPO")
    parser.add_argument("--site-url", required=True)
    parser.add_argument("--release-prefix", required=True, help="Primary crate tag prefix or 'none'")
    parser.add_argument("--release-overlay", type=Path, metavar="MANIFEST_PATH")
    parser.add_argument("--max-releases", type=int, default=1)
    parser.add_argument("--artifact-path", type=Path, default=Path("web/dist"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--build-command", required=True)
    parser.add_argument("--skill-repo", metavar="OWNER/REPO")
    try:
        build(parser.parse_args())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

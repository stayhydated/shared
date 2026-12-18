# Versioned Pages skill and user guide

Pick a [Pages release](https://github.com/stayhydated/shared/releases) whose
commit matches the shared crates in your workspace. Each `pages-vX.Y.Z` tag
identifies a single commit. Use that full SHA for Cargo, the build check and
the reusable deployment workflow. Review any separate compatibility workflow
pin independently. Keep your project's own book and skills in place.

The ZIP contains the following files.

| Path | Use |
| --- | --- |
| `docs/index.html` | Open the versioned HTML book offline. Keep its assets beside it. |
| `skills/use-stayhydated-github-pages/` | Install this directory with its Markdown guide, references and Python audit. |
| `skills/use-stayhydated-github-pages/shared.json` | Check the workspace version, tag and exact source commit. |

## Install in a consumer cloud environment

Run this Bash example from the consumer root in a Linux setup script with
Python 3.11+, curl and unzip. Set `SHARED_PAGES_VERSION` to the release
number without the prefix and pin `SHARED_PAGES_SHA256` to the digest in the
reviewed release's `.zip.sha256` file. Keep those two values in the environment
configuration. No Shared checkout is needed.

```bash
(
  set -euo pipefail
  tag="pages-v${SHARED_PAGES_VERSION:?}"
  file="shared-$tag.zip"
  base="$HOME/.local/share/stayhydated"
  name=use-stayhydated-github-pages
  link="$HOME/.agents/skills/$name"
  mkdir -p "$base" "$HOME/.agents/skills"
  tmp=$(mktemp -d "$base/.pages.XXXXXXXX")
  trap 'rm -rf -- "$tmp"' EXIT
  curl -fsSL "https://github.com/stayhydated/shared/releases/download/$tag/$file" -o "$tmp/$file"
  (cd "$tmp" && printf '%s  %s\n' "${SHARED_PAGES_SHA256:?}" "$file" | sha256sum -c -)
  unzip -q "$tmp/$file" -d "$tmp/bundle"
  python3 -B "$tmp/bundle/skills/$name/scripts/audit_consumer.py" .
  if [[ -e "$base/$tag" ]]; then
    diff -qr -x __pycache__ "$tmp/bundle" "$base/$tag"
  else
    mv -T "$tmp/bundle" "$base/$tag"
  fi
  if [[ -L "$link" && $(readlink "$link") == "$base"/pages-v*/skills/"$name" ]]; then
    ln -sfnT "$base/$tag/skills/$name" "$link"
  else
    ln -sT "$base/$tag/skills/$name" "$link"
  fi
)
```

The example assumes the standard site layout. It verifies the download and
runs the source audit before switching the skill. An unrelated installation at
the same path blocks activation. For a new site still under construction,
extract the verified archive and consult its guide before running the audit.
Open `$HOME/.local/share/stayhydated/pages-vX.Y.Z/docs/index.html` to read the
installed book. To roll back, restore the matching Cargo pins and lockfile,
then rerun setup with the previous version and digest.

## Check a site before deployment

Use [check-pages](.github/actions/check-pages/action.yml) in a Linux CI job
with read access. Replace the placeholder with the release commit. The default
build suits a book and site such as Koruma. For a Bevy site such as es-fluent,
add `with: { bevy-demo: "true" }` to the check step. Override `rust-toolchain`,
`dioxus-cli-version` or `trunk-version` when a site needs different tools.

```yaml
jobs:
  site:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: stayhydated/shared/.github/actions/check-pages@<40-character-sha>
```

This checks locked metadata, runs the consumer's locked `xtask` builds in
order, checks for a nonempty `web/dist/index.html`, and detects tracked
lockfile drift. Keep the [deployment workflow](.github/workflows/deploy-pages.yml)
in a separate job with its own permissions and build command. Existing
[compatibility callers](.github/workflows/deploy-pages-compat.yml) can keep
their deployment settings.

## Cut a release

From a clean checkout of the reviewed commit, run `just test-audit`,
`python3 -B -m unittest discover -s scripts` and `just pages-package`.
Packaging uses Python 3.11+ and mdBook 0.5.4 on the committed sources at
`HEAD`. Inspect the ZIP and checksum in `target/pages/`. The normal
`just book-build` development preview is unchanged.

After CI passes, push a new `pages-vX.Y.Z` tag at that commit, matching
`workspace.package.version` in Cargo.toml. The [bundle workflow](.github/workflows/pages-bundle.yml)
checks the version and creates a GitHub release with the archive and checksum.
Use a new workspace version for subsequent releases. Branch pushes do not
publish bundles or crates.

## Add version selection to a project site

Shared does not host a Pages site. The version picker is assembled into each
consumer's own site, including its landing page, demos, and book. Use one
complete build per version. Build `master` at `PROJECT/master` and each
released checkout at `PROJECT/vX.Y.Z`. Build your book, demos, and other
assets for those bases as well; moving an existing Dioxus build into a deeper
directory does not change its compiled asset URLs.

For new Dioxus builds, pass the base to
`WebBuildConfig::github_pages(root).dioxus_base_path(base)`. For an older
release that predates this API, set `web.app.base_path` in the isolated
checkout's Dioxus configuration before running its existing locked build.
Do not change the release tag or its lockfile.

```sh
# Set these to the exact commits used to build the two complete snapshots.
master_sha=$(git -C "$MASTER_CHECKOUT" rev-parse HEAD)
release_sha=$(git -C "$RELEASE_CHECKOUT" rev-parse 'refs/tags/koruma-v0.15.0^{commit}')
test "$release_sha" = "$(git -C "$RELEASE_CHECKOUT" rev-parse HEAD)"

python3 -B /path/to/shared/scripts/build_versioned_site.py \
  --master "$MASTER_CHECKOUT/web/dist" \
  --release "0.15.0=$RELEASE_CHECKOUT/web/dist" \
  --skill-repo stayhydated/koruma --master-revision "$master_sha" \
  --release-revision "0.15.0=$release_sha" --output preview/koruma

python3 -m http.server --bind 127.0.0.1 --directory preview 8765
```

Open <http://127.0.0.1:8765/koruma/> locally. Repeat `--release` and
`--release-revision` for other published stable versions. Pass only releases
whose tags you verified; the assembler cannot infer what source built a
directory. Start with a fresh output path. The latest staged stable release
is the default, and the picker keeps your route and anchor when available.

The site root also serves that latest stable snapshot's `llms.txt`,
`llms-full.txt`, and `llms/` Markdown mirror when present. It never fills
in missing files from an older version or from `master`. Generate absolute
links in each snapshot's LLM index with that snapshot's versioned base URL
so older indexes continue to link to their own Markdown.

For a released version, the skill command uses `npx skills add OWNER/REPO@SHA`.
It pins the project skills to the same immutable commit as that site's
snapshot. Choose a newer release and copy its command to upgrade; the
`master` preview has no skill install command. Omit all skill flags only on
a site that doesn't advertise skill installation.

Preview output is local until you explicitly pass it to the consumer's own
deployment. This command does not enable Pages, deploy, or create releases.

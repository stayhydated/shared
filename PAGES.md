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

## Preview the version picker

Build the static guide from the current commit and any downloaded Pages
release bundles. Keep each ZIP beside its matching `.zip.sha256` file:

```sh
python3 -B scripts/preview_versioned_book.py --output target/pages-preview \
  --release-bundle /path/to/shared-pages-v0.3.0.zip
python3 -m http.server --bind 127.0.0.1 --directory target/pages-preview 8765
```

The version in the example is illustrative. Omit `--release-bundle` when no
releases exist, or repeat it to add several releases. Open
<http://127.0.0.1:8765/>. The index opens the latest stable release, or the
unreleased book when no stable release is available. The unreleased book is
labeled `master`; for a branch preview, it shows the checked-out commit.
Release books are read from their checksum-verified bundles, not rebuilt from
the current checkout. Use a fresh output directory on each build.

The **Pages guide preview** workflow uploads the built site as an Actions
artifact on PRs, pushes to `master`, and after a successful Pages bundle
release. It can also run manually. It includes published stable releases,
not previews or drafts, and does not enable or deploy a GitHub Pages site.

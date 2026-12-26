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
in a separate job with its own permissions and build command.

The check defaults to Rust 1.101.0, the same version pinned by the deployment
workflow. The [compatibility workflow](.github/workflows/deploy-pages-compat.yml)
continues to follow the `stable` channel for existing callers. Only GPUI demo
builds need the additional nightly WebAssembly toolchain.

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
is the default.

Selecting a different version opens one new document so that scripts,
WebAssembly and book assets come from the selected build. The picker looks
up the current route in the staged site index. It keeps the query on a
matching page and keeps the fragment if the destination HTML contains that
ID. A missing page goes straight to the selected version's home page.
Without JavaScript, the version links still open the matching static page
or its fallback.

Browsers with same-origin view transitions can cross-fade between builds
unless the reader prefers reduced motion. Try switching on a demo and partway
through an mdBook chapter, then use Back and Forward. Check the selected
version, the chapter heading, and the version directory of each loaded asset.
In browsers with the Navigation API, an unanchored chapter can also carry its
scroll position across the switch.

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

### Build versioned sites from published releases in GitHub Actions

For a consumer whose site already deploys with a reusable Shared Pages workflow,
pass these inputs alongside its existing build commands and tool versions:

- `versioned-site-url`: the canonical HTTPS project URL without a trailing slash.
- `versioned-release-prefix`: its primary crate tag prefix (for example,
  `koruma-v`). The builder considers published stable GitHub releases for
  that prefix, not sibling-crate releases. Use `none` if no published release
  has the required site sources. This stages only `master/`, with no Skills
  install button or release aliases for LLM docs.
- `versioned-max-releases`: set only when the project can build more than one
  stable release with these commands. Defaults to one.
- `versioned-helper-revision`: the same full Shared commit SHA as the
  workflow reference. The reusable workflow checks out the helper at that SHA.
- `versioned-skills`: set to `true` when the project publishes skills.
- `publish-pages`: leave on for an existing Pages site; set to `false` for
  a build-only consumer. It never enables Pages.

Reuse the existing per-project build commands and artifact path. The helper
builds the latest compatible stable release and the exact current commit in
independent disposable worktrees. Builds receive `STAYHYDATED_SITE_BASE_PATH`
and `STAYHYDATED_SITE_URL`. The helper also sets `web/Dioxus.toml`'s base path in
each disposable checkout for older releases and adjusts first-party links in
the generated LLM index and sitemap to each snapshot's URL. The local command
`scripts/build_versioned_project.py --help` lists standalone equivalents,
including how to increase the count of compatible releases to stage.

For release freshness, run the consumer deploy only after its successful
default-branch push CI has finished publishing, or dispatch it manually after
publishing. A `workflow_run` caller should verify the upstream event was a push
to the same repository and that its checked SHA still equals the default
branch head. Do not download upstream artifacts or deploy a pull-request
checkout.

#### Preview a build-only project

From an AutoVM checkout, build the site's existing `site/` artifact under
`master/`. This command uses temporary worktrees and does not enable or upload
anything to GitHub Pages:

```sh
python3 -B /path/to/shared/scripts/build_versioned_project.py \
  --repository stayhydated/autovm \
  --site-url https://stayhydated.github.io/autovm \
  --release-prefix none --artifact-path site \
  --output preview/autovm --build-command 'cargo xtask build site'

python3 -m http.server --bind 127.0.0.1 --directory preview 8765
```

Open <http://127.0.0.1:8765/autovm/> on the same machine. Use a fresh
output path for each run. For another build-only consumer, replace the
repository, site URL, artifact path, and build command with that project's
existing inputs.

#### Backport a site-only correction to an existing release

A release overlay is optional and never moves a release tag. Use
`versioned-release-overlay: .github/pages-release-overlay.json` with an
explicit entry of this form:

```json
{
  "v0.15.0": {
    "commit": "36621abc8121831aa50b2a902faf6583c84cd483",
    "patch": ".github/pages-overlays/v0.15.0.patch"
  }
}
```

Keep the patch reviewable in the consumer repository. The helper rejects a
mismatched release commit or a patch outside the allowed web UI, Fluent
resources, and site dependency files. Root `Cargo.toml` updates may only
change Shared and localization dependency entries. For example, use this
to backport a language-picker correction without patching a released library
crate. Since tags and published skills remain unchanged, the Skills button
still copies the original release commit. If the caller updates a patch,
re-run the locked site build for both snapshots.

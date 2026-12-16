# stayhydated-xtask

[![Codecov: stayhydated-xtask][codecov-badge]][codecov]

`stayhydated-xtask` provides reusable helpers for maintainers of repository-owned
Rust xtasks. It generates documentation and LLM text outputs, assembles Dioxus
static sites, builds Trunk browser demos, and serves assembled artifacts.

Call these helpers from a consumer's own xtask so project paths, packages,
routes, and optional outputs remain consumer-owned. Follow the
[GitHub Pages integration guidance][adoption] for standard site assembly.
Use the [versioned Pages bundle and CI check](../../PAGES.md) for the
consumer's shared revision.

Requires Rust 1.100 or newer. This is an unpublished Git-sourced package; keep
directly used shared packages on the same revision. Web assembly invokes the
consumer's Dioxus 0.7 Web build with `--locked`; it requires an up-to-date consumer
`Cargo.lock` and generated inputs.

The standalone package uses the shared route and sitemap data without
compiling Dioxus. An xtask that imports a Dioxus web library for its route
manifest still builds that library and its browser dependencies.

## Example

For a consumer using the standard `web/` layout, construct a build plan from
its route manifest. This example inspects the plan without invoking the
external Dioxus CLI:

```rust
use stayhydated_site::{SiteRouteManifest, routing::SiteUrl};
use stayhydated_xtask::web::WebBuildConfig;

fn main() -> anyhow::Result<()> {
    let workspace_root = stayhydated_xtask::workspace_root_from_xtask_manifest()?;
    let manifest = SiteRouteManifest::new(
        SiteUrl::new("https://example.test/project/"),
        ["/", "/demos/"],
    );

    let config = WebBuildConfig::github_pages(&workspace_root)
        .package("web")
        .route_manifest(manifest)
        .build();

    assert_eq!(config.dist_dir, workspace_root.join("web/dist"));
    Ok(())
}
```

Passing that configuration to `stayhydated_xtask::web::build` runs a release
Dioxus Web build with static-site generation and assembles `web/dist`. Declare
consumer-owned demo outputs with `.extra_dir(...)`.

For a named package, the Pages builder uses Cargo metadata to locate
`target/dx/<binary>/release/web/public`. It selects `default-run`, then a sole
binary, then the package name. Without metadata it assumes the package name.
Omitting `.package(...)` keeps the `web` output directory. For a custom target
directory, set `dx_public_dir` explicitly on the build configuration.

[adoption]: https://github.com/stayhydated/shared/blob/master/skills/use-stayhydated-github-pages/SKILL.md
[codecov-badge]: https://codecov.io/github/stayhydated/shared/branch/master/graph/badge.svg?component=stayhydated-xtask
[codecov]: https://app.codecov.io/github/stayhydated/shared

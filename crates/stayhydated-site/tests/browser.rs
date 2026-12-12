use dioxus::prelude::*;
use stayhydated_site::{
    SiteRouteManifest, launch,
    routing::{BasePath, Href, SiteUrl, base_href, dioxus_base_href},
};

#[test]
fn browser_helpers_remain_available() {
    let _: fn(fn() -> Element) = launch;
    let base = dioxus::cli_config::base_path().map(BasePath::new);
    assert_eq!(dioxus_base_href(), base_href(base.as_ref()));
}

#[derive(Clone, Debug, PartialEq, Routable)]
enum TestRoute {
    #[route("/", TestHome)]
    Home {},
    #[route("/guide/", TestGuide)]
    Guide {},
    #[route("/articles/:id/", TestArticle)]
    Article { id: u64 },
}

#[component]
fn TestHome() -> Element {
    rsx! {}
}

#[component]
fn TestGuide() -> Element {
    rsx! {}
}

#[component]
fn TestArticle(id: u64) -> Element {
    rsx! { "{id}" }
}

#[test]
fn project_manifest_uses_every_statically_enumerable_routable_path() {
    let manifest = SiteRouteManifest::project_from_routable::<TestRoute>(SiteUrl::new(
        "https://example.test/project",
    ));

    assert_eq!(
        manifest.application_paths(),
        [Href::new("/"), Href::new("/guide/")]
    );
    assert!(matches!(
        "/articles/42/".parse(),
        Ok(TestRoute::Article { id: 42 })
    ));
    assert!(
        !manifest
            .application_paths()
            .iter()
            .any(|path| path.as_str().contains("articles"))
    );
    assert_eq!(
        manifest.static_paths(),
        [
            Href::new("/book/"),
            Href::new("/llms.txt"),
            Href::new("/llms-full.txt"),
        ]
    );
}

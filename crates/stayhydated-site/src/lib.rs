use dioxus::prelude::Element;

pub mod route_cache;

#[doc(inline)]
pub use stayhydated_site_data::{SiteRouteManifest, routing, sitemap};

/// Launches the repository's browser-only Dioxus application.
pub fn launch(app: fn() -> Element) {
    dioxus::launch(app);
}

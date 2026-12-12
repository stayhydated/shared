//! Routing and sitemap data shared by the browser and standalone build tools.
//! The site crate enables the Dioxus adapters on these same types.

mod manifest;
pub mod routing;
pub mod sitemap;

pub use manifest::SiteRouteManifest;

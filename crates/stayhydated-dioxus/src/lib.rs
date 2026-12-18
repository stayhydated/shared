mod app;
mod embedded_demo;
mod landing;
#[cfg(feature = "locale-picker")]
pub mod locale;
mod portal;
mod project;
mod project_site;
mod single_page;

pub use app::{StayhydatedDioxusApp, StayhydatedDocumentAssets, StayhydatedRouterApp};
pub use embedded_demo::StayhydatedEmbeddedDemoProjectApp;
pub use landing::StayhydatedProjectLanding;
pub use portal::{StayhydatedProjectPortal, StayhydatedProjectPortalShell};
pub use project::{Project, StayhydatedProjectPageMetadata};
pub use project_site::{ProjectSite, StayhydatedProjectApp, StayhydatedProjectSitePortal};
pub use single_page::StayhydatedSinglePageProjectApp;
pub use stayhydated_dioxus_core::{
    CodeBlock, DemoCard, DemoCardAccent, DemoGallery, DemoGalleryColumns, DemoGalleryItem,
    DisplayText, FullscreenDemoFrame, Href, LandingLink, LandingTheme, NavigationTarget,
    PortalAccent, PortalDestination, ProjectLanding, ProjectPageMetadata, ProjectPortal,
    ProjectPortalShell, ShaderBackground, TabContent, TabList, TabTrigger, Tabs, TabsOrientation,
    page_entry_reveal_style, project_document_title, select, surface_reveal_style,
};

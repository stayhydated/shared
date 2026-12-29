use dioxus::prelude::*;
use stayhydated_dioxus::{NavigationTarget, StayhydatedProjectPortalShell};

use crate::{
    site::{
        constants::{PROJECT, VERSION},
        routing::PageKind,
    },
    terminal,
};

#[component]
pub(crate) fn TerminalDemoPage() -> Element {
    let mut terminal = use_signal(terminal::TerminalDemo::default);

    rsx! {
        StayhydatedProjectPortalShell {
            project: PROJECT,
            version: VERSION,
            home: NavigationTarget::Internal(crate::site::routing::app_route(PageKind::Home)),
            div { class: "demo-page sum-terminal-demo",
                div {
                    id: terminal::TERMINAL_MOUNT_ID,
                    class: "sum-ratzilla-terminal",
                    role: "textbox",
                    tabindex: "0",
                    aria_label: "Enter a sum-numbers-ai terminal command",
                    onresize: move |_| terminal.write().resize(),
                    onkeydown: move |event| terminal.write().keydown(event),
                }
            }
        }
    }
}

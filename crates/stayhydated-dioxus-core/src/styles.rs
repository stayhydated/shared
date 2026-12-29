use dioxus::prelude::*;

#[component]
pub fn SharedStyles() -> Element {
    rsx! {
        document::Stylesheet { href: asset!("./theme.css") }
        document::Stylesheet { href: asset!("./layout.css") }
        document::Stylesheet { href: asset!("./cards.css") }
        document::Stylesheet { href: asset!("./motion.css") }
        document::Stylesheet { href: asset!("./demo.css") }
        document::Stylesheet { href: asset!("./portal.css") }
        document::Stylesheet { href: asset!("./dx-components-theme.css") }
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn shared_dx_components_theme_exposes_expected_tokens() {
        let theme = include_str!("dx-components-theme.css");

        assert!(theme.contains("--primary-color"));
        assert!(theme.contains("--focused-border-color"));
    }

    #[test]
    fn skills_tooltip_preserves_command_case() {
        let code = rule(include_str!("layout.css"), ".skills-command-tooltip code");
        assert!(code.contains("text-transform: none"));
    }

    #[test]
    fn tab_grid_respects_hidden_panels() {
        let css = include_str!("demo.css");
        let visible = rule(css, ".collection-module-content:not([hidden])");
        assert!(visible.contains("display: grid"));
        assert!(!css.contains(".collection-module-content {"));
    }

    #[test]
    fn skills_command_tooltip_uses_a_yellow_border() {
        let layout_css = include_str!("layout.css");

        assert!(layout_css.contains("border: 1px solid rgba(255, 255, 0, 0.72)"));
        assert!(layout_css.contains("0 0 18px rgba(255, 255, 0, 0.34)"));
        assert!(layout_css.contains("0 0 44px rgba(255, 255, 0, 0.16)"));
        assert!(!layout_css.contains("rgba(255, 0, 230, 0.58)"));
    }

    #[test]
    fn portal_header_constrains_and_wraps_project_copy() {
        let portal_css = include_str!("portal.css");
        let title_copy_rule = rule(portal_css, ".portal-title-copy");
        let version_rule = rule(portal_css, ".portal-version");
        let tagline_rule = rule(portal_css, ".portal-header p");

        assert!(title_copy_rule.contains("flex: 1 1 auto"));
        assert!(title_copy_rule.contains("min-width: 0"));
        assert!(version_rule.contains("flex: 0 0 auto"));
        assert!(version_rule.contains("white-space: nowrap"));
        assert!(tagline_rule.contains("width: 100%"));
        assert!(tagline_rule.contains("min-width: 0"));
        assert!(tagline_rule.contains("overflow-wrap: anywhere"));
        assert!(tagline_rule.contains("white-space: normal"));
    }

    #[test]
    fn portal_width_is_capped_at_sixteen_ninths_of_viewport_height() {
        let portal_css = include_str!("portal.css");
        let portal_rule = rule(portal_css, ".project-portal");

        assert!(portal_rule.contains("width: 100%"));
        assert!(portal_rule.contains("max-width: 177.777778vh"));
        assert!(portal_rule.contains("max-width: 177.777778dvh"));
        assert!(portal_rule.contains("margin-inline: auto"));
    }

    #[test]
    fn narrow_portals_reserve_a_row_for_embedded_demos() {
        let (_, narrow) = include_str!("portal.css")
            .split_once("@media (max-width: 720px), (orientation: portrait)")
            .expect("narrow and portrait portal layout");
        let demo_rule = rule(narrow, ".project-portal:has(> .fullscreen-demo)");

        assert!(demo_rule.contains("grid-template-rows: auto minmax(0, 1fr)"));
    }

    fn rule<'a>(css: &'a str, selector: &str) -> &'a str {
        css.split_once(&format!("{selector} {{"))
            .and_then(|(_, declarations)| declarations.split_once('}'))
            .map(|(declarations, _)| declarations)
            .unwrap_or_else(|| panic!("missing CSS rule for {selector}"))
    }
}

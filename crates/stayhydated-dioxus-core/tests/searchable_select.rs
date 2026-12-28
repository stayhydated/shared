use std::rc::Rc;

use dioxus::core::{ElementId, Mutation, NoOpMutations};
use dioxus::html::{
    HasFileData, HasFormData, HasKeyboardData, HasMouseData, HasPointerData,
    InteractionElementOffset, InteractionLocation, ModifiersInteraction, PointerInteraction,
    geometry::{ClientPoint, ElementPoint, PagePoint, ScreenPoint},
    input_data::{MouseButton, MouseButtonSet, keyboard_types},
};
use dioxus::prelude::*;
use stayhydated_dioxus_core::select::{SearchableSelect, SelectItem};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Locale {
    En,
    Fr,
    De,
}

#[component]
fn LanguageSelect() -> Element {
    let mut locale = use_signal(|| Some(Locale::En));

    rsx! {
        SearchableSelect::<Locale> {
            items: vec![
                SelectItem::new(Locale::En, "English"),
                SelectItem::new(Locale::Fr, "Français").with_icon("/flags/fr.svg"),
                SelectItem { disabled: true, ..SelectItem::new(Locale::De, "Deutsch") },
            ],
            aria_label: "Language",
            placeholder: "Search languages...",
            empty_message: "No languages found",
            option_language: |locale: Locale| match locale {
                Locale::En => "en-US",
                Locale::Fr => "fr-FR",
                Locale::De => "de-DE",
            },
            value: Some(locale.into()),
            on_value_change: move |value| locale.set(value),
        }
        output { "{locale():?}" }
    }
}

fn settle(dom: &mut VirtualDom) {
    // Effects register option labels and update popup visibility after rendering.
    for _ in 0..10 {
        dom.render_immediate(&mut NoOpMutations);
    }
}

fn language_select() -> (VirtualDom, ElementId) {
    select_app(LanguageSelect)
}

fn select_app(app: fn() -> Element) -> (VirtualDom, ElementId) {
    static EVENTS: std::sync::Once = std::sync::Once::new();
    EVENTS.call_once(|| dioxus::html::set_event_converter(Box::new(TestEventConverter)));
    let mut dom = VirtualDom::new(app);
    let mutations = dom.rebuild_to_vec();
    let input = mutations
        .edits
        .iter()
        .find_map(|edit| match edit {
            Mutation::NewEventListener { name, id } if name == "input" => Some(*id),
            _ => None,
        })
        .expect("search input has an input handler");
    settle(&mut dom);
    (dom, input)
}

fn type_query(dom: &mut VirtualDom, input: ElementId, query: &str) {
    let data = dioxus::html::PlatformEventData::new(Box::new(query.to_owned()));
    dom.runtime()
        .handle_event("input", Event::new(Rc::new(data), true).into_any(), input);
    settle(dom);
}

fn press_key(dom: &mut VirtualDom, input: ElementId, key: Key) {
    dispatch_key(dom, input, key, false);
}

fn dispatch_key(
    dom: &mut VirtualDom,
    input: ElementId,
    key: Key,
    composing: bool,
) -> Event<dyn std::any::Any> {
    let data = dioxus::html::PlatformEventData::new(Box::new(KeyData { key, composing }));
    let event = Event::new(Rc::new(data), true).into_any();
    dom.runtime().handle_event("keydown", event.clone(), input);
    settle(dom);
    event
}

// Renderer event data drives the actual component handlers in the virtual DOM.
struct TestEventConverter;

macro_rules! event_converter {
    (enum Event {
        $(
            #[convert = $converter:ident]
            #[events = [$($events:tt)*]]
            $(#[raw = [$($raw:tt)*]])?
            $group:ident($data:ident),
        )*
    }) => {
        impl dioxus::html::HtmlEventConverter for TestEventConverter {
            $(
                fn $converter(&self, event: &dioxus::html::PlatformEventData) -> dioxus::html::$data {
                    event_converter!(@data $data, event)
                }
            )*
        }
    };
    (@data FormData, $event:ident) => {
        FormData::new(InputData($event.downcast::<String>().unwrap().clone()))
    };
    (@data KeyboardData, $event:ident) => {
        KeyboardData::new($event.downcast::<KeyData>().unwrap().clone())
    };
    (@data MouseData, $event:ident) => {
        MouseData::new(*$event.downcast::<TestPoint>().unwrap())
    };
    (@data PointerData, $event:ident) => {
        PointerData::new(*$event.downcast::<TestPoint>().unwrap())
    };
    (@data $data:ident, $event:ident) => {{
        let _ = $event;
        panic!("unsupported test event: {}", stringify!($data))
    }};
}

dioxus::html::with_html_event_groups!(event_converter);

struct InputData(String);

impl HasFileData for InputData {
    fn files(&self) -> Vec<dioxus::html::FileData> {
        Vec::new()
    }
}

impl HasFormData for InputData {
    fn value(&self) -> String {
        self.0.clone()
    }

    fn valid(&self) -> bool {
        true
    }

    fn values(&self) -> Vec<(String, dioxus::html::FormValue)> {
        Vec::new()
    }

    fn as_any(&self) -> &dyn std::any::Any {
        self
    }
}

#[derive(Clone)]
struct KeyData {
    key: Key,
    composing: bool,
}

impl ModifiersInteraction for KeyData {
    fn modifiers(&self) -> keyboard_types::Modifiers {
        keyboard_types::Modifiers::empty()
    }
}

impl HasKeyboardData for KeyData {
    fn key(&self) -> Key {
        self.key.clone()
    }

    fn code(&self) -> keyboard_types::Code {
        keyboard_types::Code::Unidentified
    }

    fn location(&self) -> keyboard_types::Location {
        keyboard_types::Location::Standard
    }

    fn is_auto_repeating(&self) -> bool {
        false
    }

    fn is_composing(&self) -> bool {
        self.composing
    }

    fn as_any(&self) -> &dyn std::any::Any {
        self
    }
}

#[derive(Clone, Copy)]
struct TestPoint(f64, &'static str);

impl InteractionLocation for TestPoint {
    fn client_coordinates(&self) -> ClientPoint {
        ClientPoint::new(self.0, 0.0)
    }

    fn screen_coordinates(&self) -> ScreenPoint {
        ScreenPoint::new(self.0, 0.0)
    }

    fn page_coordinates(&self) -> PagePoint {
        PagePoint::new(self.0, 0.0)
    }
}

impl InteractionElementOffset for TestPoint {
    fn element_coordinates(&self) -> ElementPoint {
        ElementPoint::new(self.0, 0.0)
    }
}

impl ModifiersInteraction for TestPoint {
    fn modifiers(&self) -> keyboard_types::Modifiers {
        keyboard_types::Modifiers::empty()
    }
}

impl PointerInteraction for TestPoint {
    fn trigger_button(&self) -> Option<MouseButton> {
        Some(MouseButton::Primary)
    }

    fn held_buttons(&self) -> MouseButtonSet {
        MouseButtonSet::empty()
    }
}

impl HasMouseData for TestPoint {
    fn as_any(&self) -> &dyn std::any::Any {
        self
    }
}

impl HasPointerData for TestPoint {
    fn pointer_id(&self) -> i32 {
        1
    }
    fn pointer_type(&self) -> String {
        self.1.into()
    }
    fn is_primary(&self) -> bool {
        true
    }
    fn width(&self) -> f64 {
        1.0
    }
    fn height(&self) -> f64 {
        1.0
    }
    fn pressure(&self) -> f32 {
        0.5
    }
    fn tangential_pressure(&self) -> f32 {
        0.0
    }
    fn tilt_x(&self) -> i32 {
        0
    }
    fn tilt_y(&self) -> i32 {
        0
    }
    fn twist(&self) -> i32 {
        0
    }
    fn as_any(&self) -> &dyn std::any::Any {
        self
    }
}

fn filtered_options<const N: usize>(
    dom: &mut VirtualDom,
    input: ElementId,
    query: &str,
) -> [ElementId; N] {
    let data = dioxus::html::PlatformEventData::new(Box::new(query.to_owned()));
    dom.runtime()
        .handle_event("input", Event::new(Rc::new(data), true).into_any(), input);
    dom.render_immediate_to_vec()
        .edits
        .iter()
        .filter_map(|edit| match edit {
            Mutation::NewEventListener { name, id } if name == "pointerdown" => Some(*id),
            _ => None,
        })
        .collect::<Vec<_>>()
        .try_into()
        .expect("each matching option handles pointer events")
}

fn point(
    dom: &mut VirtualDom,
    option: ElementId,
    name: &'static str,
    x: f64,
    pointer_type: &'static str,
) {
    let data = dioxus::html::PlatformEventData::new(Box::new(TestPoint(x, pointer_type)));
    dom.runtime()
        .handle_event(name, Event::new(Rc::new(data), true).into_any(), option);
    settle(dom);
}

#[test]
fn touch_keeps_the_option_mounted_until_click_and_ignores_drags() {
    let (mut dom, input) = language_select();
    let [option] = filtered_options(&mut dom, input, "Français");
    for distance in [7.0, 5.0] {
        point(&mut dom, option, "pointerdown", 100.0, "touch");
        point(&mut dom, option, "pointerup", 100.0 + distance, "touch");
        let released = dioxus::ssr::render(&dom);
        assert!(released.contains("Some(En)"), "{released}");
        assert!(released.contains("role=\"option\""), "{released}");

        // A browser can synthesize the click at the original touch position.
        point(&mut dom, option, "click", 100.0, "touch");
        let clicked = dioxus::ssr::render(&dom);
        if distance > 5.0 {
            assert!(clicked.contains("Some(En)"), "{clicked}");
            assert!(clicked.contains("role=\"option\""), "{clicked}");
        } else {
            assert!(clicked.contains("Some(Fr)"), "{clicked}");
            assert!(!clicked.contains("role=\"option\""), "{clicked}");
        }
    }
}

#[test]
fn dragging_between_options_does_not_consume_the_next_click() {
    let (mut dom, input) = language_select();
    let [english, french] = filtered_options(&mut dom, input, "n");
    point(&mut dom, english, "pointerdown", 100.0, "mouse");
    point(&mut dom, french, "pointerup", 150.0, "mouse");
    let released = dioxus::ssr::render(&dom);
    assert!(released.contains("Some(En)"), "{released}");

    // The browser targets the listbox for this drag. A later option click is independent.
    point(&mut dom, french, "click", 0.0, "");
    let clicked = dioxus::ssr::render(&dom);
    assert!(clicked.contains("Some(Fr)"), "{clicked}");
}

#[test]
fn click_without_pointer_input_only_selects_enabled_options() {
    let (mut dom, input) = language_select();
    let [disabled] = filtered_options(&mut dom, input, "Deutsch");
    point(&mut dom, disabled, "click", 0.0, "");
    let rendered = dioxus::ssr::render(&dom);
    assert!(rendered.contains("Some(En)"), "{rendered}");
    assert!(rendered.contains("role=\"option\""), "{rendered}");

    let [enabled] = filtered_options(&mut dom, input, "Français");
    point(&mut dom, enabled, "click", 0.0, "");
    let rendered = dioxus::ssr::render(&dom);
    assert!(rendered.contains("Some(Fr)"), "{rendered}");
    assert!(!rendered.contains("role=\"option\""), "{rendered}");
}

#[test]
fn language_labels_carry_their_own_tags_without_affecting_selection() {
    let (mut dom, input) = language_select();
    type_query(&mut dom, input, "français");
    let filtered = dioxus::ssr::render(&dom);
    assert!(
        filtered.contains("lang=\"fr-FR\" dir=\"auto\""),
        "{filtered}"
    );
    assert!(filtered.contains(">Français</span>"), "{filtered}");
    assert!(!filtered.contains("lang=\"en-US\""), "{filtered}");
    press_key(&mut dom, input, Key::ArrowDown);
    press_key(&mut dom, input, Key::Enter);
    assert!(dioxus::ssr::render(&dom).contains("Some(Fr)"));
}

#[test]
fn search_filters_labels_and_reports_empty_results_without_changing_selection() {
    let (mut dom, input) = language_select();
    let initial = dioxus::ssr::render(&dom);
    assert!(initial.contains("role=\"combobox\""));
    assert!(initial.contains("aria-label=\"Language\""));
    assert!(initial.contains("placeholder=\"Search languages...\""));
    assert!(initial.contains("value=\"English\""));

    type_query(&mut dom, input, " fRaN ");
    let filtered = dioxus::ssr::render(&dom);
    assert!(filtered.contains("Français"));
    assert!(!filtered.contains("English"));
    assert!(!filtered.contains("Deutsch"));
    assert!(!filtered.contains("No languages found"));
    assert!(filtered.contains("Some(En)"));

    type_query(&mut dom, input, "no such language");
    let empty = dioxus::ssr::render(&dom);
    assert!(empty.contains("No languages found"));
    assert!(!empty.contains("role=\"option\""));
    assert!(empty.contains("Some(En)"));

    type_query(&mut dom, input, "");
    let cleared = dioxus::ssr::render(&dom);
    assert_eq!(cleared.matches("role=\"option\"").count(), 3);
    assert!(!cleared.contains("No languages found"));
}

#[test]
fn keyboard_selects_filtered_typed_value_and_reopening_clears_search() {
    let (mut dom, input) = language_select();
    type_query(&mut dom, input, "fran");
    press_key(&mut dom, input, Key::ArrowDown);
    let focused = dioxus::ssr::render(&dom);
    assert!(focused.contains("aria-activedescendant="));
    assert!(focused.contains("data-highlighted=true"), "{focused}");

    press_key(&mut dom, input, Key::Enter);
    let selected = dioxus::ssr::render(&dom);
    assert!(selected.contains("Some(Fr)"));
    assert!(selected.contains("value=\"Français\""));
    assert!(selected.contains("aria-expanded=false"));

    assert!(selected.contains("/flags/fr.svg"));
    press_key(&mut dom, input, Key::ArrowDown);
    let reopened = dioxus::ssr::render(&dom);
    assert!(reopened.contains("value=\"\""));
    assert!(reopened.contains("/flags/fr.svg"));
    assert!(reopened.contains("loading=\"lazy\""));
    assert!(reopened.contains("aria-hidden=\"true\""));
    assert_eq!(reopened.matches("role=\"option\"").count(), 3);
}

#[test]
fn composing_keys_leave_the_search_and_selection_to_the_input_method() {
    let (mut dom, input) = language_select();
    type_query(&mut dom, input, "fran");
    press_key(&mut dom, input, Key::ArrowDown);
    for key in [Key::Enter, Key::Escape, Key::ArrowUp, Key::ArrowDown] {
        let event = dispatch_key(&mut dom, input, key, true);
        let popup = dioxus::ssr::render(&dom);
        assert!(popup.contains("Some(En)"), "{popup}");
        assert!(popup.contains("aria-expanded=true"));
        assert!(popup.contains("value=\"fran\""));
        assert!(event.default_action_enabled());
    }
    press_key(&mut dom, input, Key::Enter);
    assert!(dioxus::ssr::render(&dom).contains("Some(Fr)"));
}

#[test]
fn disabled_match_cannot_be_selected_and_escape_restores_previous_label() {
    let (mut dom, input) = language_select();
    type_query(&mut dom, input, "deutsch");
    let filtered = dioxus::ssr::render(&dom);
    assert!(filtered.contains("Deutsch"));
    assert!(filtered.contains("aria-disabled=true"), "{filtered}");

    press_key(&mut dom, input, Key::ArrowDown);
    press_key(&mut dom, input, Key::Enter);
    let unchanged = dioxus::ssr::render(&dom);
    assert!(unchanged.contains("Some(En)"));
    assert!(unchanged.contains("aria-expanded=true"));

    press_key(&mut dom, input, Key::Escape);
    let closed = dioxus::ssr::render(&dom);
    assert!(closed.contains("Some(En)"));
    assert!(closed.contains("value=\"English\""));
    assert!(closed.contains("aria-expanded=false"));
}

#[component]
fn ChangingItemsSelect() -> Element {
    let mut selected = use_signal(|| None::<Locale>);
    let items = if selected() == Some(Locale::Fr) {
        vec![SelectItem::new(Locale::Fr, "Français canadien").with_icon("/flags/ca.svg")]
    } else {
        vec![
            SelectItem::new(Locale::En, "English"),
            SelectItem::new(Locale::Fr, "Français").with_icon("/flags/fr.svg"),
        ]
    };
    rsx! {
        SearchableSelect::<Locale> {
            items, aria_label: "Language", value: Some(selected.into()),
            default_value: Locale::En,
            on_value_change: move |next| selected.set(next),
        }
        output { "{selected():?}" }
    }
}

#[test]
fn controlled_none_overrides_default_and_replacement_items_refresh_the_index_and_label() {
    let (mut dom, input) = select_app(ChangingItemsSelect);
    let initial = dioxus::ssr::render(&dom);
    assert!(initial.contains("value=\"\""));
    assert!(!initial.contains("role=\"option\""));
    type_query(&mut dom, input, "fran");
    press_key(&mut dom, input, Key::ArrowDown);
    press_key(&mut dom, input, Key::Enter);
    let selected = dioxus::ssr::render(&dom);
    assert!(selected.contains("Some(Fr)"));
    assert!(selected.contains("value=\"Français canadien\""));
    assert!(selected.contains("/flags/ca.svg"));
    assert!(!selected.contains("/flags/fr.svg"));
    press_key(&mut dom, input, Key::ArrowDown);
    let reopened = dioxus::ssr::render(&dom);
    assert!(reopened.contains("/flags/ca.svg"));
    assert!(reopened.contains("loading=\"lazy\""));
    assert!(reopened.contains("aria-hidden=\"true\""));
    assert_eq!(reopened.matches("role=\"option\"").count(), 1);
    assert!(reopened.contains("Français canadien"));
    type_query(&mut dom, input, "english");
    assert!(dioxus::ssr::render(&dom).contains("No matches found"));
}

#[component]
fn LargeSelect() -> Element {
    rsx! {
        SearchableSelect::<usize> {
            items: (0..5_027).map(|index| SelectItem::new(index, format!("Area {index:04}"))).collect(),
            aria_label: "Area", default_value: 0,
        }
    }
}

#[test]
fn large_catalog_search_reaches_the_last_item_and_closed_popup_has_no_option_rows() {
    let (mut dom, input) = select_app(LargeSelect);
    assert!(!dioxus::ssr::render(&dom).contains("role=\"option\""));
    type_query(&mut dom, input, "area 5026");
    let filtered = dioxus::ssr::render(&dom);
    assert_eq!(filtered.matches("role=\"option\"").count(), 1);
    press_key(&mut dom, input, Key::End);
    press_key(&mut dom, input, Key::Enter);
    let selected = dioxus::ssr::render(&dom);
    assert!(selected.contains("value=\"Area 5026\""));
    assert!(!selected.contains("role=\"option\""));
}

#[test]
fn navigation_wraps_skips_disabled_options_and_handles_no_matches() {
    let (mut dom, input) = language_select();
    for (keys, expected) in [
        ([Key::ArrowDown, Key::ArrowDown], "Some(Fr)"),
        ([Key::ArrowUp, Key::ArrowDown], "Some(En)"),
        ([Key::ArrowUp, Key::ArrowUp], "Some(En)"),
        ([Key::ArrowDown, Key::ArrowUp], "Some(Fr)"),
    ] {
        for key in keys {
            press_key(&mut dom, input, key);
        }
        press_key(&mut dom, input, Key::Enter);
        let selected = dioxus::ssr::render(&dom);
        assert!(selected.contains(expected), "{selected}");
        assert!(selected.contains("aria-expanded=false"));
    }
    type_query(&mut dom, input, "no match");
    for key in [
        Key::ArrowDown,
        Key::ArrowUp,
        Key::Home,
        Key::End,
        Key::Enter,
    ] {
        press_key(&mut dom, input, key);
    }
    let empty = dioxus::ssr::render(&dom);
    assert!(empty.contains("Some(Fr)"));
    assert!(!empty.contains("aria-activedescendant="));
}

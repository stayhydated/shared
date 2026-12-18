//! Build endonym-labeled options for a site's existing typed locale picker.
//!
//! Use the application's es-fluent manager to switch languages and translate
//! picker chrome. Each option names itself instead of following the UI language.

use iso_types::{
    LanguageIdentifier,
    icu_locale::{
        LanguageIdentifier as IcuLanguageIdentifier, Locale,
        names::{
            LanguageDisplay, LanguageIdentifierDisplayName, LanguageIdentifierDisplayNameOptions,
        },
    },
};
use stayhydated_dioxus_core::select::SelectItem;
use writeable::TryWriteable as _;

/// Build searchable options from the app's configured `#[iso_locale]` values.
///
/// A language with a single configured locale gets a short name, for example
/// “English” or “Français”. Multiple variants of one language keep their
/// script or region to distinguish the choices. Labels use ICU data from
/// iso-types and never depend on the active es-fluent UI locale. If ICU lacks a
/// name, the canonical locale tag remains visible instead.
pub fn items<T>(values: impl IntoIterator<Item = T>) -> Vec<SelectItem<T>>
where
    T: Clone + Into<LanguageIdentifier>,
{
    let locales = values
        .into_iter()
        .map(|value| {
            let id: LanguageIdentifier = value.clone().into();
            let tag = id.to_string();
            let locale = tag.parse::<IcuLanguageIdentifier>().ok();
            (value, tag, locale)
        })
        .collect::<Vec<_>>();

    let mut language_counts = std::collections::HashMap::new();
    for (_, _, locale) in &locales {
        if let Some(locale) = locale {
            *language_counts.entry(locale.language).or_insert(0) += 1;
        }
    }

    locales
        .into_iter()
        .map(|(value, tag, locale)| {
            let label = locale
                .and_then(|locale| {
                    let distinguish = language_counts[&locale.language] > 1;
                    endonym(locale, distinguish)
                })
                .unwrap_or(tag);
            SelectItem::new(value, label)
        })
        .collect()
}

fn endonym(locale: IcuLanguageIdentifier, distinguish: bool) -> Option<String> {
    let display: Locale = locale.clone().into();
    let target = if distinguish {
        locale
    } else {
        locale.language.into()
    };
    let mut options = LanguageIdentifierDisplayNameOptions::default();
    options.language_display = Some(LanguageDisplay::Standard);
    let name =
        LanguageIdentifierDisplayName::try_new_heavy((&display).into(), target, options).ok()?;
    let borrowed = name.as_borrowed();
    let text = borrowed.try_write_to_string().ok()?;
    let mut chars = text.chars();
    let first = chars.next()?;
    Some(first.to_uppercase().chain(chars).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn single_language_choices_use_short_endonyms() {
        let options = items([
            iso_types::langid!("en-US"),
            iso_types::langid!("fr-FR"),
            iso_types::langid!("zh-CN"),
        ]);
        assert_eq!(
            options
                .iter()
                .map(|option| option.label.as_str())
                .collect::<Vec<_>>(),
            ["English", "Français", "中文"]
        );
        assert_eq!(options[1].value, iso_types::langid!("fr-FR"));
    }

    #[test]
    fn multiple_variants_of_one_language_remain_distinct() {
        let options = items([
            iso_types::langid!("en-US"),
            iso_types::langid!("en-GB"),
            iso_types::langid!("fr-FR"),
        ]);
        assert_ne!(options[0].label, options[1].label);
        assert!(options[0].label.starts_with("English"));
        assert!(options[1].label.starts_with("English"));
        assert_eq!(options[2].label, "Français");
    }

    #[test]
    fn chinese_scripts_get_distinct_labels_in_their_own_scripts() {
        let options = items([
            iso_types::langid!("zh-Hans-CN"),
            iso_types::langid!("zh-Hant-TW"),
        ]);
        assert!(options[0].label.contains("简体"), "{:?}", options[0]);
        assert!(options[1].label.contains("繁體"), "{:?}", options[1]);
    }
}

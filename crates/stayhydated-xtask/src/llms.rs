use std::borrow::Cow;
use std::collections::{BTreeMap, HashSet};
use std::fs;
use std::path::Path;

use anyhow::Context as _;
use bon::Builder;
use mdbook_driver::MDBook;
use mdbook_driver::book::BookItem;
use path_slash::PathExt as _;
use percent_encoding::{AsciiSet, NON_ALPHANUMERIC, percent_decode_str, utf8_percent_encode};
use pulldown_cmark::{Event, LinkType, Parser, Tag};

// Keep URL path separators and unreserved characters in the Markdown link.
const CHAPTER_PATH: &AsciiSet = &NON_ALPHANUMERIC
    .remove(b'/')
    .remove(b'-')
    .remove(b'.')
    .remove(b'_')
    .remove(b'~');

#[derive(Builder)]
pub struct LlmsConfig<'a> {
    pub book_root: &'a Path,
    pub llms_path: &'a Path,
    pub llms_full_path: &'a Path,
    pub llms_markdown_dir: &'a Path,
    pub base_url: &'a str,
    pub markdown_dir_name: &'a str,
}

pub fn build_workspace_llms(
    workspace_root: &Path,
    base_url: &str,
    markdown_dir_name: Option<&str>,
) -> anyhow::Result<()> {
    let markdown_dir_name = markdown_dir_name.unwrap_or("llms");
    let output_dir = workspace_root.join("web").join("public");
    let book_root = workspace_root.join("book");
    let llms_path = output_dir.join("llms.txt");
    let llms_full_path = output_dir.join("llms-full.txt");
    let llms_markdown_dir = output_dir.join(markdown_dir_name);

    build(
        LlmsConfig::builder()
            .book_root(&book_root)
            .llms_path(&llms_path)
            .llms_full_path(&llms_full_path)
            .llms_markdown_dir(&llms_markdown_dir)
            .base_url(base_url)
            .markdown_dir_name(markdown_dir_name)
            .build(),
    )
}

struct ChapterInfo<'a> {
    name: &'a str,
    path: String,
    content: &'a str,
}

pub fn build(config: LlmsConfig<'_>) -> anyhow::Result<()> {
    println!("Building llms.txt to {}", config.llms_path.display());
    println!(
        "Building llms-full.txt to {}",
        config.llms_full_path.display()
    );
    println!(
        "Building llms Markdown files to {}",
        config.llms_markdown_dir.display()
    );

    let mdbook = MDBook::load(config.book_root)
        .with_context(|| format!("Failed to load book from {}", config.book_root.display()))?;

    let chapters: Vec<ChapterInfo<'_>> = mdbook
        .iter()
        .filter_map(|item| match item {
            BookItem::Chapter(chapter) if !chapter.is_draft_chapter() => Some(chapter),
            _ => None,
        })
        .map(|chapter| {
            let path = chapter
                .path
                .as_ref()
                .with_context(|| format!("Missing path for book chapter '{}'", chapter.name))?;

            Ok(ChapterInfo {
                name: &chapter.name,
                path: book_markdown_path(path)?,
                content: &chapter.content,
            })
        })
        .collect::<anyhow::Result<_>>()?;

    let llms_txt = build_llms_txt(&chapters, config.base_url, config.markdown_dir_name);
    let llms_full_txt = build_llms_full_txt(&chapters, config.markdown_dir_name);

    ensure_parent_dir(config.llms_path)?;
    ensure_parent_dir(config.llms_full_path)?;
    write_llms_markdown_files(&chapters, config.llms_markdown_dir)?;

    fs::write(config.llms_path, llms_txt)
        .with_context(|| format!("Failed to write llms.txt to {}", config.llms_path.display()))?;

    fs::write(config.llms_full_path, llms_full_txt).with_context(|| {
        format!(
            "Failed to write llms-full.txt to {}",
            config.llms_full_path.display()
        )
    })?;

    println!("llms.txt and llms-full.txt built successfully");
    Ok(())
}

fn ensure_parent_dir(path: &Path) -> anyhow::Result<()> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)
            .with_context(|| format!("Failed to create output directory {}", parent.display()))?;
    }
    Ok(())
}

fn book_markdown_path(path: &Path) -> anyhow::Result<String> {
    path.to_slash()
        .map(|path| path.into_owned())
        .with_context(|| format!("Book chapter path is not valid UTF-8: {}", path.display()))
}

fn write_llms_markdown_files(
    chapters: &[ChapterInfo<'_>],
    llms_markdown_dir: &Path,
) -> anyhow::Result<()> {
    if llms_markdown_dir.exists() {
        fs::remove_dir_all(llms_markdown_dir).with_context(|| {
            format!(
                "Failed to clear existing llms Markdown directory {}",
                llms_markdown_dir.display()
            )
        })?;
    }

    fs::create_dir_all(llms_markdown_dir).with_context(|| {
        format!(
            "Failed to create llms Markdown directory {}",
            llms_markdown_dir.display()
        )
    })?;

    for chapter in chapters {
        let path = llms_markdown_dir.join(&chapter.path);
        ensure_parent_dir(&path)?;
        fs::write(&path, chapter.content)
            .with_context(|| format!("Failed to write llms Markdown file {}", path.display()))?;
    }

    Ok(())
}

fn build_llms_txt(chapters: &[ChapterInfo<'_>], base_url: &str, markdown_dir_name: &str) -> String {
    let base_url = base_url.trim_end_matches('/');
    let directory = utf8_percent_encode(markdown_dir_name, CHAPTER_PATH);
    let mut output = String::new();
    output.push_str("## Docs\n\n");

    for chapter in chapters {
        let path = utf8_percent_encode(&chapter.path, CHAPTER_PATH);
        let url = format!("{base_url}/{directory}/{path}");
        output.push_str(&format!("- [{}]({})\n", chapter.name, url));
    }

    output
}

fn linked_chapter(source: &str, destination: &str) -> Option<String> {
    if destination.is_empty() || destination.starts_with('/') || destination.contains(':') {
        return None;
    }
    let mut parts: Vec<_> = source
        .split('/')
        .filter(|part| !matches!(*part, "" | "."))
        .map(Cow::Borrowed)
        .collect();
    parts.pop();
    for part in destination.split('/') {
        match part {
            "." | "" => {},
            ".." => {
                parts.pop()?;
            },
            _ => {
                let name = percent_decode_str(part).decode_utf8().ok()?;
                if name.contains(['/', '\\', '\0']) || matches!(name.as_ref(), "." | "..") {
                    return None;
                }
                parts.push(name);
            },
        }
    }
    Some(parts.join("/"))
}

fn build_llms_full_txt(chapters: &[ChapterInfo<'_>], markdown_dir_name: &str) -> String {
    let paths: HashSet<_> = chapters
        .iter()
        .map(|chapter| chapter.path.trim_start_matches("./"))
        .collect();
    let directory = utf8_percent_encode(markdown_dir_name, CHAPTER_PATH);
    let mut output = String::new();
    output.push_str("## Docs\n\n");

    for chapter in chapters {
        // References can share a definition or point backwards. Edit its source once,
        // in document order, leaving code, labels, titles and unrelated URLs intact.
        let mut edits = BTreeMap::new();
        let mut events = Parser::new(chapter.content).into_offset_iter();
        while let Some((event, span)) = events.next() {
            let Event::Start(Tag::Link {
                dest_url,
                link_type,
                id,
                ..
            }) = event
            else {
                continue;
            };
            let path = dest_url.split(['?', '#']).next().unwrap_or_default();
            let Some(target) =
                linked_chapter(&chapter.path, path).filter(|p| paths.contains(p.as_str()))
            else {
                continue;
            };
            // Unescaping an entity in the query makes the parser copy the entire URL.
            // Recover the original path only inside this link or its definition.
            let range = chapter.content.substr_range(path).or_else(|| {
                let (source, marker) = if link_type == LinkType::Inline {
                    (&chapter.content[span], "](")
                } else {
                    let definition = events.reference_definitions().get(&id)?;
                    (&chapter.content[definition.span.clone()], "]:")
                };
                let destination = source.rsplit_once(marker)?.1.trim_start();
                let destination = destination.strip_prefix('<').unwrap_or(destination);
                let suffix = destination.strip_prefix(path)?;
                if !suffix.starts_with(['?', '#']) {
                    return None;
                }
                chapter.content.substr_range(&destination[..path.len()])
            });
            if let Some(range) = range {
                edits.insert(range.start, (range.end, target));
            }
        }

        let mut cursor = 0;
        for (start, (end, target)) in edits {
            output.push_str(&chapter.content[cursor..start]);
            let path = utf8_percent_encode(&target, CHAPTER_PATH);
            output.push_str(&format!("{directory}/{path}"));
            cursor = end;
        }
        output.push_str(&chapter.content[cursor..]);
        output.push_str("\n\n---\n\n");
    }

    output
}

#[cfg(test)]
mod tests {
    use super::*;

    fn write_book(book_dir: &Path) {
        fs::create_dir_all(book_dir.join("src/guide")).expect("book source should be created");
        fs::write(
            book_dir.join("book.toml"),
            "[book]\ntitle = \"Test book\"\n",
        )
        .expect("book config should be written");
        fs::write(
            book_dir.join("src/SUMMARY.md"),
            "# Summary\n\n- [Introduction](introduction.md)\n- [Setup](guide/setup.md)\n",
        )
        .expect("summary should be written");
        fs::write(
            book_dir.join("src/introduction.md"),
            "# Introduction\n\nHello.\n",
        )
        .expect("introduction should be written");
        fs::write(
            book_dir.join("src/guide/setup.md"),
            "# Setup\n\nInstall it.\n",
        )
        .expect("nested chapter should be written");
    }

    fn chapter<'a>(name: &'a str, path: &str, content: &'a str) -> ChapterInfo<'a> {
        ChapterInfo {
            name,
            path: path.to_owned(),
            content,
        }
    }

    #[test]
    fn llms_txt_lists_docs_without_extra_header() {
        let chapters = [
            chapter("Introduction", "introduction.md", "# Introduction"),
            chapter("Getting Started", "getting_started.md", "# Getting Started"),
        ];

        let output = build_llms_txt(&chapters, "https://example.com/project", "llms");

        assert_eq!(
            output,
            "\
## Docs

- [Introduction](https://example.com/project/llms/introduction.md)
- [Getting Started](https://example.com/project/llms/getting_started.md)
"
        );
    }

    #[test]
    fn llms_full_txt_uses_chapter_content_as_docs_body() {
        let chapters = [
            chapter("Introduction", "introduction.md", "# Introduction"),
            chapter("Getting Started", "getting_started.md", "# Getting Started"),
        ];

        let output = build_llms_full_txt(&chapters, "llms");

        assert_eq!(
            output,
            "\
## Docs

# Introduction

---

# Getting Started

---

"
        );
    }

    #[test]
    fn combined_book_links_resolve_from_the_generated_full_text() {
        let temp = tempfile::tempdir().expect("temporary workspace");
        let book = temp.path().join("book");
        write_book(&book);
        let intro = concat!(
            "[Setup](./guide/setup.md?mode=all#install \"Read more\")\n\n",
            "[guide/setup.md](<guide/setup.md?lang=en&amp;mode=all#install> \"guide/setup.md\")\n\n",
            "`[Example](guide/setup.md)`\n\n",
            "[Elsewhere](https://example.com/guide/setup.md)\n",
        );
        let setup = concat!(
            "[Back][intro] or [again][intro]\n\n",
            "[intro]: ../introduction.md?lang=en&amp;mode=all#start\n",
        );
        fs::write(book.join("src/introduction.md"), intro).expect("write introduction");
        fs::write(book.join("src/guide/setup.md"), setup).expect("write setup");

        build_workspace_llms(
            temp.path(),
            "https://example.com/project/",
            Some("chapters"),
        )
        .expect("generate combined book");
        let full_path = temp.path().join("web/public/llms-full.txt");
        let full = fs::read_to_string(&full_path).expect("read combined book");
        assert!(full.contains("`[Example](guide/setup.md)`"));
        assert!(full.contains("https://example.com/guide/setup.md"));
        assert!(full.contains("\"Read more\""));
        let mut resolved = Vec::new();
        for event in Parser::new(&full) {
            if let Event::Start(Tag::Link { dest_url, .. }) = event
                && !dest_url.starts_with("https:")
            {
                let path = dest_url.split(['?', '#']).next().expect("path");
                let file = full_path.parent().expect("output directory").join(path);
                resolved.push(
                    fs::read_to_string(&file).unwrap_or_else(|e| panic!("{}: {e}", file.display())),
                );
            }
        }
        assert_eq!(resolved, [setup, setup, intro, intro]);
        assert!(full.contains("chapters/guide/setup.md?mode=all#install"));
        assert!(full.contains(
            "[guide/setup.md](<chapters/guide/setup.md?lang=en&amp;mode=all#install> \"guide/setup.md\")"
        ));
        assert!(full.contains("[intro]: chapters/introduction.md?lang=en&amp;mode=all#start"));
    }

    #[test]
    fn combined_links_decode_each_filename_once() {
        let chapters = [
            chapter(
                "Intro",
                "intro.md",
                concat!(
                    "[Café](guide/Caf%C3%A9%20100%2520.md?a=1&amp;b=2#start)\n",
                    "[Other](guide%2FCaf%C3%A9%20100%2520.md)\n",
                ),
            ),
            chapter("Café", "guide/Café 100%20.md", "# Café"),
        ];
        let output = build_llms_full_txt(&chapters, "docs mirror");
        assert!(
            output
                .contains("[Café](docs%20mirror/guide/Caf%C3%A9%20100%2520.md?a=1&amp;b=2#start)")
        );
        assert!(output.contains("[Other](guide%2FCaf%C3%A9%20100%2520.md)"));
    }

    #[test]
    fn chapter_links_encode_filenames_without_renaming_the_mirror() {
        let temp = tempfile::tempdir().expect("temporary workspace");
        let book = temp.path().join("book");
        write_book(&book);
        let path = "guide/Café #1 (50%).md";
        fs::write(book.join("src").join(path), "# Café").expect("write chapter");
        fs::write(
            book.join("src/SUMMARY.md"),
            format!("# Summary\n\n- [Café](<{path}>)\n"),
        )
        .expect("write summary");

        build_workspace_llms(
            temp.path(),
            "https://example.com/my%20site/",
            Some("docs mirror"),
        )
        .expect("build chapter mirror");

        let public = temp.path().join("web/public");
        assert_eq!(
            fs::read_to_string(public.join("docs mirror").join(path)).expect("read chapter"),
            "# Café"
        );
        let index = fs::read_to_string(public.join("llms.txt")).expect("read index");
        assert_eq!(
            index,
            "## Docs\n\n- [Café](https://example.com/my%20site/docs%20mirror/guide/Caf%C3%A9%20%231%20%2850%25%29.md)\n"
        );
    }

    #[test]
    fn builds_workspace_llms_indexes_and_markdown_mirror() {
        let temp = tempfile::tempdir().expect("temporary directory should be created");
        write_book(&temp.path().join("book"));
        let stale_dir = temp.path().join("web/public/llms");
        fs::create_dir_all(&stale_dir).expect("stale output should be created");
        fs::write(stale_dir.join("stale.md"), "stale").expect("stale output should be written");

        build_workspace_llms(temp.path(), "https://example.com/project/", None)
            .expect("workspace llms output should build");

        let public = temp.path().join("web/public");
        let index =
            fs::read_to_string(public.join("llms.txt")).expect("llms index should be readable");
        assert!(index.contains("https://example.com/project/llms/guide/setup.md"));
        assert!(public.join("llms/introduction.md").is_file());
        assert!(public.join("llms/guide/setup.md").is_file());
        assert!(!public.join("llms/stale.md").exists());
        assert!(
            fs::read_to_string(public.join("llms-full.txt"))
                .expect("full llms output should be readable")
                .contains("# Setup")
        );

        build_workspace_llms(temp.path(), "https://example.com/project", Some("markdown"))
            .expect("custom markdown directory should build");
        assert!(public.join("markdown/guide/setup.md").is_file());
    }
}

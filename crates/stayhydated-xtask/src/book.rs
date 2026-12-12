use std::fs;
use std::path::Path;

use mdbook_driver::MDBook;

pub fn build(book_dir: &Path, output_dir: &Path) -> anyhow::Result<()> {
    println!("Building mdBook to {}", output_dir.display());

    let mut book = MDBook::load(book_dir)?;
    // mdBook resolves relative build directories against the book root.
    book.config.build.build_dir = std::path::absolute(output_dir)?;
    book.build()?;

    let gitignore_path = book.config.build.build_dir.join(".gitignore");
    fs::write(&gitignore_path, "*")?;

    println!("mdBook built successfully");
    Ok(())
}

pub fn build_workspace_book(workspace_root: &Path) -> anyhow::Result<()> {
    build(
        &workspace_root.join("book"),
        &workspace_root.join("web").join("public").join("book"),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    fn write_book(book_dir: &Path) {
        fs::create_dir_all(book_dir.join("src")).expect("book source should be created");
        fs::write(
            book_dir.join("book.toml"),
            "[book]\ntitle = \"Test book\"\n",
        )
        .expect("book config should be written");
        fs::write(
            book_dir.join("src/SUMMARY.md"),
            "# Summary\n\n- [Introduction](introduction.md)\n",
        )
        .expect("summary should be written");
        fs::write(
            book_dir.join("src/introduction.md"),
            "# Introduction\n\nHello.\n",
        )
        .expect("chapter should be written");
    }

    #[test]
    fn builds_book_output_and_workspace_layout() {
        let temp = tempfile::tempdir().expect("temporary directory should be created");
        write_book(&temp.path().join("book"));

        build_workspace_book(temp.path()).expect("workspace book should build");
        assert_workspace_output(temp.path());
    }

    #[test]
    fn builds_book_from_current_directory() {
        const CHILD: &str = "STAYHYDATED_TEST_RELATIVE_BOOK";
        if std::env::var_os(CHILD).is_some() {
            build_workspace_book(Path::new(".")).expect("workspace book should build");
            return;
        }

        // Isolate the working directory from other tests running in parallel.
        let temp = tempfile::tempdir().expect("temporary workspace");
        write_book(&temp.path().join("book"));
        let child = std::process::Command::new(std::env::current_exe().expect("test binary"))
            .args(["--exact", "book::tests::builds_book_from_current_directory"])
            .current_dir(temp.path())
            .env(CHILD, "1")
            .env("MDBOOK_BUILD__CREATE_MISSING", "false")
            .output()
            .expect("run relative book build");
        assert!(
            child.status.success(),
            "{}{}",
            String::from_utf8_lossy(&child.stdout),
            String::from_utf8_lossy(&child.stderr)
        );
        assert_workspace_output(temp.path());
    }

    fn assert_workspace_output(root: &Path) {
        assert!(!root.join("book/web").exists());
        let output = root.join("web/public/book");
        assert!(output.join("index.html").is_file());
        assert_eq!(
            fs::read_to_string(output.join(".gitignore"))
                .expect("generated gitignore should be readable"),
            "*"
        );
    }
}

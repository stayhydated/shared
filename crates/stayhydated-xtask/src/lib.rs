use std::path::{Path, PathBuf};

use anyhow::Context as _;
use cargo_metadata::MetadataCommand;

pub mod book;
pub mod llms;
pub mod preview;
pub mod trunk;
pub mod web;

pub fn workspace_root_from_xtask_manifest() -> anyhow::Result<PathBuf> {
    let metadata = MetadataCommand::new()
        .no_deps()
        .exec()
        .context("failed to read cargo metadata from the current workspace")?;

    Ok(metadata.workspace_root.into_std_path_buf())
}

pub fn workspace_root_from_xtask_manifest_dir(manifest_dir: &Path) -> anyhow::Result<PathBuf> {
    manifest_dir
        .parent()
        .map(Path::to_path_buf)
        .context("failed to resolve workspace root from xtask manifest directory")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn standalone_xtask_does_not_build_dioxus() {
        // The workspace test build unifies features with the browser crates.
        let tree = std::process::Command::new(env!("CARGO"))
            .args([
                "tree",
                "--locked",
                "--package",
                env!("CARGO_PKG_NAME"),
                "--edges=normal,build",
                "--prefix=none",
                "--color=never",
            ])
            .output()
            .expect("run cargo tree");
        assert!(
            tree.status.success(),
            "{}",
            String::from_utf8_lossy(&tree.stderr)
        );
        for package in String::from_utf8_lossy(&tree.stdout).lines() {
            assert!(
                !package.starts_with("dioxus ") && !package.starts_with("dioxus-"),
                "standalone xtask pulled in {package}"
            );
        }
    }

    #[test]
    fn resolves_workspace_roots_from_metadata_and_manifest_directory() {
        let metadata_root = workspace_root_from_xtask_manifest()
            .expect("current workspace metadata should resolve");
        let manifest_root = workspace_root_from_xtask_manifest_dir(&metadata_root.join("xtask"))
            .expect("xtask manifest parent should resolve");

        assert_eq!(metadata_root, manifest_root);
    }

    #[test]
    fn rejects_manifest_directory_without_parent() {
        let error = workspace_root_from_xtask_manifest_dir(Path::new("/"))
            .expect_err("filesystem root should not have a parent");

        assert_eq!(
            error.to_string(),
            "failed to resolve workspace root from xtask manifest directory"
        );
    }
}

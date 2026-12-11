import { expect, test } from "bun:test";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { resolveFile } from "./static_site_preview.js";

test("preview resolves directory indexes even when the route contains a dot", () => {
  const root = mkdtempSync(join(tmpdir(), "preview-"));
  try {
    const directory = join(root, "guide", "v1.2");
    mkdirSync(directory, { recursive: true });
    const index = join(directory, "index.html");
    writeFileSync(index, "Version guide");

    expect(resolveFile(root, "/guide/v1.2/")).toBe(index);
    expect(resolveFile(root, "/guide/v1.2")).toBe(index);
    expect(resolveFile(root, "/guide/v1.2/index.html")).toBe(index);
    expect(resolveFile(root, "/guide/missing.css")).toBeNull();
  } finally {
    rmSync(root, { recursive: true });
  }
});

test("preview decodes mirrored chapter filenames once", () => {
  const root = mkdtempSync(join(tmpdir(), "preview-"));
  try {
    const directory = join(root, "docs mirror");
    mkdirSync(directory);
    const chapter = join(directory, "Café #1 (50%).md");
    writeFileSync(chapter, "Chapter");
    const path = new URL("https://example.com/docs%20mirror/Caf%C3%A9%20%231%20%2850%25%29.md")
      .pathname;
    expect(resolveFile(root, path)).toBe(chapter);
    const literal = join(root, "100%20.md");
    writeFileSync(literal, "Literal percent");
    expect(resolveFile(root, "/100%2520.md")).toBe(literal);
    expect(resolveFile(root, "/bad%")).toBeNull();
  } finally {
    rmSync(root, { recursive: true });
  }
});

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

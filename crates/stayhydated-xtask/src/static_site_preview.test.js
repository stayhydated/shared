import { expect, test } from "bun:test";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { previewResponse, resolveFile } from "./static_site_preview.js";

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

test("directory redirects keep sibling links under the same project path", async () => {
  const root = mkdtempSync(join(tmpdir(), "preview-"));
  try {
    const directory = join(root, "guide", "v1.2");
    mkdirSync(directory, { recursive: true });
    const html = '<a href="sibling.html">Read</a>';
    writeFileSync(join(directory, "index.html"), html);
    writeFileSync(join(directory, "sibling.html"), "Sibling");

    for (const prefix of ["", "/project"]) {
      const get = (url) => previewResponse(root, prefix, new Request(url));
      const path = `https://example.com${prefix}/guide/v1%2E2`;
      const query = "?topic=a%2Bb&lang=en";
      const response = get(path + query);
      expect(response.status).toBe(302);
      const location = response.headers.get("location");
      expect(location).toBe(`${path}/${query}`);
      expect(await get(location).text()).toBe(html);
      expect(await get(new URL("sibling.html", location)).text()).toBe("Sibling");
      expect(await get(`${path}/index.html`).text()).toBe(html);
      expect(get(`${path}/missing`).status).toBe(404);
    }
  } finally {
    rmSync(root, { recursive: true });
  }
});

test("project previews redirect to the project root and keep root assets available", async () => {
  const root = mkdtempSync(join(tmpdir(), "preview-"));
  try {
    writeFileSync(join(root, "index.html"), "Home");
    mkdirSync(join(root, "assets"));
    writeFileSync(join(root, "assets", "page.css"), "Styles");
    const get = (path) => previewResponse(root, "/demo", new Request(`https://example.com${path}`));
    for (const path of ["/", "/demo"]) {
      expect(get(`${path}?x=1`).headers.get("location")).toBe("https://example.com/demo/?x=1");
    }
    expect(await get("/demo/").text()).toBe("Home");
    expect(get("/demo-other").status).toBe(404);
    expect(await get("/assets/page.css").text()).toBe("Styles");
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

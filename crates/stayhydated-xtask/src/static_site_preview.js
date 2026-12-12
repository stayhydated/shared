import { existsSync, statSync } from "node:fs";
import { join, normalize } from "node:path";

const distDir = process.env.STAYHYDATED_PREVIEW_DIST;
const basePath = process.env.STAYHYDATED_PREVIEW_BASE_PATH ?? "";
const buildHint = process.env.STAYHYDATED_PREVIEW_BUILD_HINT ?? "Build the web site first.";
const host = process.env.HOST ?? "127.0.0.1";
const requestedPort = Number(process.env.PORT ?? "8081");

function safeJoin(root, relativePath) {
  const normalized = normalize(relativePath).replace(/^(\.\.(\/|\\|$))+/, "");
  return join(root, normalized);
}

function isFile(path) {
  return existsSync(path) && statSync(path).isFile();
}

export function resolveFile(root, pathname) {
  return resolveRoute(root, pathname)?.path ?? null;
}

function resolveRoute(root, pathname) {
  // Decode filenames once without turning encoded separators into new path segments.
  if (/%(?:2f|5c|00)/i.test(pathname)) {
    return null;
  }
  let relativePath;
  try {
    relativePath = decodeURIComponent(pathname).replace(/^\/+/, "");
  } catch {
    return null;
  }
  const directPath = safeJoin(root, relativePath);
  if (isFile(directPath)) {
    return { path: directPath, isDirectoryIndex: false };
  }
  const indexPath = join(directPath, "index.html");
  return isFile(indexPath) ? { path: indexPath, isDirectoryIndex: true } : null;
}

function isAddressInUse(error) {
  return (
    typeof error === "object" &&
    error !== null &&
    (error.code === "EADDRINUSE" ||
      (typeof error.message === "string" && error.message.includes("EADDRINUSE")))
  );
}

export function previewResponse(distDir, basePath, request) {
  const url = new URL(request.url);

  if (basePath && url.pathname === "/") {
    url.pathname = `${basePath}/`;
    return Response.redirect(url, 302);
  }

  const rootAsset =
    url.pathname.startsWith("/assets/") || url.pathname === "/dx-components-theme.css"
      ? resolveRoute(distDir, url.pathname)
      : null;
  if (
    !rootAsset &&
    basePath &&
    url.pathname !== basePath &&
    !url.pathname.startsWith(`${basePath}/`)
  ) {
    return new Response("Not Found", { status: 404 });
  }

  const sitePath = basePath ? url.pathname.slice(basePath.length) || "/" : url.pathname;
  const route = rootAsset ?? resolveRoute(distDir, sitePath);
  if (route) {
    // Browsers resolve sibling links against the parent of a slashless URL.
    if (route.isDirectoryIndex && !url.pathname.endsWith("/")) {
      url.pathname += "/";
      return Response.redirect(url, 302);
    }
    return new Response(Bun.file(route.path));
  }

  const fallback = join(distDir, "404.html");
  return isFile(fallback)
    ? new Response(Bun.file(fallback), { status: 404 })
    : new Response("Not Found", { status: 404 });
}

function serve(port) {
  for (let candidatePort = port; candidatePort <= 65535; candidatePort += 1) {
    try {
      return Bun.serve({
        hostname: host,
        port: candidatePort,
        fetch: (request) => previewResponse(distDir, basePath, request),
      });
    } catch (error) {
      if (!isAddressInUse(error)) {
        throw error;
      }
    }
  }
  throw new Error(`No available port found at or above ${port}`);
}

if (import.meta.main) {
  if (!distDir || !existsSync(distDir)) {
    console.error(`Missing build output at ${distDir ?? "<unset>"}`);
    console.error(buildHint);
    process.exit(1);
  }

  const server = serve(requestedPort);
  if (requestedPort !== 0 && server.port !== requestedPort) {
    console.warn(`Port ${requestedPort} is in use; using ${server.port} instead.`);
  }
  console.log(`Previewing SSG output at http://${server.hostname}:${server.port}${basePath}/`);
  setInterval(() => {}, 1_000_000);
}

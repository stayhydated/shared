(() => {
  const script = document.currentScript;
  const picker = document.getElementById("shared-site-version");
  const control = document.getElementById("shared-site-version-control");
  const links = document.getElementById("shared-site-version-links");
  const base = new URL(".", script.src);
  const current = new URL(script.dataset.version + "/", base);

  function currentRoute() {
    if (!location.pathname.startsWith(current.pathname)) return "";
    try {
      return decodeURIComponent(location.pathname.slice(current.pathname.length)).replace(
        /(^|\/)index\.html$/,
        "$1",
      );
    } catch {
      return "";
    }
  }

  picker.addEventListener("change", () => {
    if (!Object.hasOwn(sharedSiteRoutes, picker.value)) return;
    const routes = sharedSiteRoutes[picker.value];
    const raw = currentRoute();
    const page = Object.hasOwn(routes, raw) ? raw : raw + "/";
    const exists = Object.hasOwn(routes, page);
    const encoded = exists ? page.split("/").map(encodeURIComponent).join("/") : "";
    const destination = new URL(picker.value + "/" + encoded, base);
    let anchor;
    try {
      anchor = decodeURIComponent(location.hash.slice(1));
    } catch {
      // Invalid percent escapes aren't a usable anchor.
    }
    if (exists) {
      destination.search = location.search;
      if (anchor && routes[page].includes(anchor)) destination.hash = location.hash;
    }
    location.assign(destination);
  });
  addEventListener("pageshow", () => {
    picker.value = script.dataset.version;
  });
  const nav = control.parentElement;
  // Demo frames use the version header on their containing page.
  if (window.self !== window.top) {
    nav.hidden = true;
    return;
  }
  const root = document.documentElement;
  let frame = 0;
  let target;
  const observer = new ResizeObserver(queuePlacement);

  function queuePlacement() {
    if (!frame) frame = requestAnimationFrame(place);
  }

  function place() {
    frame = 0;
    const portal = document.querySelector(".portal-header .portal-version");
    const book = document.getElementById("mdbook-menu-bar");
    const next = portal || book;
    if (next !== target) {
      if (target) observer.unobserve(target);
      if (next) observer.observe(next);
      target = next;
    }
    if (!target) {
      delete root.dataset.sharedVersionHeader;
      return;
    }
    root.dataset.sharedVersionHeader = portal ? "portal" : "book";
    const rect = target.getBoundingClientRect();
    const end =
      book && !portal
        ? (book.querySelector(".right-buttons")?.getBoundingClientRect().left ?? rect.right) - 8
        : rect.right;
    const width = portal ? rect.width : nav.offsetWidth;
    const left = portal ? rect.left : Math.max(rect.left, end - width);
    const boundedLeft = Math.max(4, left);
    const panelWidth = Math.min(416, innerWidth - 32);
    const panelLeft = Math.max(8, Math.min(boundedLeft, innerWidth - panelWidth - 8));
    nav.style.setProperty("--version-left", `${boundedLeft}px`);
    nav.style.setProperty("--version-panel-left", `${panelLeft - boundedLeft}px`);
    nav.style.setProperty("--version-top", `${rect.top + (rect.height - nav.offsetHeight) / 2}px`);
    if (portal) nav.style.setProperty("--version-width", `${width}px`);
    else nav.style.removeProperty("--version-width");
  }

  new MutationObserver(queuePlacement).observe(document.body, { childList: true, subtree: true });
  observer.observe(document.body);
  addEventListener("resize", queuePlacement, { passive: true });
  addEventListener("scroll", queuePlacement, { passive: true, capture: true });
  document.fonts?.ready.then(queuePlacement);
  document.addEventListener("click", (event) => {
    const panel = nav.querySelector("[data-shared-skill-fallback][open]");
    if (panel && !nav.contains(event.target)) panel.open = false;
  });
  nav.addEventListener("keydown", (event) => {
    const panel = nav.querySelector("[data-shared-skill-fallback][open]");
    if (event.key === "Escape" && panel) {
      panel.open = false;
      panel.querySelector("summary").focus();
      event.stopPropagation();
    }
  });
  queuePlacement();

  control.hidden = false;
  links.hidden = true;
})();

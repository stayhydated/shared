(() => {
  const script = document.currentScript;
  const picker = document.getElementById("shared-site-version");
  const control = document.getElementById("shared-site-version-control");
  const links = document.getElementById("shared-site-version-links");
  const nav = control.parentElement;
  // Demo frames use the version header on their containing page.
  if (window.self !== window.top) {
    nav.hidden = true;
    return;
  }
  // Leave the generated links usable if the enhanced picker can't run.
  if (!Object.hasOwn || typeof ResizeObserver !== "function") return;

  const base = new URL(".", script.src);
  const version = script.dataset.version;
  const current = new URL(version + "/", base);
  const book = document.getElementById("mdbook-menu-bar");

  // A chapter switch without a fragment otherwise starts at the very top.
  // Use the outgoing entry only, leaving history.state and any consumer data alone.
  function rememberChapter(destination) {
    const navigation = window.navigation;
    if (!navigation?.currentEntry || !navigation.updateCurrentEntry) return;
    try {
      const state = navigation.currentEntry.getState();
      if (state !== undefined && !state?.sharedVersionChapter) return;
      navigation.updateCurrentEntry({
        state: { ...state, sharedVersionChapter: { path: destination.pathname, top: scrollY } },
      });
    } catch {
      // Saving the reading position is optional. Always follow the selection.
    }
  }

  function matchingRoute(routes) {
    if (!location.pathname.startsWith(current.pathname)) return null;
    try {
      const path = decodeURIComponent(location.pathname.slice(current.pathname.length)).replace(
        /(^|\/)index\.html$/,
        "$1",
      );
      if (Object.hasOwn(routes, path)) return path;
      return Object.hasOwn(routes, path + "/") ? path + "/" : null;
    } catch {
      return null;
    }
  }

  picker.addEventListener("change", () => {
    const next = picker.value;
    // The outgoing snapshot and its history entry still belong to this build.
    picker.value = version;
    if (next === version || !Object.hasOwn(sharedSiteRoutes, next)) return;
    const routes = sharedSiteRoutes[next];
    const page = matchingRoute(routes);
    const destination = new URL(next + "/", base);
    if (page !== null) {
      destination.pathname += page.split("/").map(encodeURIComponent).join("/");
      destination.search = location.search;
      try {
        const anchor = decodeURIComponent(location.hash.slice(1));
        if (anchor && routes[page].includes(anchor)) destination.hash = location.hash;
      } catch {
        // Invalid percent escapes aren't a usable anchor.
      }
      if (book && !location.hash && routes[page].includes(book.id)) rememberChapter(destination);
    }
    location.assign(destination);
  });
  addEventListener("pageshow", () => {
    picker.value = version;
    queuePlacement();
  });

  // Other projects on the same Pages origin can use this stylesheet too.
  function otherVersion(href) {
    if (!href) return false;
    const url = new URL(href);
    if (url.origin !== location.origin || !url.pathname.startsWith(base.pathname)) return false;
    const slug = url.pathname.slice(base.pathname.length).split("/")[0];
    return slug !== version && Object.hasOwn(sharedSiteRoutes, slug);
  }

  addEventListener("pageswap", (event) => {
    if (event.viewTransition && !otherVersion(event.activation?.entry?.url)) {
      event.viewTransition.skipTransition();
    }
  });
  addEventListener("pagereveal", (event) => {
    if (event.viewTransition && !otherVersion(window.navigation?.activation?.from?.url)) {
      event.viewTransition.skipTransition();
    }
  });

  const root = document.documentElement;
  const app = document.querySelector('script[type="module"][src*="-dxh"]')
    ? document.getElementById("main")
    : null;
  // Let mdBook's own layout and sticky scrolling position the controls.
  if (book) book.insertBefore(nav, book.querySelector(":scope > .right-buttons"));

  const activation = window.navigation?.activation;
  const switching = otherVersion(activation?.from?.url ?? document.referrer);
  // A cached Wasm app can normalize the URL before this deferred script runs.
  let arrival =
    app &&
    new URL(
      activation?.entry?.url ||
        window.performance?.getEntriesByType("navigation")[0]?.name ||
        location.href,
    );
  if (app) root.dataset.sharedVersionApp = "";
  let fallback;
  if (switching && (app || book)) {
    root.dataset.sharedVersionPending = "";
    // A captured view can cover a cold Wasm load. With no snapshot, make
    // the picker available sooner. Neither path waits indefinitely on errors.
    fallback = setTimeout(reveal, app && document.activeViewTransition ? 2000 : 750);
  }

  function reveal() {
    clearTimeout(fallback);
    fallback = undefined;
    delete root.dataset.sharedVersionPending;
  }

  function revealChapter() {
    if (document.fonts?.status === "loading") return;
    // Back, Forward and fragment navigation already have native scroll targets.
    if (activation?.navigationType === "push") {
      const position = activation.from?.getState?.()?.sharedVersionChapter;
      if (!location.hash && position?.path === location.pathname && Number.isFinite(position.top)) {
        scrollTo({ top: position.top, behavior: "instant" });
      }
      // A scroll to a deep heading can also hide mdBook's mobile menu.
      if ((location.hash || scrollY > 0) && document.activeElement === document.body) {
        picker.focus({ preventScroll: true });
      }
    }
    reveal();
  }

  function onMount(portal) {
    // Some Dioxus routers replace the initial URL with just its path on mount.
    // Keep the original suffix once, without changing the router's scroll state.
    const initial = arrival;
    arrival = null;
    if (
      portal &&
      initial.origin === location.origin &&
      initial.pathname === location.pathname &&
      (initial.search || initial.hash) &&
      !location.search &&
      !location.hash
    ) {
      history.replaceState(history.state, "", initial);
    }
    if (!switching) return;
    // The app attaches its stylesheets at mount, after the document's load event.
    const loading = [...document.querySelectorAll('link[rel="stylesheet"]')].filter(
      (link) => !link.sheet && !link.disabled && matchMedia(link.media || "all").matches,
    );
    let remaining = loading.length;
    if (!remaining) return finishEntrance();
    function settled() {
      if (--remaining === 0) {
        queuePlacement();
        requestAnimationFrame(finishEntrance);
      }
    }
    for (const link of loading) {
      link.addEventListener("load", settled, { once: true });
      link.addEventListener("error", settled, { once: true });
    }
  }

  function finishEntrance() {
    // Finish only this mount's entrances, even if Wasm outlasted the timeout.
    const entrances = [
      "portal-typewriter-reveal",
      "portal-destination-appear",
      "demo-card-appear",
      "motion-reveal-in",
    ];
    for (const animation of app.getAnimations?.({ subtree: true }) ?? []) {
      if (entrances.includes(animation.animationName)) animation.finish();
    }
    reveal();
  }

  let frame = 0;
  let target;
  const observer = new ResizeObserver(queuePlacement);

  function queuePlacement() {
    if (!frame) frame = requestAnimationFrame(place);
  }

  function place() {
    frame = 0;
    const portal = document.querySelector(".portal-header .portal-version");
    const next = portal || book;
    if (fallback && book) revealChapter();
    if (arrival && app.firstElementChild) onMount(portal);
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
    const rect = (portal || nav).getBoundingClientRect();
    const boundedLeft = Math.max(4, rect.left);
    const panelWidth = Math.min(416, innerWidth - 32);
    const panelLeft = Math.max(8, Math.min(boundedLeft, innerWidth - panelWidth - 8));
    nav.style.setProperty("--version-panel-left", `${panelLeft - boundedLeft}px`);
    if (portal) {
      nav.style.setProperty("--version-left", `${boundedLeft}px`);
      nav.style.setProperty(
        "--version-top",
        `${rect.top + (rect.height - nav.offsetHeight) / 2}px`,
      );
      nav.style.setProperty("--version-width", `${rect.width}px`);
    }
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

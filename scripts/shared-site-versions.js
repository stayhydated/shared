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
  control.hidden = false;
  links.hidden = true;
})();

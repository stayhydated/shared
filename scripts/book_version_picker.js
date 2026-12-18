(() => {
  const script = document.currentScript;
  const picker = document.getElementById("shared-book-version");
  const links = document.getElementById("shared-book-version-links");
  const chapter = script.dataset.page;
  const base = new URL(".", script.src);

  picker.addEventListener("change", () => {
    if (!Object.hasOwn(sharedBookRoutes, picker.value)) return;
    const routes = sharedBookRoutes[picker.value];
    const exists = Object.hasOwn(routes, chapter);
    const path = exists ? chapter : "introduction.html";
    const encoded = path.split("/").map(encodeURIComponent).join("/");
    const destination = new URL(picker.value + "/" + encoded, base);
    let anchor;
    try {
      anchor = decodeURIComponent(location.hash.slice(1));
    } catch {
      // Invalid percent escapes aren't a usable anchor.
    }
    if (exists && anchor && routes[path].includes(anchor)) {
      destination.hash = location.hash;
    }
    location.assign(destination);
  });
  addEventListener("pageshow", () => {
    const selected = Array.from(picker.options).find((option) => option.defaultSelected);
    if (selected) picker.value = selected.value;
  });
  picker.hidden = false;
  links.hidden = true;
})();

(() => {
  for (const button of document.querySelectorAll("[data-shared-skill-copy]")) {
    const panel = button.closest(".shared-site-skill");
    const command = panel?.querySelector("[data-shared-skill-command]");
    const status = panel?.querySelector("[data-shared-skill-status]");
    const fallback = panel?.querySelector("[data-shared-skill-fallback]");
    const icon = button.querySelector("svg");
    if (!command || !status || !fallback || !icon || !navigator.clipboard?.writeText) continue;
    const copyIcon = icon.innerHTML;
    let reset;
    button.hidden = false;
    fallback.hidden = true;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(command.textContent);
        status.textContent = "Copied.";
        icon.innerHTML = '<path d="m4 12 5 5L20 6"/>';
        clearTimeout(reset);
        reset = setTimeout(() => {
          icon.innerHTML = copyIcon;
          status.textContent = "";
        }, 1800);
      } catch {
        status.textContent = "Clipboard unavailable. Select and copy the displayed command.";
        button.hidden = true;
        fallback.hidden = false;
        fallback.open = true;
        fallback.querySelector("summary").focus();
      }
    });
  }
})();

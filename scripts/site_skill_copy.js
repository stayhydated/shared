(() => {
  for (const button of document.querySelectorAll("[data-shared-skill-copy]")) {
    const panel = button.closest("details");
    const command = panel?.querySelector("[data-shared-skill-command]");
    const status = panel?.querySelector("[data-shared-skill-status]");
    if (!command || !status || !navigator.clipboard?.writeText) continue;
    button.hidden = false;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(command.textContent);
        status.textContent = "Copied.";
      } catch {
        status.textContent = "Clipboard unavailable. Select and copy the displayed command.";
      }
    });
  }
})();

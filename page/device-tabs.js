(() => {
  const tabs = [...document.querySelectorAll("[data-device-tab]")];
  const panels = [...document.querySelectorAll("[data-device-panel]")];
  if (!tabs.length) return;

  const select = (key, focusGroup) => {
    for (const tab of tabs) {
      const active = tab.dataset.deviceTab === key;
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.tabIndex = active ? 0 : -1;
      if (active && focusGroup && tab.closest("[data-device-tabs]") === focusGroup) {
        tab.focus();
      }
    }
    for (const panel of panels) {
      panel.hidden = panel.dataset.devicePanel !== key;
    }
  };

  for (const tab of tabs) {
    tab.addEventListener("click", () => select(tab.dataset.deviceTab, null));
    tab.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      const group = tab.closest("[data-device-tabs]");
      const items = [...group.querySelectorAll("[data-device-tab]")];
      const idx = items.indexOf(tab);
      const next = items[(idx + (e.key === "ArrowRight" ? 1 : items.length - 1)) % items.length];
      e.preventDefault();
      select(next.dataset.deviceTab, group);
    });
  }
})();

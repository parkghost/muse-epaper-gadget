// A link to an answer in the FAQ opens it.
for (const link of document.querySelectorAll('a[href^="#faq-"]')) {
  link.addEventListener("click", () => {
    const answer = document.querySelector(link.getAttribute("href"));
    if (answer) answer.open = true;
  });
}

(() => {
  const realSelect = document.getElementById("board");
  if (!realSelect) return;

  const TEXT = {
    "zh-Hant": {
      device: "裝置",
      board: "主板／接線",
      panel: "面板",
      tunnel: "啟用家庭網路通道（with home-network tunnel）",
      note: "讓 Muse 可透過這台裝置存取你家的區網與網路（例如控制燈、喇叭）。預設關閉，建議放在訪客網路或隔離的 VLAN。",
    },
    en: {
      device: "Device",
      board: "Board / Wiring",
      panel: "Panel",
      tunnel: "Enable home-network tunnel",
      note: "Lets Muse reach your home LAN and the internet through this gadget. Off by default; put it on a guest network or isolated VLAN if enabled.",
    },
    ja: {
      device: "デバイス",
      board: "基板／配線",
      panel: "パネル",
      tunnel: "ホームネットワークトンネルを有効にする（with home-network tunnel）",
      note: "Muse がこのデバイス経由で自宅 LAN とインターネットにアクセスできるようになります。既定はオフです。有効にする場合はゲストネットワークや分離 VLAN に置いてください。",
    },
  };

  const currentLang = () => {
    const lang = (document.documentElement.lang || "zh-Hant").toLowerCase();
    if (lang.startsWith("ja")) return "ja";
    if (lang.startsWith("en")) return "en";
    return "zh-Hant";
  };

  const cleanLabel = (name) =>
    name.replace(/,\s*(no|with)\s+home-network\s+tunnel(?=\))/i, "");

  const parseMeta = (opt, metaMap) => {
    const entry = metaMap.get(opt.value);
    const cleaned = cleanLabel(opt.textContent);
    if (entry?.group && entry?.panel) {
      return { group: entry.group, panel: entry.panel };
    }
    const parts = cleaned.split(/\s*\+\s*/);
    if (parts.length >= 2) {
      return { group: parts[0], panel: parts.slice(1).join(" + ") };
    }
    return { group: cleaned, panel: "" };
  };

  let boardMeta = new Map();

  const setup = () => {
    const options = [...realSelect.options];
    if (!options.length) return false;
    if (document.getElementById("board-picker")) return true;

    const allValues = new Set(options.map((o) => o.value));
    const groupMap = new Map();
    for (const opt of options) {
      if (opt.value.endsWith("-tunnel") && allValues.has(opt.value.slice(0, -7))) {
        continue;
      }
      const { group, panel } = parseMeta(opt, boardMeta);
      if (!groupMap.has(group)) groupMap.set(group, []);
      groupMap.get(group).push({
        base: opt.value,
        panel: panel || cleanLabel(opt.textContent),
        hasTunnel: allValues.has(`${opt.value}-tunnel`),
      });
    }

    // A device's own page (pages.json) lists one board. ?panel=KEY (a
    // boards.json panel_key) in its link picks the panel too; a missing or
    // unknown key leaves the choice of panels.
    const oneBoard = groupMap.size === 1;
    if (oneBoard) {
      const key = new URLSearchParams(location.search).get("panel")?.toLowerCase();
      const [[group, items]] = groupMap;
      const linked = key && items.find((i) => boardMeta.get(i.base)?.panel_key === key);
      if (linked) groupMap.set(group, [linked]);
    }
    const onePanel = oneBoard && [...groupMap.values()][0].length === 1;

    const boardPicker = document.createElement("select");
    boardPicker.id = "board-picker";
    for (const group of groupMap.keys()) {
      boardPicker.add(new Option(group, group));
    }

    const fieldLabel = document.querySelector('label[for="board"]');
    if (fieldLabel) fieldLabel.setAttribute("for", boardPicker.id);

    const panelLabel = document.createElement("label");
    panelLabel.className = "field";
    panelLabel.htmlFor = "panel-picker";
    panelLabel.style.marginTop = "0.75rem";
    panelLabel.style.display = "block";

    const panelPicker = document.createElement("select");
    panelPicker.id = "panel-picker";

    const tunnelRow = document.createElement("label");
    tunnelRow.className = "checkbox";
    tunnelRow.id = "tunnel-row";
    tunnelRow.hidden = true;
    const tunnelBox = document.createElement("input");
    tunnelBox.type = "checkbox";
    tunnelBox.id = "tunnel-toggle";
    const tunnelText = document.createElement("span");
    tunnelRow.append(tunnelBox, " ", tunnelText);

    const tunnelNote = document.createElement("p");
    tunnelNote.className = "warning";
    tunnelNote.id = "tunnel-note";
    tunnelNote.hidden = true;

    const fixed = document.createElement("p");
    fixed.className = "board-fixed";
    fixed.id = "board-fixed";
    fixed.hidden = !oneBoard;
    if (oneBoard) {
      const [[group, [item]]] = groupMap;
      fixed.textContent = onePanel ? `${group} + ${item.panel}` : group;
      boardPicker.hidden = true;
    }
    if (onePanel) {
      panelPicker.hidden = true;
      panelLabel.style.display = "none";
    }

    const applyText = () => {
      const t = TEXT[currentLang()];
      if (fieldLabel) fieldLabel.textContent = onePanel ? t.device : t.board;
      panelLabel.textContent = t.panel;
      tunnelText.textContent = t.tunnel;
      tunnelNote.textContent = t.note;
    };

    const syncReal = () => {
      const items = groupMap.get(boardPicker.value) || [];
      const item = items.find((i) => i.base === panelPicker.value) || items[0];
      const canTunnel = Boolean(item?.hasTunnel);
      tunnelRow.hidden = !canTunnel;
      if (!canTunnel) tunnelBox.checked = false;
      tunnelNote.hidden = !canTunnel || !tunnelBox.checked;
      const target = canTunnel && tunnelBox.checked ? `${item.base}-tunnel` : (item?.base ?? "");
      if (target && realSelect.value !== target) {
        realSelect.value = target;
        realSelect.dispatchEvent(new Event("change", { bubbles: true }));
      }
    };

    const fillPanels = (preferBase) => {
      const items = groupMap.get(boardPicker.value) || [];
      panelPicker.innerHTML = "";
      for (const item of items) {
        panelPicker.add(new Option(item.panel, item.base));
      }
      if (preferBase && items.some((i) => i.base === preferBase)) {
        panelPicker.value = preferBase;
      }
      syncReal();
    };

    // Match initial selection from realSelect.
    const initialRaw = realSelect.value;
    const initialBase = initialRaw.endsWith("-tunnel") && allValues.has(initialRaw.slice(0, -7))
      ? initialRaw.slice(0, -7)
      : initialRaw;
    for (const [group, items] of groupMap.entries()) {
      if (items.some((i) => i.base === initialBase)) {
        boardPicker.value = group;
        break;
      }
    }
    tunnelBox.checked = initialRaw.endsWith("-tunnel") && allValues.has(initialBase);

    realSelect.hidden = true;
    realSelect.after(fixed, boardPicker, panelLabel, panelPicker, tunnelRow, tunnelNote);

    boardPicker.addEventListener("change", () => fillPanels(null));
    panelPicker.addEventListener("change", syncReal);
    tunnelBox.addEventListener("change", syncReal);

    const langObserver = new MutationObserver(applyText);
    langObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });

    applyText();
    fillPanels(initialBase);
    return true;
  };

  fetch("boards.json", { cache: "no-cache" })
    .then((r) => (r.ok ? r.json() : []))
    .then((list) => {
      if (Array.isArray(list)) {
        boardMeta = new Map(list.map((b) => [b.board, b]));
      }
    })
    .catch(() => {})
    .finally(() => {
      if (setup()) return;
      const observer = new MutationObserver(() => {
        if (setup()) observer.disconnect();
      });
      observer.observe(realSelect, { childList: true });
    });
})();

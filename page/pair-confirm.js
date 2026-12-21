// Confirm a Muse setup over USB, for gadgets whose setup button is inside the
// case (CONFIG_HOMEHUB_PAIR_CONFIRM_USB in the firmware).
//
// The port is opened before the setup starts: opening it can restart the
// gadget, which would end a setup under way. The gadget prints
// "@pair.pending" once a setup waits for its press, then draws the prompt on
// the e-paper (a few seconds); a press counts only once the prompt is shown,
// so the button turns on when the gadget logs that refresh. ">pair.confirm"
// is the press; the gadget answers "@pair.confirm confirmed", "consumed"
// (the prompt wasn't shown yet) or "none" (nothing waits).
//
// Loaded before page.js, so it keeps Web Serial's own requestPort and never
// goes through the installer's.

const serial = navigator.serial;
const nativeRequestPort = serial?.requestPort?.bind(serial);
const FILTERS = [{ usbVendorId: 0x303a, usbProductId: 0x1001 }];   // the ESP32-S3's own USB port
const PROMPT_FALLBACK_MS = 9000;   // if no refresh line is heard, assume the prompt is up by then
const ANSWER_TIMEOUT_MS = 4000;

let port = null;
let reader = null;
let writer = null;
let pending = false;
let promptShown = false;
let fallbackTimer = 0;
let answerTimer = 0;

const $ = (id) => document.getElementById(id);

function show(text, kind = "") {
  const el = $("pair-status");
  if (el) {
    el.textContent = text;
    el.className = `pair-status ${kind}`.trim();
  }
  const resetEl = $("reset-status");
  if (resetEl) {
    resetEl.textContent = text;
    resetEl.className = `pair-status ${kind}`.trim();
  }
}

function render() {
  const connected = Boolean(port);
  $("pair-connect").hidden = connected;
  $("pair-disconnect").hidden = !connected;
  $("pair-confirm").disabled = !(connected && pending && promptShown);
  const resetConnect = $("reset-connect");
  const resetDisconnect = $("reset-disconnect");
  const resetBtn = $("pair-reset");
  if (resetConnect) resetConnect.hidden = connected;
  if (resetDisconnect) resetDisconnect.hidden = !connected;
  if (resetBtn) resetBtn.disabled = !connected;
  $("pair-card").classList.toggle("waiting", connected && pending);
}

function promptReady() {
  clearTimeout(fallbackTimer);
  if (!pending || promptShown) return;
  promptShown = true;
  show("電子紙已顯示確認提示，請按「確認配對」。", "ready");
  render();
}

function onLine(line) {
  if (line.includes("@pair.pending")) {
    pending = true;
    promptShown = false;
    show("裝置正在等待確認，電子紙正在顯示提示…");
    clearTimeout(fallbackTimer);
    fallbackTimer = setTimeout(promptReady, PROMPT_FALLBACK_MS);
    render();
  } else if (pending && !promptShown && /link\.led: e-paper .*refresh/.test(line)) {
    promptReady();
  } else if (line.startsWith("@pair.confirm ")) {
    clearTimeout(answerTimer);
    const answer = line.slice("@pair.confirm ".length).trim();
    if (answer === "confirmed") {
      pending = false;
      show("配對已確認！請回到 Muse app 繼續設定 Wi-Fi。", "ok");
    } else if (answer === "consumed") {
      promptShown = false;
      show("電子紙還沒顯示提示，請等提示出現後再按一次。", "error");
      clearTimeout(fallbackTimer);
      fallbackTimer = setTimeout(promptReady, 3000);
    } else {
      pending = false;
      show("目前沒有等待確認的配對。請在 Muse app 開始配對。", "error");
    }
    render();
  } else if (line.startsWith("@setup.reset ")) {
    clearTimeout(answerTimer);
    pending = false;
    promptShown = false;
    show("已送出重置，裝置正在清除配對與 Wi-Fi（會保留 SDK token）並重新開機…", "ok");
    render();
  } else if (/setup stage: confirm -> (?!confirmed)/.test(line)) {
    // The phone gave up or the prompt was dismissed.
    pending = false;
    show("配對已取消。請在 Muse app 重新開始配對。", "error");
    render();
  }
}

async function readLoop() {
  const decoder = new TextDecoder();
  let text = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      text += decoder.decode(value, { stream: true });
      let n;
      while ((n = text.indexOf("\n")) >= 0) {
        onLine(text.slice(0, n).replace(/\r$/, ""));
        text = text.slice(n + 1);
      }
      if (text.length > 4096) text = "";
    }
  } catch {
    // The gadget was unplugged or the port closed.
  }
  if (port) await disconnect("連線已中斷。");
}

async function connect() {
  if (!nativeRequestPort) {
    show("你的瀏覽器不支援 Web Serial，請使用桌機的 Chrome 或 Edge。", "error");
    return;
  }
  let picked;
  try {
    picked = await nativeRequestPort({ filters: FILTERS });
  } catch {
    return;   // no port picked
  }
  try {
    await picked.open({ baudRate: 115200 });
  } catch (e) {
    show(`無法開啟序列埠（${e?.message ?? e}）。請關閉其他使用它的分頁或程式，再試一次。`, "error");
    return;
  }
  // Leave EN and BOOT alone.
  await picked.setSignals({ dataTerminalReady: false, requestToSend: false }).catch(() => {});
  port = picked;
  reader = port.readable.getReader();
  writer = port.writable.getWriter();
  pending = false;
  promptShown = false;
  show("已連接。請保持 USB 連接，到 Muse app 開始配對。");
  render();
  readLoop();
}

async function disconnect(why = "已中斷連接。") {
  clearTimeout(fallbackTimer);
  clearTimeout(answerTimer);
  const closing = port;
  port = null;
  pending = false;
  try { await reader?.cancel(); } catch {}
  try { reader?.releaseLock(); } catch {}
  try { writer?.releaseLock(); } catch {}
  reader = writer = null;
  try { await closing?.close(); } catch {}
  show(why);
  render();
}

async function confirm() {
  if (!writer) return;
  $("pair-confirm").disabled = true;
  try {
    await writer.write(new TextEncoder().encode(">pair.confirm\n"));
  } catch (e) {
    show(`無法送出確認（${e?.message ?? e}）。`, "error");
    render();
    return;
  }
  show("已送出確認，等待裝置回應…");
  answerTimer = setTimeout(() => {
    show("裝置沒有回應。請確認它執行的是這個網頁安裝的韌體。", "error");
    render();
  }, ANSWER_TIMEOUT_MS);
}

async function resetSetup() {
  if (!writer) return;
  if (!window.confirm("確定要重置配對與 Wi-Fi 設定嗎？（會保留 SDK token，重置後需重新用 Muse app 配對）")) {
    return;
  }
  const resetBtn = $("pair-reset");
  if (resetBtn) resetBtn.disabled = true;
  try {
    await writer.write(new TextEncoder().encode(">setup.reset\n"));
  } catch (e) {
    show(`無法送出重置（${e?.message ?? e}）。`, "error");
    render();
    return;
  }
  show("已送出重置指令，等待裝置回應…");
  answerTimer = setTimeout(() => {
    show("裝置沒有回應。請確認它執行的是新版韌體。", "error");
    render();
  }, ANSWER_TIMEOUT_MS);
}

function init() {
  if (!$("pair-card")) return;
  $("pair-connect").addEventListener("click", connect);
  $("pair-disconnect").addEventListener("click", () => disconnect());
  $("pair-confirm").addEventListener("click", confirm);
  $("reset-connect")?.addEventListener("click", connect);
  $("reset-disconnect")?.addEventListener("click", () => disconnect());
  $("pair-reset")?.addEventListener("click", resetSetup);
  if (!serial) show("你的瀏覽器不支援 Web Serial，請使用桌機的 Chrome 或 Edge。", "error");
  serial?.addEventListener("disconnect", (e) => {
    if (e.target === port) disconnect("裝置已被拔除。");
  });
  render();
}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
else init();

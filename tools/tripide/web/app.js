const element = (id) => document.getElementById(id);
const examples = element("examples");
const status = element("status");
const source = element("source");
const canvas = element("waveform");
const dockTabs = [...document.querySelectorAll(".dock-tabs [role=tab]")];
const guide = element("guide");
const browserRuntime = document.documentElement.dataset.runtime === "browser";
let simulationWorker;
const symbols = element("symbols");
const symbolQuery = element("symbol-query");
const symbolResults = element("symbol-results");
const peer = {
  together: "115200 baud UART · I²C controller and reference target",
  uart: "8N1 serial source → host + echo",
  spi: "Mode 0 reference target",
  i2c: "Repeated START readback · 400 kHz nominal",
  sandbox: "Custom pin and host inputs",
};
const parameters = {uart: "BAUD", spi: "PERIOD", i2c: "ADDR", together: "PERIOD"};
const tags = ["DATA", "CTRL", "EVENT", "ERR"];
let trace = null;
const clockNs = 20;
const traceLeft = 62;
const traceRight = 15;
let probeTime = null;
let busy = false;

let activeExample = "uart";
let originalSource = "";
let diagnosticLine = null;
let activeRow;
let exampleRequest = 0;
let draftTimer;
let workspaceLoaded = false;
let runInput = null;
const draftPrefix = "tripwire-ide.v1.";

function readLocal(key) {
  try {
    return JSON.parse(localStorage.getItem(draftPrefix + key));
  } catch {
    return null;
  }
}

function writeLocal(key, value) {
  try {
    localStorage.setItem(draftPrefix + key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}

function saveDraft() {
  clearTimeout(draftTimer);
  draftTimer = undefined;
  if (!workspaceLoaded) return;
  const draft = {session: session(), originalSource};
  const saved = writeLocal(activeExample, draft);
  if (saved && activeExample === "sandbox") element("sandbox").textContent = "Custom program";
  element("draft-status").textContent = saved ? "Draft saved locally" : "Draft storage unavailable";
}

function workspaceEdited() {
  if (!workspaceLoaded) return;
  clearTimeout(draftTimer);
  draftTimer = setTimeout(saveDraft, 250);
  if (runInput !== null && runInput !== JSON.stringify(session())) {
    reportStatus("Inputs changed. Run again to update the output.");
  }
}

function flushDraft() {
  if (draftTimer !== undefined) saveDraft();
}

window.addEventListener("pagehide", flushDraft);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) flushDraft();
});

const syntax = /#.*$|"[^"\\]*(?:\\.[^"\\]*)*"|[A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)*|0x[\da-f]+|0b[01]+|\d+(?:\.\d+)?|<-|->|[|&<>^=:]/gi;
const keywords = new Set("program param const pin own connect accept lane states slot when is do deq then table routine tag keep if urgent require_delivery mode tap".split(" "));
const opcodes = new Set("MOV MOVB ADD SUB AND OR XOR SHL SHR PAR CMPM LTU EXT SHOR MKCTL CALL LDI LDIH LOAD16 LD ST OUT RET BR DJNZ GETT GETK SETST SETF CLRF TSTF CPYF".split(" "));
const register = /^(?:r[0-3]|K[0-3]|[LOIU][0-9](?:\.[A-Za-z0-9_]+)?|(?:ui|uo|uio)\d+|HOST_IN|HOST_OUT|DATA|CTRL|EVENT|ERR|rb|zero|none)$/;

function renderSource() {
  const code = document.createDocumentFragment();
  const gutter = document.createDocumentFragment();
  source.value.split("\n").forEach((line, index) => {
    const row = document.createElement("div");
    const number = document.createElement("div");
    number.textContent = index + 1;
    if (index + 1 === diagnosticLine) {
      row.classList.add("error-line");
      number.classList.add("error-line");
    }
    let from = 0;
    const label = /^\s*([A-Za-z_]\w*):/.exec(line)?.[1];
    for (const match of line.matchAll(syntax)) {
      const word = match[0];
      row.append(line.slice(from, match.index));
      const kind = word.startsWith("#") ? "comment" : word.startsWith('"') ? "string"
        : keywords.has(word) ? "keyword" : opcodes.has(word.toUpperCase()) ? "opcode"
          : register.test(word) ? "register" : /^\d/.test(word) ? "number"
            : word === label ? "label" : /^[^\w]/.test(word) ? "symbol" : "";
      if (kind) {
        const span = document.createElement("span");
        span.className = "syntax-" + kind;
        span.textContent = word;
        row.append(span);
      } else row.append(word);
      from = match.index + word.length;
    }
    row.append(line.slice(from));
    code.append(row);
    gutter.append(number);
  });
  element("highlight").replaceChildren(code);
  element("lines").replaceChildren(gutter);
  const name = /^\s*program\s+(\w+)/m.exec(source.value)?.[1];
  element("filename").textContent = name ? name + ".trw" : "Firmware";
  element("modified").hidden = source.value === originalSource;
  syncScroll();
  updateCursor();
}

function syncScroll() {
  element("highlight").style.transform = "translate(" + (-source.scrollLeft) + "px, " + (-source.scrollTop) + "px)";
  element("lines").style.transform = "translateY(" + (-source.scrollTop) + "px)";
}

function updateCursor() {
  const prefix = source.value.slice(0, source.selectionStart);
  const row = prefix.split("\n").length - 1;
  const column = prefix.length - prefix.lastIndexOf("\n");
  element("cursor").textContent = "Ln " + (row + 1) + ", Col " + column;
  for (const id of ["highlight", "lines"]) {
    const children = element(id).children;
    children[activeRow]?.classList.remove("active-line");
    children[row]?.classList.add("active-line");
  }
  activeRow = row;
}

function showDiagnostic(message = "") {
  const match = /\.trw:(\d+):/.exec(message);
  diagnosticLine = match ? Number(match[1]) : null;
  const diagnostic = element("diagnostic");
  diagnostic.hidden = !match;
  source.setAttribute("aria-invalid", String(Boolean(match)));
  diagnostic.textContent = match ? "Line " + diagnosticLine + " · " + message.slice(match.index + match[0].length).trim() : "";
  renderSource();
}


async function request(path, payload) {
  if (browserRuntime && payload) return runInBrowser(path, payload);
  const options = payload ? {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload)} : undefined;
  const url = browserRuntime ? "." + path + ".json" : path;
  const response = await fetch(url, options);
  if (!response.headers.get("content-type")?.startsWith("application/json")) {
    throw new Error(`The IDE server returned HTTP ${response.status}. Reload or restart the local server.`);
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.error ?? response.statusText);
  return data;
}

function runInBrowser(path, session) {
  return new Promise((resolve, reject) => {
    const worker = simulationWorker ??= new Worker(new URL("./browser-worker.js", import.meta.url));
    const cleanup = () => {
      clearTimeout(timer);
      worker.onmessage = null;
      worker.onerror = null;
    };
    const reset = (message) => {
      cleanup();
      worker.terminate();
      simulationWorker = undefined;
      reject(new Error(message));
    };
    const timer = setTimeout(() => reset("The browser worker timed out. Try a shorter run."), 60_000);
    worker.onerror = () => reset("The browser worker failed to load. Reload the page and try again.");
    worker.onmessage = ({data}) => {
      cleanup();
      if (data.error) reject(new Error(data.error));
      else resolve(data);
    };
    worker.postMessage({session, simulate: path === "/api/run"});
  });
}

function session() {
  if (activeExample === "sandbox") {
    return {example: activeExample, source: source.value,
      clocks: element("clocks").valueAsNumber, watch: element("watch").value,
      stimulus: element("stimulus").value, expected: element("expected").value};
  }
  return {example: activeExample, source: source.value,
    parameter: element("parameter").valueAsNumber, bytes: element("bytes").value,
    fault: activeExample === "uart" && element("fault").checked};
}

function reportStatus(message, kind = "") {
  status.textContent = message;
  status.className = kind;
}

function download(name, content, mime = "text/plain") {
  const url = URL.createObjectURL(new Blob([content], {type: mime}));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function validateSession(data) {
  const custom = data?.example === "sandbox";
  const validSettings = custom
    ? (Number.isFinite(data.clocks) || data.clocks === null) && ["watch", "stimulus", "expected"].every(
      (id) => typeof data[id] === "string")
    : Object.hasOwn(parameters, data?.example) && typeof data.bytes === "string"
      && (Number.isFinite(data.parameter) || data.parameter === null);
  if (!validSettings || typeof data.source !== "string") {
    throw new Error("This file is not a TRIPWIRE IDE session.");
  }
  if (data.source.length > 48_000) throw new Error("Firmware source is limited to 48,000 characters.");
}

function applySession(data, draft = null) {
  validateSession(data);
  const custom = data.example === "sandbox";
  activeExample = data.example;
  for (const button of examples.querySelectorAll("button")) {
    button.setAttribute("aria-current", String(button.dataset.key === activeExample));
  }
  source.value = data.source;
  originalSource = draft?.originalSource ?? data.source;
  source.setSelectionRange(0, 0);
  source.scrollTop = 0;
  source.scrollLeft = 0;
  showDiagnostic();
  element("peer-fields").hidden = custom;
  element("sandbox-fields").hidden = !custom;
  element("reset").textContent = custom ? "Reset workspace" : "Restore example";
  if (custom) {
    for (const id of ["clocks", "watch", "stimulus", "expected"]) element(id).value = data[id];
  } else {
    element("parameter").value = data.parameter;
    element("parameter-label").textContent = data.example === "i2c" ? "ADDR (decimal)" : parameters[data.example];
    if (data.example === "together") element("parameter-label").textContent = "I²C period (clocks)";
    element("bytes").value = data.bytes;
    element("bytes-label").textContent = data.example === "together" ? "UART input (hex)" : "Hex bytes";
    element("fault").checked = data.fault === true;
    element("fault").closest("label").hidden = data.example !== "uart";
  }
  element("peer").textContent = peer[data.example];
  element("showcase-help").hidden = data.example !== "together";
  show(null);
  runInput = null;
  closeFind(false);
  workspaceLoaded = true;
  writeLocal("active", activeExample);
  element("draft-status").textContent = draft ? "Draft restored" : "";
  reportStatus(draft ? "Draft restored. Run to update the output." : "Ready.");
}

function traceWindow() {
  const span = trace.end_ns / Number(element("zoom").value);
  const start = (trace.end_ns - span) * Number(element("position").value) / 1000;
  return {span, start, end: start + span};
}

function waveform() {
  const width = canvas.clientWidth;
  if (!width) return;
  const height = canvas.clientHeight;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  ctx.font = "12px ui-monospace, monospace";
  ctx.fillStyle = "#abb2cb";
  if (!trace?.edges) {
    ctx.fillText("Run an experiment to record pin levels.", 15, 24);
    return;
  }
  const {span, start, end} = traceWindow();
  const left = traceLeft;
  const graph = Math.max(1, width - left - traceRight);
  const x = (time) => left + (time - start) * graph / span;
  const rowHeight = (height - 30) / trace.signals.length;
  ctx.strokeStyle = "#34374e";
  for (let mark = 0; mark <= 4; mark++) {
    const position = left + graph * mark / 4;
    ctx.beginPath(); ctx.moveTo(position, 10); ctx.lineTo(position, height - 25); ctx.stroke();
    ctx.textAlign = mark === 4 ? "right" : "left";
    if (width >= 440 || mark % 2 === 0) {
      ctx.fillText(`${((start + span * mark / 4) / 1000).toFixed(2)} μs`, position, height - 9);
    }
  }
  ctx.textAlign = "left";
  trace.signals.forEach((label, index) => {
    const base = 10 + rowHeight * index;
    const y = (value) => base + (value ? 7 : rowHeight - 8);
    ctx.fillStyle = index % 2 ? "#c0b7ff09" : "#a9eed609";
    ctx.fillRect(left, base, graph, rowHeight);
    ctx.fillStyle = "#abb2cb";
    ctx.fillText(label, 12, base + 16);
    ctx.strokeStyle = ["#a9eed6", "#c0b7ff", "#f6cb8b", "#8bdef6"][index % 4];
    ctx.lineWidth = 1.5;
    let level = 0;
    ctx.beginPath();
    for (const [time, signal, value] of trace.edges) {
      if (signal !== index) continue;
      if (time <= start) { level = value; continue; }
      break;
    }
    ctx.moveTo(left, y(level));
    for (const [time, signal, value] of trace.edges) {
      if (signal !== index || time <= start || time > end) continue;
      ctx.lineTo(x(time), y(level)); ctx.lineTo(x(time), y(value));
      level = value;
    }
    ctx.lineTo(left + graph, y(level));
    ctx.stroke();
  });
  if (probeTime !== null && start <= probeTime && probeTime <= end) {
    ctx.strokeStyle = "#f6cb8b";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(x(probeTime), 10);
    ctx.lineTo(x(probeTime), height - 25);
    ctx.stroke();
  }
}

function inspectTrace(time) {
  const first = trace.edges[0][0];
  probeTime = Math.max(first, Math.min(trace.end_ns, Math.round(time / clockNs) * clockNs));
  const levels = Array(trace.signals.length).fill("—");
  for (const [edgeTime, signal, value] of trace.edges) {
    if (edgeTime > probeTime) break;
    levels[signal] = value;
  }
  element("probe").textContent = [
    `Cycle ${probeTime / clockNs} · ${(probeTime / 1000).toFixed(2)} μs`,
    ...trace.signals.map((signal, i) => `${signal}=${levels[i]}`),
  ].join("   ");
  waveform();
}

function show(result) {
  trace = result;
  probeTime = null;
  element("position").value = 0;
  element("zoom").value = 1;
  element("probe").textContent = "Click the trace to inspect pin levels. Use ← and → to step.";
  canvas.style.height = `${Math.max(184, (result?.signals?.length ?? 0) * 28 + 30)}px`;
  for (const id of ["position", "zoom", "vcd"]) element(id).disabled = !result?.edges;
  for (const id of ["report", "image"]) element(id).disabled = !result;
  element("report-content").textContent = result?.report ?? "";
  element("token-list").textContent = result?.tokens?.map(({time_ns, tag, value}) =>
    `${(time_ns / 1000).toFixed(2)} μs  ${tags[tag]}  0x${value.toString(16).padStart(4, "0")}`
  ).join("\n") || "No host output tokens.";
  element("checks").replaceChildren();
  if (!result?.checks?.length) {
    const empty = document.createElement("p");
    empty.className = "dock-message";
    empty.textContent = result?.edges ? "This run has no configured checks." : "Run a simulation to see its checks.";
    element("checks").append(empty);
  }
  for (const check of result?.checks ?? []) {
    const row = document.createElement("div");
    const badge = document.createElement("strong");
    const details = document.createElement("pre");
    row.className = "check";
    badge.className = check.pass ? "pass" : "fail";
    badge.textContent = check.pass ? "PASS" : "FAIL";
    details.textContent = `Expected ${JSON.stringify(check.expected)}\nObserved ${JSON.stringify(check.observed)}`;
    row.append(badge, document.createTextNode(check.label), details);
    element("checks").append(row);
  }
  for (const warning of result?.warnings ?? []) {
    const row = document.createElement("p");
    row.className = "dock-message fail";
    row.textContent = warning;
    element("checks").append(row);
  }
  waveform();
}

async function execute(mode) {
  if (busy || !workspaceLoaded) return;
  busy = true;
  for (const id of ["run", "compile", "reset", "open-button"]) element(id).disabled = true;
  for (const button of examples.querySelectorAll("button")) button.disabled = true;
  const code = source.value;
  const submitted = session();
  const snapshot = JSON.stringify(submitted);
  runInput = null;
  showDiagnostic();
  show(null);
  reportStatus(mode === "run" ? "Running model…" : "Compiling…");
  try {
    const result = await request(`/api/${mode}`, submitted);
    show(result);
    runInput = snapshot;
    if (mode === "compile") selectOutput(element("report-tab"));
    else if (!result.passed) selectOutput(element("checks-tab"));
    else if (element("report-tab").getAttribute("aria-selected") === "true") {
      selectOutput(element("trace-tab"));
    }
    const outcome = result.passed
      ? (result.checks?.length ? "All checks passed." : "Run complete.")
      : "Run reported failures.";
    reportStatus(mode === "compile" ? "Compiled. Compiler report is ready."
      : [outcome, ...result.warnings].join(" "),
    mode === "compile" ? "" : result.passed ? "pass" : "fail");
    if (snapshot !== JSON.stringify(session())) {
      reportStatus("Inputs changed. Run again to update the output.");
    }
  } catch (error) {
    if (source.value === code) showDiagnostic(error.message);
    reportStatus(error.message, "fail");
  } finally {
    busy = false;
    for (const button of examples.querySelectorAll("button")) button.disabled = false;
    for (const id of ["run", "compile", "reset", "open-button"]) element(id).disabled = false;
  }
}

async function loadExample(key = activeExample, restoreDraft = true) {
  const generation = ++exampleRequest;
  if (workspaceLoaded && key === activeExample && restoreDraft) return;
  if (draftTimer !== undefined) saveDraft();
  try {
    const draft = restoreDraft ? readLocal(key) : null;
    if (draft?.session?.example === key && typeof draft.originalSource === "string") {
      try {
        applySession(draft.session, draft);
        return;
      } catch {
        // Recover from a corrupt or obsolete draft by loading the preset.
      }
    }
    const sample = await request("/api/example/" + key);
    if (generation === exampleRequest) {
      applySession(sample);
      if (!restoreDraft) saveDraft();
    }
  } catch (error) {
    if (generation === exampleRequest) reportStatus(error.message, "fail");
  }
}

element("open-button").addEventListener("click", () => element("open").click());
function selectOutput(selected) {
  for (const tab of dockTabs) {
    const active = tab === selected;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    element(tab.getAttribute("aria-controls")).hidden = !active;
  }
  waveform();
}

for (const [index, tab] of dockTabs.entries()) {
  tab.addEventListener("click", () => selectOutput(tab));
  tab.addEventListener("keydown", (event) => {
    const last = dockTabs.length - 1;
    const next = {
      ArrowLeft: (index + last) % dockTabs.length,
      ArrowRight: (index + 1) % dockTabs.length,
      Home: 0,
      End: last,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    dockTabs[next].focus();
    selectOutput(dockTabs[next]);
  });
}

function toggleFocusMode() {
  const enabled = document.querySelector("main").classList.toggle("editor-only");
  const button = element("focus-mode");
  button.setAttribute("aria-pressed", String(enabled));
  button.textContent = enabled ? "Show workspace" : "Focus editor";
  if (enabled) source.focus();
  waveform();
}

element("focus-mode").addEventListener("click", toggleFocusMode);

function renderSymbols() {
  const terms = symbolQuery.value.toLowerCase().trim().split(/\s+/);
  const matches = document.createDocumentFragment();
  source.value.split("\n").forEach((line, index) => {
    const declaration = line.match(/^\s*(program|lane|pin|routine|table|param|const)\s+(\w+)/);
    if (!declaration) return;
    const [, kind, name] = declaration;
    if (!terms.every((term) => `${kind} ${name}`.toLowerCase().includes(term))) return;
    const button = document.createElement("button");
    const location = document.createElement("small");
    button.textContent = `${kind} ${name}`;
    location.textContent = `Ln ${index + 1}`;
    button.append(location);
    button.addEventListener("click", () => {
      symbols.close();
      requestAnimationFrame(() => jumpToLine(index));
    });
    matches.append(button);
  });
  symbolResults.replaceChildren(matches);
  if (!symbolResults.firstChild) symbolResults.textContent = "No matching declarations.";
}

function openSymbols() {
  if (symbols.open) return;
  symbolQuery.value = "";
  renderSymbols();
  symbols.showModal();
}

const findBar = element("find-bar");
const findQuery = element("find-query");
let findMatches = [];
let findIndex = -1;

function showFindMatch() {
  const match = findMatches[findIndex];
  element("find-count").textContent = match
    ? `${findIndex + 1} of ${findMatches.length}`
    : findQuery.value ? "No matches" : "";
  for (const id of ["find-prev", "find-next"]) element(id).disabled = !match;
  if (!match) return;
  source.setSelectionRange(match.index, match.index + match[0].length);
  const row = source.value.slice(0, match.index).split("\n").length - 1;
  source.scrollTop = Math.max(0, row * 22 - source.clientHeight / 3);
  updateCursor();
}

function updateFind() {
  const literal = findQuery.value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  findMatches = literal ? [...source.value.matchAll(new RegExp(literal, "giu"))] : [];
  const next = findMatches.findIndex((match) => match.index >= source.selectionStart);
  findIndex = next < 0 ? 0 : next;
  showFindMatch();
}

function stepFind(direction) {
  if (!findMatches.length) return;
  findIndex = (findIndex + direction + findMatches.length) % findMatches.length;
  showFindMatch();
}

function openFind() {
  findBar.hidden = false;
  findQuery.focus();
  findQuery.select();
  updateFind();
}

function closeFind(focusEditor = true) {
  findBar.hidden = true;
  if (focusEditor) source.focus({preventScroll: true});
}

element("find-button").addEventListener("click", openFind);
element("find-prev").addEventListener("click", () => stepFind(-1));
element("find-next").addEventListener("click", () => stepFind(1));
element("find-close").addEventListener("click", () => closeFind());
findQuery.addEventListener("input", updateFind);
findBar.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeFind();
  if (event.key === "Enter" && event.target === findQuery) {
    event.preventDefault();
    stepFind(event.shiftKey ? -1 : 1);
  }
});

element("symbols-button").addEventListener("click", openSymbols);
symbolQuery.addEventListener("input", renderSymbols);
symbolQuery.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    symbolResults.querySelector("button")?.click();
  } else if (event.key === "ArrowDown") {
    event.preventDefault();
    symbolResults.querySelector("button")?.focus();
  }
});
element("sandbox").addEventListener("click", async () => {
  await loadExample("sandbox");
  if (activeExample === "sandbox") source.focus();
});
source.addEventListener("input", () => {
  showDiagnostic();
  workspaceEdited();
  if (!findBar.hidden) findBar.hidden = true;
});
for (const id of ["clocks", "watch", "stimulus", "expected", "parameter", "bytes", "fault"]) {
  element(id).addEventListener("input", workspaceEdited);
}
source.addEventListener("scroll", syncScroll);
source.addEventListener("select", updateCursor);
source.addEventListener("click", updateCursor);
source.addEventListener("keyup", updateCursor);
source.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    element("reset").focus();
  } else if (event.key === "Tab" && !event.shiftKey) {
    event.preventDefault();
    // insertText preserves the editor's native undo history.
    if (!document.execCommand("insertText", false, "    ")) {
      source.setRangeText("    ", source.selectionStart, source.selectionEnd, "end");
      showDiagnostic();
      workspaceEdited();
    }
  }
});
document.addEventListener("keydown", (event) => {
  if (guide.open) return;
  if (!(event.ctrlKey || event.metaKey)) return;
  if (event.shiftKey && event.key.toLowerCase() === "o") {
    event.preventDefault();
    openSymbols();
    return;
  }
  if (symbols.open) return;
  if (!event.shiftKey && event.key.toLowerCase() === "f") {
    event.preventDefault();
    openFind();
  } else if (event.key === "Enter") {
    event.preventDefault();
    execute(event.shiftKey ? "compile" : "run");
  } else if (event.shiftKey && event.key.toLowerCase() === "f") {
    event.preventDefault();
    toggleFocusMode();
  }
});
function jumpToLine(index) {
  const parts = source.value.split("\n");
  const start = parts.slice(0, index).reduce((count, line) => count + line.length + 1, 0);
  source.focus();
  source.setSelectionRange(start, start + (parts[index]?.length ?? 0));
  source.scrollTop = Math.max(0, index * 22 - source.clientHeight / 3);
  updateCursor();
}

element("diagnostic").addEventListener("click", () => jumpToLine(diagnosticLine - 1));

element("reset").addEventListener("click", () => {
  if (window.confirm("Replace this workspace and its local draft with the default?")) {
    loadExample(activeExample, false);
  }
});
element("run").addEventListener("click", () => execute("run"));
element("compile").addEventListener("click", () => execute("compile"));
element("position").addEventListener("input", waveform);
element("zoom").addEventListener("change", waveform);
canvas.addEventListener("click", (event) => {
  if (!trace?.edges?.length) return;
  const {start, span} = traceWindow();
  const width = canvas.clientWidth - traceLeft - traceRight;
  if (width <= 0 || event.offsetX < traceLeft || event.offsetX > traceLeft + width) return;
  inspectTrace(start + (event.offsetX - traceLeft) * span / width);
});
canvas.addEventListener("keydown", (event) => {
  if (!trace?.edges?.length || !["ArrowRight", "ArrowLeft"].includes(event.key)) return;
  event.preventDefault();
  const {start} = traceWindow();
  const time = probeTime ?? start;
  inspectTrace(time + (event.key === "ArrowRight" ? clockNs : -clockNs));
  const {start: visibleStart, end, span} = traceWindow();
  if (span < trace.end_ns && (probeTime < visibleStart || probeTime > end)) {
    const newStart = probeTime < visibleStart ? probeTime : probeTime - span;
    element("position").value = Math.round(newStart / (trace.end_ns - span) * 1000);
    waveform();
  }
});
window.addEventListener("resize", waveform);
element("save").addEventListener("click", () =>
  download("tripwire-session.json", JSON.stringify(session(), null, 2), "application/json"));
element("save-source").addEventListener("click", () => {
  const name = source.value.match(/^\s*program\s+(\w+)/m)?.[1] ?? "untitled";
  download(name + ".trw", source.value);
});
element("open").addEventListener("change", async (event) => {
  try {
    if (event.target.files[0]) {
      const generation = ++exampleRequest;
      const file = event.target.files[0];
      if (file.size > 300_000) throw new Error("Open a .trw or JSON session of at most 300 KB.");
      const content = await file.text();
      const data = file.name.toLowerCase().endsWith(".trw")
        ? {...await request("/api/example/sandbox"), source: content}
        : JSON.parse(content);
      if (generation === exampleRequest) {
        validateSession(data);
        flushDraft();
        if (readLocal(data?.example) && !window.confirm("Replace the saved draft for this workspace with the file?")) return;
        applySession(data);
        saveDraft();
      }
    }
  }
  catch (error) {
    if (error instanceof SyntaxError) reportStatus("This file is not valid session JSON.", "fail");
    else reportStatus(error.message, "fail");
  }
  finally { event.target.value = ""; }
});
element("vcd").addEventListener("click", () => download("tripwire-pins.vcd", trace.vcd));
element("image").addEventListener("click", () =>
  download("tripwire-image.json", JSON.stringify(trace.image, null, 2), "application/json"));
element("report").addEventListener("click", () => download("tripwire-report.md", trace.report));
element("guide-button").addEventListener("click", () => guide.showModal());
guide.addEventListener("close", () => writeLocal("guide-seen", true));

try {
  const samples = await request("/api/examples");
  for (const [key, label] of Object.entries(samples)) {
    const button = document.createElement("button");
    button.textContent = label;
    button.dataset.key = key;
    if (key === "together") button.classList.add("showcase-example");
    button.addEventListener("click", async () => {
      await loadExample(key);
      if (key === "together" && activeExample === key) await execute("run");
    });
    examples.append(button);
  }
  if (readLocal("sandbox")) element("sandbox").textContent = "Custom program";
  const last = readLocal("active");
  const showcase = new URLSearchParams(location.search).get("demo") === "together"
    && Object.hasOwn(samples, "together");
  const first = showcase ? "together" : last === "sandbox" || Object.hasOwn(samples, last) ? last : "uart";
  await loadExample(first);
  if (workspaceLoaded && !showcase && !last && !readLocal("guide-seen")) guide.showModal();
  if (workspaceLoaded && (showcase || (!readLocal(first) && first === "uart"))) await execute("run");
} catch (error) {
  reportStatus(error.message, "fail");
}

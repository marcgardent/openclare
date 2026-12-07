// The page that remeshes a model in the browser (docs/WEB_REMESH.md): the 3D
// view, the column of settings, and what links them to the worker. The model
// stays on the machine, and nothing but the engine is fetched.

import { ADAPTIVE, LIMITS, formatOf, half, refusal, resultName, sample, stageOf, writeObj } from "./model.js";
import { createView } from "./view.js";
import { words } from "./words.js";

const root = document.getElementById("try");
const language = document.documentElement.lang;
const say = words[language] ?? words.en;
const { version, source, addon, issues, home, other } = root.dataset;
const number = (n) => Number(n).toLocaleString(language);
const supported = typeof WebAssembly === "object" && typeof Worker === "function";

// ---------------------------------------------------------------- elements

/** An element; texts are set as texts, never as HTML. */
function make(tag, properties = {}, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children);
  return element;
}
/** The logo of the site, the symbol #logo of the page. */
function logo() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "logo");
  svg.setAttribute("width", "72");
  svg.setAttribute("height", "28");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", "#logo");
  svg.append(use);
  return svg;
}
const button = (text, onclick, className = "") => make("button", { type: "button", textContent: text, className, onclick });

/** Cells of which one is chosen, as radio buttons. */
function cells(name, label, choices, chosen, onchange) {
  const inputs = choices.map(([value]) => make("input", { type: "radio", name, value, id: `${name}-${value}`, checked: value === chosen }));
  const group = make("div", { className: "cells" }, ...choices.flatMap(([value, text], k) => [inputs[k], make("label", { htmlFor: `${name}-${value}`, textContent: text })]));
  group.setAttribute("role", "radiogroup");
  group.setAttribute("aria-label", label);
  group.addEventListener("change", () => onchange?.(value()));
  const value = () => inputs.find((input) => input.checked)?.value;
  return { group, inputs, value, choose: (wanted) => inputs.forEach((input) => (input.checked = input.value === wanted)) };
}
const row = (label, ...content) => make("div", { className: "row" }, make("span", { className: "label", textContent: label }), ...content);
const panel = (title, ...content) => make("details", { className: "panel", open: true }, make("summary", { textContent: title }), make("div", { className: "inside" }, ...content));
const figure = (name) => make("span", { className: "figure", id: `try-${name}`, textContent: "–" });

const input = make("input", { type: "file", accept: ".blend,.blend1,.obj,.stl", hidden: true });
const pick = () => input.click();

const aboutBox = make("dialog", {});
aboutBox.setAttribute("aria-labelledby", "try-about-title");
const closeAbout = button(say.close, () => aboutBox.close(), "main");
closeAbout.autofocus = true;
aboutBox.append(
  make("div", { className: "sheet" },
    make("h2", { id: "try-about-title", textContent: say.engine(version) }),
    make("p", { textContent: say.aboutLead }),
    make("h3", { textContent: say.limitsTitle }),
    make("dl", {}, ...say.limits.flatMap(([name, text]) => [make("dt", { textContent: name }), make("dd", { textContent: text })])),
    make("h3", { textContent: say.privacyTitle }), make("p", { textContent: say.privacy }),
    make("p", { className: "dim" }, `${say.licence} `, make("a", { href: source, textContent: say.sourceCode }), " · ", make("a", { href: new URL("licences.txt", import.meta.url).href, textContent: say.licences, target: "_blank" }), " · ", make("a", { href: new URL("rust-library.html", import.meta.url).href, textContent: say.rustLibrary, target: "_blank" })),
    make("div", { className: "buttons" }, make("a", { className: "button", href: addon, textContent: say.addonGet }), closeAbout)));
// A press on the ground around it closes it, as Escape does.
aboutBox.onclick = (event) => event.target === aboutBox && aboutBox.close();

// Asked before a computation that runs, or a result not downloaded, is lost.
const askBox = make("dialog", { className: "ask" });
askBox.setAttribute("aria-labelledby", "try-ask-title");
const askTitle = make("h2", { id: "try-ask-title" });
const askText = make("p");
const stay = button(say.stay, () => unask(), "main");
stay.autofocus = true;
const goOn = button("", () => {
  const { yes } = asked;
  asked = null;
  askBox.close();
  yes();
}, "stop");
let asked = null; // { yes, no }: what is done on the answer
askBox.append(make("div", { className: "sheet" }, askTitle, askText, make("div", { className: "buttons" }, goOn, stay)));
/** Stays, and puts back what asked as it was. At once: the event of the closing
 * comes later, when another question may be open. */
function unask() {
  const { no } = asked ?? {};
  asked = null;
  askBox.close();
  no?.();
}
// Escape is the other way to stay.
askBox.oncancel = (event) => {
  event.preventDefault();
  unask();
};
function askFirst(title, text, word, yes, no) {
  aboutBox.close();
  askTitle.textContent = title;
  askText.textContent = text;
  goOn.textContent = word;
  asked = { yes, no };
  if (!askBox.open) askBox.showModal();
}

// The header, over the view.// The header, over the view.
const mode = cells("mode", say.shown, [["source", say.source], ["both", say.both], ["remesh", say.remeshed]], "source", (value) => view?.show(value));
const spin = button(say.spin, () => turn(), "toggle");
spin.setAttribute("aria-pressed", "false");
const header = make("header", {},
  make("a", { className: "brand", href: home, ariaLabel: "openclare LITE" }, logo(), make("span", { className: "lite", textContent: "LITE" })),
  mode.group,
  make("div", { className: "tools" }, spin, button(say.frame, () => view?.reset()), button(say.about, () => aboutBox.showModal())));

// The view, with what is said while there is nothing to see.
const stage = make("div", { className: "stage" });
const open = button(say.open, pick, "main");
const invite = make("div", { className: "invite" },
  make("p", { className: "large", textContent: say.drop }), make("p", { className: "formats", textContent: say.formats }),
  make("div", { className: "buttons" }, open, button(say.sample, () => take(new File([writeObj(sample())], say.sampleName)))),
  make("p", { className: "dim", textContent: say.private }));
const dropHere = make("div", { className: "drop-here", textContent: say.drop, hidden: true });
stage.append(invite, dropHere);

// The column.
const fileName = make("span", { className: "figure name", id: "try-file", textContent: say.none });
const [sourceVertices, sourceFaces, sourceTriangles] = ["source-vertices", "source-faces", "source-triangles"].map(figure);
const reopen = button(say.open, pick);
const objects = make("select", { id: "try-object" });
objects.setAttribute("aria-label", say.object);
const objectRow = row(say.object, objects);
objects.disabled = true;
const target = make("input", { type: "number", id: "try-vertices", min: LIMITS.minVertices, step: 1, required: true, title: say.targetHelp });
target.setAttribute("aria-label", say.targetHelp);
const parts = [[2, "1/2"], [4, "1/4"], [8, "1/8"], [16, "1/16"]].map(([by, text]) =>
  button(text, () => {
    if (shownSource) target.value = half((2 * shownSource.vertices) / by);
    told();
  }));
const kind = cells("preset", say.kind, [["organic", say.organic], ["hard-surface", say["hard-surface"]]], "organic", (preset) => adapt(ADAPTIVE[preset]));
const adaptive = make("input", { type: "range", id: "try-adaptive", min: 0, max: 100, step: 1, title: say.adaptiveHelp });
adaptive.setAttribute("aria-label", `${say.adaptive}. ${say.adaptiveHelp}`);
const adaptiveValue = make("output", { htmlFor: "try-adaptive" });
/** Sets the cursor, its figure and its fill. A kind of model brings its own. */
function adapt(percent = adaptive.value) {
  adaptive.value = percent;
  adaptiveValue.textContent = `${adaptive.value}\u00a0%`;
  adaptive.setAttribute("aria-valuetext", adaptiveValue.textContent);
  adaptive.style.setProperty("--filled", `${adaptive.value}%`);
}
adaptive.oninput = () => adapt();
adapt(ADAPTIVE.organic);
const go = make("button", { type: "submit", className: "main", textContent: say.remesh });
const stop = button(say.stop, () => {
  rest();
  clearMessages();
  log(say.stopped);
  go.focus();
}, "stop");
// The status bar: the last line of the log, the seconds of the run, the keys.
// Nothing said moves the column. A press on the line shows the whole log, over
// the view, and so is a failure told, in full.
const statusText = make("span", { className: "status-text", textContent: say.ready });
statusText.setAttribute("role", "status"); // the lines are announced, not the seconds
const statusButton = button("", () => showLog(logBox.hidden), "status");
statusButton.title = say.log;
statusButton.setAttribute("aria-expanded", "false");
statusButton.append(statusText);
const clock = make("span", { className: "clock" });
const logLines = make("ol");
const logBox = make("div", { className: "log", tabIndex: 0, hidden: true }, logLines);
logBox.setAttribute("aria-label", say.log);
const problem = make("div", { className: "problem", hidden: true });
problem.setAttribute("role", "alert");
stage.append(make("div", { className: "overlays" }, problem, logBox));

const LOG_LINES = 300;
/** Says `text` in the status bar, and keeps it in the log; `kind` is "" , "warning" or "error". */
function log(text, kind = "") {
  footer.dataset.kind = kind;
  if (statusText.textContent === text) return;
  statusText.textContent = statusText.title = text;
  const time = new Date().toLocaleTimeString(language);
  logLines.append(make("li", { className: kind }, make("time", { textContent: time }), ` ${text}`));
  while (logLines.children.length > LOG_LINES) logLines.firstChild.remove();
  logBox.scrollTop = logBox.scrollHeight;
}

function showLog(on) {
  logBox.hidden = !on;
  statusButton.setAttribute("aria-expanded", String(on));
  if (on) logBox.scrollTop = logBox.scrollHeight;
}

const form = make("form", { className: "panel-form", noValidate: true },
  panel(say.settings, row(say.target, target), row(say.part, make("div", { className: "parts" }, ...parts)), row(say.kind, kind.group), row(say.adaptive, make("div", { className: "slider" }, adaptive, adaptiveValue)), go, stop));
const [madeFaces, madeVertices, madePoles, madePieces] = ["faces", "result-vertices", "poles", "pieces"].map(figure);
const warnings = make("div", { className: "warnings" });
const download = make("a", { className: "button main", textContent: say.download, onclick: () => (downloaded = true) });
const result = panel(say.result, row(say.faces, madeFaces), row(say.vertices, madeVertices), row(say.poles, madePoles), row(say.pieces, madePieces), warnings, download);
const wires = make("input", { type: "checkbox", checked: true, id: "try-wires", onchange: () => view?.wires(wires.checked) });
const up = cells("up", say.up, [["y", "Y"], ["z", "Z"]], "y", (axis) => view?.up(axis));
const formats = panel(say.formatsTitle,
  make("dl", {}, ...say.formatList.flatMap(([name, text]) => [make("dt", { textContent: name === "out" ? say.out : name }), make("dd", { textContent: text })])),
  make("p", { className: "notice", textContent: say.formatLimits }));
const column = make("aside", {},
  panel(say.file, row(say.file, fileName), objectRow, row(say.vertices, sourceVertices), row(say.faces, sourceFaces), row(say.triangles, sourceTriangles), reopen),
  form, result,
  panel(say.display, row(say.up, up.group), row(say.wires, make("label", { className: "check" }, wires))),
  formats,
  make("p", { className: "links" },
    make("a", { href: addon, textContent: say.addon }), make("a", { href: source, textContent: say.engine(version) }), make("a", { href: other, textContent: say.language, lang: language === "en" ? "fr" : "en" })));
const footer = make("footer", {}, statusButton, clock, make("span", { className: "help", textContent: say.help, title: say.help }));
root.append(make("h1", { className: "hidden-title", textContent: say.title }), header, stage, column, footer, input, aboutBox, askBox);

let view = null;
try {
  view = createView(stage);
  view.canvas.setAttribute("aria-label", say.view);
} catch {
  stage.append(make("p", { className: "no-view", textContent: say.noView }));
}

// ---------------------------------------------------------------- state

let origin = null; // the file given
let file = null; // what the engine reads of it, an OBJ, once it is accepted
let shownSource = null; // what was read of it
let scene = null; // the objects of a Blender file
let worker = null; // what runs, if anything does
let engine = null; // the promise of the compiled module
let about = ""; // what is to be known of the object of a Blender file
let downloaded = false; // whether the result was
let turnOf = 0; // each run, or file, has its own: what a former one says is let go
let timer = 0;
let url = null;

/** The engine, fetched once; a failed fetch is tried again at the next call. */
function compiled() {
  engine ??= (async () => {
    const response = await fetch(new URL("openclare.wasm", import.meta.url));
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return WebAssembly.compile(await response.arrayBuffer());
  })().catch((error) => {
    engine = null;
    throw error;
  });
  return engine;
}

/** The state of the page, and what can be pressed in it. */
function be(state) {
  root.dataset.state = state;
  const running = state === "running";
  stop.hidden = !running;
  clock.hidden = !running;
  // Nothing runs any more: nothing is to be asked.
  if (!running) unask();
  go.hidden = running;
  go.disabled = !file;
  invite.hidden = file !== null || scene !== null || state === "reading";
  objects.disabled = running || objects.options.length === 0;
  for (const element of [reopen, open, ...invite.querySelectorAll("button")]) element.disabled = running || !supported;
  for (const element of [target, adaptive, ...parts, ...kind.inputs]) element.disabled = running || !file;
  mode.inputs.forEach((cell) => (cell.disabled = cell.value === "source" ? !file : !url));
}

/** Ends what runs and leaves the page at rest. */
function rest(state = file ? "ready" : "empty") {
  turnOf++;
  worker?.terminate();
  worker = null;
  clearInterval(timer);
  be(state);
}

function show(name) {
  mode.choose(name);
  view?.show(name);
}

function clearResult() {
  if (url) URL.revokeObjectURL(url);
  url = null;
  for (const field of [madeFaces, madeVertices, madePoles, madePieces]) field.textContent = "–";
  warnings.replaceChildren();
  download.removeAttribute("href");
  view?.set("remesh", null);
  show("source");
}

function clearMessages() {
  problem.hidden = true;
  problem.replaceChildren();
  footer.dataset.kind = "";
}

function fail(cause, text = "") {
  rest("failed");
  log([say.errors[cause], ["unreadable", "invalid", "numerical", "crash"].includes(cause) ? text : ""].filter(Boolean).join(" "), "error");
  const said = [make("p", { textContent: say.errors[cause] })];
  if (cause === "crash") {
    const details = `openclare LITE ${version}, ${target.value} vertices, ${kind.value()}, adaptive ${adaptive.value} %\n${navigator.userAgent}\n${text}`;
    said.push(make("pre", { tabIndex: 0, textContent: details }), make("a", { href: issues, textContent: say.report }));
  } else if (["unreadable", "invalid", "numerical"].includes(cause) && text) {
    said.push(make("pre", { tabIndex: 0, textContent: text }));
  }
  problem.replaceChildren(...said);
  problem.hidden = false;
}

/** A fresh worker given `job`; `answer` is told what it says. */
function start(job, answer) {
  const mine = turnOf;
  worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" });
  worker.onmessage = ({ data }) => {
    if (mine !== turnOf) return;
    if (data.type === "failed") fail(data.cause, data.text);
    else answer(data);
  };
  // Also where modules are not run in workers.
  worker.onerror = (event) => {
    event.preventDefault();
    if (mine === turnOf) fail(event.message ? "crash" : "unsupported", event.message);
  };
  worker.postMessage(job);
}

/** What is to be known before the run of what is asked. */
function told() {
  if (!shownSource) return;
  const mobile = navigator.maxTouchPoints > 0 && matchMedia("(pointer: coarse)").matches;
  const heavy = shownSource.triangleCount > LIMITS.warnTriangles;
  const warning = heavy ? say.heavy : Number(target.value) > LIMITS.warnVertices ? say.many : mobile ? say.phone : "";
  const said = [about, warning].filter(Boolean).join(" ");
  log(said || say.ready, said ? "warning" : "");
}

// ---------------------------------------------------------------- actions

function take(chosen) {
  if (!chosen || !supported || root.dataset.state === "running") return;
  origin = chosen;
  scene = null;
  objects.replaceChildren();
  fileName.textContent = fileName.title = chosen.name;
  const refused = refusal(chosen);
  if (refused) {
    unload("failed");
    return fail(refused);
  }
  load();
}

/** Lets go of the model shown. */
function unload(state) {
  file = shownSource = null;
  rest(state);
  clearMessages();
  clearResult();
  view?.set("source", null);
  about = "";
  for (const field of [sourceVertices, sourceFaces, sourceTriangles]) field.textContent = "–";
}

/** Reads the file given; of a Blender file the object of that index, all of
 * them for -1, or the one that is picked. */
async function load(object = null) {
  unload("reading");
  const mine = turnOf;
  log(say.reading);
  // The engine comes while the file is looked at; a failure is told when it is asked for.
  const engineHere = compiled();
  engineHere.catch(() => {});
  let module = null;
  if (formatOf(origin.name) === "blend") {
    try {
      module = await engineHere;
    } catch {
      if (mine === turnOf) fail("engine");
      return;
    }
    if (mine !== turnOf) return;
  }
  start({ job: "read", file: origin, module, object }, (data) => {
    if (data.type === "objects") listObjects(data);
    else accept(data);
  });
}

function listObjects(data) {
  const first = !scene;
  scene = data;
  if (!first) return;
  const solid = data.objects.map((o, index) => [o, index]).filter(([o]) => o.faces > 0);
  objects.replaceChildren(...solid.map(([o, index]) => make("option", { value: index, textContent: `${o.name} (${number(o.vertices)})` })));
  if (solid.length > 1) objects.append(make("option", { value: -1, textContent: say.all }));
  // None chosen yet: what is picked is told with the model.
  objects.value = "";
}

function accept({ view: read, obj, object }) {
  if (object !== null) objects.value = shownObject = String(object);
  if (read.faces === 0) return fail("noFaces");
  file = obj ? new Blob([obj]) : origin;
  const triangleCount = read.triangles.length / 3;
  shownSource = { vertices: read.vertices, center: read.center, triangleCount, object: scene?.objects[object]?.name ?? null };
  sourceVertices.textContent = number(read.vertices);
  sourceFaces.textContent = number(read.faces);
  sourceTriangles.textContent = number(triangleCount);
  target.value = half(read.vertices);
  if (scene) {
    const modifiers = (object < 0 ? scene.objects : [scene.objects[object]]).reduce((sum, o) => sum + o.modifiers, 0);
    about = [modifiers && say.modifiers(number(modifiers)), scene.linked && say.linked(number(scene.linked))].filter(Boolean).join(" ");
    // What is read of a Blender file is Y up.
    up.choose("y");
    view?.up("y");
  }
  view?.set("source", read);
  rest();
  told();
}

async function run() {
  if (!file || worker) return;
  clearMessages();
  // A mesh of quads has as many vertices as faces, or nearly: the engine is
  // asked for as many quads.
  const quads = Number(target.value);
  if (!Number.isInteger(quads) || quads < LIMITS.minVertices || quads > 0xffffffff) {
    fail("quads");
    target.focus();
    return;
  }
  clearResult();
  rest("running");
  const mine = turnOf;
  const from = performance.now();
  let slow = false;
  log(say.loading);
  const tick = () => {
    const seconds = Math.floor((performance.now() - from) / 1000);
    clock.textContent = say.elapsed(seconds);
    // Told once: the stages that follow are said after it.
    if (seconds >= 60 && !slow) {
      slow = true;
      log(say.slow, "warning");
    }
  };
  tick();
  timer = setInterval(tick, 500);

  let module;
  try {
    module = await compiled();
  } catch {
    if (mine === turnOf) fail("engine");
    return;
  }
  if (mine !== turnOf) return;
  log(say.starting);
  start({ job: "remesh", file, module, quads, preset: kind.value(), adaptivity: adaptive.value / 100, center: shownSource.center }, (data) => {
    if (data.type === "stage") {
      const { stage: name, piece, pieces } = stageOf(data.name);
      log(`${say.stages[name] ?? name}${piece ? ` · ${say.piece(piece, pieces)}` : ""}`);
    } else {
      finish(data);
    }
  });
}

function finish({ obj, report, view: made }) {
  downloaded = false;
  url = URL.createObjectURL(new Blob([obj], { type: "model/obj" }));
  rest("done");
  clearMessages();
  madeFaces.textContent = number(report.faces);
  madeVertices.textContent = number(report.vertices);
  madePoles.textContent = number(report.poles);
  madePieces.textContent = number(report.pieces);
  const said = [];
  if (report.fell_back || report.pieces_fell_back > 0) said.push(say.fellBack);
  if (report.pieces_failed > 0) said.push(say.missing(number(report.pieces_failed)));
  warnings.replaceChildren(...said.map((textContent) => make("p", { textContent })));
  download.href = url;
  download.download = resultName(origin.name, shownSource.object);
  log([say.done(number(report.faces), number(report.vertices)), ...said].join(" "), said.length ? "warning" : "");
  view?.set("remesh", made);
  show("both");
}

function turn(on = !view?.turning) {
  view?.turn(on);
  spin.setAttribute("aria-pressed", String(on));
}

// ---------------------------------------------------------------- events

input.onchange = () => {
  const [chosen] = input.files;
  if (chosen) change(() => take(chosen));
  input.value = ""; // so that the same file, changed, can be chosen again
};
form.onsubmit = (event) => {
  event.preventDefault();
  run();
};
target.oninput = told;
let shownObject = "";
objects.onchange = () => {
  const chosen = Number(objects.value);
  change(() => load(chosen), () => (objects.value = shownObject));
};

// The keys of the view, wherever the focus is but where they type or press.
// What a click leaves the focus on does not keep them: a click on the column
// gives them back to the view, the Tab key does not.
let byKeyboard = false;
addEventListener("pointerdown", () => (byKeyboard = false), true);
addEventListener("keydown", (event) => {
  if (event.key === "Tab") byKeyboard = true;
  if (event.ctrlKey || event.metaKey || event.altKey || !view || document.querySelector("dialog[open]")) return;
  const at = document.activeElement;
  const types = at.matches("input[type=number]");
  if (event.code === "Space") {
    const presses = byKeyboard && at.matches("button, summary, a, input, select");
    if (types || presses) return;
    event.preventDefault();
    if (!event.repeat) turn();
    return;
  }
  if (types) return;
  const directions = { Digit1: [0, -1, 0], Digit3: [1, 0, 0], Digit7: [0, -1e-3, 1] };
  const direction = directions[event.code.replace("Numpad", "Digit")];
  if (direction) view.frame(direction);
  else if (event.key === "Home") view.reset();
  else return;
  event.preventDefault();
});
// A button pressed by a click would be pressed again by the space that ends.
addEventListener("keyup", (event) => {
  if (event.code === "Space" && !byKeyboard && !document.querySelector("dialog[open]") && !document.activeElement.matches("input[type=number]")) event.preventDefault();
});

// A computation that runs, or a result not downloaded, is not lost without a
// word: by a link or another model the page asks; by the tab, its closing or
// the way back, the browser does, in its own words.
const running = () => root.dataset.state === "running";
const unsaved = () => url !== null && !downloaded;

/** Takes another model, or another object, once it is agreed to lose the result. */
function change(yes, no) {
  if (unsaved() && !running()) askFirst(say.loseTitle, say.loseOther, say.loseNow, yes, no);
  else yes();
}

addEventListener("click", (event) => {
  const link = event.target.closest?.("a[href]");
  const elsewhere = event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey;
  if (!link || link.download || link.target === "_blank" || elsewhere || !(running() || unsaved())) return;
  event.preventDefault();
  const leave = () => {
    // Asked once: nothing is left to lose.
    rest();
    downloaded = true;
    location.href = link.href;
  };
  if (running()) askFirst(say.leaveTitle, say.leave, say.leaveNow, leave);
  else askFirst(say.loseTitle, say.loseLeave, say.leaveNow, leave);
});
addEventListener("beforeunload", (event) => {
  if (running() || unsaved()) event.preventDefault();
});

// A file is taken wherever it is dropped, and never replaces the page.
let over = 0;
const dragging = (on) => (dropHere.hidden = !on || root.dataset.state === "running");
addEventListener("dragenter", (event) => {
  if (![...(event.dataTransfer?.types ?? [])].includes("Files")) return;
  over++;
  dragging(true);
});
addEventListener("dragleave", () => {
  over = Math.max(0, over - 1);
  if (!over) dragging(false);
});
addEventListener("dragover", (event) => event.preventDefault());
addEventListener("drop", (event) => {
  event.preventDefault();
  over = 0;
  dragging(false);
  const [chosen] = event.dataTransfer.files;
  if (chosen) change(() => take(chosen));
});

be("empty");
if (!supported) fail("unsupported");

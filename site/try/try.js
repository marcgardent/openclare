// The page that remeshes a model in the browser (docs/WEB_REMESH.md). The
// model stays on the machine: the page reads it, a worker remeshes it, and
// nothing but the engine is fetched.

import { LIMITS, refusal, resultName, stageOf } from "./model.js";
import { words } from "./words.js";

const root = document.getElementById("try");
const language = document.documentElement.lang;
const say = words[language] ?? words.en;
const { version, source, addon, issues } = root.dataset;
const number = (n) => Number(n).toLocaleString(language);
const supported = typeof WebAssembly === "object" && typeof Worker === "function";

/** An element; texts are set as texts, never as HTML. */
function make(tag, properties = {}, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children);
  return element;
}

const input = make("input", { type: "file", accept: ".obj", hidden: true });
const choose = make("button", { type: "button", className: "button", textContent: say.choose });
const fileLine = make("p", { className: "try-file" });
const invite = make("p", { className: "try-invite", textContent: say.drop });
const drop = make("div", { className: "try-drop" }, invite, fileLine, choose, input);

const quads = make("input", {
  type: "number", id: "try-quads", min: LIMITS.minQuads, max: LIMITS.maxQuads, step: 1, value: 3000, required: true,
});
quads.setAttribute("aria-describedby", "try-quads-help");
const kinds = ["organic", "hard-surface"].flatMap((preset, k) => [
  make("input", { type: "radio", name: "preset", id: `try-${preset}`, value: preset, checked: k === 0 }),
  make("label", { htmlFor: `try-${preset}`, textContent: say[preset] }),
]);
const go = make("button", { type: "submit", className: "button primary", textContent: say.remesh });
const stop = make("button", { type: "button", className: "button", textContent: say.stop, hidden: true });
const form = make("form", { className: "try-form", noValidate: true },
  make("div", {},
    make("label", { htmlFor: "try-quads", className: "try-label", textContent: say.quads }), quads,
    make("p", { id: "try-quads-help", className: "note", textContent: say.quadsHelp(number(LIMITS.minQuads), number(LIMITS.maxQuads)) })),
  make("fieldset", { className: "switch" }, make("legend", { textContent: say.kind }), make("div", { className: "switch-cells" }, ...kinds)),
  make("div", { className: "actions" }, go, stop));

const stage = make("span");
const clock = make("span", { className: "try-clock" });
// Only the stage is announced, not the seconds.
stage.setAttribute("role", "status");
const progress = make("p", { className: "try-progress", hidden: true }, stage, clock);
const notice = make("p", { className: "note" });
notice.setAttribute("role", "status");
const problem = make("div", { className: "try-problem", hidden: true });
problem.setAttribute("role", "alert");
const result = make("div", { className: "try-result", hidden: true });
result.setAttribute("aria-live", "polite");
const about = make("p", { className: "note" }, make("a", { href: source, textContent: say.source(version) }));

root.replaceChildren(drop, form, progress, notice, problem, result, about);

let file = null; // the file accepted
let worker = null; // what runs, if anything does
let engine = null; // the promise of the compiled module
let turn = 0; // each run, or file, has its own: what a former one says is let go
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

/** Ends what runs and shows the page at rest. */
function rest() {
  turn++;
  worker?.terminate();
  worker = null;
  clearInterval(timer);
  progress.hidden = stop.hidden = true;
  go.hidden = false;
  go.disabled = !file;
  choose.disabled = !supported;
  for (const field of [quads, ...form.querySelectorAll("[type=radio]")]) field.disabled = false;
  root.dataset.state = file ? "ready" : "empty";
}

function clearResult() {
  if (url) URL.revokeObjectURL(url);
  url = null;
  result.hidden = true;
  result.replaceChildren();
}

function clearMessages() {
  problem.hidden = true;
  problem.replaceChildren();
  notice.textContent = "";
}

function fail(cause, text = "") {
  rest();
  const parts = [make("p", { textContent: say.errors[cause] })];
  if (cause === "crash") {
    const details = `openclare ${version}, ${quads.value} quads, ${preset()}\n${navigator.userAgent}\n${text}`;
    const link = make("a", { href: issues, textContent: say.report });
    parts.push(make("pre", { tabIndex: 0, textContent: details }), make("p", {}, link));
  } else if (["unreadable", "invalid", "numerical"].includes(cause) && text) {
    parts.push(make("pre", { tabIndex: 0, textContent: text }));
  }
  problem.replaceChildren(...parts);
  problem.hidden = false;
  root.dataset.state = "failed";
}

const preset = () => form.querySelector("[name=preset]:checked").value;

/** A fresh worker given `job`; `answer` is told what it says. */
function start(job, answer) {
  const mine = turn;
  worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" });
  worker.onmessage = ({ data }) => {
    if (mine !== turn) return;
    if (data.type === "failed") fail(data.cause, data.text);
    else answer(data);
  };
  // Also where modules are not run in workers.
  worker.onerror = (event) => {
    event.preventDefault();
    if (mine === turn) fail(event.message ? "crash" : "unsupported", event.message);
  };
  worker.postMessage(job);
}

function take(chosen) {
  if (!chosen || !supported) return;
  file = null;
  rest();
  clearMessages();
  clearResult();
  go.textContent = say.remesh;
  fileLine.textContent = chosen.name;
  choose.textContent = say.change;
  const refused = refusal(chosen);
  if (refused) return fail(refused);
  root.dataset.state = "reading";
  fileLine.textContent = `${chosen.name} · ${say.reading}`;
  // The engine comes while the file is looked at; a failure is told when it is asked for.
  compiled().catch(() => {});
  start({ job: "count", file: chosen }, ({ triangles }) => {
    fileLine.textContent = `${chosen.name} · ${say.triangles(number(triangles))}`;
    if (triangles === 0) return fail("noFaces");
    if (triangles > LIMITS.triangles) return fail("triangles");
    file = chosen;
    rest();
    const mobile = navigator.maxTouchPoints > 0 && matchMedia("(pointer: coarse)").matches;
    notice.textContent = triangles > LIMITS.warn ? say.heavy : mobile ? say.phone : "";
  });
}

async function run() {
  if (!file || worker) return;
  clearMessages();
  const asked = Number(quads.value);
  if (!Number.isInteger(asked) || asked < LIMITS.minQuads || asked > LIMITS.maxQuads) {
    fail("quads");
    quads.focus();
    return;
  }
  clearResult();
  rest();
  const mine = turn;
  const from = performance.now();
  root.dataset.state = "running";
  // What ran keeps the settings it was asked with.
  for (const field of [quads, ...form.querySelectorAll("[type=radio]")]) field.disabled = true;
  go.hidden = true;
  progress.hidden = stop.hidden = false;
  choose.disabled = true;
  stop.focus();
  stage.textContent = say.loading;
  const tick = () => {
    const seconds = Math.floor((performance.now() - from) / 1000);
    clock.textContent = say.elapsed(seconds);
    if (seconds >= 60) notice.textContent ||= say.slow;
  };
  tick();
  timer = setInterval(tick, 500);

  let module;
  try {
    module = await compiled();
  } catch {
    if (mine === turn) fail("engine");
    return;
  }
  if (mine !== turn) return;
  stage.textContent = say.starting;
  start({ job: "remesh", file, module, quads: asked, preset: preset() }, (data) => {
    if (data.type === "stage") {
      const { stage: name, piece, pieces } = stageOf(data.name);
      const place = piece ? ` · ${say.piece(piece, pieces)}` : "";
      stage.textContent = `${say.stages[name] ?? name}${place}`;
    } else {
      finish(data);
    }
  });
}

function finish({ obj, report }) {
  rest();
  clearMessages();
  root.dataset.state = "done";
  go.textContent = say.again;
  url = URL.createObjectURL(new Blob([obj], { type: "model/obj" }));
  const counts = [say.done(number(report.faces), number(report.vertices)), say.poles(number(report.poles)), say.pieces(number(report.pieces))];
  const download = make("a", { className: "button primary", href: url, download: resultName(file.name), textContent: say.download });
  const parts = [make("p", { className: "try-counts", textContent: counts.join(" · ") })];
  if (report.fell_back || report.pieces_fell_back > 0) parts.push(make("p", { className: "try-warning", textContent: say.fellBack }));
  if (report.pieces_failed > 0) parts.push(make("p", { className: "try-warning", textContent: say.missing(number(report.pieces_failed)) }));
  const more = make("p", { className: "note" }, `${say.addon} `, make("a", { href: addon, textContent: say.addonLink }), ".");
  result.replaceChildren(...parts, make("p", { className: "actions" }, download), more);
  result.hidden = false;
  download.focus();
}

choose.onclick = () => input.click();
input.onchange = () => {
  take(input.files[0]);
  // So that the same file, changed, can be chosen again.
  input.value = "";
};
form.onsubmit = (event) => {
  event.preventDefault();
  run();
};
stop.onclick = () => {
  rest();
  clearMessages();
  notice.textContent = say.stopped;
  go.focus();
};
// A file dropped beside the area must not replace the page.
addEventListener("dragover", (event) => event.preventDefault());
addEventListener("drop", (event) => {
  event.preventDefault();
  root.classList.remove("dragging");
  if (!["running", "reading"].includes(root.dataset.state)) take(event.dataTransfer.files[0]);
});
addEventListener("dragenter", () => root.classList.add("dragging"));
addEventListener("dragleave", (event) => {
  if (!event.relatedTarget) root.classList.remove("dragging");
});

rest();
if (!supported) fail("unsupported");

// The visit of the page that remeshes, in a headless Firefox:
//
//   python3 site/build.py --try
//   python3 site/try_page.py <openclare_wasm.wasm>
//   node --test site/test_try_firefox.mjs
//
// Read from the environment: FIREFOX, the browser (firefox by default), and
// SITE, the site built. Needs Node 22 and nothing installed: the browser is
// spoken to in WebDriver BiDi, which needs no driver. test_try.mjs, in
// Chrome, says more; CHROME=microsoft-edge runs it in Edge.

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { homedir } from "node:os";
import { extname, join, normalize } from "node:path";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";

import { words } from "./try/words.js";

const SITE = process.env.SITE ?? fileURLToPath(new URL("_build", import.meta.url));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".wasm": "application/wasm", ".svg": "image/svg+xml", ".txt": "text/plain" };
const say = words.en;

// In the home folder, and not hidden: a Firefox from a snap sees nothing else.
const folder = mkdtempSync(join(homedir(), "openclare-try-"));
const downloads = join(folder, "downloads");
mkdirSync(downloads);

let server, firefox, socket, origin, tab;
let last = 0;
const pending = new Map();
const prompts = []; // the kinds of the questions the browser asked

const wait = (ms) => new Promise((done) => setTimeout(done, ms));

function send(method, params = {}) {
  return new Promise((done, fail) => {
    const id = ++last;
    const timer = setTimeout(() => fail(new Error(`${method}: no answer`)), 60_000);
    pending.set(id, (message) => {
      clearTimeout(timer);
      if (message.type === "error") fail(new Error(`${method}: ${message.message}`));
      else done(message.result);
    });
    socket.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate(expression) {
  const { type, result, exceptionDetails } = await send("script.evaluate", {
    expression: `(async () => JSON.stringify(await (${expression})) ?? "null")()`, target: { context: tab }, awaitPromise: true, userActivation: true,
  });
  assert.equal(type, "success", exceptionDetails?.text);
  return JSON.parse(result.value);
}

async function until(expression, seconds = 120) {
  for (let k = 0; k < seconds * 10; k++) {
    if (await evaluate(expression)) return;
    await wait(100);
  }
  assert.fail(`never came: ${expression}\n${await evaluate("document.body.innerText")}`);
}
const state = (name) => until(`document.getElementById("try")?.dataset.state === "${name}"`);
const number = (id) => evaluate(`Number(document.getElementById("${id}").textContent.replace(/\\D/g, ""))`);
const pressed = (label) => evaluate(`[...document.querySelectorAll("#try button")].find((b) => b.textContent === ${JSON.stringify(label)}).click()`);

async function element(selector) {
  const { nodes } = await send("browsingContext.locateNodes", { context: tab, locator: { type: "css", value: selector } });
  return { sharedId: nodes[0].sharedId };
}
const choose = async (...files) => send("input.setFiles", { context: tab, element: await element("#try > input[type=file]"), files });
async function click(selector) {
  await evaluate(`document.querySelector(${JSON.stringify(selector)}).scrollIntoView()`);
  const at = { type: "pointerMove", x: 0, y: 0, origin: { type: "element", element: await element(selector) } };
  await send("input.performActions", { context: tab, actions: [{ type: "pointer", id: "mouse", actions: [at, { type: "pointerDown", button: 0 }, { type: "pointerUp", button: 0 }] }] });
}

async function open() {
  tab = (await send("browsingContext.create", { type: "tab" })).context;
  await send("browsingContext.navigate", { context: tab, url: `${origin}/try.html`, wait: "complete" });
  await state("empty");
}

function cube(side) {
  const at = new Map();
  const lines = [];
  const faces = [];
  const vertex = (p) => {
    const key = p.join(" ");
    if (!at.has(key)) {
      at.set(key, at.size + 1);
      lines.push(`v ${key}`);
    }
    return at.get(key);
  };
  for (let axis = 0; axis < 3; axis++)
    for (const end of [0, side])
      for (let i = 0; i < side; i++)
        for (let j = 0; j < side; j++) {
          const corners = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]].map(([a, b]) => {
            const p = [];
            p[axis] = end;
            p[(axis + 1) % 3] = a;
            p[(axis + 2) % 3] = b;
            return vertex(p);
          });
          faces.push(`f ${(end ? corners : corners.reverse()).join(" ")}`);
        }
  const path = join(folder, "cube.obj");
  writeFileSync(path, [...lines, ...faces].join("\n"));
  return path;
}

before(async () => {
  server = createServer((request, response) => {
    const path = normalize(decodeURIComponent(new URL(request.url, "http://x").pathname));
    try {
      const data = readFileSync(join(SITE, path));
      response.writeHead(200, { "content-type": TYPES[extname(path)] ?? "application/octet-stream" }).end(data);
    } catch {
      response.writeHead(404).end();
    }
  });
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  origin = `http://127.0.0.1:${server.address().port}`;

  const profile = join(folder, "profile");
  mkdirSync(profile);
  const prefs = { "browser.download.folderList": 2, "browser.download.dir": downloads, "browser.download.useDownloadDir": true, "browser.download.always_ask_before_handling_new_types": false };
  writeFileSync(join(profile, "user.js"), Object.entries(prefs).map(([name, value]) => `user_pref(${JSON.stringify(name)}, ${JSON.stringify(value)});`).join("\n"));
  firefox = spawn(process.env.FIREFOX ?? "firefox", ["--headless", "--no-remote", "--remote-debugging-port", "0", "--profile", profile]);
  const address = await new Promise((done, fail) => {
    let text = "";
    firefox.on("error", fail);
    firefox.on("exit", () => fail(new Error(`Firefox ended: ${text}`)));
    firefox.stderr.on("data", (data) => {
      const match = /ws:\/\/[\d.:]+/.exec((text += data));
      if (match) done(match[0]);
    });
  });
  socket = new WebSocket(`${address}/session`);
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    if (message.type === "event") prompts.push(message.params.type);
    else if (pending.has(message.id)) pending.get(message.id)(message);
  };
  await new Promise((done, fail) => ((socket.onopen = done), (socket.onerror = fail)));
  const { capabilities } = await send("session.new", { capabilities: { alwaysMatch: { unhandledPromptBehavior: { default: "ignore", beforeUnload: "ignore" } } } });
  console.log(`Firefox ${capabilities.browserVersion}`);
  await send("session.subscribe", { events: ["browsingContext.userPromptOpened"] });
}, { timeout: 60_000 });

after(async () => {
  // Asked to end rather than killed: a snap refuses the signal of some.
  const ended = firefox?.exitCode === null && new Promise((done) => firefox.on("exit", done));
  if (socket?.readyState === WebSocket.OPEN) await send("browser.close").catch(() => {});
  else firefox?.kill();
  await Promise.race([ended, wait(10_000)]);
  firefox?.unref();
  server?.closeAllConnections();
  server?.close();
  try { rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch { /* left to the system */ }
});

async function remeshed(vertices = 400) {
  await evaluate(`document.getElementById("try-vertices").value = ${vertices}`);
  await click("form button.main");
  await state("done");
}

/** Closes the tab as its cross does; whether the browser asks first. Stays when it does. */
async function closing() {
  prompts.length = 0;
  const closed = send("browsingContext.close", { context: tab, promptUnload: true }).then(() => "closed", (error) => error.message);
  for (let k = 0; k < 50 && !prompts.length; k++) await wait(100);
  if (!prompts.length) return false;
  assert.deepEqual(prompts, ["beforeunload"]);
  await send("browsingContext.handleUserPrompt", { context: tab, accept: false });
  await Promise.race([closed, wait(500)]);
  return true;
}

test("the whole visit: open, remesh, download", { timeout: 300_000 }, async () => {
  await open();
  await choose(cube(16));
  await state("ready");
  assert.equal(await number("try-source-vertices"), 6 * 16 * 16 + 2);
  await remeshed();
  const faces = await number("try-faces");
  assert.ok(faces > 200 && faces < 800, `${faces} faces`);
  assert.equal(await evaluate(`document.querySelector(".problem").hidden`), true);
  const [canvas, without] = await evaluate(`[!!document.querySelector("canvas"), !!document.querySelector(".no-view")]`);
  assert.notEqual(canvas, without);
  console.log(canvas ? "with the 3D view" : "without WebGL");
  // Not downloaded, then downloaded: the tab asks, then does not.
  assert.equal(await closing(), true, "a result not downloaded is lost without a word");
  assert.equal(await evaluate(`document.getElementById("try").dataset.state`), "done");
  await click("a.button.main");
  const file = join(downloads, "cube-quads.obj");
  for (let k = 0; k < 100 && !existsSync(file); k++) await wait(100);
  await wait(300);
  assert.match(readFileSync(file, "utf8"), /^f \d+(\/\S*)? \d+/m);
  assert.equal(await closing(), false);
});

test("a tab that computes asks before it is closed, and Stop ends the run", { timeout: 300_000 }, async () => {
  await open();
  await choose(cube(60));
  await state("ready");
  await click("form button.main");
  await state("running");
  assert.equal(await closing(), true, "a computation is lost without a word");
  await pressed(say.stop);
  await state("ready");
  assert.equal(await closing(), false);
});

test("the sample and a Blender file go through", { timeout: 300_000 }, async () => {
  await open();
  await pressed(say.sample);
  await state("ready");
  const blend = join(folder, "scene.blend");
  writeFileSync(blend, readFileSync(fileURLToPath(new URL("../crates/openclare-wasm/tests/data/scene-5.2.blend", import.meta.url))));
  await choose(blend);
  await until(`document.getElementById("try-file").textContent === "scene.blend" && document.getElementById("try").dataset.state === "ready"`);
  await remeshed();
});

test("the cursor, the log and About answer", { timeout: 120_000 }, async () => {
  await open();
  await pressed(say.sample);
  await state("ready");
  await evaluate(`(() => { const a = document.getElementById("try-adaptive"); a.value = 70; a.dispatchEvent(new Event("input")); })()`);
  assert.match(await evaluate(`document.querySelector("output[for=try-adaptive]").textContent`), /70/);
  await click("footer .status");
  assert.equal(await evaluate(`document.querySelector(".log").hidden`), false);
  await pressed(say.about);
  assert.equal(await evaluate(`document.querySelector("dialog:not(.ask)").open`), true);
});

test("nothing leaves the machine, and a wrong file is told", { timeout: 120_000 }, async () => {
  await open();
  assert.equal(await evaluate(`fetch("http://127.0.0.2:9/").then(() => "sent", (e) => e.name)`), "TypeError");
  const bad = join(folder, "model.fbx");
  writeFileSync(bad, "x");
  await choose(bad);
  await state("failed");
  assert.ok((await evaluate(`document.querySelector(".problem").innerText`)).includes(say.errors.format));
});

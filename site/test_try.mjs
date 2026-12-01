// The page that remeshes, visited in a headless Chrome:
//
//   python3 site/build.py --remesh <openclare_wasm.wasm>
//   node --test site/test_try.mjs
//
// Read from the environment: CHROME, the browser (google-chrome by default),
// and SITE, the site built. Needs Node 22 and nothing installed.

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { extname, join, normalize } from "node:path";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";

import { LIMITS, causeOf, countTriangles, refusal, resultName, stageOf } from "./try/model.js";
import { words } from "./try/words.js";

const SITE = process.env.SITE ?? fileURLToPath(new URL("_build", import.meta.url));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".wasm": "application/wasm", ".svg": "image/svg+xml", ".woff2": "font/woff2" };

const folder = mkdtempSync(join(tmpdir(), "openclare-try-"));
const asked = []; // what the site was asked for
let server, chrome, send, events, session, origin;

// ---------------------------------------------------------------- models

const write = (name, text) => {
  const path = join(folder, name);
  writeFileSync(path, text);
  return path;
};

function torus(around, across, name = "torus.obj") {
  const lines = [];
  for (let i = 0; i < around; i++)
    for (let j = 0; j < across; j++) {
      const [u, v] = [(2 * Math.PI * i) / around, (2 * Math.PI * j) / across];
      const r = 1 + 0.4 * Math.cos(v);
      lines.push(`v ${r * Math.cos(u)} ${r * Math.sin(u)} ${0.4 * Math.sin(v)}`);
    }
  const at = (i, j) => (i % around) * across + (j % across) + 1;
  for (let i = 0; i < around; i++)
    for (let j = 0; j < across; j++) lines.push(`f ${at(i, j)} ${at(i + 1, j)} ${at(i + 1, j + 1)} ${at(i, j + 1)}`);
  return write(name, lines.join("\n"));
}

// ---------------------------------------------------------------- browser

const wait = (ms) => new Promise((done) => setTimeout(done, ms));

before(async () => {
  server = createServer((request, response) => {
    const path = normalize(decodeURIComponent(new URL(request.url, "http://x").pathname));
    asked.push(path);
    try {
      const data = readFileSync(join(SITE, path));
      response.writeHead(200, { "content-type": TYPES[extname(path)] ?? "application/octet-stream" }).end(data);
    } catch {
      response.writeHead(404).end();
    }
  });
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  origin = `http://127.0.0.1:${server.address().port}`;

  chrome = spawn(process.env.CHROME ?? "google-chrome", [
    "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run", "--disable-background-networking",
    "--remote-debugging-port=0", `--user-data-dir=${join(folder, "profile")}`, "about:blank",
  ]);
  const address = await new Promise((done, fail) => {
    let text = "";
    chrome.on("error", fail);
    chrome.stderr.on("data", (data) => {
      text += data;
      const match = /ws:\/\/\S+/.exec(text);
      if (match) done(match[0]);
    });
  });
  const socket = new WebSocket(address);
  await new Promise((done) => (socket.onopen = done));
  let last = 0;
  const pending = new Map();
  events = [];
  send = (method, params = {}, sessionId = session) =>
    new Promise((done, fail) => {
      pending.set(++last, { done, fail });
      socket.send(JSON.stringify({ id: last, method, params, sessionId }));
    });
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    if (message.id) {
      const { done, fail } = pending.get(message.id);
      message.error ? fail(new Error(message.error.message)) : done(message.result);
    } else {
      events.push(message);
      // Workers are followed too: what they ask for is told as what the page asks for.
      if (message.method === "Target.attachedToTarget" && session) {
        send("Network.enable", {}, message.params.sessionId);
        send("Runtime.runIfWaitingForDebugger", {}, message.params.sessionId);
      }
    }
  };
  const { targetId } = await send("Target.createTarget", { url: "about:blank" });
  ({ sessionId: session } = await send("Target.attachToTarget", { targetId, flatten: true }));
  await send("Target.setAutoAttach", { autoAttach: true, waitForDebuggerOnStart: true, flatten: true });
  for (const domain of ["Page", "Runtime", "Network", "DOM", "Log"]) await send(`${domain}.enable`);
  await send("Browser.setDownloadBehavior", { behavior: "allow", downloadPath: folder });
}, { timeout: 60_000 });

after(async () => {
  if (chrome?.exitCode === null) {
    const ended = new Promise((done) => chrome.on("exit", done));
    chrome.kill("SIGKILL");
    await ended;
  }
  server?.closeAllConnections();
  server?.close();
  rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
});

async function evaluate(expression) {
  const { result, exceptionDetails } = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  assert.equal(exceptionDetails, undefined, JSON.stringify(exceptionDetails));
  return result.value;
}

async function until(expression, seconds = 120) {
  for (let k = 0; k < seconds * 10; k++) {
    if (await evaluate(expression)) return;
    await wait(100);
  }
  assert.fail(`never came: ${expression}\n${await evaluate("document.querySelector('main').innerText")}`);
}

const state = (name) => until(`document.getElementById("try")?.dataset.state === "${name}"`);
const text = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)}).innerText`);
const press = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
const ask = (quads) => evaluate(`document.getElementById("try-quads").value = ${JSON.stringify(quads)}; 0`);

async function open(page = "/try.html") {
  events.length = asked.length = 0;
  await send("Page.navigate", { url: origin + page });
  await until(`location.pathname === "${page}" && document.readyState === "complete"`);
  await state("empty");
}

async function choose(path) {
  const { root } = await send("DOM.getDocument");
  const { nodeId } = await send("DOM.querySelector", { nodeId: root.nodeId, selector: "#try input[type=file]" });
  await send("DOM.setFileInputFiles", { files: [path], nodeId });
}

const problems = () =>
  events.filter((e) => e.method === "Runtime.exceptionThrown" || (e.method === "Log.entryAdded" && e.params.entry.level === "error"));

// ---------------------------------------------------------------- tests

test("the triangles are counted from the text", () => {
  const count = (s) => countTriangles(new TextEncoder().encode(s));
  assert.equal(count(""), 0);
  assert.equal(count("v 0 0 0\nf 1 2 3\nf 1 2 3 4\n"), 3);
  assert.equal(count("f 1/1/1 2//2 3/3\r\n  f\t1 2 3 4 5 # f 1 2 3\r\n"), 4);
  assert.equal(count("f 1 2 \\\r\n 3 4\nf 1 2 3"), 3);
  assert.equal(count("# f 1 2 3\nfoo 1 2 3\nusemtl f 1 2 3\nf 1 2"), 0);
});

test("a file is refused by its name or size, and a failure has its cause", () => {
  assert.equal(refusal({ name: "a.OBJ", size: 10 }), null);
  assert.equal(refusal({ name: "a.stl", size: 10 }), "format");
  assert.equal(refusal({ name: "a.obj", size: 0 }), "empty");
  assert.equal(refusal({ name: "a.obj", size: LIMITS.bytes + 1 }), "bytes");
  assert.equal(causeOf({ panicked: true, message: "unreachable" }), "crash");
  assert.equal(causeOf({ panicked: false, message: "unreachable executed" }), "memory");
  assert.equal(causeOf(new RangeError("Maximum call stack size exceeded")), "crash");
  assert.deepEqual(stageOf("piece 3 of 12: cross field"), { stage: "cross field", piece: "3", pieces: "12" });
  assert.equal(resultName("my.model.obj"), "my.model-quads.obj");
});

test("both languages say the same things", () => {
  const shape = (value) => (typeof value === "object" ? Object.fromEntries(Object.keys(value).sort().map((k) => [k, shape(value[k])])) : typeof value);
  assert.deepEqual(shape(words.en), shape(words.fr));
});

for (const page of ["/try.html", "/fr/try.html"]) {
  test(`${page}: the whole visit, and nothing is sent`, { timeout: 300_000 }, async () => {
    const path = torus(64, 32, `torus${page.length}.obj`);
    await open(page);
    assert.ok(!asked.some((p) => p.endsWith(".wasm")), "the engine is loaded before it is needed");
    await choose(path);
    await state("ready");
    assert.match(await text(".try-file"), /4\D?096 triangles/);
    await until(`performance.getEntriesByType("resource").some((e) => e.name.endsWith(".wasm") && e.responseEnd > 0)`);

    // From here, the worker's own modules are all the page asks for.
    asked.length = events.length = 0;
    await ask("500");
    await press("[type=submit]");
    await state("done");
    assert.match(await text(".try-counts"), /^\d+ faces/);
    const expected = join(folder, `torus${page.length}-quads.obj`);
    await press(".try-result .button.primary");
    let obj;
    for (let k = 0; k < 100 && !obj; k++) {
      await wait(100);
      try { obj = readFileSync(expected, "utf8"); } catch { /* not there yet */ }
    }
    const faces = obj.split("\n").filter((line) => line.startsWith("f "));
    assert.equal(String(faces.length), /^\d+/.exec(await text(".try-counts"))[0]);
    assert.ok(faces.every((face) => face.trim().split(/\s+/).length === 5));

    assert.deepEqual(asked.filter((p) => !/\/(worker|engine|model)\.js$/.test(p)), []);
    const requests = events.filter((e) => e.method === "Network.requestWillBeSent").map((e) => e.params.request);
    assert.deepEqual(requests.filter((r) => r.method !== "GET" || r.hasPostData || !/^(http:\/\/127\.0\.0\.1:\d+\/|blob:)/.test(r.url)), []);
    assert.deepEqual(problems(), []);

    // Another setting, without dropping the file again.
    await press("[value=hard-surface]");
    await ask("800");
    await press("[type=submit]");
    await state("done");
  });
}

test("the page refuses to ask anything of another host", async () => {
  await open();
  assert.equal(await evaluate(`fetch("http://127.0.0.2:9/").then(() => "sent", (e) => e.name)`), "TypeError");
  assert.ok(problems().some((e) => /Content.Security.Policy/i.test(JSON.stringify(e))));
});

test("Stop ends the run, and another can begin", { timeout: 300_000 }, async () => {
  await open();
  await choose(torus(256, 128, "large.obj"));
  await state("ready");
  await ask("10000");
  await press("[type=submit]");
  await state("running");
  await until(`document.querySelector(".try-progress span").innerText !== ""`);
  await evaluate(`[...document.querySelectorAll("#try button")].find((b) => b.textContent === "Stop").click()`);
  await state("ready");
  assert.match(await text("#try"), /Stopped/);
  await choose(torus(48, 24));
  await until(`document.querySelector(".try-file").innerText.startsWith("torus.obj ·") && document.getElementById("try").dataset.state === "ready"`);
  await ask("300");
  await press("[type=submit]");
  await state("done");
});

for (const [name, content, sentence] of [
  ["model.stl", "solid", words.en.errors.format],
  ["empty.obj", "", words.en.errors.empty],
  ["points.obj", "v 0 0 0\n", words.en.errors.noFaces],
]) {
  test(`${name} is refused with its sentence, and the page goes on`, { timeout: 120_000 }, async () => {
    await open();
    await choose(write(name, content));
    await state("failed");
    assert.equal(await text(".try-problem p"), sentence);
    assert.equal(await evaluate(`document.querySelector("[type=submit]").disabled`), true);
    await choose(torus(48, 24));
    await state("ready");
  });
}

test("a file that does not read says the line, and a wrong number is told", { timeout: 120_000 }, async () => {
  await open();
  await choose(write("broken.obj", "v 0 0 0\nv 1 0 0\nf 1 2 9\n"));
  await state("ready");
  await ask("99");
  await press("[type=submit]");
  await state("failed");
  assert.equal(await text(".try-problem p"), words.en.errors.quads);
  await ask("300");
  await press("[type=submit]");
  await until(`document.querySelector(".try-problem pre")?.innerText.length > 0`);
  assert.equal(await text(".try-problem p"), words.en.errors.unreadable);
});

test("an engine that does not load is told, and asked for again", { timeout: 120_000 }, async () => {
  await open();
  await send("Network.setBlockedURLs", { urls: ["*.wasm"] });
  try {
    await choose(torus(48, 24));
    await state("ready");
    await press("[type=submit]");
    await state("failed");
    assert.equal(await text(".try-problem p"), words.en.errors.engine);
  } finally {
    await send("Network.setBlockedURLs", { urls: [] });
  }
  await ask("300");
  await press("[type=submit]");
  await state("done");
});

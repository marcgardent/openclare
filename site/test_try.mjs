// The page that remeshes, visited in a headless Chrome:
//
//   python3 site/build.py --try
//   python3 site/try_page.py <openclare_wasm.wasm>
//   node --test site/test_try.mjs
//
// Read from the environment: CHROME, the browser (google-chrome by default),
// and SITE, the site built. Needs Node 22 and nothing installed.

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { extname, join, normalize } from "node:path";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";

import { LIMITS, Unreadable, causeOf, drawn, formatOf, half, pickObject, readObj, readStl, refusal, resultName, sample, stageOf, writeObj } from "./try/model.js";
import { words } from "./try/words.js";

const SITE = process.env.SITE ?? fileURLToPath(new URL("_build", import.meta.url));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".wasm": "application/wasm", ".svg": "image/svg+xml", ".woff2": "font/woff2" };

const folder = mkdtempSync(join(tmpdir(), "openclare-try-"));
const asked = []; // what the site was asked for
let staying = false; // whether the question of the browser is answered by staying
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
    "--headless=new", "--no-sandbox", "--enable-unsafe-swiftshader", "--no-first-run", "--disable-background-networking",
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
      // The question of the browser before a result is lost: the tests go on.
      if (message.method === "Page.javascriptDialogOpening") send("Page.handleJavaScriptDialog", { accept: !staying }).catch(() => {}); // the page may be gone
      // Workers are followed too: what they ask for is told as what the page asks for.
      if (message.method === "Target.attachedToTarget" && session) {
        // A worker may be gone before it is answered: that is no failure of the page.
        send("Network.enable", {}, message.params.sessionId).catch(() => {});
        send("Runtime.runIfWaitingForDebugger", {}, message.params.sessionId).catch(() => {});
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
  // What is left of Chrome may still be writing its profile: not a failure.
  try { rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch { /* left to the system */ }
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
  assert.fail(`never came: ${expression}\n${await evaluate("document.body.innerText")}`);
}

const state = (name) => until(`document.getElementById("try")?.dataset.state === "${name}"`);
const text = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)}).innerText`);
const press = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
const pressed = (label) => evaluate(`[...document.querySelectorAll("#try button")].find((b) => b.textContent === ${JSON.stringify(label)}).click()`);
const ask = (vertices) => evaluate(`document.getElementById("try-vertices").value = ${JSON.stringify(vertices)}; 0`);
const asks = () => evaluate(`document.getElementById("try-vertices").value`);
const mode = () => evaluate(`document.querySelector("[name=mode]:checked").value`);
const modes = () => evaluate(`[...document.querySelectorAll("[name=mode]:enabled")].map((e) => e.value).join(" ")`);
const turning = () => evaluate(`document.querySelector("[aria-pressed]").getAttribute("aria-pressed") === "true"`);

async function open(page = "/try.html") {
  events.length = asked.length = 0;
  await send("Page.navigate", { url: "about:blank" });
  await send("Page.navigate", { url: origin + page });
  await until(`location.pathname === "${page}" && document.readyState === "complete"`);
  await state("empty");
}

async function choose(path) {
  const { root } = await send("DOM.getDocument");
  const { nodeId } = await send("DOM.querySelector", { nodeId: root.nodeId, selector: "#try > input[type=file]" });
  await send("DOM.setFileInputFiles", { files: [path], nodeId });
}

async function space() {
  for (const type of ["keyDown", "keyUp"]) await send("Input.dispatchKeyEvent", { type, key: " ", code: "Space", text: type === "keyDown" ? " " : undefined, windowsVirtualKeyCode: 32 });
}

/** The picture of the view, of which only the sameness matters. */
async function picture() {
  await wait(300);
  const { x, y, width, height } = await evaluate(`document.querySelector("canvas").getBoundingClientRect().toJSON()`);
  return (await send("Page.captureScreenshot", { clip: { x, y, width, height, scale: 0.5 } })).data;
}

// Chrome tells, as an error, that it does not ask on a page nobody touched.
const untouched = /'beforeunload' confirmation panel/;
const problems = () =>
  events.filter(
    ({ method, params }) =>
      method === "Runtime.exceptionThrown" ||
      (method === "Log.entryAdded" && params.entry.level === "error" && !untouched.test(params.entry.text)),
  );

// ---------------------------------------------------------------- the files

const bytes = (s) => new TextEncoder().encode(s);

test("an OBJ is read as the engine reads it", () => {
  const quad = drawn(readObj(bytes("# quad\r\nv 0 0 0\r\nv 2 0 0\r\nv 2 2 0\r\nv 0 2 0\r\nvn 0 0 1\r\nv 9 9 9\r\nf 1/1/1 2//1 3/3 -2\r\n")));
  assert.deepEqual([...quad.triangles], [0, 1, 2, 0, 2, 3]);
  assert.equal(quad.edges.length, 8);
  // A vertex no face has is not counted, nor does it move the centre.
  assert.equal(quad.vertices, 4);
  assert.deepEqual(quad.center, [1, 1, 0]);
  for (const [line, content] of [[1, "v 0 0\n"], [2, "v 0 0 0\nf 1 2 3\n"], [4, "v 0 0 0\nv 0 0 1\nv 0 1 0\nf 1 2\n"], [2, "v 0 0 0\nf a 1 1\n"], [1, "v nan 0 0"]])
    assert.throws(() => readObj(bytes(content)), (e) => e instanceof Unreadable && e.message.startsWith(`line ${line}:`), content);
  assert.equal(drawn(readObj(bytes(""))).faces, 0);
});

test("an OBJ longer than a piece of text loses nothing at the cuts", () => {
  const lines = [];
  for (let k = 0; k < 700_000; k++) lines.push(`v ${k} 0.5 0.25`);
  lines.push("f 1 2 700000");
  const mesh = readObj(bytes(lines.join("\n")));
  assert.equal(mesh.positions.length, 2_100_000);
  assert.ok(mesh.positions.every((x, k) => x === [Math.floor(k / 3), 0.5, 0.25][k % 3]));
});

test("an STL is read in both its forms, its vertices welded", () => {
  const [a, b, c, d] = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]];
  const facets = [[a, c, b], [a, b, d], [b, c, d], [a, d, c]];
  const ascii = `solid x\n${facets.map((f) => `facet normal 0 0 0\nouter loop\n${f.map((v) => `vertex ${v.join(" ")}`).join("\n")}\nendloop\nendfacet`).join("\n")}\nendsolid x\n`;
  const binary = new Uint8Array(84 + 50 * 4);
  binary.set(bytes("solid, but binary"));
  const view = new DataView(binary.buffer);
  view.setUint32(80, 4, true);
  facets.forEach((f, i) => f.forEach((v, j) => v.forEach((x, k) => view.setFloat32(84 + 50 * i + 12 + 12 * j + 4 * k, x, true))));
  for (const file of [bytes(ascii), binary]) {
    const mesh = drawn(readStl(file));
    assert.deepEqual([mesh.vertices, mesh.faces, mesh.edges.length / 2], [4, 4, 6]);
  }
  assert.throws(() => readStl(bytes("anything else")), Unreadable);
});

test("the poles are the vertices inside without four edges, and the sample is closed", () => {
  const cube = readObj(bytes("v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nv 0 0 1\nv 1 0 1\nv 1 1 1\nv 0 1 1\nf 4 3 2 1\nf 5 6 7 8\nf 1 2 6 5\nf 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n"));
  assert.equal(drawn(cube).poles.length, 8);
  const knot = drawn(sample());
  assert.equal(knot.vertices - knot.edges.length / 2 + knot.faces, 0);
  assert.equal(drawn(readObj(writeObj(sample()))).vertices, knot.vertices);
});

test("a file is refused by its name or size, and a failure has its cause", () => {
  assert.equal(refusal({ name: "a.OBJ", size: 10 }), null);
  assert.equal(refusal({ name: "a.stl", size: 10 }), null);
  assert.equal(refusal({ name: "a.fbx", size: 10 }), "format");
  assert.equal(refusal({ name: "a.obj", size: 0 }), "empty");
  assert.equal(refusal({ name: "a.obj", size: LIMITS.bytes + 1 }), "bytes");
  assert.deepEqual(["a.blend", "a.BLEND1", "a.Obj", "a.stl", "a.fbx", "blend"].map(formatOf), ["blend", "blend", "obj", "stl", null, null]);
  assert.equal(pickObject([{ faces: 2, triangles: 4 }, { faces: 9, triangles: LIMITS.triangles + 1 }, { faces: 5, triangles: 10 }, { faces: 0, triangles: 0 }]), 2);
  assert.equal(pickObject([{ faces: 0, triangles: 0 }]), null);
  assert.equal(resultName("a.blend", "b/c"), "a-b_c-quads.obj");
  assert.equal(half(10_001), 5001);
  assert.equal(half(4), LIMITS.minVertices);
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

// ---------------------------------------------------------------- the page

for (const page of ["/try.html", "/fr/try.html"]) {
  test(`${page}: the whole visit, and nothing is sent`, { timeout: 300_000 }, async () => {
    const path = torus(64, 32, `torus${page.length}.obj`);
    await open(page);
    assert.ok(!asked.some((p) => p.endsWith(".wasm")), "the engine is loaded before it is needed");
    assert.equal(await modes(), "");
    await choose(path);
    await state("ready");
    assert.match(await text("#try-source-triangles"), /^4\D?096$/);
    // Half the vertices, unless one says otherwise.
    assert.equal(await asks(), "1024");
    assert.equal(await modes(), "source");
    await until(`performance.getEntriesByType("resource").some((e) => e.name.endsWith(".wasm") && e.responseEnd > 0)`);

    // From here, the worker's own modules are all the page asks for.
    asked.length = events.length = 0;
    const before = await picture();
    await press("[type=submit]");
    await state("done");
    const faces = Number((await text("#try-faces")).replace(/\D/g, ""));
    assert.ok(faces > 512 && faces < 2048, `${faces} faces for 1024 asked`);

    // Source, both, remesh: three pictures, of which the first is that of before.
    assert.equal(await modes(), "source both remesh");
    assert.equal(await mode(), "both");
    const pictures = { both: await picture() };
    for (const name of ["remesh", "source"]) {
      await press(`label[for=mode-${name}]`);
      pictures[name] = await picture();
    }
    assert.equal(pictures.source, before);
    assert.equal(new Set(Object.values(pictures)).size, 3);

    // Both draws the edges of the source too, under those of the remesh, which
    // stay when the box takes the former away.
    await press("label[for=mode-both]");
    await press("#try-wires");
    const without = await picture();
    assert.notEqual(without, pictures.both);
    await press("label[for=mode-remesh]");
    assert.notEqual(await picture(), without);
    await press("#try-wires");
    await press("label[for=mode-both]");
    assert.equal(await picture(), pictures.both);

    const expected = join(folder, `torus${page.length}-quads.obj`);
    await press("a.button.main");
    let obj;
    for (let k = 0; k < 100 && !obj; k++) {
      await wait(100);
      try { obj = readFileSync(expected, "utf8"); } catch { /* not there yet */ }
    }
    const lines = obj.split("\n").filter((line) => line.startsWith("f "));
    assert.equal(lines.length, faces);
    assert.ok(lines.every((line) => line.trim().split(/\s+/).length === 5));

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

test("a file dropped is loaded, and shown", { timeout: 120_000 }, async () => {
  await open();
  const empty = await picture();
  await evaluate(`(() => {
    const data = new DataTransfer();
    data.items.add(new File([${JSON.stringify(readFileSync(torus(48, 24), "utf8"))}], "dropped.obj"));
    for (const type of ["dragenter", "dragover", "drop"])
      document.querySelector(".stage").dispatchEvent(new DragEvent(type, { dataTransfer: data, bubbles: true, cancelable: true }));
  })()`);
  await state("ready");
  assert.equal(await text("#try-file"), "dropped.obj");
  assert.equal(await text("#try-source-vertices"), "1,152");
  assert.equal(await evaluate(`document.querySelector(".drop-here").hidden && document.querySelector(".invite").hidden`), true);
  assert.notEqual(await picture(), empty);
});

test("space turns the model, and not while a number is typed", { timeout: 120_000 }, async () => {
  await open();
  await choose(torus(48, 24));
  await state("ready");
  assert.equal(await picture(), await picture());
  await space();
  assert.equal(await turning(), true);
  assert.notEqual(await picture(), await picture());
  await space();
  assert.equal(await turning(), false);
  assert.equal(await picture(), await picture());
  await evaluate(`document.getElementById("try-vertices").focus()`);
  await space();
  assert.equal(await turning(), false);
  // Where the focus is left on a button by a click, space does not press it.
  await evaluate(`document.querySelector("[type=submit]").focus()`);
  await space();
  assert.equal(await turning(), true);
  assert.equal(await evaluate(`document.getElementById("try").dataset.state`), "ready");
});

test("the sample and an STL go through", { timeout: 300_000 }, async () => {
  await open();
  await pressed(words.en.sample);
  await state("ready");
  await ask("1500");
  await press("[type=submit]");
  await state("done");
  const facets = [];
  const mesh = drawn(readObj(readFileSync(torus(48, 24))));
  for (let t = 0; t < mesh.triangles.length; t += 3)
    facets.push(`facet normal 0 0 0\nouter loop\n${[0, 1, 2].map((k) => `vertex ${[...mesh.positions.subarray(3 * mesh.triangles[t + k], 3 * mesh.triangles[t + k] + 3)].join(" ")}`).join("\n")}\nendloop\nendfacet`);
  await choose(write("torus.stl", `solid torus\n${facets.join("\n")}\nendsolid torus\n`));
  await pressed(words.en.loseNow);
  await state("ready");
  assert.equal(await text("#try-source-vertices"), "1,152");
  assert.equal(await modes(), "source");
  await press("[type=submit]");
  await state("done");
  assert.deepEqual(problems(), []);
});

test("a Blender file shows its objects, one or all, and remeshes", { timeout: 300_000 }, async () => {
  await open();
  await choose(fileURLToPath(new URL("../crates/openclare-wasm/tests/data/scene-5.2.blend", import.meta.url)));
  await state("ready");
  const names = await evaluate(`[...document.querySelectorAll("#try-object option")].map((o) => o.textContent)`);
  assert.equal(names.length, 9);
  assert.ok(names.includes("XYZ é (8)"), names.join());
  assert.equal(await text("#try-source-faces"), "7");
  const pick = async (label) => {
    await evaluate(`(() => {
      const select = document.getElementById("try-object");
      select.value = [...select.options].find((o) => o.textContent.startsWith(${JSON.stringify(label)})).value;
      select.dispatchEvent(new Event("change"));
    })()`);
  };
  await pick("XYZ");
  await until(`/modifiers/.test(document.querySelector(".status-text").innerText)`);
  assert.match(await text(".status-text"), /^2 modifiers not applied/);
  await pick(words.en.all);
  await until(`document.getElementById("try-source-vertices").innerText === "64"`);
  await pick("YXZ");
  await until(`document.getElementById("try-source-vertices").innerText === "8"`);
  assert.equal(await text(".status-text"), words.en.ready);
  await ask("300");
  await press("[type=submit]");
  await state("done");
  assert.equal(await evaluate(`document.querySelector("a.button.main").download`), "scene-5.2-YXZ é-quads.obj");
  // A file without objects empties the list.
  await choose(torus(48, 24));
  await pressed(words.en.loseNow);
  await state("ready");
  assert.equal(await evaluate(`document.querySelector("#try-object").disabled`), true);
  assert.deepEqual(problems(), []);
});

test("About says the limits, and the keys of the view wait for its end", { timeout: 120_000 }, async () => {
  for (const [page, say] of [["/try.html", words.en], ["/fr/try.html", words.fr]]) {
    await open(page);
    const shown = () => evaluate(`document.querySelector("dialog:not(.ask)").open`);
    assert.equal(await shown(), false);
    await pressed(say.about);
    assert.equal(await shown(), true);
    const sheet = await text("dialog");
    for (const words of say.limits.flat()) assert.ok(sheet.includes(words), words);
    await evaluate(`document.querySelector("dialog:not(.ask)").focus()`);
    await space();
    assert.equal(await turning(), false);
    await evaluate(`document.querySelector("dialog:not(.ask)").open || document.querySelector("dialog:not(.ask)").showModal()`);
    await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
    await until(`!document.querySelector("dialog:not(.ask)").open`, 5);
    await space();
    assert.equal(await turning(), true);
    // The licences of what is served are beside it, and reachable.
    const links = await evaluate(`[...document.querySelectorAll("dialog a[target=_blank]")].map((a) => a.href)`);
    assert.deepEqual(links.map((link) => link.split("/").pop()), ["licences.txt", "rust-library.html"]);
    for (const link of links) assert.ok((await (await fetch(link)).text()).length > 1000, link);
  }
});

test("the licences served name every crate of the module", async () => {
  const assets = readdirSync(join(SITE, "assets")).find((name) => name.startsWith("try-"));
  const served = readFileSync(join(SITE, "assets", assets, "licences.txt"), "utf8");
  for (const name of ["faer", "glam", "rayon", "ruzstd", "flate2", "miniz_oxide", "crc32fast", "nano-gemm"]) assert.match(served, new RegExp(`^${name} \\d`, "m"));
  for (const notice of ["Mozilla Public License Version 2.0", "AMD, Copyright", "COLAMD, Copyright", "three.js (MIT)", "GNU GENERAL PUBLIC LICENSE"]) assert.ok(served.includes(notice), notice);
});

test("what is said is in the status bar, and moves nothing", { timeout: 120_000 }, async () => {
  const shape = () => evaluate(`JSON.stringify([...document.querySelectorAll("header, .stage, aside, aside .panel, footer, aside .row")].map((e) => Object.values(e.getBoundingClientRect().toJSON()).map(Math.round)))`);
  await open();
  const before = await shape();
  await choose(torus(48, 24));
  await state("ready");
  assert.equal(await shape(), before);
  await ask("99999");
  await evaluate(`document.getElementById("try-vertices").dispatchEvent(new Event("input"))`);
  assert.equal(await text(".status-text"), words.en.many);
  assert.equal(await shape(), before);
  await ask("300");
  await press("[type=submit]");
  await state("running");
  assert.equal(await shape(), before);
  await state("done");
  assert.match(await text(".status-text"), /^Done: \d+ faces/);
  assert.equal(await shape(), before);
  await press("button.status");
  const said = await text(".log");
  for (const line of [words.en.reading, words.en.many, words.en.stages.layout, "Done:"]) assert.ok(said.includes(line), `${line} in ${said}`);
  await ask("1");
  await press("[type=submit]");
  await state("failed");
  assert.equal(await text(".status-text"), words.en.errors.quads);
  assert.equal(await shape(), before);
  await press("button.status");
  assert.equal(await evaluate(`document.querySelector(".log").hidden`), true);
});

test("a button is on one line, and a press on it is seen", { timeout: 120_000 }, async () => {
  for (const page of ["/try.html", "/fr/try.html"]) {
    await open(page);
    assert.deepEqual(await evaluate(`[...document.querySelectorAll("button, .button, .cells label")].filter((e) => getComputedStyle(e).whiteSpace !== "nowrap" || (e.scrollWidth > e.clientWidth + 1 && !e.matches(".status"))).map((e) => e.textContent)`), []);
  }
  for (const selector of [".tools button:nth-child(2)", ".invite .main", "label[for=up-z]"]) {
    const { x, y } = await evaluate(`(() => { const e = document.querySelector("${selector}"); e.scrollIntoView({ block: "center" }); const r = e.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; })()`);
    const look = () => evaluate(`(({ backgroundColor, boxShadow, transform }) => backgroundColor + boxShadow + transform)(getComputedStyle(document.querySelector("${selector}")))`);
    await send("Input.dispatchMouseEvent", { type: "mouseMoved", x, y });
    await wait(300);
    const hover = await look();
    await send("Input.dispatchMouseEvent", { type: "mousePressed", x, y, button: "left", clickCount: 1 });
    assert.notEqual(await look(), hover, selector);
    // Let go of elsewhere: pressed is not clicked.
    await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: 5, y: 60, button: "left" });
    await send("Input.dispatchMouseEvent", { type: "mouseReleased", x: 5, y: 60, button: "left", clickCount: 1 });
  }
});

test("the adaptive size follows the kind of model, and is heard", { timeout: 300_000 }, async () => {
  await open();
  const value = () => evaluate(`document.getElementById("try-adaptive").value`);
  const set = (percent) => evaluate(`(() => { const s = document.getElementById("try-adaptive"); s.value = ${percent}; s.dispatchEvent(new Event("input")); })()`);
  assert.equal(await value(), "50");
  const lines = readFileSync(torus(96, 48), "utf8").split("\n");
  await choose(write("long.obj", lines.map((l) => (l[0] === "v" ? l.replace(/^v (\S+)/, (_, x) => `v ${4 * x}`) : l)).join("\n")));
  await state("ready");
  await press("label[for=preset-hard-surface]");
  assert.equal(await value(), "0");
  await press("label[for=preset-organic]");
  assert.equal(await value(), "50");
  const pictures = [];
  for (const percent of [0, 100]) {
    await set(percent);
    assert.match(await text(".slider output"), new RegExp(`^${percent}.%$`));
    await ask("800");
    await press("[type=submit]");
    await state("done");
    await press("label[for=mode-remesh]");
    pictures.push(await picture());
  }
  assert.notEqual(pictures[0], pictures[1]);
});

test("a computation that runs is not left without a word", { timeout: 300_000 }, async () => {
  const asksToLeave = () => evaluate(`document.querySelector("dialog.ask").open`);
  await open("/fr/try.html");
  await choose(torus(256, 128, "long-run.obj"));
  await state("ready");
  await ask("10000");
  await press("[type=submit]");
  await state("running");
  for (const link of [".brand", ".links a"]) {
    await press(link);
    assert.equal(await asksToLeave(), true, link);
    assert.match(await text("dialog.ask"), /Calcul en cours/);
    await pressed(words.fr.stay);
    assert.equal(await asksToLeave(), false);
    assert.equal(await evaluate(`location.pathname`), "/fr/try.html");
    assert.equal(await evaluate(`document.getElementById("try").dataset.state`), "running");
  }
  // The tab: the browser asks, and is told to stay.
  const unloading = () => evaluate(`!dispatchEvent(new Event("beforeunload", { cancelable: true }))`);
  assert.equal(await unloading(), true);
  await press(".brand");
  await pressed(words.fr.leaveNow);
  await until(`location.pathname.endsWith("/fr/index.html")`, 20);
  // At rest, nothing is asked.
  await open();
  assert.equal(await unloading(), false);
  await press(".brand");
  await until(`location.pathname.endsWith("/index.html")`, 20);
});

test("a real tab, closed, asks before a computation or a result is lost", { timeout: 300_000 }, async () => {
  // What the cross of the tab does, on a page that was touched: the browser asks.
  const closing = async () => {
    events.length = 0;
    await send("Input.dispatchMouseEvent", { type: "mousePressed", x: 300, y: 300, button: "left", clickCount: 1 });
    await send("Input.dispatchMouseEvent", { type: "mouseReleased", x: 300, y: 300, button: "left", clickCount: 1 });
    await send("Page.close");
    for (let k = 0; k < 30; k++) {
      await wait(100);
      const asked = events.find(({ method }) => method === "Page.javascriptDialogOpening");
      if (asked) return asked.params.type;
    }
    return null;
  };
  staying = true;
  try {
    await open();
    await choose(torus(256, 128, "closed.obj"));
    await state("ready");
    await ask("10000");
    await press("[type=submit]");
    await state("running");
    assert.equal(await closing(), "beforeunload");
    assert.equal(await evaluate(`document.getElementById("try").dataset.state`), "running");
    await pressed(words.en.stop);
    await choose(torus(48, 24, "closed.obj"));
    await until(`document.getElementById("try-source-vertices").innerText === "1,152"`);
    await ask("400");
    await press("[type=submit]");
    await state("done");
    assert.equal(await closing(), "beforeunload");
    assert.equal(await evaluate(`document.getElementById("try").dataset.state`), "done");
    // Downloaded, so that the test that follows leaves in silence.
    await press("a.button.main");
  } finally {
    staying = false;
  }
});

for (const [name, width, height] of [["a phone", 390, 844], ["a phone on its side", 844, 390], ["a tablet", 820, 1180]]) {
  test(`on ${name} everything is reached, and the visit is whole`, { timeout: 300_000 }, async () => {
    await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 2, mobile: true });
    await send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
    try {
      await open("/fr/try.html");
      const within = () => evaluate(`document.documentElement.scrollWidth <= innerWidth && innerWidth === ${width}`);
      const cut = () => evaluate(`[...document.querySelectorAll("#try button, #try a.button, #try .cells label, #try input[type=number], #try select")].filter((e) => e.checkVisibility() && !e.closest("dialog")).filter((e) => { const r = e.getBoundingClientRect(); return r.left < -1 || r.right > innerWidth + 1 || r.width === 0; }).map((e) => e.textContent || e.id)`);
      assert.equal(await within(), true, "wider than the screen");
      assert.deepEqual(await cut(), []);
      await pressed(words.fr.sample);
      await state("ready");
      await ask("800");
      // A finger on the button, rather than a script.
      await evaluate(`document.querySelector("[type=submit]").scrollIntoView({ block: "center" })`);
      const { x, y, width: w, height: h } = await evaluate(`document.querySelector("[type=submit]").getBoundingClientRect().toJSON()`);
      await send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: x + w / 2, y: y + h / 2 }] });
      await send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
      await state("done");
      assert.equal(await within(), true, "wider than the screen");
      assert.deepEqual(await cut(), []);
      await evaluate(`document.querySelector("a.button.main").scrollIntoView({ block: "center" })`);
      const at = await evaluate(`(() => { const r = document.querySelector("a.button.main").getBoundingClientRect(); return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)?.className; })()`);
      assert.equal(at, "button main", "the download is under something else");
      await pressed(words.fr.about);
      const sheet = await evaluate(`(() => { const d = document.querySelector("dialog:not(.ask)"); const r = d.getBoundingClientRect(); return [r.left >= 0, r.right <= innerWidth, r.height <= innerHeight + 1]; })()`);
      assert.deepEqual(sheet, [true, true, true]);
      if (process.env.SHOTS) writeFileSync(join(process.env.SHOTS, `${width}.png`), Buffer.from((await send("Page.captureScreenshot")).data, "base64"));
      await evaluate(`document.querySelector("dialog:not(.ask)").close()`);
      await press("a.button.main");
      await evaluate(`scrollTo(0, 0)`);
      await wait(300);
      if (process.env.SHOTS) writeFileSync(join(process.env.SHOTS, `${width}-page.png`), Buffer.from((await send("Page.captureScreenshot")).data, "base64"));
    } finally {
      await send("Emulation.clearDeviceMetricsOverride");
      await send("Emulation.setTouchEmulationEnabled", { enabled: false });
    }
  });
}

test("the page says it is LITE", async () => {
  for (const page of ["/try.html", "/fr/try.html"]) {
    await open(page);
    assert.match(await evaluate(`document.querySelector(".brand").getAttribute("aria-label")`), /^openclare LITE$/);
    assert.match(await text(".brand"), /^LITE$/);
    assert.ok(await evaluate(`!!document.querySelector(".brand svg.logo use[href='#logo']") && !!document.querySelector("symbol#logo path")`));
    assert.match(await evaluate("document.title"), /openclare LITE$/);
    assert.match(await evaluate(`document.getElementById("try-about-title").textContent`), /^openclare LITE \d/);
  }
});

test("a result not downloaded is not lost without a word", { timeout: 300_000 }, async () => {
  const asksFirst = () => evaluate(`document.querySelector("dialog.ask").open`);
  const unloading = () => evaluate(`!dispatchEvent(new Event("beforeunload", { cancelable: true }))`);
  const remeshed = async () => {
    await ask("300");
    await press("[type=submit]");
    await state("done");
  };
  await open();
  await choose(fileURLToPath(new URL("../crates/openclare-wasm/tests/data/scene-5.2.blend", import.meta.url)));
  await state("ready");
  assert.equal(await unloading(), false);
  await remeshed();
  assert.equal(await unloading(), true);

  // Another file, another object, a link: asked, and Stay changes nothing.
  const object = await evaluate(`document.getElementById("try-object").value`);
  const pick = () => evaluate(`(() => { const s = document.getElementById("try-object"); s.value = [...s.options].find((o) => !o.selected).value; s.dispatchEvent(new Event("change")); })()`);
  for (const lose of [() => choose(torus(48, 24)), pick, () => press(".brand")]) {
    await lose();
    assert.equal(await asksFirst(), true);
    assert.match(await text("dialog.ask"), /not downloaded/);
    await pressed(words.en.stay);
    await wait(100);
    assert.equal(await evaluate(`document.getElementById("try").dataset.state`), "done");
    assert.equal(await evaluate(`document.getElementById("try-object").value`), object);
    assert.equal(await modes(), "source both remesh");
  }
  // Escape stays too.
  await pick();
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await until(`!document.querySelector("dialog.ask").open`, 5);
  assert.equal(await evaluate(`document.getElementById("try-object").value`), object);

  // Lost, on a yes.
  await choose(torus(48, 24));
  await pressed(words.en.loseNow);
  await until(`document.getElementById("try-source-vertices").innerText === "1,152"`);
  assert.equal(await modes(), "source");

  // Downloaded: nothing is asked.
  await remeshed();
  await press("a.button.main");
  assert.equal(await unloading(), false);
  await choose(torus(64, 32));
  await until(`document.getElementById("try-source-vertices").innerText === "2,048"`);
  assert.equal(await asksFirst(), false);

  // Made again, it is to be downloaded again; a link leaves on a yes.
  await remeshed();
  await press(".brand");
  await pressed(words.en.leaveNow);
  await until(`location.pathname.endsWith("/index.html")`, 20);
});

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
  await pressed("Stop");
  await state("ready");
  assert.match(await text(".status-text"), /Stopped/);
  await choose(torus(48, 24));
  await until(`document.getElementById("try-source-vertices").innerText === "1,152"`);
  await ask("300");
  await press("[type=submit]");
  await state("done");
});

for (const [name, content, sentence] of [
  ["model.fbx", "solid", words.en.errors.format],
  ["broken.blend", "BLENDER-v405RENDH", words.en.errors.unreadable],
  ["empty.obj", "", words.en.errors.empty],
  ["points.obj", "v 0 0 0\n", words.en.errors.noFaces],
  ["broken.obj", "v 0 0 0\nv 1 0 0\nf 1 2 9\n", words.en.errors.unreadable],
]) {
  test(`${name} is refused with its sentence, and the page goes on`, { timeout: 120_000 }, async () => {
    await open();
    await choose(write(name, content));
    await state("failed");
    assert.equal(await text(".problem p"), sentence);
    assert.equal(await evaluate(`document.querySelector("[type=submit]").disabled`), true);
    await choose(torus(48, 24));
    await state("ready");
    assert.equal(await evaluate(`document.querySelector(".problem").hidden`), true);
  });
}

test("a wrong number is told", { timeout: 120_000 }, async () => {
  await open();
  await choose(torus(48, 24));
  await state("ready");
  await ask("49");
  await press("[type=submit]");
  await state("failed");
  assert.equal(await text(".problem p"), words.en.errors.quads);
  await ask("300");
  await press("[type=submit]");
  await state("done");
});

test("an engine that does not load is told, and asked for again", { timeout: 120_000 }, async () => {
  await open();
  await send("Network.setBlockedURLs", { urls: ["*.wasm"] });
  try {
    await choose(torus(48, 24));
    await state("ready");
    await press("[type=submit]");
    await state("failed");
    assert.equal(await text(".problem p"), words.en.errors.engine);
  } finally {
    await send("Network.setBlockedURLs", { urls: [] });
  }
  await ask("300");
  await press("[type=submit]");
  await state("done");
});

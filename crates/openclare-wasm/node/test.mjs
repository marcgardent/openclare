// The module against the native engine, and what it says of each failure:
//
//   node --test crates/openclare-wasm/node/test.mjs
//
// Read from the environment: OPENCLARE_WASM, the module, and OPENCLARE_CLI,
// the native command line, both of the same commit (by default where
// `cargo build` puts them); OPENCLARE_WASM_THREADS, the module built with
// threads (scripts/wasm-threads.sh), whose tests are skipped where it is not.

import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";
import { Worker } from "node:worker_threads";

import { remesh } from "./engine.mjs";

const ROOT = fileURLToPath(new URL("../../..", import.meta.url));
const WASM = process.env.OPENCLARE_WASM ?? join(ROOT, "target/wasm32-unknown-unknown/wasm/openclare_wasm.wasm");
const CLI = process.env.OPENCLARE_CLI ?? join(ROOT, "target/release/openclare");
const WASM_THREADS = process.env.OPENCLARE_WASM_THREADS ?? join(ROOT, "target/wasm-threads/openclare_wasm_threads.wasm");
const module = new WebAssembly.Module(readFileSync(WASM));
const folder = mkdtempSync(join(tmpdir(), "openclare-wasm-"));
after(() => rmSync(folder, { recursive: true }));

const bytes = (text) => new TextEncoder().encode(text);
const faces = (obj) => new TextDecoder().decode(obj).split("\n").filter((line) => line.startsWith("f "));

const primitive = (kind, detail) => {
  const path = join(folder, `${kind}.obj`);
  execFileSync(CLI, ["primitive", kind, path, String(detail)], { stdio: "ignore" });
  return path;
};

// The floating point of the two targets differs in the last places, so the
// files do; the number of faces does not on these. The last number says
// whether the chain falls back, which the sphere has it do, and the native
// engine with it.
for (const [name, path, quads, preset, fellBack = false] of [
  ["torus", () => primitive("torus", 64), 1000, "organic"],
  ["sphere", () => primitive("sphere", 5), 1000, "organic", true],
  ["cube", () => primitive("cube", 16), 1000, "hard-surface"],
  ["lblock", () => primitive("lblock", 8), 1000, "hard-surface"],
]) {
  test(`${name}: as many faces as the native engine, all quads`, () => {
    const input = path();
    const output = join(folder, "native.obj");
    execFileSync(CLI, ["remesh", input, output, "--quads", String(quads), "--preset", preset], { stdio: "ignore" });
    const stages = [];
    const result = remesh(module, readFileSync(input), { quads, preset, onStage: (name) => stages.push(name) });
    assert.equal(result.status, 0, result.text);
    const made = faces(result.obj);
    assert.equal(made.length, faces(readFileSync(output)).length);
    assert.ok(made.every((face) => face.split(" ").length === 5));
    const report = JSON.parse(result.text);
    assert.equal(report.faces, made.length);
    assert.equal(report.fell_back, fellBack);
    assert.equal(report.pieces_failed, 0);
    assert.equal(stages[0], "preprocessing");
    assert.equal(stages.at(-1), "fitting");
  });
}

test("with threads, the same file as without", { skip: !existsSync(WASM_THREADS) }, () => {
  const threaded = new WebAssembly.Module(readFileSync(WASM_THREADS));
  const makeWorker = (data) => new Worker(new URL("./thread.mjs", import.meta.url), { workerData: data });
  const input = readFileSync(primitive("torus", 64));
  const alone = remesh(module, input, { quads: 1000 });
  for (const threads of [1, 3]) {
    const stages = [];
    const result = remesh(threaded, input, { quads: 1000, threads, makeWorker, onStage: (name) => stages.push(name) });
    assert.equal(result.status, 0, result.text);
    assert.deepEqual(result.obj, alone.obj, `${threads} threads`);
    assert.ok(stages.some((name) => /^quantization \d+\/\d+$/.test(name)), stages.join(", "));
  }
});

test("the same input gives the same file", () => {
  const input = readFileSync(primitive("torus", 64));
  const [a, b] = [1, 2].map(() => remesh(module, input, { quads: 500 }).obj);
  assert.deepEqual(a, b);
});

test("each failure has its status and a sentence", () => {
  const cube = readFileSync(primitive("cube", 4));
  for (const [status, file, settings] of [
    [1, bytes("v 0 0 0\nf 1 2 3\n"), {}],
    [1, new Uint8Array([0xff, 0xfe, 0, 10]), {}],
    [2, new Uint8Array(), {}],
    [2, bytes("v 0 0 0\nv 1 0 0\nv nan 1 0\nf 1 2 3\n"), {}],
    [3, cube, { quads: 0 }],
    [3, cube, { preset: "unheard of" }],
  ]) {
    const result = remesh(module, file, { quads: 500, ...settings });
    assert.equal(result.status, status, result.text);
    assert.ok(result.text.length > 0);
    assert.equal(result.obj.length, 0);
  }
});

test("a file larger than the memory traps, and does not hang", () => {
  const { exports } = new WebAssembly.Instance(module, {
    env: { openclare_stage() {}, openclare_panic() {} },
  });
  assert.throws(() => exports.openclare_input(0xffff0000), WebAssembly.RuntimeError);
});

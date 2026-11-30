// The command line of the module, for the bench and by hand:
//
//   node remesh.mjs <openclare_wasm.wasm> <input.obj> <output.obj>
//        [--quads 3000] [--preset organic] [--report run.json]
//
// The report holds that of the engine, the size of the wasm memory at the end
// (it never shrinks: the peak) and the seconds each stage took.

import { readFileSync, writeFileSync } from "node:fs";
import { parseArgs } from "node:util";

import { remesh } from "./engine.mjs";

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    quads: { type: "string", default: "3000" },
    preset: { type: "string", default: "organic" },
    report: { type: "string" },
  },
});
const [wasm, input, output] = positionals;
const stages = [];
const module = new WebAssembly.Module(readFileSync(wasm));
const result = remesh(module, readFileSync(input), {
  quads: Number(values.quads),
  preset: values.preset,
  onStage: (name) => {
    console.log(name);
    stages.push([name, performance.now()]);
  },
});
const end = performance.now();
if (result.status !== 0) {
  console.error(result.text);
  process.exit(result.status);
}
// Of several pieces, the stages of a name are added up.
const seconds = {};
stages.forEach(([name, from], k) => {
  const stage = name.replace(/^piece \d+ of \d+: /, "");
  seconds[stage] = (seconds[stage] ?? 0) + ((stages[k + 1]?.[1] ?? end) - from) / 1000;
});
const report = { ...JSON.parse(result.text), memory_mib: result.memory / 2 ** 20, stages: seconds };
writeFileSync(output, result.obj);
if (values.report) writeFileSync(values.report, JSON.stringify(report) + "\n");
console.log(JSON.stringify(report));

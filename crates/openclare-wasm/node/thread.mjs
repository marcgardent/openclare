// A thread of the module built with threads (openclare_wasm_threads.wasm), in
// a Worker: given { module, memory, job, stack, tls } by the instance that
// asked for it (`openclare_spawn`), it instantiates the module on the same
// memory, gives this thread its own stack and thread-local block, and runs
// the thread, which does not return. In node, the data is the Worker's
// `workerData`; in a browser, the first message it is sent.

import { imports } from "./engine.mjs";

function run({ module, memory, job, stack, tls }) {
  let exports;
  exports = new WebAssembly.Instance(
    module,
    imports(memory, () => exports, {
      onPanic: (said) => console.error(`openclare thread: ${said}`),
      spawn: () => {
        throw new Error("only the first instance starts threads");
      },
    }),
  ).exports;
  exports.__stack_pointer.value = stack;
  exports.__wasm_init_tls(tls);
  exports.openclare_thread(job);
}

if (globalThis.process?.versions?.node) {
  const { workerData } = await import("node:worker_threads");
  run(workerData);
} else {
  self.onmessage = ({ data }) => run(data);
}

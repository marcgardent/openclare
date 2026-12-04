// The module driven by a host in JavaScript: one instance for one run.

const PRESETS = ["organic", "hard-surface"];

/** The end of an instance; `panicked` tells a panic from a trap of the machine,
 * such as memory run out. */
export class Trap extends Error {
  constructor(message, panicked) {
    super(message);
    this.panicked = panicked;
  }
}

/** Whether the module is the one built with threads: it imports its memory,
 * shared between the Workers that run its threads. */
export const threaded = (module) => WebAssembly.Module.imports(module).some(({ kind }) => kind === "memory");

/** The memory a threaded module is given: shared, as large as wasm32 allows. */
export const sharedMemory = () => new WebAssembly.Memory({ initial: 256, maximum: 65536, shared: true });

/** The imports of an instance on `memory` (for a threaded module), whose
 * exports are `exports()` once it is made. `spawn(job, stack, tls)` starts a
 * thread of the module, in a Worker that runs `thread.mjs` on it. */
export function imports(memory, exports, { onStage = () => {}, onPanic = () => {}, spawn } = {}) {
  const bytes = (at, length) => new Uint8Array((memory ?? exports().memory).buffer, at >>> 0, length >>> 0);
  // Not decoded from shared memory directly: TextDecoder refuses it.
  const text = (at, length) => new TextDecoder().decode(bytes(at, length).slice());
  const env = {
    openclare_stage: (at, length) => onStage(text(at, length)),
    openclare_panic: (at, length) => onPanic(text(at, length)),
  };
  if (memory) {
    Object.assign(env, {
      memory,
      openclare_spawn: (job, stack, tls) => spawn(job, stack, tls),
      openclare_tls_size: () => exports().__tls_size.value,
      openclare_tls_align: () => exports().__tls_align.value,
    });
  }
  return { env };
}

/** An instance of the compiled module. A panic, or memory run out, throws a
 * Trap from what was called, and the instance is lost. A threaded module is
 * given a shared memory and `threads` Workers made by `makeWorker(data)`. */
function instance(module, onStage = () => {}, { threads = 0, makeWorker } = {}) {
  let panic = null;
  const memory = threaded(module) ? sharedMemory() : null;
  const workers = [];
  let exports;
  const spawn = (job, stack, tls) => workers.push(makeWorker({ module, memory, job, stack, tls }));
  const own = imports(memory, () => exports, { onStage, onPanic: (said) => (panic = said), spawn });
  exports = new WebAssembly.Instance(module, own).exports;
  const bytes = (at, length) => new Uint8Array((memory ?? exports.memory).buffer, at >>> 0, length >>> 0);
  const text = (at, length) => new TextDecoder().decode(bytes(at, length).slice());
  if (memory && threads > 0) exports.openclare_threads(threads);
  const guarded = (call) => {
    try {
      return call();
    } catch (error) {
      if (!(error instanceof WebAssembly.RuntimeError)) throw error;
      throw new Trap(panic ?? error.message, panic !== null);
    }
  };
  return {
    /** Ends the Workers of the threads. */
    end: () => workers.forEach((worker) => worker.terminate()),
    input: (file) =>
      guarded(() => {
        const at = exports.openclare_input(file.length);
        bytes(at, file.length).set(file);
      }),
    /** Calls an export that gives a status, and what it left behind. */
    call: (name, ...values) =>
      guarded(() => {
        const status = exports[name](...values);
        return {
          status,
          text: text(exports.openclare_text(), exports.openclare_text_length()),
          obj: bytes(exports.openclare_output(), exports.openclare_output_length()).slice(),
          memory: (memory ?? exports.memory).buffer.byteLength,
        };
      }),
  };
}

/** Remeshes the OBJ file `file` (bytes) with the compiled module. Gives
 * { status, text, obj, memory }, the memory in bytes; `onStage(name)` is told
 * each stage. The adaptivity, from 0 to 1, is that of the preset unless given. */
export function remesh(module, file, { quads, preset = "organic", adaptivity = NaN, onStage, threads = 0, makeWorker }) {
  const engine = instance(module, onStage, { threads, makeWorker });
  try {
    engine.input(file);
    return engine.call("openclare_remesh", quads, PRESETS.indexOf(preset), adaptivity);
  } finally {
    engine.end();
  }
}

/** Reads a Blender file (bytes). Gives { status, text }, the text in JSON being
 * its objects, and `mesh(index)`, the OBJ of one, or of all for -1, in the same
 * form as `remesh`. */
export function openBlend(module, file) {
  const engine = instance(module);
  engine.input(file);
  const { status, text } = engine.call("openclare_blend");
  return { status, text, mesh: (index) => engine.call("openclare_blend_mesh", index) };
}

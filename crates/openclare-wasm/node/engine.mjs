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

/** Remeshes the OBJ file `file` (bytes) with the compiled module. Gives
 * { status, text, obj, memory }, the memory in bytes; `onStage(name)` is told
 * each stage. A panic, or memory run out, throws a Trap. */
export function remesh(module, file, { quads, preset = "organic", onStage = () => {} }) {
  let panic = null;
  let memory;
  // A view made anew at each reading: the memory moves when it grows.
  const bytes = (at, length) => new Uint8Array(memory.buffer, at >>> 0, length >>> 0);
  const text = (at, length) => new TextDecoder().decode(bytes(at, length));
  const { exports } = new WebAssembly.Instance(module, {
    env: {
      openclare_stage: (at, length) => onStage(text(at, length)),
      openclare_panic: (at, length) => (panic = text(at, length)),
    },
  });
  memory = exports.memory;
  try {
    const at = exports.openclare_input(file.length);
    bytes(at, file.length).set(file);
    const status = exports.openclare_remesh(quads, PRESETS.indexOf(preset));
    return {
      status,
      text: text(exports.openclare_text(), exports.openclare_text_length()),
      obj: bytes(exports.openclare_output(), exports.openclare_output_length()).slice(),
      memory: memory.buffer.byteLength,
    };
  } catch (error) {
    if (!(error instanceof WebAssembly.RuntimeError)) throw error;
    throw new Trap(panic ?? error.message, panic !== null);
  }
}

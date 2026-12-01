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

/** An instance of the compiled module. A panic, or memory run out, throws a
 * Trap from what was called, and the instance is lost. */
function instance(module, onStage = () => {}) {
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
  const guarded = (call) => {
    try {
      return call();
    } catch (error) {
      if (!(error instanceof WebAssembly.RuntimeError)) throw error;
      throw new Trap(panic ?? error.message, panic !== null);
    }
  };
  return {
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
          memory: memory.buffer.byteLength,
        };
      }),
  };
}

/** Remeshes the OBJ file `file` (bytes) with the compiled module. Gives
 * { status, text, obj, memory }, the memory in bytes; `onStage(name)` is told
 * each stage. The adaptivity, from 0 to 1, is that of the preset unless given. */
export function remesh(module, file, { quads, preset = "organic", adaptivity = NaN, onStage }) {
  const engine = instance(module, onStage);
  engine.input(file);
  return engine.call("openclare_remesh", quads, PRESETS.indexOf(preset), adaptivity);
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

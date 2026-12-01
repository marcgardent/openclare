// Reads and remeshes one file, away from the page (docs/WEB_REMESH.md, R4).
// The page ends this worker to stop a run, and after any failure.
//
// In:  { job: "read", file } or { job: "remesh", file, module, quads, preset, center }
// Out: { type: "read", view }, { type: "stage", name },
//      { type: "done", obj, report, view } or { type: "failed", cause, text }
// A view is what is drawn of a mesh (`drawn` in model.js).

import { remesh } from "./engine.js";
import { causeOf, drawn, read, readObj, readStl, writeObj } from "./model.js";

const CAUSES = ["", "unreadable", "invalid", "invalid", "numerical"];
const buffers = (view) => [view.positions.buffer, view.triangles.buffer, view.edges.buffer, view.poles.buffer];

self.onmessage = async ({ data }) => {
  let bytes;
  try {
    bytes = new Uint8Array(await data.file.arrayBuffer());
  } catch (error) {
    postMessage({ type: "failed", cause: "gone", text: String(error) });
    return;
  }
  try {
    if (data.job === "read") {
      const view = drawn(read(data.file.name, bytes));
      postMessage({ type: "read", view }, buffers(view));
      return;
    }
    // The engine reads OBJ only.
    if (/\.stl$/i.test(data.file.name)) bytes = writeObj(readStl(bytes));
    const { quads, preset } = data;
    const onStage = (name) => postMessage({ type: "stage", name });
    const { status, text, obj } = remesh(data.module, bytes, { quads, preset, onStage });
    if (status !== 0) {
      postMessage({ type: "failed", cause: CAUSES[status] ?? "crash", text });
      return;
    }
    const view = drawn(readObj(obj), data.center);
    postMessage({ type: "done", obj, report: JSON.parse(text), view }, [obj.buffer, ...buffers(view)]);
  } catch (error) {
    postMessage({ type: "failed", cause: causeOf(error), text: error.message });
  }
};

// Reads and remeshes one file, away from the page (docs/WEB_REMESH.md, R4).
// The page ends this worker to stop a run, and after any failure.
//
// In:  { job: "read", file, module, object } (the module and the object, or
//      null for the one to be picked, for a Blender file only)
//      or { job: "remesh", file, module, quads, preset, adaptivity, center }, the file an OBJ
// Out: { type: "objects", objects, linked }, { type: "read", view, obj, object },
//      { type: "stage", name }, { type: "done", obj, report, view }
//      or { type: "failed", cause, text }
// A view is what is drawn of a mesh (`drawn` in model.js). The OBJ of a read is
// what the file is to the engine, or null where it is one already.

import { openBlend, remesh } from "./engine.js";
import { LIMITS, TooLarge, causeOf, drawn, formatOf, pickObject, readObj, readStl, writeObj } from "./model.js";

const CAUSES = ["", "unreadable", "invalid", "invalid", "numerical"];
const buffers = (view) => [view.positions.buffer, view.triangles.buffer, view.edges.buffer, view.poles.buffer];
const failed = (cause, text = "") => postMessage({ type: "failed", cause, text });

function readBlend({ module, object }, bytes) {
  const blend = openBlend(module, bytes);
  if (blend.status !== 0) return failed("unreadable", blend.text);
  const { objects, linked } = JSON.parse(blend.text);
  postMessage({ type: "objects", objects, linked });
  object ??= pickObject(objects);
  if (object === null) return failed("noMesh");
  const triangles = object < 0 ? objects.reduce((sum, o) => sum + o.triangles, 0) : objects[object].triangles;
  if (triangles > LIMITS.triangles) throw new TooLarge();
  const { status, text, obj } = blend.mesh(object);
  if (status !== 0) return failed("unreadable", text);
  const view = drawn(readObj(obj));
  postMessage({ type: "read", view, obj, object }, [obj.buffer, ...buffers(view)]);
}

self.onmessage = async ({ data }) => {
  let bytes;
  try {
    bytes = new Uint8Array(await data.file.arrayBuffer());
  } catch (error) {
    failed("gone", String(error));
    return;
  }
  try {
    if (data.job === "read") {
      const format = formatOf(data.file.name);
      if (format === "blend") return readBlend(data, bytes);
      const mesh = format === "stl" ? readStl(bytes) : readObj(bytes);
      const view = drawn(mesh);
      postMessage({ type: "read", view, obj: format === "stl" ? writeObj(mesh) : null, object: null }, buffers(view));
      return;
    }
    const { quads, preset, adaptivity } = data;
    const onStage = (name) => postMessage({ type: "stage", name });
    const { status, text, obj } = remesh(data.module, bytes, { quads, preset, adaptivity, onStage });
    if (status !== 0) return failed(CAUSES[status] ?? "crash", text);
    const view = drawn(readObj(obj), data.center);
    postMessage({ type: "done", obj, report: JSON.parse(text), view }, [obj.buffer, ...buffers(view)]);
  } catch (error) {
    failed(causeOf(error), error.message);
  }
};

// Reads and remeshes one file, away from the page (docs/WEB_REMESH.md, R4).
// The page ends this worker to stop a run, and after any failure.
//
// In:  { job: "count", file } or { job: "remesh", file, module, quads, preset }
// Out: { type: "counted", triangles }, { type: "stage", name },
//      { type: "done", obj, report } or { type: "failed", cause, text }

import { remesh } from "./engine.js";
import { causeOf, countTriangles } from "./model.js";

const CAUSES = ["", "unreadable", "invalid", "invalid", "numerical"];

self.onmessage = async ({ data }) => {
  let bytes;
  try {
    bytes = new Uint8Array(await data.file.arrayBuffer());
  } catch (error) {
    postMessage({ type: "failed", cause: "gone", text: String(error) });
    return;
  }
  try {
    if (data.job === "count") {
      postMessage({ type: "counted", triangles: countTriangles(bytes) });
      return;
    }
    const { quads, preset } = data;
    const onStage = (name) => postMessage({ type: "stage", name });
    const { status, text, obj } = remesh(data.module, bytes, { quads, preset, onStage });
    if (status === 0) postMessage({ type: "done", obj, report: JSON.parse(text) }, [obj.buffer]);
    else postMessage({ type: "failed", cause: CAUSES[status] ?? "crash", text });
  } catch (error) {
    postMessage({ type: "failed", cause: causeOf(error), text: error.message });
  }
};

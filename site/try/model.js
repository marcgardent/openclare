// What the page works out by itself, without the engine.

export const LIMITS = { bytes: 150e6, triangles: 1_500_000, warn: 200_000, minQuads: 100, maxQuads: 10_000 };

/** The triangles the faces of an OBJ file (bytes) make, none of it parsed. */
export function countTriangles(bytes) {
  const [NEWLINE, RETURN, SPACE, TAB, HASH, F, BACKSLASH] = [10, 13, 32, 9, 35, 102, 92];
  const blank = (c) => c === SPACE || c === TAB || c === RETURN;
  let triangles = 0;
  let k = 0;
  while (k < bytes.length) {
    while (k < bytes.length && blank(bytes[k])) k++;
    if (bytes[k] === F && blank(bytes[k + 1])) {
      let corners = 0;
      let inWord = false;
      for (k++; k < bytes.length && bytes[k] !== NEWLINE && bytes[k] !== HASH; k++) {
        // A backslash continues the line.
        if (bytes[k] === BACKSLASH) {
          while (k + 1 < bytes.length && bytes[k + 1] !== NEWLINE) k++;
          k++;
          inWord = false;
        } else if (blank(bytes[k])) {
          inWord = false;
        } else if (!inWord) {
          inWord = true;
          corners++;
        }
      }
      triangles += Math.max(0, corners - 2);
    }
    const end = bytes.indexOf(NEWLINE, k);
    if (end < 0) break;
    k = end + 1;
  }
  return triangles;
}

/** Why a file is refused before it is read, or null. */
export function refusal({ name, size }) {
  if (!/\.obj$/i.test(name)) return "format";
  if (size === 0) return "empty";
  if (size > LIMITS.bytes) return "bytes";
  return null;
}

/** Whether what the engine threw is memory run out, or a crash of its own. A
 * failed allocation traps without a panic. */
export function causeOf(error) {
  if (error.panicked) return "crash";
  if (error instanceof RangeError && /stack/i.test(error.message)) return "crash";
  return error instanceof RangeError || /unreachable|memory/i.test(error.message) ? "memory" : "crash";
}

/** "piece 3 of 12: meshing" in its parts. */
export function stageOf(name) {
  const match = /^piece (\d+) of (\d+): (.*)$/.exec(name);
  return match ? { stage: match[3], piece: match[1], pieces: match[2] } : { stage: name };
}

export const resultName = (name) => `${name.replace(/\.[^.]*$/, "")}-quads.obj`;

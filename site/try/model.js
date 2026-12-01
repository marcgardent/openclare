// What the page works out by itself, without the engine: reading a file,
// what is drawn of it, what is said of it.

export const LIMITS = { bytes: 150e6, triangles: 1_500_000, warnTriangles: 200_000, minVertices: 50, warnVertices: 10_000 };

/** A list of numbers that grows, in a typed array. */
class List {
  constructor(Type) {
    this.data = new Type(1024);
    this.length = 0;
  }
  push(value) {
    if (this.length === this.data.length) {
      const larger = new this.data.constructor(2 * this.length);
      larger.set(this.data);
      this.data = larger;
    }
    this.data[this.length++] = value;
  }
  done() {
    return this.data.slice(0, this.length);
  }
}

export class Unreadable extends Error {}
export class TooLarge extends Error {}

/** A mesh: `positions` (3 a vertex), `corners` (the vertices of each face, end
 * to end) and `starts` (where each face begins there, and the end). */
function mesh(positions, corners, starts) {
  return { positions: positions.done(), corners: corners.done(), starts: starts.done() };
}

/** The lines of a text in bytes, decoded a piece at a time. */
function* linesOf(bytes) {
  const decoder = new TextDecoder();
  for (let from = 0; from < bytes.length; ) {
    let to = Math.min(bytes.length, from + (1 << 23));
    if (to < bytes.length) {
      const end = bytes.lastIndexOf(10, to - 1);
      if (end >= from) to = end + 1;
      else {
        const next = bytes.indexOf(10, to);
        to = next < 0 ? bytes.length : next + 1;
      }
    }
    const lines = decoder.decode(bytes.subarray(from, to)).split("\n");
    if (to < bytes.length) lines.pop(); // the cut is at the end of a line
    yield* lines;
    from = to;
  }
}

/** An OBJ file (bytes), read as the engine reads it. */
export function readObj(bytes) {
  const [positions, corners, starts] = [new List(Float64Array), new List(Uint32Array), new List(Uint32Array)];
  let triangles = 0;
  let at = 0;
  starts.push(0);
  for (const line of linesOf(bytes)) {
    at++;
    const text = line.trimStart();
    const blank = text.charCodeAt(1) === 32 || text.charCodeAt(1) === 9;
    if (!blank) continue;
    if (text[0] === "v") {
      const numbers = text.trimEnd().split(/\s+/);
      for (let axis = 1; axis <= 3; axis++) {
        const value = Number(numbers[axis] ?? NaN);
        if (!Number.isFinite(value)) throw new Unreadable(`line ${at}: expected three vertex coordinates`);
        positions.push(value);
      }
    } else if (text[0] === "f") {
      const tokens = text.trimEnd().split(/\s+/);
      if (tokens.length < 4) throw new Unreadable(`line ${at}: face with fewer than three vertices`);
      const count = positions.length / 3;
      for (let k = 1; k < tokens.length; k++) {
        const index = Number(tokens[k].split("/", 1)[0] || NaN);
        if (!Number.isInteger(index)) throw new Unreadable(`line ${at}: malformed face index`);
        const vertex = index < 0 ? count + index : index - 1;
        if (vertex < 0 || vertex >= count) throw new Unreadable(`line ${at}: face index out of range`);
        corners.push(vertex);
      }
      triangles += tokens.length - 3;
      if (triangles > LIMITS.triangles) throw new TooLarge();
      starts.push(corners.length);
    }
  }
  return mesh(positions, corners, starts);
}

/** An STL file (bytes), binary or text, the vertices of one place made one. */
export function readStl(bytes) {
  const [positions, corners, starts] = [new List(Float64Array), new List(Uint32Array), new List(Uint32Array)];
  const known = new Map();
  starts.push(0);
  const facet = [];
  const vertex = (x, y, z) => {
    if (![x, y, z].every(Number.isFinite)) throw new Unreadable("a vertex is not a place");
    // + 0: minus zero is zero.
    const key = `${x + 0} ${y + 0} ${z + 0}`;
    let index = known.get(key);
    if (index === undefined) {
      index = positions.length / 3;
      known.set(key, index);
      positions.push(x);
      positions.push(y);
      positions.push(z);
    }
    facet.push(index);
    if (facet.length < 3) return;
    const [a, b, c] = facet.splice(0);
    if (a === b || b === c || c === a) return;
    corners.push(a);
    corners.push(b);
    corners.push(c);
    starts.push(corners.length);
    if (starts.length - 1 > LIMITS.triangles) throw new TooLarge();
  };
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const count = bytes.length >= 84 ? view.getUint32(80, true) : -1;
  // The size tells: a binary file may begin with "solid" too.
  if (count >= 0 && bytes.length >= 84 + 50 * count && (bytes.length === 84 + 50 * count || !/^\s*solid/.test(new TextDecoder().decode(bytes.subarray(0, 80))))) {
    for (let f = 0; f < count; f++)
      for (let k = 0; k < 3; k++) {
        const at = 84 + 50 * f + 12 + 12 * k;
        vertex(view.getFloat32(at, true), view.getFloat32(at + 4, true), view.getFloat32(at + 8, true));
      }
  } else {
    if (!/^\s*solid/.test(new TextDecoder().decode(bytes.subarray(0, 80)))) throw new Unreadable("neither a binary nor a text STL");
    for (const line of linesOf(bytes)) {
      const words = line.trim().split(/\s+/);
      if (words[0].toLowerCase() === "vertex") vertex(Number(words[1]), Number(words[2]), Number(words[3]));
    }
    if (facet.length) throw new Unreadable("the last facet is cut short");
  }
  return mesh(positions, corners, starts);
}

/** The format of a file by its name, "blend", "obj" or "stl", or null. The
 * copies Blender keeps (.blend1) are Blender files. */
export const formatOf = (name) => /\.(?:(blend)\d*|(obj)|(stl))$/i.exec(name)?.slice(1).find(Boolean).toLowerCase() ?? null;

/** Which of the objects of a Blender file is shown first: the largest that is
 * not too large, or the smallest if all are. null: none has a face. */
export function pickObject(objects) {
  const solid = objects.map((object, index) => ({ ...object, index })).filter(({ faces }) => faces > 0);
  solid.sort((a, b) => a.triangles - b.triangles);
  return (solid.filter(({ triangles }) => triangles <= LIMITS.triangles).pop() ?? solid[0])?.index ?? null;
}

/** The OBJ of a mesh, in bytes. */
export function writeObj({ positions, corners, starts }) {
  const lines = [];
  for (let v = 0; v < positions.length; v += 3) lines.push(`v ${positions[v]} ${positions[v + 1]} ${positions[v + 2]}`);
  for (let f = 0; f + 1 < starts.length; f++) lines.push(`f ${Array.from(corners.subarray(starts[f], starts[f + 1]), (c) => c + 1).join(" ")}`);
  return new TextEncoder().encode(`${lines.join("\n")}\n`);
}

/** What is drawn of a mesh: triangles, edges once each, and the poles (the
 * vertices inside that have not four edges), about `center`, that of its box
 * unless given. The vertices and triangles counted are those of the faces. */
export function drawn({ positions, corners, starts }, center = null) {
  const faces = starts.length - 1;
  const total = positions.length / 3;
  const triangles = new Uint32Array(3 * Math.max(0, corners.length - 2 * faces));
  const sides = new Float64Array(corners.length);
  const used = new Uint8Array(total);
  let t = 0;
  for (let f = 0; f < faces; f++) {
    const [from, to] = [starts[f], starts[f + 1]];
    for (let k = from; k < to; k++) {
      const [a, b] = [corners[k], corners[k + 1 < to ? k + 1 : from]];
      used[a] = 1;
      sides[k] = a < b ? a * total + b : b * total + a;
      if (k >= from + 2) {
        triangles[t++] = corners[from];
        triangles[t++] = corners[k - 1];
        triangles[t++] = a;
      }
    }
  }
  sides.sort();
  const edges = new Uint32Array(2 * sides.length);
  const valence = new Uint32Array(total);
  const border = new Uint8Array(total);
  let e = 0;
  for (let k = 0; k < sides.length; ) {
    let next = k + 1;
    while (next < sides.length && sides[next] === sides[k]) next++;
    const [a, b] = [Math.floor(sides[k] / total), sides[k] % total];
    edges[e++] = a;
    edges[e++] = b;
    valence[a]++;
    valence[b]++;
    if (next - k === 1) border[a] = border[b] = 1;
    k = next;
  }
  const poles = [];
  const low = [Infinity, Infinity, Infinity];
  const high = [-Infinity, -Infinity, -Infinity];
  let vertices = 0;
  for (let v = 0; v < total; v++) {
    if (!used[v]) continue;
    vertices++;
    if (valence[v] !== 4 && !border[v]) poles.push(v);
    for (let axis = 0; axis < 3; axis++) {
      low[axis] = Math.min(low[axis], positions[3 * v + axis]);
      high[axis] = Math.max(high[axis], positions[3 * v + axis]);
    }
  }
  center ??= vertices ? low.map((x, axis) => (x + high[axis]) / 2) : [0, 0, 0];
  return {
    positions: Float32Array.from(positions, (x, k) => x - center[k % 3]),
    triangles, edges: edges.slice(0, e), poles: Uint32Array.from(poles), center, vertices, faces,
    size: vertices ? low.map((x, axis) => high[axis] - x) : [0, 0, 0],
  };
}

/** A model to try without one's own: a knot in a tube, some 9,000 vertices. */
export function sample(around = 320, across = 28) {
  const positions = [];
  const at = (t) => [(2 + Math.cos(3 * t)) * Math.cos(2 * t), Math.sin(3 * t), (2 + Math.cos(3 * t)) * Math.sin(2 * t)];
  const minus = (a, b) => a.map((x, k) => x - b[k]);
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const unit = (a) => a.map((x) => x / Math.hypot(...a));
  for (let i = 0; i < around; i++) {
    const t = (2 * Math.PI * i) / around;
    const along = unit(minus(at(t + 1e-3), at(t - 1e-3)));
    // The way out of the torus the knot goes round gives a frame that closes.
    const out = [Math.cos(3 * t) * Math.cos(2 * t), Math.sin(3 * t), Math.cos(3 * t) * Math.sin(2 * t)];
    const side = unit(cross(along, out));
    const up = cross(side, along);
    for (let j = 0; j < across; j++) {
      const u = (2 * Math.PI * j) / across;
      at(t).forEach((x, k) => positions.push(x + 0.42 * (Math.cos(u) * up[k] + Math.sin(u) * side[k])));
    }
  }
  const corners = [];
  const v = (i, j) => (i % around) * across + (j % across);
  for (let i = 0; i < around; i++)
    for (let j = 0; j < across; j++) corners.push(v(i, j), v(i + 1, j), v(i + 1, j + 1), v(i, j), v(i + 1, j + 1), v(i, j + 1));
  return {
    positions: Float64Array.from(positions), corners: Uint32Array.from(corners),
    starts: Uint32Array.from({ length: corners.length / 3 + 1 }, (_, f) => 3 * f),
  };
}

/** The adaptive size of each kind of model, in percent: that of the presets. */
export const ADAPTIVE = { organic: 50, "hard-surface": 0 };

/** Half the vertices of the model: what is asked for unless one says otherwise. */
export const half = (vertices) => Math.max(LIMITS.minVertices, Math.round(vertices / 2));

/** Why a file is refused before it is read, or null. */
export function refusal({ name, size }) {
  if (!formatOf(name)) return "format";
  if (size === 0) return "empty";
  if (size > LIMITS.bytes) return "bytes";
  return null;
}

/** Why a worker failed. A failed allocation of the engine traps without a panic. */
export function causeOf(error) {
  if (error instanceof Unreadable) return "unreadable";
  if (error instanceof TooLarge) return "triangles";
  if (error.panicked || (error instanceof RangeError && /stack/i.test(error.message))) return "crash";
  return error instanceof RangeError || /unreachable|memory/i.test(error.message) ? "memory" : "crash";
}

/** "piece 3 of 12: meshing" in its parts. */
export function stageOf(name) {
  const match = /^piece (\d+) of (\d+): (.*)$/.exec(name);
  return match ? { stage: match[3], piece: match[1], pieces: match[2] } : { stage: name };
}

/** The name of the result, with that of the object of a Blender file. */
export const resultName = (name, object = null) =>
  `${[name.replace(/\.[^.]*$/, ""), object].filter(Boolean).join("-").replace(/[\\/:*?"<>|]/g, "_")}-quads.obj`;

# Cutting a curve where faces are gone

*[Version française](CURVES_CUT.fr.md)*

<p class="subtitle">A specification for whoever implements it. A curve drawn on a mesh is anchored to the faces that carry it; when an edit removes faces, what was drawn on them goes with them. The method depends on no software.</p>

## Contract

**Trigger.** After each finished edit (not during a gesture), if the topology changed: number of vertices, of faces, or the checksum of the corner vertices.

**Inputs.**

| Data | Content |
|---|---|
| Surface left | The faces after the edit, each with its **identity** (an integer; 0 = unknown). A *nearest* query that gives, for a point, the nearest place, its normal, its face and the distance; and a *within* query that gives all those under a given distance. |
| Rim | The edges of a single face. |
| Faces before | For each identity before the edit, the normal of the face. Kept from one edit to the next, sorted by identity. |
| Curve | Its control points (position, left handle, right handle, corner or not, identity of their face, id, pin); closed or open; its **line**: the curve laid on the surface, sampled, each sample with its position and the identity of its face. |

Identities survive edits: a face cut passes its own to its pieces, a face removed takes it away, faces merged keep only one. How the mesh keeps them is outside this page.

**Output.** None, one or several open curves in place of the curve (or the curve itself, anchored again), and the number of points gone.

**Constants.** *h*, the step, is a hundredth of the diagonal of the bounding box of the object.

| Name | Value | Role |
|---|---|---|
| `NEAR` | 0.25 *h* | A point closer than this to the surface is on it. |
| `REACH` | 10 *h* | Radius to look for the face that replaced its own. |
| `FAR` | 2 *h* | Fallback without identities: a point further hangs over a hole. |
| `FACING` | −0.2 | Least dot product of the normals: 101.5° at most. |
| `ON_RIM` | 10⁻⁴ *h* | A place closer than this to a rim edge is on the rim. |
| `HALVES` | 24 | Bisections to find the rim: 1/16,777,216 of the interval. |
| `T_MIN` | 0.001 | A cut closer to an end of its segment is ignored. |

## 1. Which points go

`gone(p, f)` is asked of each control point and of each sample of the line, at position *p*, with face identity *f*.

```text
gone(p, f):
  (q, face, d) = nearest(p)
  if q is none: return true
  if f > 0 and f in identities_after: return false
  if f > 0 and d <= NEAR: return false
  if f == 0:                    # identities lost (a remesh)
    return d > FAR and on_rim(q, face)
  way = normal_before(f)
  if way is none:
    return d > FAR or on_rim(q, face)
  hits = within(p, REACH)
  hits = [h in hits if dot(h.normal, way) >= FACING]
  if hits is empty: return true
  h = nearest of hits
  return on_rim(h.place, h.face)
```

A face of before that no longer exists does not mean the point goes: a merge keeps a single identity of the faces it joins and lays a curved region flat, so the face that replaced it lies under the point, a little off. Hence the search within `REACH`, and a point goes only if the place found is on the rim of a hole.

## 2. Cutting at the rims

The status of the samples of the line tells where the curve crosses a rim; the cut is made on the curve itself.

```text
for each pair (i, i+1) of the line (wrapping if closed):
  if gone[i] == gone[i+1]: continue
  (k, g) = the kept sample, the gone sample
  off(x) = distance(x, surface) > NEAR
  s = last parameter on the chord k→g not off,
      by HALVES bisections of [0, 1]
  R = k + s·(g − k)             # the rim, seen from the line
  (seg, t) = parameter_on(curve, R, segments near i)
  if T_MIN < t < 1 − T_MIN:
    way = normal_before(face of k)
    cuts[seg] += (t, way)
```

`parameter_on` looks for the place of the curve nearest *R* only in the segment of sample *i* and its two neighbours: 32 samples per segment, then 24 reductions by thirds around the best. On a curved surface, a search over the whole curve would find another passage at the same place in space.

The cuts are put in **segment by segment, from the last to the first**, and within a segment **from the largest *t* to the smallest**, each *t* divided by the *t* of the cut before: the indices and parameters still to process do not move.

**De Casteljau.** A segment (P0, P1, P2, P3) split at *t*:

```text
a = lerp(P0, P1, t)   b = lerp(P1, P2, t)
c = lerp(P2, P3, t)   d = lerp(a, b, t)
e = lerp(b, c, t)     M = lerp(d, e, t)
left = (P0, a, d, M)  right = (M, e, c, P3)
```

The two halves draw exactly the old segment. *M* becomes a control point, with handles *d* and *e*. It is carried to the nearest place of the surface **facing as the face of the kept point did** (the `FACING` filter), and its handles are moved by the same vector.

## 3. Laying, removing

1. Each control point kept is carried to the nearest place of the surface, its handles moved by the same vector.
2. The control points gone are marked **removed**.
3. A segment is **cut** if the curve, at *t* = ¼, ½ or ¾, is nearer a sample gone than a sample kept: it crossed a hole from rim to rim, as between two cuts.

## 4. The pieces

```text
pieces(count, closed, removed, cut):
  if removed and cut are empty: return [all points]
  if closed: start = min(removed) if removed else min(cut)
             order = start+1, start+2, …, start   (wrapping)
  else:      order = 0, 1, …, count−1
  walk order:
    a removed point ends the piece, without itself;
    a point before a cut segment ends it, with itself
  keep the pieces of two points or more
```

- **Nothing cut**: the curve is laid again, each point keeping its id and its pin. If the line laid has fewer than two points, the curve is removed.
- **No piece**: the curve is removed.
- Otherwise the **first piece** keeps the identity of the curve; each other becomes an open curve of its own, with the settings of the one it came from. A piece the surface cannot carry is dropped.
- **Pins.** A point keeps its id and its pin in the piece it is in. A pin cycle goes round the points gone (A → B → C → A without B becomes A → C → A); a pin left with one point goes. The pins are then imposed again, once every point is anchored.

**A curve without control points** (a plain line): the same pieces, computed on the samples. At each end of a piece, the samples that hang over the hole (further than `NEAR`) are taken off, then the rim point found by bisection is added.

<figure class="plate">
<!-- figure:open -->
<svg viewBox="0 0 440 526" font-size="13" role="img" aria-label="An open curve over two holes: 1 / 3">
<text x="20" y="34" style="font-weight:700">before: the faces to remove, shaded</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="164.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M44.0,196.0C66.7,184.0 144.0,125.3 180.0,124.0C216.0,122.7 224.0,184.0 260.0,188.0C296.0,192.0 373.3,154.7 396.0,148.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="44.0" cy="196.0" r="5" fill="currentColor"/>
<text x="36.0" y="184.0" font-size="13" text-anchor="end">P0</text>
<circle cx="180.0" cy="124.0" r="5" fill="currentColor"/>
<text x="172.0" y="112.0" font-size="13" text-anchor="end">P1</text>
<circle cx="260.0" cy="188.0" r="5" fill="currentColor"/>
<text x="252.0" y="176.0" font-size="13" text-anchor="end">P2</text>
<circle cx="396.0" cy="148.0" r="5" fill="currentColor"/>
<text x="388.0" y="136.0" font-size="13" text-anchor="end">P3</text>
<g transform="translate(0 240)">
<text x="20" y="34" style="font-weight:700">after: the faces removed, dashed</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="164.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M44.0,196.0C60.0,187.5 103.3,155.8 140.0,137.4C155.3,129.7 169.4,124.4 180.0,124.0C198.0,123.3 209.0,138.3 220.0,154.0C231.0,169.7 242.0,186.0 260.0,188.0C270.6,189.2 284.7,186.8 300.0,182.6C313.0,179.1 326.8,174.3 340.0,169.4C364.0,160.5 385.7,151.0 396.0,148.0" fill="none" style="stroke:var(--a)" stroke-width="2" stroke-dasharray="5 4" opacity=".7"/>
<path d="M44.0,196.0C60.0,187.5 103.3,155.8 140.0,137.4" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M220.0,154.0C231.0,169.7 242.0,186.0 260.0,188.0C270.6,189.2 284.7,186.8 300.0,182.6" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M340.0,169.4C364.0,160.5 385.7,151.0 396.0,148.0" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<circle cx="44.0" cy="196.0" r="5" fill="currentColor"/>
<text x="36.0" y="184.0" font-size="13" text-anchor="end">P0</text>
<rect x="134.5" y="131.9" width="11" height="11" style="fill:var(--c)" transform="rotate(45 140.0 137.4)"/>
<path d="M175.0,119.0L185.0,129.0M175.0,129.0L185.0,119.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="172.0" y="112.0" font-size="13" text-anchor="end">P1</text>
<rect x="214.5" y="148.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 220.0 154.0)"/>
<circle cx="260.0" cy="188.0" r="5" fill="currentColor"/>
<text x="252.0" y="176.0" font-size="13" text-anchor="end">P2</text>
<rect x="294.5" y="177.1" width="11" height="11" style="fill:var(--c)" transform="rotate(45 300.0 182.6)"/>
<rect x="334.5" y="163.9" width="11" height="11" style="fill:var(--c)" transform="rotate(45 340.0 169.4)"/>
<circle cx="396.0" cy="148.0" r="5" fill="currentColor"/>
<text x="388.0" y="136.0" font-size="13" text-anchor="end">P3</text>
</g>
<circle cx="20.0" cy="488.0" r="5" fill="currentColor"/>
<text x="32" y="492.5" font-size="13">point kept</text>
<rect x="124.5" y="482.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 130.0 488.0)"/>
<text x="142" y="492.5" font-size="13">point put on the rim</text>
<path d="M315.0,483.0L325.0,493.0M315.0,493.0L325.0,483.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="332" y="492.5" font-size="13">point gone</text>
<path d="M14,510h20" style="stroke:var(--b)" stroke-width="3.5"/>
<text x="40" y="514.5" font-size="13">a piece, a curve of its own</text>
</svg>
<!-- /figure:open -->
<figcaption>An open curve over two holes. P1 lies on a removed face: it goes. The curve crosses a rim four times: segment P0–P1 at t = 0.706; P1–P2 at t = 0.5; P2–P3 at t = 0.294, then 0.544. Between these last two cuts the segment passes over the second hole: it goes. Three curves are left.</figcaption>
</figure>

<figure class="plate">
<!-- figure:closed -->
<svg viewBox="0 0 440 526" font-size="13" role="img" aria-label="A closed curve over one hole: 1 / 1">
<text x="20" y="34" style="font-weight:700">before: the faces to remove, shaded</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M300.0,144.0C300.0,99.8 264.2,64.0 220.0,64.0C175.8,64.0 140.0,99.8 140.0,144.0C140.0,188.2 175.8,224.0 220.0,224.0C264.2,224.0 300.0,188.2 300.0,144.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="300.0" cy="144.0" r="5" fill="currentColor"/>
<text x="292.0" y="132.0" font-size="13" text-anchor="end">P0</text>
<circle cx="220.0" cy="64.0" r="5" fill="currentColor"/>
<text x="212.0" y="52.0" font-size="13" text-anchor="end">P1</text>
<circle cx="140.0" cy="144.0" r="5" fill="currentColor"/>
<text x="132.0" y="132.0" font-size="13" text-anchor="end">P2</text>
<circle cx="220.0" cy="224.0" r="5" fill="currentColor"/>
<text x="212.0" y="212.0" font-size="13" text-anchor="end">P3</text>
<g transform="translate(0 240)">
<text x="20" y="34" style="font-weight:700">after: the faces removed, dashed</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M300.0,144.0C300.0,137.1 299.1,130.4 297.5,124.0C288.6,89.5 257.3,64.0 220.0,64.0C175.8,64.0 140.0,99.8 140.0,144.0C140.0,188.2 175.8,224.0 220.0,224.0C257.3,224.0 288.6,198.5 297.5,164.0C299.1,157.6 300.0,150.9 300.0,144.0" fill="none" style="stroke:var(--a)" stroke-width="2" stroke-dasharray="5 4" opacity=".7"/>
<path d="M297.5,124.0C288.6,89.5 257.3,64.0 220.0,64.0C175.8,64.0 140.0,99.8 140.0,144.0C140.0,188.2 175.8,224.0 220.0,224.0C257.3,224.0 288.6,198.5 297.5,164.0" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M295.0,139.0L305.0,149.0M295.0,149.0L305.0,139.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="292.0" y="132.0" font-size="13" text-anchor="end">P0</text>
<rect x="292.0" y="118.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 297.5 124.0)"/>
<circle cx="220.0" cy="64.0" r="5" fill="currentColor"/>
<text x="212.0" y="52.0" font-size="13" text-anchor="end">P1</text>
<circle cx="140.0" cy="144.0" r="5" fill="currentColor"/>
<text x="132.0" y="132.0" font-size="13" text-anchor="end">P2</text>
<circle cx="220.0" cy="224.0" r="5" fill="currentColor"/>
<text x="212.0" y="212.0" font-size="13" text-anchor="end">P3</text>
<rect x="292.0" y="158.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 297.5 164.0)"/>
</g>
<circle cx="20.0" cy="488.0" r="5" fill="currentColor"/>
<text x="32" y="492.5" font-size="13">point kept</text>
<rect x="124.5" y="482.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 130.0 488.0)"/>
<text x="142" y="492.5" font-size="13">point put on the rim</text>
<path d="M315.0,483.0L325.0,493.0M315.0,493.0L325.0,483.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="332" y="492.5" font-size="13">point gone</text>
<path d="M14,510h20" style="stroke:var(--b)" stroke-width="3.5"/>
<text x="40" y="514.5" font-size="13">a piece, a curve of its own</text>
</svg>
<!-- /figure:closed -->
<figcaption>A closed curve over one hole. P0 lies on a removed face: it goes. The curve is cut at t = 0.156 on P0–P1 and at t = 0.844 on P3–P0. It opens there: one curve is left, open, of five points.</figcaption>
</figure>

## Difficulties

| Pitfall | Solution |
|---|---|
| The top of a thin plate falls on its bottom when the top is removed | Only places facing as the face of before are looked for (`FACING`). |
| A merge erases a face's identity without removing anything | The point stays if a face facing the same way lies under it within `REACH`, other than the rim. |
| Bringing the rim point back to a *t* of the curve on a curved surface | A local search, on the segment of the sample and its two neighbours. |
| Several cuts in one segment | Put in from the largest *t* to the smallest, *t* renormalised. |
| A cut falls on a control point | Ignored (`T_MIN`): the status of the point alone decides. |
| A segment crosses a hole though no control point goes | Test at ¼, ½, ¾ of the segment against the samples gone. |
| A closed curve | Opened at the first point removed, or after the first segment cut. |
| Identities lost (a remesh) | Fallback: what is further than `FAR` and whose nearest place is on the rim goes. |
| A face of before whose normal is unknown | Goes if further than `FAR`, or if its nearest place is on the rim. |

The figures and their numbers are computed by `scripts/curves_cut_figures.py`.

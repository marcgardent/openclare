# windmill

An extra model; 14 962 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | AutoRemesher | openclare |
|---|---|---|
| ![Source](img/windmill__source.webp) | ![AutoRemesher](img/windmill__autoremesher.webp) | ![openclare](img/windmill__openclare.webp) |
| 14 962 triangles | 1 003 quads | 432 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | — | — | — | — | — | — |
| AutoRemesher | — | — | — | — | — | — |
| openclare | 0 % | 0 % | 100 % | 0 % | 0 | 20 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| quadwild-bimdf | 24539 | **39** | 0 | 49 | 17 | 81 | 82 | 75 | 7 | 40 | 0 | 0 |
| openclare-uniform | 90 | **32** | 100 | 22 | 0 | 0 | 1 | 61 | 0 | 37 | 0 | 75 |
| **openclare** | 131 | **31** | 100 | 1 | 0 | 0 | 2 | 89 | 0 | 43 | 0 | 47 |
| instant-meshes | 595 | **20** | 0 | 49 | 40 | 11 | 12 | 0 | 4 | 45 | 0 | 100 |
| instant-meshes-jakob | 1328 | **18** | 0 | 49 | 43 | 8 | 19 | 0 | — | — | 0 | 96 |
| autoremesher | 370 | **10** | 0 | 55 | 0 | 0 | 2 | 0 | — | — | 0 | 100 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |
| integer-grid | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| quadwild-bimdf | 24793 | **37** | 0 | 48 | 20 | 78 | 64 | 76 | 8 | 39 | 0 | 0 |
| **openclare** | 187 | **36** | 100 | 36 | 0 | 0 | 2 | 64 | 0 | 50 | 0 | 0 |
| openclare-uniform | 140 | **33** | 100 | 41 | 0 | 0 | 2 | 86 | 6 | 7 | 0 | 59 |
| instant-meshes-jakob | 3219 | **30** | 0 | 52 | 57 | 0 | 19 | 40 | — | — | 71 | 100 |
| instant-meshes | 1886 | **23** | 0 | 48 | 58 | 7 | 10 | 0 | 6 | 54 | 0 | 100 |
| autoremesher | 1003 | **15** | 0 | 56 | 28 | 0 | 2 | 5 | — | — | 0 | 89 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |
| integer-grid | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 262 | **45** | 100 | 54 | 15 | 0 | 2 | 97 | 38 | 55 | 0 | 53 |
| quadwild-bimdf | 25801 | **35** | 0 | 47 | 28 | 75 | 46 | 79 | 8 | 38 | 0 | 0 |
| instant-meshes-jakob | 9421 | **32** | 0 | 57 | 77 | 0 | 23 | 60 | — | — | 29 | 86 |
| **openclare** | 254 | **31** | 100 | 30 | 11 | 0 | 2 | 56 | 4 | 13 | 0 | 0 |
| instant-meshes | 5699 | **31** | 0 | 56 | 73 | 34 | 10 | 26 | 7 | 58 | 0 | 97 |
| autoremesher | 2364 | **26** | 0 | 63 | 65 | 0 | 5 | 51 | — | — | 0 | 73 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | — |
| integer-grid | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

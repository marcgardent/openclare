# camera

An extra model, with hard edges, with open borders; 34 600 triangles in the source.
Its licence does not allow passing it on: the model is not in the repository (`make blenderkit`).
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | AutoRemesher | openclare |
|---|---|---|
| ![Source](img/camera__source.webp) | ![AutoRemesher](img/camera__autoremesher.webp) | ![openclare](img/camera__openclare.webp) |
| 34 600 triangles | 2 222 quads | 3 445 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | — | — | — | — | — | — |
| AutoRemesher | — | — | — | — | — | — |
| openclare | 50 % | 8 % | 28 % | 13 % | 72 | 78 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| integer-grid | 834 | **75** | 86 | 100 | 91 | 54 | 30 | 100 | — | 86 | 34 | 16 |
| openclare-uniform | 1093 | **74** | 100 | 100 | 60 | 40 | 46 | 52 | 79 | 94 | 63 | 35 |
| **openclare** | 1125 | **70** | 100 | 100 | 57 | 49 | 50 | 42 | 70 | 70 | 50 | 33 |
| autoremesher | 988 | **33** | 0 | 90 | 0 | 32 | 23 | 0 | — | — | 95 | 100 |
| instant-meshes | 508 | **29** | 0 | 90 | 39 | 29 | 24 | 0 | 16 | 37 | 0 | 100 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

Lines of the scene, as openclare reports them: 2 edges laid along the guide curves and the borders between materials, lines let go on 6 pieces.

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 3056 | **82** | 100 | 100 | 49 | 59 | 71 | 98 | 79 | 82 | 93 | 30 |
| integer-grid | 1113 | **65** | 86 | 99 | 70 | 42 | 25 | 77 | — | 79 | 0 | 0 |
| openclare-uniform | 2878 | **63** | 0 | 100 | 58 | 59 | 64 | 95 | 82 | 89 | 84 | 35 |
| instant-meshes | 2216 | **38** | 0 | 97 | 77 | 45 | 20 | 30 | 24 | 34 | 0 | 95 |
| autoremesher | 2222 | **26** | 0 | 100 | 17 | 25 | 12 | 0 | — | — | 0 | 100 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

Lines of the scene, as openclare reports them: 84 edges laid along the guide curves and the borders between materials, lines let go on 11 pieces.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 8129 | **91** | 100 | 100 | 77 | 72 | 85 | 100 | 92 | 98 | 94 | 41 |
| **openclare** | 8142 | **90** | 100 | 100 | 71 | 72 | 85 | 100 | 88 | 92 | 93 | 19 |
| integer-grid | 7147 | **59** | 0 | 100 | 100 | 51 | 44 | 100 | — | — | 57 | 0 |
| instant-meshes | 6839 | **49** | 0 | 100 | 91 | 42 | 27 | 72 | 35 | 39 | 42 | 73 |
| autoremesher | 4114 | **30** | 0 | 95 | 36 | 18 | 9 | 52 | — | — | 0 | 97 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

Lines of the scene, as openclare reports them: 304 edges laid along the guide curves and the borders between materials, lines let go on 15 pieces.

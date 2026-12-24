# rock

An organic model; 81 920 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/rock__source.webp) | ![QuadriFlow (Blender)](img/rock__quadriflow.webp) | ![AutoRemesher](img/rock__autoremesher.webp) | ![openclare](img/rock__openclare.webp) |
| 81 920 triangles | 3 036 quads | 2 412 quads | 3 010 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 0 % | 57 % | 43 % | 0 % | 5 | 528 |
| AutoRemesher | 0 % | 27 % | 73 % | 0 % | 4 | 317 |
| openclare | 0 % | 9 % | 91 % | 0 % | 3 | 207 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 1011 | **77** | 100 | 40 | 100 | 86 | — | 100 | 0 | 50 | 96 | 70 |
| **openclare** | 982 | **76** | 100 | 40 | 100 | 85 | — | 100 | 10 | 47 | 93 | 82 |
| quadwild-bimdf | 1064 | **65** | 100 | 28 | 95 | 80 | — | 100 | 0 | 0 | 74 | 8 |
| integer-grid | 867 | **64** | 100 | 44 | 85 | 83 | — | 100 | 0 | 0 | 47 | 74 |
| instant-meshes-jakob | 996 | **63** | 100 | 0 | 100 | 81 | — | 100 | 6 | 3 | 98 | 100 |
| instant-meshes | 966 | **62** | 100 | 0 | 100 | 79 | — | 100 | 6 | 3 | 86 | 100 |
| quadriflow | 947 | **61** | 100 | 0 | 100 | 81 | — | 100 | 1 | 0 | 79 | 100 |
| autoremesher | 778 | **61** | 100 | 22 | 100 | 72 | — | 100 | 35 | 11 | 11 | 100 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 3010 | **76** | 100 | 47 | 100 | 91 | — | 100 | 0 | 30 | 99 | 57 |
| openclare-uniform | 2953 | **76** | 100 | 43 | 100 | 90 | — | 100 | 0 | 39 | 94 | 63 |
| integer-grid | 2793 | **69** | 100 | 47 | 94 | 91 | — | 100 | 0 | 0 | 72 | 45 |
| instant-meshes-jakob | 3000 | **69** | 100 | 0 | 100 | 88 | — | 100 | 0 | 39 | 100 | 93 |
| instant-meshes | 2898 | **68** | 100 | 0 | 100 | 89 | — | 100 | 0 | 44 | 86 | 100 |
| quadwild-bimdf | 2997 | **68** | 100 | 26 | 94 | 88 | — | 100 | 11 | 4 | 100 | 7 |
| quadriflow | 3036 | **63** | 100 | 0 | 100 | 89 | — | 100 | 6 | 0 | 91 | 90 |
| autoremesher | 2412 | **61** | 100 | 26 | 100 | 85 | — | 100 | 0 | 0 | 22 | 100 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 8037 | **78** | 100 | 41 | 100 | 95 | — | 100 | 0 | 50 | 98 | 32 |
| **openclare** | 8081 | **78** | 100 | 42 | 100 | 95 | — | 100 | 0 | 50 | 96 | 29 |
| integer-grid | 7291 | **74** | 100 | 45 | 95 | 94 | — | 100 | 0 | 39 | 65 | 13 |
| instant-meshes-jakob | 8006 | **71** | 100 | 0 | 100 | 94 | — | 100 | 0 | 50 | 100 | 76 |
| instant-meshes | 7792 | **70** | 100 | 0 | 100 | 94 | — | 100 | 0 | 48 | 90 | 100 |
| quadwild-bimdf | 8115 | **65** | 100 | 16 | 92 | 92 | — | 100 | 0 | 0 | 94 | 5 |
| autoremesher | 5842 | **62** | 100 | 27 | 100 | 92 | — | 100 | 14 | 12 | 0 | 82 |
| quadriflow | 7342 | **61** | 100 | 1 | 100 | 86 | — | 100 | 0 | 0 | 67 | 72 |

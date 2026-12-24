# cylinder

A mechanical model, with hard edges; 3 584 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/cylinder__source.webp) | ![QuadriFlow (Blender)](img/cylinder__quadriflow.webp) | ![AutoRemesher](img/cylinder__autoremesher.webp) | ![openclare](img/cylinder__openclare.webp) |
| 3 584 triangles | 2 892 quads | 1 306 quads | 2 952 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 33 % | 55 % | 12 % | 0 % | 6 | 207 |
| AutoRemesher | 75 % | 0 % | 25 % | 0 % | 0 | 178 |
| openclare | 95 % | 0 % | 5 % | 0 % | 0 | 35 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 1000 | **100** | 100 | 100 | 100 | 97 | 100 | 100 | 99 | 100 | 100 | 83 |
| **openclare** | 978 | **99** | 100 | 100 | 100 | 97 | 100 | 100 | 99 | 100 | 91 | 76 |
| quadwild-bimdf | 1034 | **99** | 100 | 100 | 100 | 97 | 100 | 100 | 99 | 100 | 86 | 61 |
| integer-grid | 960 | **98** | 100 | 100 | 100 | 98 | 100 | 100 | 99 | 100 | 84 | 84 |
| quadriflow | 995 | **91** | 100 | 100 | 100 | 92 | 100 | 100 | 62 | 50 | 93 | 100 |
| instant-meshes-jakob | 1010 | **90** | 100 | 100 | 100 | 63 | 97 | 100 | 59 | 72 | 96 | 100 |
| instant-meshes | 1006 | **88** | 100 | 100 | 100 | 70 | 99 | 100 | 46 | 46 | 96 | 100 |
| autoremesher | 612 | **74** | 100 | 100 | 95 | 71 | 32 | 100 | 73 | 50 | 0 | 100 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 2992 | **100** | 100 | 100 | 100 | 98 | 100 | 100 | 100 | 100 | 99 | 83 |
| **openclare** | 2958 | **99** | 100 | 100 | 100 | 98 | 100 | 100 | 100 | 100 | 94 | 81 |
| quadwild-bimdf | 2904 | **99** | 100 | 100 | 100 | 98 | 100 | 100 | 100 | 100 | 87 | 54 |
| integer-grid | 2871 | **93** | 100 | 100 | 100 | 98 | 100 | 100 | 96 | 50 | 83 | 81 |
| quadriflow | 2900 | **91** | 100 | 100 | 100 | 96 | 100 | 100 | 65 | 50 | 87 | 100 |
| instant-meshes-jakob | 3042 | **85** | 100 | 100 | 100 | 85 | 99 | 100 | 26 | 16 | 94 | 100 |
| instant-meshes | 2972 | **84** | 100 | 100 | 100 | 98 | 100 | 100 | 0 | 0 | 96 | 100 |
| autoremesher | 1306 | **82** | 100 | 100 | 99 | 81 | 33 | 100 | 95 | 100 | 0 | 99 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 7946 | **100** | 100 | 100 | 100 | 99 | 100 | 100 | 100 | 100 | 97 | 59 |
| **openclare** | 8062 | **100** | 100 | 100 | 100 | 99 | 100 | 100 | 100 | 100 | 97 | 57 |
| quadwild-bimdf | 7874 | **99** | 100 | 100 | 100 | 98 | 100 | 100 | 100 | 100 | 94 | 57 |
| instant-meshes-jakob | 7960 | **94** | 100 | 100 | 100 | 91 | 99 | 100 | 58 | 73 | 98 | 100 |
| integer-grid | 7768 | **93** | 100 | 100 | 100 | 99 | 100 | 100 | 99 | 50 | 88 | 46 |
| quadriflow | 7916 | **92** | 100 | 100 | 100 | 96 | 100 | 100 | 67 | 50 | 96 | 70 |
| instant-meshes | 7936 | **82** | 60 | 100 | 100 | 87 | 99 | 100 | 37 | 45 | 97 | 100 |
| autoremesher | 2565 | **81** | 98 | 100 | 100 | 89 | 74 | 100 | — | 50 | 0 | 98 |

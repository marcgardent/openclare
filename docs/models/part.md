# part

A mechanical model, with hard edges; 406 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | QuadriFlow (Blender) | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/part__source.webp) | ![QuadriFlow (Blender)](img/part__quadriflow.webp) | ![AutoRemesher](img/part__autoremesher.webp) | ![openclare](img/part__openclare.webp) |
| 406 triangles | 2 843 quads | 1 855 quads | 2 999 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | — | — | — | — | — | — |
| QuadriFlow (Blender) | 51 % | 26 % | 22 % | 0 % | 7 | 90 |
| AutoRemesher | — | — | — | — | — | — |
| openclare | 85 % | 0 % | 15 % | 0 % | 0 | 50 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 992 | **96** | 100 | 82 | 100 | 96 | 100 | 100 | 94 | 100 | 97 | 79 |
| quadwild-bimdf | 967 | **90** | 100 | 78 | 100 | 95 | 100 | 100 | 86 | 58 | 87 | 57 |
| openclare-uniform | 988 | **89** | 100 | 59 | 100 | 69 | 98 | 100 | 93 | 100 | 95 | 78 |
| quadriflow | 943 | **86** | 100 | 63 | 100 | 84 | 100 | 100 | 76 | 68 | 77 | 100 |
| integer-grid | 1002 | **85** | 100 | 68 | 100 | 59 | 81 | 100 | 88 | 79 | 99 | 38 |
| instant-meshes-jakob | 1004 | **83** | 100 | 61 | 100 | 78 | 98 | 97 | 56 | 45 | 98 | 100 |
| instant-meshes | 1036 | **76** | 100 | 54 | 97 | 59 | 98 | 47 | 39 | 62 | 86 | 100 |
| autoremesher | 348 | **8** | 0 | 21 | 32 | 0 | 2 | 0 | — | — | 0 | 90 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 3036 | **96** | 100 | 79 | 100 | 99 | 100 | 100 | 98 | 100 | 95 | 65 |
| quadwild-bimdf | 3038 | **93** | 100 | 78 | 100 | 98 | 100 | 100 | 96 | 77 | 95 | 58 |
| openclare-uniform | 2945 | **92** | 100 | 70 | 100 | 77 | 100 | 100 | 97 | 100 | 93 | 79 |
| integer-grid | 3026 | **86** | 100 | 71 | 100 | 87 | 89 | 100 | 81 | 50 | 97 | 46 |
| instant-meshes-jakob | 2946 | **86** | 100 | 67 | 100 | 81 | 99 | 100 | 63 | 57 | 93 | 100 |
| instant-meshes | 2938 | **82** | 100 | 59 | 100 | 81 | 99 | 83 | 39 | 57 | 92 | 100 |
| quadriflow | 2890 | **82** | 80 | 66 | 100 | 89 | 100 | 100 | 79 | 50 | 85 | 82 |
| autoremesher | 1855 | **36** | 0 | 47 | 75 | 64 | 8 | 87 | — | — | 0 | 95 |

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 7877 | **96** | 100 | 78 | 100 | 99 | 100 | 100 | 99 | 100 | 94 | 46 |
| openclare-uniform | 7904 | **95** | 100 | 71 | 100 | 99 | 100 | 100 | 99 | 100 | 95 | 54 |
| quadwild-bimdf | 7987 | **91** | 100 | 79 | 100 | 98 | 100 | 100 | 96 | 54 | 99 | 50 |
| integer-grid | 7902 | **90** | 100 | 72 | 100 | 89 | 63 | 100 | 99 | 100 | 95 | 20 |
| instant-meshes-jakob | 8116 | **84** | 100 | 67 | 100 | 86 | 98 | 100 | 55 | 42 | 94 | 100 |
| instant-meshes | 7732 | **83** | 100 | 62 | 100 | 90 | 100 | 100 | 39 | 45 | 87 | 82 |
| quadriflow | 7983 | **79** | 60 | 63 | 100 | 90 | 100 | 100 | 85 | 50 | 99 | 56 |
| autoremesher | 4954 | **40** | 0 | 58 | 66 | 77 | 9 | 100 | — | — | 0 | 74 |

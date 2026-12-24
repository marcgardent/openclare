# marine

An extra model, with open borders; 247 198 triangles in the source.
Its licence does not allow passing it on: the model is not in the repository (`make blenderkit`).
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | AutoRemesher | openclare |
|---|---|---|
| ![Source](img/marine__source.webp) | ![AutoRemesher](img/marine__autoremesher.webp) | ![openclare](img/marine__openclare.webp) |
| 247 198 triangles | 870 quads | 9 054 quads |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 8008 | **33** | 0 | — | 27 | 86 | 84 | 0 | — | — | 0 | 0 |
| instant-meshes | 206 | **29** | 60 | 31 | 0 | 39 | 7 | 100 | 0 | 1 | 0 | 69 |
| **openclare** | 7261 | **29** | 0 | — | 31 | 86 | 84 | 0 | 19 | 5 | 0 | 0 |
| autoremesher | 1110 | **14** | 0 | — | 0 | 39 | 10 | 0 | — | — | 56 | 88 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |
| integer-grid | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

Lines of the scene, as openclare reports them: 35 edges laid along the guide curves and the borders between materials, lines let go on 133 pieces.

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **openclare** | 7908 | **39** | 0 | 83 | 34 | 81 | 61 | 0 | — | — | 0 | 0 |
| openclare-uniform | 8231 | **34** | 0 | 79 | 33 | 82 | 60 | 0 | 22 | 5 | 0 | 0 |
| instant-meshes | 1246 | **12** | 0 | 22 | 7 | 43 | 11 | 0 | 4 | 16 | 0 | 76 |
| autoremesher | 870 | **11** | 0 | 31 | 0 | 40 | 3 | 0 | — | — | 0 | 97 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |
| integer-grid | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

Lines of the scene, as openclare reports them: 38 edges laid along the guide curves and the borders between materials, lines let go on 86 pieces.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 11893 | **39** | 0 | 75 | 48 | 82 | 56 | 0 | — | — | 0 | 0 |
| **openclare** | 11773 | **35** | 0 | 75 | 40 | 83 | 55 | 0 | 36 | 10 | 0 | 0 |
| instant-meshes | 4129 | **18** | 0 | 32 | 27 | 44 | 10 | 0 | 8 | 25 | 0 | 67 |
| autoremesher | 2388 | **16** | 0 | 51 | 0 | 43 | 3 | 0 | — | — | 0 | 96 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |
| integer-grid | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

Lines of the scene, as openclare reports them: 62 edges laid along the guide curves and the borders between materials, lines let go on 101 pieces.

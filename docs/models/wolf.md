# wolf

An extra model, with open borders; 14 797 triangles in the source.
Its licence does not allow passing it on: the model is not in the repository (`make blenderkit`).
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | AutoRemesher | openclare |
|---|---|---|
| ![Source](img/wolf__source.webp) | ![AutoRemesher](img/wolf__autoremesher.webp) | ![openclare](img/wolf__openclare.webp) |
| 14 797 triangles | 625 quads | 2 394 quads |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 795 | **39** | 90 | 51 | 30 | 12 | 25 | 0 | — | 25 | 18 | 28 |
| **openclare** | 783 | **38** | 90 | 51 | 32 | 10 | 25 | 0 | — | 20 | 13 | 35 |
| instant-meshes | 866 | **28** | 0 | 58 | 60 | 0 | 15 | 0 | 6 | 57 | 46 | 100 |
| integer-grid | 775 | **25** | 0 | 57 | 41 | 10 | 25 | 40 | — | — | 10 | 33 |
| autoremesher | 180 | **12** | 0 | 56 | 5 | 0 | 3 | 0 | — | 21 | 0 | 93 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| instant-meshes | 2774 | **32** | 0 | 53 | 80 | 6 | 17 | 10 | 9 | 47 | 70 | 100 |
| **openclare** | 2504 | **32** | 0 | 60 | 62 | 4 | 35 | 42 | — | — | 34 | 11 |
| openclare-uniform | 2501 | **32** | 0 | 59 | 62 | 4 | 36 | 44 | — | — | 33 | 15 |
| integer-grid | 2269 | **26** | 0 | 49 | 50 | 4 | 37 | 51 | — | 26 | 3 | 11 |
| autoremesher | 625 | **17** | 0 | 55 | 52 | 0 | 3 | 0 | — | — | 0 | 93 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

Lines of the scene, as openclare reports them: 8 edges laid along the guide curves and the borders between materials.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-uniform | 6930 | **63** | 99 | 64 | 70 | 54 | 44 | 84 | — | 20 | 46 | 0 |
| **openclare** | 6925 | **63** | 99 | 63 | 70 | 56 | 44 | 79 | — | 19 | 46 | 0 |
| integer-grid | 6608 | **40** | 0 | 64 | 69 | 39 | 45 | 84 | — | 23 | 30 | 0 |
| instant-meshes | 7656 | **38** | 0 | 48 | 94 | 19 | 21 | 55 | 4 | 37 | 83 | 100 |
| autoremesher | 2119 | **35** | 0 | 64 | 83 | 14 | 6 | 58 | — | 64 | 0 | 74 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | — |

Lines of the scene, as openclare reports them: 15 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.

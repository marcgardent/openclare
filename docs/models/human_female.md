# human_female

An organic model; 1 354 880 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | Modelled by hand | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/human_female__source.webp) | ![Modelled by hand](img/human_female__handmade.webp) | ![AutoRemesher](img/human_female__autoremesher.webp) | ![openclare](img/human_female__openclare.webp) |
| 1 354 880 triangles | 10 590 quads | 689 quads | 3 040 quads |

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | 32 % | 3 % | 66 % | 0 % | 3 | 274 |
| QuadriFlow (Blender) | — | — | — | — | — | — |
| AutoRemesher | 12 % | 20 % | 68 % | 0 % | 18 | 46 |
| openclare | 29 % | 5 % | 66 % | 0 % | 13 | 157 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-as-handmade | 10551 | **96** | 100 | 100 | 100 | 90 | 89 | 100 | 64 | 100 | 99 | 0 |
| handmade | 10590 | **92** | 96 | 90 | 95 | 94 | 67 | 100 | — | 98 | 100 | — |
| openclare-uniform | 1016 | **90** | 100 | 100 | 100 | 45 | — | 100 | 61 | 97 | 94 | 22 |
| **openclare** | 1000 | **83** | 100 | 100 | 97 | 65 | — | 30 | 52 | 70 | 100 | 2 |
| integer-grid | 771 | **73** | 100 | 100 | 99 | 1 | — | 93 | 59 | 70 | 8 | 29 |
| quadwild-bimdf | 1341 | **60** | 100 | 78 | 65 | 0 | — | 100 | 38 | 42 | 0 | 21 |
| instant-meshes-jakob | 1004 | **47** | 0 | 73 | 90 | 0 | — | 62 | 32 | 58 | 98 | 30 |
| instant-meshes | 877 | **45** | 0 | 79 | 89 | 0 | — | 68 | 27 | 64 | 51 | 26 |
| autoremesher | 172 | **17** | 0 | 70 | 0 | 0 | — | 0 | — | 31 | 0 | 68 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-as-handmade | 10551 | **96** | 100 | 100 | 100 | 90 | 89 | 100 | 64 | 100 | 99 | 0 |
| handmade | 10590 | **92** | 96 | 90 | 95 | 94 | 67 | 100 | — | 98 | 100 | — |
| **openclare** | 2998 | **90** | 100 | 100 | 100 | 78 | 61 | 94 | 58 | 92 | 100 | 0 |
| openclare-uniform | 2969 | **87** | 100 | 99 | 100 | 49 | 61 | 100 | 64 | 94 | 96 | 10 |
| integer-grid | 2712 | **76** | 100 | 100 | 100 | 9 | 75 | 100 | 48 | 50 | 62 | 25 |
| quadwild-bimdf | 3041 | **67** | 100 | 87 | 91 | 0 | 11 | 100 | 42 | 50 | 95 | 21 |
| instant-meshes-jakob | 3042 | **52** | 0 | 86 | 100 | 0 | 56 | 92 | 26 | 50 | 94 | 26 |
| instant-meshes | 2837 | **45** | 0 | 82 | 100 | 0 | 26 | 81 | 17 | 46 | 78 | 22 |
| autoremesher | 689 | **26** | 0 | 74 | 60 | 9 | 0 | 38 | — | 26 | 0 | 62 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

Lines of the scene, as openclare reports them: 1 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-as-handmade | 10551 | **96** | 100 | 100 | 100 | 90 | 89 | 100 | 64 | 100 | 99 | 0 |
| **openclare** | 8045 | **96** | 100 | 100 | 100 | 87 | 96 | 100 | 65 | 96 | 98 | 0 |
| handmade | 10590 | **92** | 96 | 90 | 95 | 94 | 67 | 100 | — | 98 | 100 | — |
| openclare-uniform | 7881 | **90** | 100 | 100 | 100 | 66 | 86 | 100 | 67 | 80 | 94 | 0 |
| integer-grid | 7230 | **64** | 0 | 100 | 100 | 48 | 94 | 100 | — | 50 | 62 | 4 |
| instant-meshes-jakob | 7907 | **54** | 0 | 78 | 100 | 24 | 48 | 100 | 28 | 54 | 95 | 47 |
| instant-meshes | 7648 | **47** | 0 | 75 | 100 | 17 | 26 | 98 | 16 | 42 | 82 | 24 |
| quadwild-bimdf | 7945 | **45** | 0 | 80 | 91 | 0 | 0 | 100 | 22 | 50 | 97 | 20 |
| autoremesher | 2564 | **42** | 0 | 87 | 98 | 24 | 11 | 91 | — | — | 0 | 56 |
| quadriflow | — | **0** | 0 | — | — | — | — | — | — | — | — | 100 |

# human_male

An organic model; 1 354 880 triangles in the source.
Author, source and licence: [CREDITS.md](../../CREDITS.md).

## At 3000 quads asked for

| Source | Modelled by hand | AutoRemesher | openclare |
|---|---|---|---|
| ![Source](img/human_male__source.webp) | ![Modelled by hand](img/human_male__handmade.webp) | ![AutoRemesher](img/human_male__autoremesher.webp) | ![openclare](img/human_male__openclare.webp) |
| 1 354 880 triangles | 10 590 quads | 854 quads | 2 979 quads |

QuadriFlow refuses this model at its own scale. The bench then runs it once more with the model scaled by 100 and brings the output back to the source's scale (`QUADRIFLOW_RETRY` in the bench log). Measured on this model at 3000 quads asked for: 35.5 s in all, the refused attempt included, against 32.1 s for the scaled run alone (both timed under load, about 8 to 12 on 4 cores, so not fair timings). Suzanne and the ogre are unchanged by this rule, their outputs being identical to before.

## Edge loops

At 3000 quads asked for. Each loop is followed straight on through every regular vertex: it closes, comes back beside itself a quad further (a spiral), stops at an irregular vertex, or runs from a border to a border. Share of the edges on each, those of borders and of faces that are not quads left out; "—" where the mesh is not a manifold.

| | closed | spiral | stops | border to border | spirals | longest that stops |
|---|---|---|---|---|---|---|
| Modelled by hand | 32 % | 3 % | 66 % | 0 % | 3 | 274 |
| QuadriFlow (Blender) | 0 % | 33 % | 67 % | 0 % | 15 | 126 |
| AutoRemesher | — | — | — | — | — | — |
| openclare | 33 % | 1 % | 66 % | 0 % | 4 | 155 |

## Marks

From 0 to 100; how they are made is in [SCORES.md](../../bench/results/SCORES.md).

### 1000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-as-handmade | 10484 | **96** | 100 | 98 | 100 | 89 | 94 | 100 | 70 | 100 | 96 | 0 |
| handmade | 10590 | **92** | 96 | 87 | 93 | 92 | 71 | 100 | — | 98 | 100 | — |
| **openclare** | 1014 | **85** | 100 | 99 | 96 | 74 | — | 43 | 51 | 73 | 94 | 1 |
| integer-grid | 885 | **78** | 100 | 100 | 100 | 4 | — | 100 | 73 | 63 | 54 | 33 |
| openclare-uniform | 885 | **78** | 100 | 100 | 100 | 4 | — | 100 | 73 | 63 | 54 | 4 |
| quadwild-bimdf | 1197 | **72** | 100 | 90 | 76 | 0 | — | 100 | 72 | 87 | 21 | 25 |
| instant-meshes | 868 | **49** | 20 | 79 | 90 | 0 | — | 62 | 33 | 62 | 47 | 30 |
| instant-meshes-jakob | 979 | **45** | 0 | 68 | 85 | 0 | — | 60 | 32 | 58 | 92 | 29 |
| quadriflow | 767 | **32** | 0 | 68 | 74 | 0 | — | 72 | 16 | 21 | 7 | 8 |
| autoremesher | 176 | **25** | 0 | 73 | 48 | 0 | — | 0 | — | 35 | 0 | 61 |

### 3000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-as-handmade | 10484 | **96** | 100 | 98 | 100 | 89 | 94 | 100 | 70 | 100 | 96 | 0 |
| **openclare** | 3032 | **95** | 100 | 100 | 100 | 82 | 88 | 100 | 65 | 100 | 96 | 0 |
| openclare-uniform | 2955 | **93** | 100 | 99 | 100 | 67 | 93 | 100 | 65 | 98 | 94 | 17 |
| handmade | 10590 | **92** | 96 | 87 | 93 | 92 | 71 | 100 | — | 98 | 100 | — |
| integer-grid | 2570 | **77** | 98 | 100 | 100 | 12 | 79 | 100 | — | 59 | 43 | 19 |
| quadwild-bimdf | 3027 | **51** | 0 | 91 | 91 | 0 | 0 | 100 | 77 | 72 | 96 | 23 |
| instant-meshes | 2814 | **49** | 20 | 82 | 100 | 3 | 0 | 87 | 28 | 62 | 75 | 28 |
| instant-meshes-jakob | 2939 | **48** | 0 | 90 | 100 | 5 | 0 | 96 | — | — | 92 | 30 |
| quadriflow | 2305 | **37** | 20 | 73 | 84 | 2 | 30 | 100 | 1 | 2 | 7 | 11 |
| autoremesher | 854 | **35** | 0 | 89 | 86 | 18 | 0 | 47 | — | — | 0 | 66 |

Lines of the scene, as openclare reports them: 1 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.

### 8000 quads

| Remesher | Quads | Overall | Validity | Alignment | Quad shape | Fidelity | Sharp edges | Regularity | Structure | Edge loops | Budget | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openclare-as-handmade | 10484 | **96** | 100 | 98 | 100 | 89 | 94 | 100 | 70 | 100 | 96 | 0 |
| **openclare** | 8095 | **96** | 100 | 99 | 100 | 90 | 94 | 100 | 63 | 95 | 95 | 0 |
| openclare-uniform | 8109 | **92** | 100 | 100 | 100 | 72 | 87 | 100 | 70 | 86 | 95 | 0 |
| handmade | 10590 | **92** | 96 | 87 | 93 | 92 | 71 | 100 | — | 98 | 100 | — |
| integer-grid | 7430 | **84** | 99 | 100 | 100 | 59 | 76 | 100 | — | 50 | 72 | 4 |
| instant-meshes-jakob | 7877 | **50** | 0 | 72 | 100 | 28 | 17 | 100 | 27 | 52 | 94 | 45 |
| instant-meshes | 7652 | **49** | 0 | 74 | 100 | 15 | 22 | 98 | 24 | 57 | 83 | 27 |
| quadwild-bimdf | 7971 | **47** | 0 | 83 | 95 | 0 | 0 | 100 | 61 | 50 | 99 | 23 |
| autoremesher | 2520 | **41** | 0 | 80 | 95 | 40 | 3 | 88 | — | — | 0 | 58 |
| quadriflow | 6529 | **38** | 0 | 67 | 90 | 17 | 23 | 100 | 9 | 22 | 26 | 15 |

Lines of the scene, as openclare reports them: 1 edges laid along the guide curves and the borders between materials, lines let go on 1 pieces.

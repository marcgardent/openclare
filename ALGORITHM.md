# openclare engine: requirements

What the library `crates/openclare` does, stage by stage. The stages of the default chain are named M1 to M9, in the order they run.

## 0. Aim and acceptance

- **ALG-01** The aim is a better result than Blender's quad remesh, `bpy.ops.object.quadriflow_remesh`, which is QuadriFlow.
- **ALG-02** Organic shapes come first; hard edges, guide curves and local density next.
- **ALG-03** Both tools get the same input and the same number of faces, 1000, 3000 and 8000, QuadriFlow with `mode='FACES'`, `use_mesh_symmetry=False`, and sharp edges and borders preserved where the model has some.
- **ALG-04** A tool that depends on a seed is judged on the median of 5 seeds.
- **ALG-05** A mesh is measured by `openclare measure`, whatever tool made it, with the metrics of this table.

| | Metric | Definition |
|---|---|---|
| V | Validity | all quads, manifold, consistently wound, no border the source lacks, no inverted face, no face of zero area, no interior vertex of valence 2 or over 6 |
| S | Irregular vertices | interior vertices of valence other than 4, and how many more than the 4·\|χ\| the topology of a closed surface imposes |
| C | Base complex | patches cut out by following the edges from each irregular vertex |
| A | Alignment | mean angle between the edges and the principal curvature directions, weighted by the anisotropy \|k₁−k₂\|; 22.5° is chance |
| F | Shape of the quads | mean and 95th percentile of the deviation of the angles from 90°, aspect ratio, spread of the areas |
| H | Fidelity | Hausdorff and mean distances to the source, relative to the diagonal of its bounding box |
| E | Sharp edges | share of the length of the creases of the source, those that show at the size of the quads, along which the mesh has a sharp edge |
| N | Budget | relative gap to the number of faces asked for |
| T | Time | computing time, for information |

- **ALG-06** openclare is accepted when, on each organic model and at each budget, it meets the thresholds of this table, checked by `bench/acceptance.py`.

| Metric | Acceptance | Target |
|---|---|---|
| V | valid on every run | same |
| A | at least 2° better than QuadriFlow, where QuadriFlow does better than 20° | 6° or less on smooth shapes |
| S | at most 1.5 times QuadriFlow | none |
| C | no more than QuadriFlow | half of QuadriFlow |
| F | mean angle deviation no higher than QuadriFlow | same |
| H | Hausdorff at most 1.2 times that of QuadriFlow | same |
| N | gap of at most 5 % | same |

- **ALG-07** A metric QuadriFlow has no value for cannot be lost.
- **ALG-08** Mechanical models are held to the same thresholds, for reference.
- **ALG-09** Desert Rose, whose shells go through one another, and the models whose licence forbids redistribution do not count.
- **ALG-10** C is read only with S: close to the number of faces, it no longer tells meshes apart.
- **ALG-11** A is read at the scale of a quad.

## 1. References

The papers the engine follows:

| Reference | Used for |
|---|---|
| Huang, Zhou, Niessner, Shewchuk, Guibas, [*QuadriFlow*](https://onlinelibrary.wiley.com/doi/10.1111/cgf.13498), SGP 2018 | the tool to beat |
| Jakob, Tarini, Panozzo, Sorkine-Hornung, [*Instant Field-Aligned Meshes*](https://dl.acm.org/doi/10.1145/2816795.2818078), SIGGRAPH Asia 2015 | the chain `instant-meshes`, written from the paper |
| Garland, Heckbert, [*Surface Simplification Using Quadric Error Metrics*](https://dl.acm.org/doi/10.1145/258734.258849), SIGGRAPH 1997 | M1, decimation |
| Botsch, Kobbelt, [*A Remeshing Approach to Multiresolution Modeling*](https://dl.acm.org/doi/10.1145/1057432.1057457), SGP 2004 | M1, isotropic remeshing |
| Rusinkiewicz, [*Estimating Curvatures and Their Derivatives on Triangle Meshes*](https://gfx.cs.princeton.edu/pubs/Rusinkiewicz_2004_ECA/curvpaper.pdf), 3DPVT 2004 | M1, curvatures |
| Shapira, Shamir, Cohen-Or, *Consistent Mesh Partitioning and Skeletonisation using the Shape Diameter Function*, The Visual Computer 2008 | M1 bis, thickness |
| Knöppel, Crane, Pinkall, Schröder, [*Globally Optimal Direction Fields*](https://publications.ri.cmu.edu/globally-optimal-direction-fields), SIGGRAPH 2013 | M2 |
| Bommes, Zimmer, Kobbelt, [*Mixed-Integer Quadrangulation*](https://cgg.unibe.ch/publication/031044/), SIGGRAPH 2009 | M4, and the rounding of `integer-grid` |
| Bommes, Campen, Ebke, Alliez, Kobbelt, [*Integer-Grid Maps for Reliable Quad Meshing*](https://cgg.unibe.ch/publication/031197/), SIGGRAPH 2013 | M4, what a valid map is |
| Eppstein, Goodrich, Kim, Tamstorf, [*Motorcycle Graphs*](https://disneyanimation.com/publications/motorcycle-graphs-canonical-quad-mesh-partitioning/), SGP 2008 | M5 |
| Campen, Bommes, Kobbelt, [*Quantized Global Parametrization*](https://cgg.unibe.ch/publication/031251/), SIGGRAPH Asia 2015 | M5 and M6 |
| Heistermann, Warnett, Bommes, [*Min-Deviation-Flow in Bi-directed Graphs for T-Mesh Quantization*](https://cgg.unibe.ch/publication/011282/), SIGGRAPH 2023 | M6, the flow problem |
| Marinov, Lyon, Born, [*Target face number for quantized global parameterization*](https://www.researchgate.net/publication/403764812_Target_face_number_for_quantized_global_parameterization), CAGD 2026 | M6, the budget |
| Lyon, Campen, Kobbelt, [*Simpler Quad Layouts using Relaxed Singularities*](https://onlinelibrary.wiley.com/doi/full/10.1111/cgf.14365), CGF 2021 | M6, compared with "Merging singularities" |
| Halstead, Kass, DeRose, *Efficient, Fair Interpolation using Catmull-Clark Surfaces*, SIGGRAPH 1993 | the fitter `limit-surface` |
| Mikkelsen, *Simulation of Wrinkled Surfaces Revisited*, 2008 | the tangents of the normal map (MikkTSpace) |

The code of others:

| Code | Licence | Use allowed |
|---|---|---|
| [`hjwdzh/QuadriFlow`](https://github.com/hjwdzh/QuadriFlow) | MIT | porting |
| [`wjakob/instant-meshes`](https://github.com/wjakob/instant-meshes) | BSD 3-Clause | porting |
| [`cgg-bern/libSatsuma`](https://github.com/cgg-bern/libSatsuma) | MIT, its optional Blossom-V not free | porting, except Blossom-V |
| [`komietty/metriko`](https://github.com/komietty/metriko) | MPL-2.0 | porting |
| [`nicopietroni/quadwild`](https://github.com/nicopietroni/quadwild), `cgg-bern/quadwild-bimdf` | GPL-3.0 | porting |
| `libQEx` | GPL-3.0 | porting |
| MikkTSpace, the reference implementation by Morten S. Mikkelsen, as in Blender's `intern/mikktspace` | Apache-2.0 | porting |
| CoMISo | GPL, version to check first | porting if the version allows it |

- **ALG-12** The project is under GPL-3.0-or-later, which Blender's extensions platform demands of an add-on.
- **ALG-13** Non-free code is forbidden, Blossom-V and commercial solvers such as Gurobi included.
- **ALG-14** A file ported from other code keeps the original copyright notices and cites its source.
- **ALG-15** How a commercial remesher works is unpublished: anything said of it is a hypothesis, not a reference.

## 2. Inputs, outputs and settings

### Input

- **ALG-16** The input is a triangle mesh; the engine is made for 10⁵ to 10⁷ triangles.
- **ALG-17** Open borders and separate pieces are accepted; pieces that go through one another are meshed one by one, not merged.
- **ALG-18** Vertices of open borders at the same place are welded, even where that gives an edge more than two faces.
- **ALG-19** Round an edge with more than two faces, those that go straight on from one another stay one sheet, and the others are taken apart along it.
- **ALG-20** A mesh with neither defect is left as it is, its numbering included.
- **ALG-21** After that, every stage demands an oriented surface with at most two faces per edge, checks it, and refuses anything else with the reason.

### Output

- **ALG-22** The output is manifold, all quads, with as few irregular vertices as the other requirements allow.
- **ALG-23** With it come the hard edges, the edges along each curve, the crease weights, the poles, the group of each face, and a report of what was let go and why.
- **ALG-24** The same input and settings give the same mesh to the byte, whatever the number of threads and whoever watches the run.

### What the user asks for

- **ALG-25** The density is one of three: a number of quads, an edge length, or a largest and a smallest quad, the number then being a result.
- **ALG-26** What is drawn on a model goes with the mesh, in `Guides`, never in the settings: painted density, curves, lines, groups of triangles, poles.
- **ALG-27** A pole placed by hand has valence 3 or 5; the quad mesh has a vertex of that valence there and places the others it needs freely.
- **ALG-28** The settings are the fields of `RemeshConfig`, written as text, one `key = value` a line; a file read back gives the same settings, a missing key keeps its default, and a mistake is told with its line.
- **ALG-29** With a Detail Size, the run is decided on the Forms of the input and laid on the input, as [docs/INSPECT.md](docs/INSPECT.md) says.
- **ALG-30** A preset is a named set of settings; the default is `organic` at 2000 quads.

| Setting | `organic` | `animation` | `hard-surface` |
|---|---|---|---|
| `method` | quad-layout | same | same |
| `alignment` | 0.05 | same | 0.02 |
| `singularity_reach` | 2 | 3 | 2 |
| `singularity_tolerance` | 1 | same | same |
| `edge_angle` | 30 | same | same |
| `crease_angle` | none | same | same |
| `adaptivity` | 0.5 | same | 0 |
| `quads_a_turn` | 12 | same | 0 |
| `quads_around` | 6 | same | 0 |
| `most_quads` | 200000 | same | same |
| `volume_fit`, `fitter` | 1, least-squares | same | same |
| `density_contrast` | 4 | same | same |
| `skip_pieces_under` | 0 | same | same |
| `close_loops`, `closing_work` | true, 0 | same | same |
| `merge_singularities` | false | same | same |
| `group_lines` | true | same | same |
| `quality`, `slow_work_limit`, `slow_time_limit` | standard, 15, 300 | same | same |
| `faces` | quads | same | same |
| `draft` | false | same | same |
| `seed` | 1 | same | same |
| `symmetry` | none | same | same |

- **ALG-31** An edge sharper than `crease_angle` must be followed; one sharper than `edge_angle` is followed where the map can keep it, and let go elsewhere.
- **ALG-32** `draft` gives a run that ends soon: the first layout is kept, or `integer-grid` takes over at once, and a locked curve let go is told in the report.

### Pieces

- **ALG-33** Each connected piece goes through the whole chain on its own, several at a time, the largest first, with its own fallback.
- **ALG-34** The number of quads is shared by area, weighted by the painted density.
- **ALG-35** A piece gets at least 1 quad if it is open, 6 if it is closed like a ball, 16 if it has a hole through it; the larger pieces give them up.
- **ALG-36** A closed piece thin all along, a ring or a wire, gets the quads it takes to have `quads_around` round it, at least 4, with edges no shorter than a sixteenth of the edge asked for; the other pieces keep half of the number.
- **ALG-37** A piece whose fair share is under `skip_pieces_under`, or with next to no area, is left out, and the report says so.
- **ALG-38** A piece among several that comes out with more than 1.5 times its share is done again on a finer work mesh.
- **ALG-39** A piece smaller than a quad that no chain meshes comes out as its bounding box, six quads, or one if it is flat.

### Chains

- **ALG-40** `quad-layout` is the default chain, the one described in section 3.
- **ALG-41** `integer-grid` is the fallback, with quads of one size: M1 to M3, a map rounded greedily on a grid twice as coarse then doubled, and the extraction of its grid.
- **ALG-42** `quad-layout` hands a piece over to it, and says why, when the map folds, a trace is lost, the layout is not made of rectangles, or it has at least 1000 rectangles and more than the quads asked for.
- **ALG-43** `instant-meshes` is the floor the other chains are measured against.
- **ALG-44** `triangles` gives triangles, described in [docs/TRIANGLES.md](docs/TRIANGLES.md).
- **ALG-45** A caller can inject a chain of its own.

## 3. Pipeline

```
 source ─► M1 work mesh, curvatures ─► M1 bis sizes ─► M2 cross field
   ─► M3 singularities ─► M4 seamless map ─► M5 T-mesh ─► M6 whole lengths
   ─► M7 quads ─► M9 relaxation ─► fitting ─► creases ─► n-gons
```

M8, the extraction of a grid, only exists in `integer-grid`.

### M0: Bench

- **ALG-46** `bench/` runs every tool on the same models and measures them all with `openclare measure`; [bench/README.md](bench/README.md) says how.

### M1: Preprocessing

- **ALG-47** The work mesh has 10 triangles per quad asked for, from 20,000 to 120,000, and at least 1500 for one piece among several.
- **ALG-48** An input much denser than that is first decimated by quadric error, then remeshed with even triangles.
- **ALG-164** A source of more than 240,000 triangles is kept at that number while it and its lines stay the same, and other sizes of work mesh are decimated from there, to the same mesh to the byte.
- **ALG-49** Borders, hard edges, curves and lines stay lines of edges of the work mesh, and their corners stay where they are.
- **ALG-50** An edge sharper than `edge_angle` is a hard edge only if it is still sharp at the size of a quad; the rest is grain.
- **ALG-51** A sliver, a triangle with an angle under 5°, is removed: a needle is collapsed, a cap over 150° is flipped or laid onto its long side.
- **ALG-52** A work mesh where more than one triangle in ten is a sliver, and more than 16 are, is left as it is.
- **ALG-53** Curvature is read at the scale of a quad, no larger than a tenth of the piece, with its directions and a confidence.
- **ALG-54** Where the quads asked for are smaller than its triangles, the work mesh is made again finer there, with at most twice the triangles.
- **ALG-55** A line is told by the position of its ends, since each piece and the cleaned mesh number their vertices anew.

### M1 bis: Sizing field

- **ALG-56** The sizing field is a factor per vertex of the work mesh on the edge asked for, 1 everywhere when nothing is asked for.
- **ALG-57** For a number of quads, the edge follows 1/√curvature by the share `adaptivity`, within a factor 3 either way, and no quad is more than 4 times smaller than the edge of quads of one size.
- **ALG-58** For a largest and a smallest quad, exactly `quads_a_turn` quads go round the circle the surface bends along, between the two bounds, and `adaptivity` is not read.
- **ALG-59** Above `most_quads`, every quad is made larger by as much as it takes, and the report says how many the shape called for.
- **ALG-60** Where fewer than `quads_around` quads would go round a thin part, they are made smaller there and larger elsewhere, for the same number.
- **ALG-61** A part more than 4 times wider than it is thick is a sheet, and asks for nothing.
- **ALG-62** The bound of a thin part is not smoothed away; the size grows again from it by half an edge per edge travelled.
- **ALG-63** Painted density is a weight per vertex of the input, from 0 to 1: a weight of 1 gets `density_contrast` times more quads per area than a weight of 0. For a number, the same weight everywhere changes nothing; between a largest and a smallest quad, a weight of 0 is the largest.
- **ALG-64** The size acts on both the unit of the map and the transport of the field, since only irregular vertices can change the density of a quad mesh.
- **ALG-65** `Analysis` tells, without remeshing, how many quads any pair of sizes makes, and proposes the sizes for a shape or for a number.

### M2: Cross field

- **ALG-66** The field is one cross per face, with its singularities at the vertices.
- **ALG-67** It is the smoothest field pulled towards the curvature directions with the weight `alignment`, times the anisotropy and the confidence, so that nothing is imposed where the shape has no direction.
- **ALG-68** One arm of the cross follows every hard edge, border, curve and line.
- **ALG-69** The indices of the singularities add up to 4χ, in quarter turns.

### M3: Singularities

- **ALG-70** A singularity of more than a quarter turn is split into simple ones where there is room.
- **ALG-71** Opposite singularities closer than `singularity_reach`, in local quad edges, are cancelled, the nearest first, if the field around them loses no more than `singularity_tolerance` of its energy.
- **ALG-72** The field is smoothed again only around the pair: elsewhere it stays the same.
- **ALG-73** A pair farther apart is cancelled only if the field is at least 6 times smoother without it and the shape calls for neither.
- **ALG-74** A pole placed by hand is never cancelled.
- **ALG-75** An acute corner between a drawn curve and a hard edge gets a quarter turn, so that quads hold both.

### M4: Seamless parametrization

- **ALG-76** The map gives each corner of each triangle coordinates that follow the field; across the cuts, the two sides differ by a quarter turn and a translation.
- **ALG-77** Every border, hard edge, curve and line stays on a grid line of the map.
- **ALG-78** The map has no folded triangle: where one folds, it is stiffened and the map is solved again.
- **ALG-79** A triangle of next to no area, or with two sides on one line, is not counted as a fold.
- **ALG-80** If the map still folds, lines are let go as "Guide curves" says.

### M5: T-mesh

- **ALG-81** From each singularity of index k, 4 − k traces leave along the grid lines of the map, the least advanced first, and stop on whatever is already there.
- **ALG-82** The traces cut the surface into patches with exactly four corners that cover it whole, checked by their area and by Euler's formula.
- **ALG-83** A piece with neither singularity nor line, a torus for instance, is cut from any one of its vertices.
- **ALG-84** A trace longer than 20 times the side of the map is given up, and the layout is refused.

#### Open borders

- **ALG-85** An open border, a hard edge, a curve or a line is a wall: a cut there from the start, on which traces stop from either side.
- **ALG-86** Where walls cut the surface round a vertex into sectors, a sector of k quarter turns sends out k − 1 traces.
- **ALG-87** A closed wall with no corner, the rim of a cylinder, gets one node to carry its arc.

### M6: Quantization

- **ALG-88** Every arc gets a whole length, and the opposite sides of every patch have the same sum.
- **ALG-89** The lengths stay near the real ones, one edge counting more on a short arc than on a long one.
- **ALG-90** The number of quads is within 2 % of the number asked for.
- **ALG-91** The lengths are searched by closed walks that lower the cost, in steps from 32 down to 1, from a slight preference per arc that `seed` draws.
- **ALG-92** The lengths are sound when the quad mesh they make is manifold, keeps the topology, has the singularities of the field and no other irregular vertex, and folds no patch between two walls; each defect gives an arc a length of at least 1, and the search runs again.
- **ALG-93** A singularity inside the surface has the valence its index asks for, 3 to 6; on a border any valence is allowed, and two corners of the border may merge.
- **ALG-94** No singularity is brought onto a drawn curve, which would break its edge loop.
- **ALG-95** Where the surface folds between 30° and 70°, the lengths pull a vertex onto the fold, the more so the sharper it is.

#### Closing loops

- **ALG-96** With `close_loops`, the lines of quads round a part are closed into rings where the plain lengths would wind them into helices.
- **ALG-97** Eight ways of finding the rings are tried, then rounds that hold those still open, and, where spirals remain, twelve other draws of the preference per arc.
- **ALG-163** For the plain lengths and the eight ways, the search for each closed walk starts over from every arc; for the other draws, it goes on from where the search before stopped, which takes a fraction of the work and may find other lengths.
- **ALG-98** Closed lengths are kept only if they make fewer spirals, stay within the budget, depart from the real lengths by at most 1.5 times the plain ones and 0.2 edge more, and take no vertex farther off the folds.
- **ALG-99** Where the mesh of the lengths kept folds, up to two other closed lengths, then the plain ones, are meshed too, and the one with the fewest folds is kept.
- **ALG-100** `closing_work` bounds the states a piece may scan, in millions; past it, the best lengths found are kept.
- **ALG-101** A host can ask a run to end soon with the best it has found.
- **ALG-165** A run that follows a draft of the same shape, with the same drawings and settings, takes up the T-mesh and the plain lengths the draft found; its mesh and what a host is told are the same as without. What a draft leaves serves one run, and none if anything asked differs.

#### Merging singularities

The option `merge_singularities`, off by default, lets singularities merge across a strip of no width:

- **ALG-102** Singularities of valences dᵢ may share a vertex inside the surface if its valence is 4 + Σ(dᵢ − 4), and that is 3, 4 or 5; on a border any valence will do.
- **ALG-103** Every other condition of ALG-92 still holds.
- **ALG-104** If nothing else is wrong and the Euler characteristic has changed, every merge is undone.

#### Slow quality

- **ALG-105** With `quality = slow`, an exact solver then chooses which rings to close together, in three rounds, on the pieces that still have spirals.
- **ALG-106** Its lengths are kept only on the terms of ALG-98, so the result never has more spirals than the engine's.
- **ALG-107** The core only knows the trait `RingSelector`; the solver, HiGHS, is in the crate `openclare-highs`, which the command line injects.
- **ALG-108** Each solve stops at `slow_work_limit`, in millions of simplex iterations times arcs, which does not depend on the load; `slow_time_limit`, in seconds, is only for safety, and where it stops a solve the result does depend on it.

#### Experiment options

Environment variables for the experiments of `docs/research`, not for users.

- **ALG-109** They are read once per quantization; a value that cannot be read is an error; with none set, the mesh is the engine's to the byte.
- **ALG-110** Any value turns a `NO_` switch on.

| Variable | Effect |
|---|---|
| `--no-close-loops`, a flag | no closing: the plain search alone |
| `OPENCLARE_CLOSE_WAYS=i,j,…` | only these ways of finding turns: way `m + 2j + 4i` starts from the shares {0.5} for `m = 0` or {0.2, 0.5, 0.8}, with the lean bound 0.05 for `j = 0` or 0.12, and the length bound 2 for `i = 0` or 6 sides |
| `OPENCLARE_NO_AIMED_REPAIR` | no walks aimed at each held turn still shifted after the repair |
| `OPENCLARE_NO_DEVIATION_CAP` | lengths closing loops kept however far from the real ones |
| `OPENCLARE_NO_DEVIATION_FLOOR` | the cap is 1.5 times the deviation of the plain search, without the 0.2 more |
| `OPENCLARE_NO_CUT_ROUNDS` | no rounds of closing by cuts after the ways |
| `OPENCLARE_NO_ACTIVE_SET` | the projection cuts the lengths it takes below their floor off afterwards, instead of holding them there and solving again |
| `OPENCLARE_ACTIVE_SET_FLOOR=s` | that floor is `s`, 0 to 1, times the real length of each arc, not nothing |
| `OPENCLARE_NO_FOLD_GUARD` | lengths closing loops may take the vertices farther off the folds than the plain search |
| `OPENCLARE_CORRIDORS` | on, not off: the turns kept are kept in their corridor, the room between singular nodes a strip needs to go that way round |
| `OPENCLARE_JITTER_SEED=n` | another draw of the preference per arc, added to that of `--seed`; 0 is the engine's |
| `OPENCLARE_EXTRA_DRAWS=n` | the number of other draws of ALG-97, 0 for none |
| `OPENCLARE_QUALITY=slow`, `OPENCLARE_SLOW_WORK_LIMIT=w` | read by `openclare remesh` as `--quality` and `--slow-work-limit`; the command line wins |
| `OPENCLARE_SLOW_LOG=<file>` | appends, after the number of the process, a line per `remesh` call, per solve of HiGHS, per try and round of the slow quality, per piece and per other draw |
| `OPENCLARE_DEBUG_TUBES`, `_TURNS`, `_REPAIR`, `_CORRIDORS`, `_WORK` | prints each way of the closing, its turns, the repair, the corridors, the work done |
| `OPENCLARE_DEBUG_LOST`, `_INDEX`, `_HIGHS` | prints the traces lost, the vertices whose index M3 and M4 count differently, the solves of HiGHS |
| `OPENCLARE_DEBUG_INDEX_PATCH=v:rings:path` | with `_INDEX`, writes the faces round vertex `v`, their sizes and the angles of the field, as an OBJ |
| `OPENCLARE_TRACE` | prints the energy of the field, round by round |

- **ALG-111** The files below are named after their T-mesh, `call-<arcs>-<patches>-<length>`: its numbers of arcs and rectangles, and the total length of its arcs in thousandths.
- **ALG-112** `OPENCLARE_EXPORT_TURNS=<dir>` writes, for each T-mesh, `call-<name>.json`, the lengths ranked first and what the engine knows of them; `call-<name>.txt`, those lengths as `OPENCLARE_LENGTHS` reads them; and, for each way, `call-<name>/way-<k>.json` and `call-<name>/way-<k>-helices.json`.
- **ALG-113** `OPENCLARE_LENGTHS=<dir>` reads `call-<name>.txt`, a first line with the scale, empty for that of the plain search, then a whole length per arc, taken in place of the whole closing; or `call-<name>/way-<k>-integer.txt`, a length per arc, in place of what way `k` finds, with no rounds of cuts after.
- **ALG-114** `OPENCLARE_AIMED=<dir>` reads `call-<name>/aimed-<k>.txt`: a first line with a length per arc for the search of way `k` to aim at, empty for that of the projection, and a second with the turns to close, by their `held_index`.
- **ALG-115** In these files lengths are in the order of the arcs, and a linear expression in the lengths is a list of `[arc, coefficient]`.

Fields of every JSON object, the T-mesh:

| Field | Content |
|---|---|
| `stations` | the balances, one expression per rectangle and pair of opposite sides |
| `arcs_at` | the middle of each arc |
| `nodes` | `at`; `kind`, among `singularity`, `corner`, `junction`; `vertex` of the work mesh, or -1; `halves`, the half-arcs leaving it; `angle`, the quarter turns round it, its index being 4 less that |
| `arcs` | `nodes`, `length`, `patches`, `border`, `feature`, `trace`, `span`; `sides`, the side of each patch it runs along, per half, -1 if none |
| `patches` | each rim from its first corner as `[half, side]` pairs, `null` for a patch that is not a rectangle |

Fields of `way-<k>.json`:

| Field | Content |
|---|---|
| `call`, `way`, `offsets`, `most_lean`, `longest` | the T-mesh, the way and its settings |
| `scale`, `quads`, `lengths`, `lower` | the whole lengths of the way, and the arcs held from vanishing |
| `spirals` | share of spiral loop edges, -1 where loops cannot be followed |
| `real` | the real lengths with the preference per arc, at scale 1 |
| `turns` | every turn found: `shift`, `along`; `around`, its length at the real lengths; `lean`, its real shift over that; `patch`, `side`, `offset`, where it starts; `at`, a place near it; `held`; `held_index`, its place among the turns held, or -1; `kept`, still held after the projection; `crossings`, as `[patch left, half-arc crossed, patch entered, how far along it]` |

`way-<k>-helices.json` lists every strip of quads those lengths make, up to 6 times the side of the mesh, with `shift`, `around`, `pitch`, its shift at the whole lengths, and `field`, its shift at the real lengths, scaled.

Fields of `call-<name>.json`:

| Field | Content |
|---|---|
| `call`, `scale`, `quads`, `lengths`, `lower`, `spirals` | the lengths ranked first, as above |
| `deviation`, `off_folds` | mean distance to the real lengths, in quad edges, and to the folds |
| `turns_held`, `from_selector`, `way`, `round` | where they come from, `null` for no way or round of cuts |
| `wanted`, `allowed`, `most_deviation`, `most_off_folds` | the bounds they were kept within, `null` where an experiment lifts one |
| `plain_quads`, `plain_scale`, `plain_deviation`, `plain_lengths`, `plain_lower` | the same for the plain search |
| `real`, `exact` | the real lengths with and without the preference per arc |
| `folds` | `[arc, share along it, sharpness]` |
| `reopen`, `unexplained`, `wrong_singularities` | what the quad mesh of these lengths breaks |
| `strips` | every strip of quads: `shift`, `around`, `pitch`, `field`; `conditions`, as `[expression, constant]`, each `expression · x + constant ≥ 0`, under which it stays the same walk |

- **ALG-116** The archived branches `rd-exact` and `maxclose-rd` write the same fields, fewer of them, with the files of a way straight in `<dir>`, numbered among the ways not skipped, and name `OPENCLARE_ACTIVE_SET_FLOOR` `OPENCLARE_ACTIVE_SET`.

### M7: Quad mesh

- **ALG-117** Each rectangle of the T-mesh becomes a grid of quads, as many a side as its whole lengths say.
- **ALG-118** The vertices are read in the seamless map, on the work mesh.
- **ALG-119** Where a length of 0 joins several points, the vertex goes to the one that ranks highest: a corner or a singularity on a line, a hard edge or a border, a corner of a drawn line, a drawn line, a singularity, any other point; between equals, the first corner or singularity, or the mean of the points.

### M9: Relaxation

- **ALG-120** Each vertex slides along the surface towards the rectangles nearest to its quads, with a quarter of plain smoothing to even out the sizes, in 60 passes.
- **ALG-121** It is then projected onto the nearest point of the source that faces the same way as the mesh there.
- **ALG-122** It ends no farther than half an edge from its start, and no move may flatten or turn over a quad.
- **ALG-123** A vertex on a border, hard edge, curve or line slides along it; a corner does not move.

### Fitting

- **ALG-124** With `volume_fit`, the vertices then leave the surface, along their normals, until as much of the mesh is above it as below, and the mesh keeps the volume of the shape; 0 leaves them on the surface.
- **ALG-125** A vertex moves at most a quarter of its shortest edge, or half of it with the fitter `limit-surface`; a face that folds or tilts more than 20° goes back; vertices on hard edges and borders do not move.
- **ALG-126** The fitter `limit-surface` fits the limit surface of the Catmull-Clark subdivision instead of the faces: the surface Blender's Subdivision Surface shows, two levels deep, with the creases of ALG-127 and ALG-128.
- **ALG-167** The full creases are then set before the fitting. The weights short of 1 are read once the mesh is fitted with those, then it is fitted again, from where it was, with them all. The creases are given with the mesh as they were fitted: the two are a pair.

### Creases

- **ALG-127** An edge of the result along a hard edge or a sharp curve has the crease weight 1.
- **ALG-168** With the fitter `limit-surface`, so has an edge along a line of edges (curve, border of materials) where the host found a hard edge by its angle, whatever that angle is. The host gives those edges apart from the curves; they change nothing else, and nothing with another fitter.
- **ALG-128** Elsewhere, an edge gets a weight where at least 60 % of the turn between its two faces happens close to it on the source: from 0 at 30° to 1 at 70°.

### Flat parts as n-gons

With `faces = ngons`, once the quads are made:

- **ALG-129** A flat part is what a walk reaches without crossing a crease of weight 1, all within 0.1 ‰ of the diagonal from one plane.
- **ALG-130** A flat part becomes one face if that face is convex, or if its subdivision, three levels deep and at the limit, folds no quad.
- **ALG-131** Otherwise its faces are merged two at a time, as long as ALG-130 holds for the two together.
- **ALG-132** Every edge of a merged face is a full crease.
- **ALG-133** No cut ends on a crease that bends, such as the rim of a round hole: the quads that touch it stay quads.
- **ALG-134** Nothing is merged across a curve or between two groups, and every vertex of an outline is kept.
- **ALG-135** Without curves, lines, poles or symmetry, a convex flat part in one group is taken out of the input before M1 and closed at the end by one face; if one cannot be closed, the run is done again with the whole input.

### Guide curves

- **ALG-136** A curve drawn on the shape becomes a line of edges of the result, through M1 to M9 like a hard edge.
- **ALG-137** A curve that passes a corner of the shape nearer than half an edge of the work mesh goes through it.
- **ALG-138** The edges along a guide curve are neither sharp nor creased; those along a curve marked `sharp` are both.
- **ALG-139** A curve is locked, unless it is marked `free`.
- **ALG-140** If a run lets go of a locked curve, the hard edges found by their angle give way to it: first within 2 quad edges of it, then all of them.
- **ALG-141** While a run lets go of a locked curve, or of a line asked for, the piece is also tried on work meshes with 1.15, 0.87 and 1.32 times the triangles, and the best run is kept.
- **ALG-161** The layouts of the tries a run may come to are made beside it, on half of the threads at most; it takes them in its own order, so that neither the mesh nor what a host is told depends on the number of threads.
- **ALG-162** A try that would come out as one before that let go of a line is not made again to the end: with the same field on the same work mesh it is not finished, and with its curves let go round acute corners where there is none it is neither laid out nor told.
- **ALG-142** If nothing holds a locked curve, the run fails and names the curve, except in a draft.
- **ALG-143** Free curves are let go before hard edges, near the folds of the map first, then whole; the field still follows them, and the report says which and why.
- **ALG-144** Where two hard edges, or two drawn curves, meet at less than 50°, they are let go within 1.5 quad edges of their tip.

### Groups

- **ALG-145** With `group_lines`, the border between two groups of triangles, such as two materials, is a line to follow, let go like a free curve. Without it, nothing is followed there.
- **ALG-146** Each face of the result has the group of the triangle of the input under its middle, whatever the method, and on both sides of a plane of symmetry.

### Symmetry

- **ALG-147** The plane of symmetry goes through the origin, across x, y or z; the input must be the same on both sides to within 2 % of its diagonal.
- **ALG-148** The plane is drawn into the input as a line that is held, the whole model is meshed, then its positive side is kept and mirrored.
- **ALG-149** The report counts the vertices put on the plane from farther than 0.6 of a quad edge.

## 4. Architecture

- **ALG-150** Each stage is a trait with a factory, so that one can be replaced without touching the others; a trait is written with its first implementation, not before.
- **ALG-151** The core is Rust and has no heavy dependency; what needs one goes in a crate of its own.
- **ALG-152** Only `linalg.rs` names `faer`, the sparse solver.
- **ALG-153** Meshes are flat arrays, the inputs are borrowed, and what is kept from one run for the next changes no mesh.
- **ALG-154** An error is a value, never a stop of the program.
- **ALG-155** `OPENCLARE_THREADS` bounds the threads of the work the engine shares out itself (pieces, tries made ahead, baked texels), by default as many as the machine has; `RAYON_NUM_THREADS` bounds those of the shared pool of its parallel maps. Both are set aside by a limit of the host (ALG-166).
- **ALG-166** A host can bound the threads (`openclare_set_threads`, in the add-on the preference *Threads*), for every computation begun from then on: with a limit of n, no more than the machine has, a computation has at most n threads at work, the thread that asked for it waiting while the others work; a thread of the pool looking for work may still show as running for an instant. 0 takes the limit away. A limit changed while a computation runs may hold from its next stage on. The limit wins over `OPENCLARE_THREADS`. The tries made ahead (ALG-161) are within the limit: the pool of the parallel maps is that much smaller while they are made. No result changes. Two computations run at the same time add the work of their own threads.

### C interface

- **ALG-156** The crate `openclare-capi` is a thin layer over the core, which knows nothing of it.
- **ALG-157** It reads the arrays of the host where they are, laid out as Blender keeps a mesh, without copying them on the host's side.
- **ALG-158** The settings travel as the name of a preset and lines of text, so a new setting does not change the interface.
- **ALG-159** A panic of the engine comes back as an error of the result.
- **ALG-160** A host can follow a run, stage by stage and shape by shape, and stop it.

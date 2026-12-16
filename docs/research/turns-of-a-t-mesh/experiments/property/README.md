# Property tests: T-meshes that do not come from the engine

> The paper this page names (`../../paper.tex`) was withdrawn on 2026-12-16, to be written again from the
> Lean sources; its last text is in the git history, at commit `954cce7`.

The measured statements of the turns paper (`../../paper.tex`) and the exact checks of
`../../lean/Check/Main.lean` have so far run on one kind of data: the T-meshes the engine
exports. The scripts here make T-meshes without the engine, write them in the engine's export
format, and let the same Lean oracle check the papers' definitions on them, exactly; then they
compute the topology the paper assumes and check each statement on it; then they look for
conflicts and read their certificates. A statement that holds on thousands of random surfaces
is corroborated, not proved; one that fails is refuted, and the instance is kept (DT-178).

## What an instance is

1. **A polygon mesh of a closed surface** (`quadmesh.py`): a grid glued into a torus, a cube,
   the surface of a box (a sphere with a tube between two caps), the convex hull of random
   points on a sphere, or its dual; then a few random moves that replace two adjacent quads
   by a triangle and a pentagon.
2. **One step of Catmull–Clark**: an all-quad mesh whose irregular vertices are the centres of
   the faces that are not quads and the vertices whose degree is not four (the triangle and
   pentagon of a move give two 3–5 pairs).
3. **The motorcycle graph** (`tracing.py`, after Eppstein et al. 2008): a trace leaves every
   irregular vertex along each of its edges, goes straight on, and stops at the first vertex
   that is irregular or already traced; the regions are the rectangles of the T-mesh, in the
   engine's conventions (nodes with their half-arcs counter-clockwise, half `2a` from the first
   node with its patch on the left, rims from the first corner with sides 0 to 3). A region
   that is not a rectangle makes the instance unusable, and the summary counts it.
4. **Traced again at random lengths**: on the symmetric grids of the subdivision, traces
   collide head-on at the same vertices and the feet of the arcs (Lemma "Combs") are seldom
   defined. The quad mesh of that first T-mesh at random whole balanced lengths (`grid.py`)
   is traced again: its traces meet at generic places.
5. **Lengths** (`walks.py`): the quad mesh's own, plus random strips of quads and random
   vectors of the lattice of balanced lengths (the null space of the balances), for the whole
   lengths; the same in eighths for the real lengths, which are then exact in floating point.
6. **Turns and strips** (`walks.py`, `go_round` and `shift_along` of
   `crates/openclare/src/quantization/tubes.rs` ported line by line in exact arithmetic): the
   turns walked at the real lengths from the middle of every side, held as the engine holds
   them, and every strip of quads of the whole lengths.
7. **The export** (`export.py`): `call-<name>/way-0.json` and `way-0-helices.json`, read by
   `Check/convert.py` and `Check/Main.lean` as the engine's own.

## Surfaces with borders: the double

The Lean model and the steps above need a closed surface. A surface with borders is tested
through its double: two mirror copies glued along the borders, a closed quad mesh with an
involution, the mirror, that fixes the border. The engine cuts along an open border from the
start and stops its traces there (`ALGORITHM.md`, "Open borders"); on the double that is the
motorcycle graph with the border traced in advance.

1. **The open families** (`quadmesh.py`): a grid as a disc or as a tube (two border circles),
   the cube without a face, and the convex hull of random points with the faces round 1 to 3
   vertices removed, the holes not touching; the moves on interior edges only. Catmull–Clark
   subdivides the border with the rest: a border vertex with `a` quads has the angle `a π/2`
   (1 at a corner of the disc, 2 on a straight border).
2. **The double** (`quadmesh.double`): the second copy with every face reversed, one vertex for
   each border vertex, so a border vertex of angle `a π/2` has valence `2a`. χ doubles: a disc
   doubles into a sphere, a tube into a torus, a sphere with `b` holes into genus `b − 1`. The
   second copy is numbered as the first (border vertices first), so that the ties of the
   motorcycle graph, settled by the order of the traces, go the same way in both.
3. **The border traced in advance** (`tracing.py`): the border edges are trail edges from the
   start (the marker `BORDER`) and their vertices occupied, so a trace that reaches the border
   stops there; a border vertex of valence `2a ≠ 4` starts traces as any singular vertex does.
   The mirror must induce an involution of the nodes, arcs and patches (`mirrored`), reversing
   orientation; an instance without one is rejected as "not symmetric".
4. **Symmetric lengths** (`generate.py`): `ℓ + ℓ ∘ mirror`, for the whole and the real lengths.
   The quad mesh at these whole lengths inherits the mirror (`grid.coarse_double`: from the
   points of the arcs, face by face, then checked), the edges it fixes are the new border,
   and it is traced again with that border.
5. **`call-<name>/double.json`**: the border components of the open mesh in the numbering of
   the traced double (the first copy on their left), with the angle `a` of each vertex; the
   mirror on vertices, nodes, arcs and patches; the border arcs and nodes; the genus; whether
   the whole and real lengths are symmetric. `way-0.json` is the double as a closed T-mesh.

```sh
python3 docs/research/turns-of-a-t-mesh/experiments/property/generate.py --count 50 --seed 1 --borders
```

writes them to `scratch/data-package/property/double-seed-1`. The checks that read the border
through the mirror are not written yet.

## Running it

```sh
python3 docs/research/turns-of-a-t-mesh/experiments/property/generate.py --count 50 --seed 1
python3 docs/research/turns-of-a-t-mesh/lean/Check/check_exports.py \
    scratch/data-package/property/seed-1 scratch/data-package/property/seed-1/lean-check --jobs 2
python3 docs/research/turns-of-a-t-mesh/experiments/property/properties.py --count 50 --seed 1 --pairs 60
python3 docs/research/turns-of-a-t-mesh/experiments/property/certificates.py --count 50 --seed 1
```

The same four run in CI (`.github/workflows/lean.yml`) on 20 instances of seed 1 whenever
the Lean folder or this one changes; a statement that fails there fails the build. The
first takes seconds and writes `summary.json` (families, seeds, genus, sizes, turns shifted,
rejections) beside the instances; the second needs the Lean project built (`make proofs
NOTE=turns-of-a-t-mesh` once) and takes about three seconds per instance; the last two read
nothing from the export and make the same instances again from the seed, in under a minute.
What `Main.lean` checks on each instance: the `TMesh` hypotheses, `NoArcAcross` and
`Oriented`; the balances; every shift form against the paper's definition, coefficient by
coefficient modulo the balances; the corridors and the walk coming back at `offset + shift` at
the walked, real and whole lengths, from every half-integer station; on spheres the words of
the turns, their holonomy and the Fox–Burgers sum; and, from the definitions of `Grid.lean`
(DT-134), the quad mesh at the whole lengths, its Euler characteristic, the valences of its
vertices, one round of the walk from every station as a closed curve of the fine grid, and on
every simple curve the regions it cuts with Lemma "Gauss–Bonnet for turns" on each; the
2-colouring of the quad graph (the constants `κ` found by propagation, `IsColouring` decided; a
sphere must be bipartite, which `SphereGrid.lean` proves, so the decision checks the program) and, where it holds, `Turn.length ≡ Turn.shift (mod 2)` for every
turn with a half-integer station in its corridor (DT-173); from `Border.lean`, the chart along
the border of every round and round every vertex of the quad graph. The Python of `grid.py` is then a
second, independent computation of the same objects. Both count the edges of the grid as
classes of midpoints, not as pairs of vertices: `GridEuler.lean` found that two edges may join
one pair at small lengths (the square torus of one patch at length 1), which both programs had
missed; `grid.py` asserts there is none where it still keys the regions by pairs. `lake build check`
compiles the program; `check_exports.py` runs the binary when it is there.

## Seed 1, 50 instances, the Lean oracle (2026-10-29)

35 spheres (cubes, boxes, hulls and duals) and 15 tori, 6 to 61 patches, 0 rejected: 50
passed, 0 failed (`results/seed-1.json`, the summary and the counts of the check). 4,898 turns,
296 of them shifted at the real lengths; 2,657 strips of the whole lengths, 137 shifted; 15,572
half-integer stations walked. On the spheres the Fox–Burgers formula held on every turn and
the recursion of the words found its convention (`G_f` the jump towards the root, children
reversed, rotation first) on all 35.

The development of every turn in the plane (`Holonomy.lean`, DT-134; 2026-10-30): on all
4,898 turns it is the translation by −α e₁ + shift e₂ (the theorem `Turn.development_eq`,
evaluated), and on the 3,865 turns of the 34 spheres with words the holonomy `Fox.hol` of the
word of `develop.py` is its inverse turned by the chart: two independent computations agree.

The regions as cut discs (`CutDisc.lean`, DT-134; 2026-10-30): on the 35 spheres, for both
regions of every simple curve, the program builds a dual spanning tree of the fine faces, checks
that the cut edges form a forest whose trees each touch the border once (the combinatorial
form of "the region is a disc"), develops the region along the tree, reads the cone points in
the order of first visit with their positions, and checks that the composite of their
rotations is the development of the turn and that the Burgers sum is its translation: 1,852
regions, all discs, all equal; on the 1,488 with a word from `develop.py` the two agree.

The chart along the border of a round (`Border.lean`, DT-134; 2026-10-30): on all 19,584
rounds the steps start at the points of the round, and the holonomy of the border, the chart
continued from face to face through the region on its left, is the development of the turn
(`borderHolonomy_round`, evaluated): 17,296 rings, 902 rounds whose closing segment has the
region inside the rectangle of the first side, 1,386 with it outside and every node of that
side met by four faces, the hypothesis of the theorem, and none outside with an irregular
node on that side, so the data do not test whether the hypothesis is needed. At
the 21,593 vertices of the quad graph the walk round each meets the valence of the union-find
and its holonomy is `R^{4−k}` about it (`holonomyAround_eq`), and the 86,092 points it meets
are in its class (`aroundStep_same`). The dual trees of the regions above now carry their
charts by the library's `crossEdge`, and every crossing takes an edge to the points glued to it.

The jumps across the cuts of a region (`Region.lean`, DT-134; 2026-10-30): on the 1,852
regions of the 35 spheres, each walked with the region on its left (the curve walked back for
the region on its right), the border is crossed face by face from the root face back to it,
the faces chained as `borderCrossings_chain` states and every face in the region. Of its
124,632 crossings, 111,168 cross the dual tree, every one with the charts agreeing
(`M g ∘ C = M f`, the hypothesis of `borderHolonomy_cuts`), and 13,464 cross the cuts; in every
region the composite of the jumps across the cuts, in border order, equals the holonomy of the
border and the development of the turn (`borderHolonomy_cuts` with `borderHolonomy_round`,
evaluated). The border turns round its own vertices only, so the cuts it crosses are the cuts
with an end on the curve, each once: 13,464 of the 1,889,092 cuts of the regions.

The forest of cuts of a region (`CutForest.lean`, DT-134; 2026-10-30): on the same 1,852
regions the program builds the forest of cuts from the cut crossings of the border, finding
below each cut the cuts the library's walk clockwise round its far end crosses
(`aroundVertexF`). In every region the forest hangs (`hangs`, decided), its cone points in
preorder, restricted to `k ≠ 4`, are the word of the walk round the cut trees, rotation by
rotation and position by position, its nodes are the interior vertices, and the composite of
its cone rotations is the development of the turn (`development_eq_cones`, evaluated). The
forests have 1,889,092 nodes, 17,289 of them with `k ≠ 4`, are at most 129 deep, and none is
empty.

On the quad meshes at the whole lengths (DT-134, DT-173; 2026-10-30, the compiled program): χ = 2
on the 35 spheres and 0 on the 15 tori, equal to the Euler characteristic of the mesh the
instances were made from; all 35 spheres bipartite and 7 of the 15 tori; on the 42 bipartite
instances `length − shift` even for 4,388 of 4,388 turns, on the 8 others odd for 345 of 510;
19,584 rounds of the walk, 2,927 regions of simple curves all with ∑ (4 − k) = 4χ, no curve
edge off the grid.

The doubles of seed 1 (`--borders`, 2026-11-01; `results/double-seed-1.json`): 53 drawn, 3
rejected, all tubes whose region lies on both sides of a trace edge, none for want of symmetry.
The 50 made are 13 caps, 9 discs, 6 tubes and 22 holed hulls (12 with one hole, 8 with two, 2
with three); 34 doubles are spheres, 14 tori and 2 of genus two, with 34, 14 and 2 instances of
1, 2 and 3 border components; 498 border nodes, 2 to 184 patches, the lengths symmetric on all
50. The quad meshes at the whole lengths are about ten times those of the closed run (226,964
quads against 21,523). The Lean oracle first passed 38 and failed 12: χ, the balances, the shift
forms modulo the balances, the walks, Gauss–Bonnet on 9,386 regions, the cut discs,
`Border.lean`, the parity (all 50 bipartite) and Fox–Burgers on the 34 spheres held everywhere;
the failures were the hypotheses of `Region.lean` and `CutForest.lean` (charts agreeing across
the dual tree, the forest hanging from the region), short in 17 and 860 of 6,082 regions. The
12, the 9 discs and 3 caps, have cone points of valence 2: border corners of angle π/2 in the
discs, interior vertices of the open mesh and their mirror images in the caps. The two faces at
such a vertex share two edges; where the breadth-first dual tree took one and left the other a
cut, the program, reading the tree by pairs of faces, took the cut crossing for a tree crossing
and the forest missed the vertex. In the closed run both edges were cuts in all 56 regions with
such a vertex inside, by the order of the search alone. The predicate `tree` of `Region.lean`
and `CutForest.lean` now reads the whole crossing, faces and change of chart, and the 12 pass
every check (2026-11-03): 2,066 of 2,066 regions with the charts agreeing across the dual tree
and the forest hanging, its cone points the word of first visits, their composite the
development. The closed run passes as before, with the same counts. The 38 others are not re-run
yet.

## The property tests (`properties.py`, milestone 2)

The topology the paper assumes is computed here instead (`grid.py`, `topology.py`): the quad
mesh at the whole lengths, refined by two so that the dual line of a strip and the sides of the
rectangles are both paths of it; the closed curve of every strip (the walk, then the closing
segment along the first side); the regions it cuts and their Euler characteristic; the cone
points strictly inside; the 2-colouring of the quad graph; the developed positions of the cone
points as linear forms in the lengths, along one chart, or along a path of faces inside a
region; the feet of the arcs; the traces that stop on a trace of their own vertex. Each
statement is then checked, exactly, on every object its hypothesis fits:

| Statement (paper) | Checked on | Seed 1 |
|---|---|---|
| Gauss–Bonnet, Lemma 1 (and the borders lemma at Θ = 0) | every region of every simple strip: Σ (4 − k) = 4 χ | 3,833 of 3,833 |
| One self-crossing, Lemma 2 | spheres: regions (3, 3, 2) or (2, 2, 4) by where the crossing is | 42 of 42 |
| Parity on a sphere, and rings even | every strip of a sphere | 1,450 of 1,450; 1,410 of 1,410 |
| Parity on any surface | every strip where the quad graph is bipartite; two strips bounding an annulus | 2,027 of 2,027; 1,960 of 1,960 |
| Same shift across an annulus without cone point, Prop. 2 (c) | pairs of disjoint simple strips | 898 of 898 |
| Checkerboard rule | pairs bounding an annulus on a sphere | 1,960 of 1,960 |
| Dislocation (i) | annuli holding exactly a 3–5 pair, the pair developed inside the annulus | 5 of 5 |
| Burgers pairing | spheres without valence 4k: full rank of the cone positions on the balanced lengths | 35 of 35; tori: 11 of 15 (a period is expected there) |
| Combs: the feet | arcs whose two feet exist | 850 of 3,009 |
| A separatrix that winds | a strip beside the trace with the shift δ | 0 of 25 found |

The two last lines are counts, not verdicts. The feet are undefined on two arcs in three: two
traces often stop on the same vertex from opposite sides, which the lemma's hypothesis excludes
(the paper's own export has about forty such arcs). The strip beside a winding separatrix was
never the turn of the statement here; whether the loop of the statement is freely homotopic to
a turn at all is not checked, and that is the hypothesis to compute next (word reduction,
DT-139). `results/properties-seed-1.json` keeps the first failures of each statement.

## The Lean cores (milestone 3)

Seven statements proved on paper only had their algebraic core checked in Lean after the first
version of the paper, and the parity on any surface its homomorphism: `lean/README.md` maps
them (`Consequences.lean`, `Periods.lean`, `Gadget.lean`, `AnySurface.lean`).

## The certificates (`certificates.py`, milestone 4)

On each instance, with the bound `ℓ ≥ 1` on every arc, the strips of the whole lengths and the
turns walked at the real lengths with a non-zero shift form are the set `H`; the exact
machinery of `Check/certify.py` finds up to six cores (irreducible infeasible sets) per instance
and for each an exact Farkas certificate. Then, with the certificate scaled to whole numbers:
does every arc of its support have two feet of odd valence (the hypothesis of Proposition
"Certificates are sums of combs"), and is its odd part a cycle of the graph of feet, as the
paper observed on the 25 certificates of the body? When it is not, could any representative
modulo the balances be one: modulo 2, a question of linear algebra over GF(2), a necessary
condition.

Seed 1: 9 instances have conflicts (3 spheres, 6 tori), 50 cores of 1 to 3 turns, 50 exact
certificates. 17 meet the hypothesis; the odd part is a cycle for 4 of them and not for 13, of
which 6 on spheres (boxes with a tube), and for none of the 13 could any representative be one
even modulo 2. The observation of the body is not general: the typical certificate is a single
arc `ℓ_a` between two distinct feet of valence 3 and 5, the shift of a turn being the offset of
the pair (`results/certificates-seed-1.json`, the exports with the bound under
`scratch/data-package/property/bound-1-seed-1/`).

## Not yet here

Borders read through the mirror (collars, the border term of the Burgers sum), the free
homotopy of the winding separatrix, and the parity of a turn complete on the combinatorial T-mesh (DT-173).

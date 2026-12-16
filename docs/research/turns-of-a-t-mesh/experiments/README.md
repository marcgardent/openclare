# Experiments of "Turns of a T-mesh": the measured statements

> The paper this page names (`../paper.tex`) was withdrawn on 2026-12-16, to be written again from the
> Lean sources; its last text is in the git history, at commit `954cce7`.

Scripts that make again every measured statement of the paper (`../paper.tex`) that comes from the
export of the male body: its paragraph "Data", the paragraphs "On the male body" of Sections "Turns
and singularities", "Conflicts between turns", "Any combination of turns" and "Combs", Tables
`tab:iis`, `tab:pairs` and `tab:forced`, and the numbers of Section "Whole lengths and size". The same export is the system of
Section "An exact look at the closing system" of the closing-loops paper, whose scripts
(`../../closing-loops/experiments/exact/`) read it with the module here.

> The paper's numbers are made on the engine of v0.7.0 as published (`e13fadb`, the `as-is`
> export of `export.py`, `NIGHT.md`), asked for 10,590 quads; the summaries are in `results/`.
> The scripts were first checked on 2026-10-28 against the drafts' old export (`male6`, below,
> "Checked"); those runs are not kept.

Every script runs from the root of a clone and takes an export directory as its first argument
(default `scratch/data-package/turns-of-a-t-mesh/male-body`, which `export.py` makes). An export
is what the engine writes with `OPENCLARE_EXPORT_TURNS=<dir>` (ALGORITHM.md, M6, "Experiment
options"); the drafts' old export (`male6`), with its way files directly in the directory, is
read too. `--ways 0,2` keeps some ways, `--call` picks the T-mesh of a model in several pieces
(by default the one with the most arcs), `--out` takes the raw output (default
`scratch/data-package/turns-of-a-t-mesh/<group>/`, not committed), `--summary` the summary (default
`results/<group>.json`, committed after the night). Every summary records the SHA-256 of the way
files read, the export's `record.json` (engine commit and build, options, source MD5), the machine
and its load, and the versions of SciPy and HiGHS with the number of HiGHS threads.

**Threads.** HiGHS runs through SciPy (`scipy.optimize.milp` and `linprog`), with its option
`threads` set to 1 (`HIGHS_THREADS=<n>` for another number, as lab sets it to the thread setting;
SciPy passes the option on as it is),
and NumPy's linear algebra on one thread. `--jobs N` (where a script has it) runs N ways or
families at a time, each in a process of its own. A time limit stops a solve at the same point
only on the same machine under the same load: the long runs are for an idle machine (DT-090).

## The statements and their commands

| Statement | Command (`B=docs/research/turns-of-a-t-mesh/experiments`) | Output |
|---|---|---|
| The export itself (the published engine; `--engine before-cuts` only for the aside) | `python3 $B/export.py --openclare <binary> --commit <hash>` | `<out>/export/`, `mesh.obj`, `measure.json`, `record.json` |
| "Data": 254 singular vertices (131, 123), 1,342 nodes, 2,146 arcs, 806 patches, 1,612 balances; 1,708 turns, 1,020 held; 36 to 197 bounds; 10,484 quads (from the export's record); Table `tab:forced`, columns "turns" and "left shifted by the engine"; the bidirected graph of the balances, its rank and the dimension 534 | `python3 $B/census.py <export>` | `results/census.json` |
| Section "Turns and singularities", "On the male body": the crossing maps give the shift of all 1,708 turns; 1,656 sides of the 828 simple turns, 4 to 250 singular vertices, the Burgers sum in the order of first visit, the order of last visit holding on 5 of 184 discs of way 2; the checkerboard rule on the discs and on the 39,617 annuli, of index 0; the 394 pairs with no singular vertex between them; the 48 annuli with one 3–5 pair, never on one trace; parity on all turns and on the 1,794 ways round of the strips; turns crossing themselves once (160 and 10), 710 more often, up to 244 times, 416 of the 1,020 held turns simple | `python3 $B/holonomy.py <export> --jobs 4` | `results/holonomy.json` |
| Table `tab:iis` (41 sets, multipliers, bounded arcs, exact check, irreducibility in whole lengths); turn 54 of way 0 not closable alone in ways 0, 1, 2, 5, 7, its form −(ℓ1892 + ℓ1908) and arc 1908 0.089 long; turn 46 of way 2 in ways 2, 3, 6, 7, ℓ1006 + ℓ1017 + ℓ1042, arc 1006 0.264 long; the sets of three (row 20); "every set found is infeasible in real numbers" | `python3 $B/conflicts.py <export>` | `results/conflicts.json`, `<out>/claims.json` |
| The certificates of `tab:iis` and τ_P(H) checked by Lean | `python3 docs/research/turns-of-a-t-mesh/lean/Check/certify.py <export>/export/call-*/way-[0-9].json --claims scratch/data-package/turns-of-a-t-mesh/conflicts/claims.json --out <export>/export/certificates.json`, then `make lean-check EXPORT=<export>/export` | Lean's report (`Check/README` of `../lean`) |
| Table `tab:pairs` (the 17 pairs, rows 3 to 19 of `tab:iis`: windings, staircases, mechanisms); "A separatrix that winds" (turn 54 of way 0, separatrix 938 of vertex 239, 6.762 long, δ = ℓ1891 + ℓ1892, 0.287, ℓ1891 ≡ ℓ1908; none for turn 46 of way 2); "Larger conflicts": the 3–5 pairs of rows 22, 23, 28 and 30 | `python3 $B/pairs.py <export>` (after `conflicts.py`) | `results/pairs.json` |
| Section "Conflicts between turns": the homotopies of Propositions "Exchanging two vertices" and "A separatrix that winds", and of the dislocation of row 14, checked by conjugacy in the free group (table below) | `python3 $B/conjugacy.py <export>` (after `pairs.py`) | `results/conjugacy.json` |
| Section "Combs", the paragraph after Lemma "Combs" and the one after Proposition "Certificates are sums of combs": Lemma "Combs" on 2,090 of the 2,146 arcs; its hypothesis failing on the 76 arcs with more than one perpendicular trace, none on a separatrix connection, 16 whose two feet coincide; 711 arcs with feet of valences three and five, 1,244 with two distinct feet of equal odd valence | `python3 $B/combs.py <export>` (after `conflicts.py`) | `results/combs.json` |
| Section "Combs", Proposition "Feet modulo 2" and "On the male body": every node met by exactly two traces but 20 of valence four, joined in pairs by 10 traces, no trace ending at a singular vertex; at the 254 singular vertices, `χ_v` the coboundary of `g_v` modulo 2 on every arc, every balance even at `χ_v`, the half-sum of the balances odd exactly at the vertices of odd valence; every shift of the 1,708 turns even at every `χ_v`; the odd parts of the 68 certificates of `../lean/Check/certificates/male-body.json` (34 distinct, scaled to whole multipliers) with an even number of feet at every singular vertex | `python3 -I $B/parity.py <export>` | `results/parity.json` |
| Section "Any combination of turns", "On the male body": every turn a word and its translation by Proposition "Fox–Burgers formula" (1,708 turns); Corollary "Checkerboard rule for any combination" on all turns and on the 41 sets of `tab:iis`; no relation of windings that the translations break; Section "Open problems and limitations": the twisted homology of dimension 504, the pairing of rank 504, kernel 0 | `python3 $B/fox.py <export> --relations 2` (after `conflicts.py`) | `results/fox.json` |
| Section "Open problems and limitations", the question of local dislocations: read strictly, 15 of the 41 sets separated, each at exact balanced lengths; the certificate of turn 54 of way 0 the winding separatrix ℓ1873 | `python3 $B/strict.py <export>` (after `conflicts.py`) | `results/strict.json` |
| Section "Whole lengths and size": dimension 534, one row of greatest common divisor 2; lattices of dimension 334 to 480 with the held turns, Euclid's steps in ways 1, 3, 4, 5, 6 and 7 | `python3 $B/lattice.py <export> --seconds 600` | `results/lattice.json` |
| Table `tab:forced`, columns "bounds", "bounds, cap", "cap, size, whole"; "exactly 1, 5, 3, 12, 5, 30, 8 and 37"; in way 3 twelve turns with ten of 21 cores disjoint; 1,166 and 1,208 s for ways 5 and 7; exactly 1 in way 0 and 3 in way 2 with the cap and the window, and the whole lengths that show it (10,730 and 10,435 quads); ways 3 and 4: 12 and 6 in real lengths, at least 13 and 7 in whole; the optimum 3 for way 2 keeping open every arc the engine keeps open | `python3 $B/forced.py <export> --whole-lower --jobs 4`; `python3 $B/forced.py <export> --ways 2 --families held --sound --summary $B/results/forced-sound.json` | `results/forced.json`, `results/forced-sound.json`, whole lengths under `<out>` |
| Section "Choosing the turns" (#216): Proposition "What dislocations between parallel turns encode", (ii) on K4, the prism, the cube and the pentagonal prism (orientations, implication classes, one chain), the reduction's instance checked exactly on them, and the graphs of conflicts of turns on 60 random spheres (no T-mesh of the male body read) | `python3 -I $B/gadget.py --count 60 --seed 1 --families box:2:2:6:2,box:3:3:8:3,box:3:3:10:6,box:4:4:10:8,box:3:3:12:10,cube:6,hull:12,dual:12` | `results/gadget.json` |
| Table `tab:forced`, the columns of P_valid ("chains", "chains, cap", "cap, size, whole"); the abstract's and the introduction's "none to 33"; Paper A, "exactly 0, 3, 1, 11, 5, 26, 7 and 33"; the engine's lengths in P_valid in every way | `python3 $B/forced.py <export> --steps bounds --valid --summary $B/results/forced-valid-bounds.json`; `python3 $B/forced.py <export> --valid --whole-lower --summary $B/results/forced-valid.json` | `results/forced-valid-bounds.json`, `results/forced-valid.json` (table below) |
| Paper A, Section "An exact look", and the rounding gap 0.399 / 0.536 quoted in "Whole lengths and size" | `../../closing-loops/experiments/exact/README.md` | |

**Batches.** The long scripts that loop over independent ways, families or rows (`lattice.py`,
`forced.py`, `holonomy.py`, `strict.py`, `conjugacy.py`, `certify.py`) run as batches of lab
(`lab/SPEC.md`, section 6b): one job per unit, each writing its summary with `--summary
{out}/<group>.json`. The batch's report, `merge.py <records.json> --file <group>.json --mode
concat|holonomy|conjugacy|certify`, makes again from the cells the summary of `results/` the script
writes unsplit (`complete` false, and `missing`, when a cell is not ok), with `merged_from` the
cells it was made of.

## What each script does

- `tmesh.py` (a module): finds the way files of an export, reads a way (extending `Way` of
  `../lean/Check/certify.py`, whose exact arithmetic it uses: rows of the balances, Farkas
  certificates, whole lengths checked), its matrices, number of quads, deviation, strips, and the
  linear and integer programs every script poses; the record of a summary.
- `geometry.py` (a module): the geometry of the turns on the T-mesh the export carries: patch
  frames, crossing maps, turns as curves (chords of the unit square per patch), the regions they
  cut, development along a spanning tree of cells, the contour order of a disc, monotone paths of
  arcs, winding numbers of a weighted cycle.
- `integer.py` (a module): the lattice of whole solutions by exact elimination (Euclid's
  algorithm where no coefficient is a unit), and LLL with Babai's nearest plane.
- `export.py`: one run of the engine with the export on. By default the engine as published
  (`as-is`), on which the papers' numbers are made. `--engine before-cuts` sets the experiment
  options that switch off the stages the engine of the drafts' first export did not have (no
  constraint rounds, no active set, no floor of the cap, no fold guard, no other draws): an aside,
  to compare with that export, whose summaries stay in `scratch/` (`NIGHT.md`, stage 5).
- `census.py`: counts. The rank of the balances is computed (dense, floating point) and the graph
  facts (each arc in two balances with ±1, components, an unbalanced cycle) by a signed search.
- `holonomy.py`: for every turn of every way, the composed crossing maps (a translation; the
  exported shift modulo the balances, for each sign convention), the parity, the self-crossings
  and regions of its curve; for each disc of a simple turn, the Burgers sum in the order of first
  and of last visit (the convention of the paper and any convention), the checkerboard rule; then
  the pairs of simple turns: annuli (index, checkerboard), pairs splitting the singular vertices
  alike (handed shifts equal), annuli with one 3–5 pair (identity (i), straight chains,
  staircases). Identities modulo the balances are tested on a basis of the balanced lengths
  (floating point); the counts are summed over the ways, with repeats, as the paper's. The pairs
  are selected as the scripts of the first version selected them.
- `conflicts.py`: per way, the held turns closable with ℓ ≥ 0 and within the bounds, those not
  closable alone, and irreducible infeasible sets by a deletion filter over the held turns in the
  engine's order (the first turn of each set dropped, the search repeated, at most `--most` = 12
  sets a way), as the table was made; each set's exact certificate (least Σ|u| with c · b = 1, and
  primitive whole multipliers) and, for each turn left out, whole lengths closing the others,
  checked exactly. Sets of the same turns in several ways make one row, with the certificate of
  the first way listed (another way may give another representative modulo the balances, as row 6
  of the paper's table gives for row 4's turns). `claims.json` also keeps each way's own
  certificate (`in_each_way`): the ways hold different arcs at length one, so the bounded arcs of
  a row differ from way to way, and `make lean-check` checks each way against its own.
- `pairs.py`: for each row of at most `--largest` turns, the crossings, the windings of the cycle
  Σ u γ round the regions, monotone staircases of at most `--depth` + 1 arcs between the singular
  vertices of the regions where it winds whose length equals the combination modulo the balances,
  and the mechanism; for a single turn, the winding separatrix. The homotopies of Propositions
  "Exchanging two vertices" and "A separatrix that winds" are left to `conjugacy.py`.
- `conjugacy.py`: the words of curves in the fundamental group of the surface without its
  singular vertices, by the crossings of `fox.py`'s tree, the word map checked to be an
  isomorphism onto the free group on the loops round the singular vertices but the root (the
  loop round every other node reduces to the empty word, that round a singular vertex to a
  conjugate of its letter); then, for each row of `pairs.py` with a mechanism, whether a loop of
  the turns (λ = γ̄1 κ γ̄2^{±1} κ^{-1} with κ inside the chart; for sets of three turns with
  multipliers ±1, products of their loops) is conjugate to the loop of the mechanism (round c,
  along the staircase, round c'; for a winding separatrix, along σ and back along τ, pushed to
  either side): cyclic reduction and comparison up to rotation, the loop and its inverse. The
  class in homology of λ, which does not depend on κ, tells where no κ can work. Results:

  | Row of `tab:iis` | Turns (way) | Mechanism | Loops tried | Conjugate to the mechanism's loop |
  |---|---|---|---|---|
  | 1 | 54 (0) | winding separatrix 938 of 239 | 2 sides | yes, pushed to the right, to the turn walked backwards |
  | 4, 5, 6, 7, 8, 9, 11, 13 | pairs | exchange | 8 to 493 | yes (1 or 2 loops each) |
  | 14 | 21, 68 (1) | 3–5 pair 192, 196 | 193 | yes (1 loop) |
  | 15, 16 | 65, 66 and 63, 66 (3) | exchange of `pairs.py` | 11, 13 | no, and no κ can: for either orientation the class in homology is not that of an exchange of any two vertices (`classes_of_the_loops`) |
  | 20, 25 | three turns (4) | exchange | 13,144, 2,841 | yes |
  | 21 | 145, 147, 149 (5) | exchange | 1,462 | none of those tried; other κ not decided |
  | 28 | 65, 103, 107 (6) | 3–5 pair 192, 196 | 13,851 | yes |
  | 22, 23, 30 | | 3–5 pairs | not tried | multipliers ±13, ±12, or four turns |

  The control, the mechanism's loop with c' walked round the other way, is conjugate to no loop
  tried. Prop. "A dislocation between two turns" (ii) has no instance on this export (the 3–5
  pairs are never on one straight chain of arcs, `holonomy.py`), so its hypothesis on κ is
  not checked: there is nothing to check it on.
- `combs.py`: the feet of every arc (the vertices where the traces perpendicular to it at its ends
  start), the comb lemma checked by developing the path foot–arc–foot, and, for every certificate
  of `conflicts.py`'s table, the boundary modulo 2 of its odd part on the graph of feet.
- `parity.py`: the hypotheses of Proposition "Feet modulo 2" on the T-mesh, the lengths `χ_v`
  (the feet of each arc at a singular vertex `v`) against the coboundary of `g_v`, the balances and
  their half-sum, the shift of every turn, and the odd part of every certificate checked by Lean.
- `fox.py`: the one chart of the surface cut along a tree of the nodes, the jumps across the tree
  written as words by the recursion of Proposition "Burgers sums" (a) (its conventions tried, one
  kept only if it holds at every node, as `../lean/Check/develop.py` does), each turn's word, its
  holonomy and Fox derivatives checked against the walk; the colours of the nodes and the
  checkerboard rule for every turn and every set (windings of Σ u γ with the turns as walked,
  zero on the region with the most nodes); the twisted windings of each set of at most
  `--largest` turns, the formula, and the 3–5 pairs whose contributions are a multiple of one arc
  length; the rank of the pairing on the twisted cycles (a basis of the balanced lengths, floating
  point); with `--relations`, a least-L1 relation among the windings of each turn and the others
  (whole coefficients, at most six terms), tested on the translations in every choice of
  quarter-turn frames.
- `strict.py`: the separation by shortest walks of the docstring, with the forms of the strict
  reading (diagonal walks between odd vertices and closed, closed axial walks, axial walks of a
  winding separatrix; `--loose` adds axial walks between two odd vertices, weight two), for the
  non-negative representative of least total of each set's certificate; a separating point made
  exact (free arcs rounded, the others solved in rational arithmetic) and checked again in
  integer arithmetic.
- `lattice.py`: the balances, then the held turns, eliminated in whole numbers per way, stopped
  after `--seconds` (in way 7 of the drafts' old export the coefficients grow without end).
- `forced.py`: τ_P(H) by implicit hitting sets for the bounds alone (exact), with the cap (exact or
  an interval after `--budget`), and with the cap, the window and whole lengths (an interval: the
  lower bound of the cap, raised with `--whole-lower` by hitting sets of no-goods in whole lengths
  within the cap; the upper bound by whole lengths closing the complement of the cap's least set,
  else by the program over a binary per turn, every solution checked exactly). With `--valid`, in
  P_valid: no bound on any one arc, but every chain of length one or more, a path of arcs between two
  singular vertices through T-junctions and corners (none runs along a single trace on the male body:
  its traces end on T-junctions), or a separatrix loop (8 on the body); the paths enter each program
  as its lengths break them, by Dijkstra from every singular vertex. "Patch sides positive" is not
  asked: 288 of the 806 patches of way 0 have a side of length zero at the engine's own lengths.

  The output of `--valid` on the export of v0.7.0 (`results/forced-valid-bounds.json`,
  `results/forced-valid.json`; P_eng beside it from `results/forced.json`):

| way | family | turns | P_eng: bounds | bounds, cap | cap, size, whole | P_valid: chains | chains, cap | cap, size, whole | chains met | left shifted by the engine |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | held | 58 | 1 | 1 | 1 | 0 | 0 | 0 | 432 | 19 |
| 1 | held | 92 | 5 | 6 | 6–16 | 3 | 3 | 3 | 536 | 40 |
| 2 | held | 64 | 3 | 3 | 3 | 1 | 1 | 1 | 480 | 23 |
| 3 | held | 102 | 12 | 12 | 13–22 | 11 | 11 | 11–18 | 540 | 52 |
| 4 | held | 125 | 5 | 6 | 7–47 | 5 | 5 | 6–47 | 537 | 61 |
| 5 | held | 219 | 30 | 30–219 | 30–171 | 26 | not run | not run | 731 | 154 |
| 6 | held | 131 | 8 | 8–131 | 10–50 | 7 | 7 | 8–54 | 564 | 72 |
| 7 | held | 229 | 37 | 37–229 | 37–229 | 33 | not run | not run | 713 | 170 |
| 2 | strips | 149 | 10 | 10–149 | 12–72 | 17 | 17–149 | 17–82 | 627 | 114 |

  Ways 5 and 7 of P_valid with the cap: not run (their bounds alone take over an hour each on one thread).

## What the scripts cannot make again, and why

- **The drafts' old export.** It was the hook of branch `rd-exact` on the engine before commit
  `c8bf2be`. The papers now describe the published engine of v0.7.0, whose export (`as-is`)
  has another field, T-mesh and work mesh, more stages (constraint rounds, active set, floor of the
  cap, fold guard, other draws) and so other turns: the turn numbers, arc numbers and vertex
  numbers of the drafts (wrist turn 42, arc 1937, vertex 246, configurations A to F...) do not
  survive. The tables are made again, with new numbers, and the text follows them. The hooks are
  on main since DT-089 (`OPENCLARE_EXPORT_TURNS`, with the same fields and more);
  `export.py --engine before-cuts` comes closest to the old engine on today's code, for comparison
  only.
- **Witnesses.** Where the paper quotes one solution among many (the whole lengths at 10,730 and
  10,435 quads, deviations 0.387 and 0.506, that show the value in ways 0 and 2), another run may
  find others; the drafts quoted 10,439 and 10,436 quads on their old export.
- **Intervals.** The ranges of `tab:forced` depend on the time limits and on the machine; the paper
  gives them (900 s a program, 1,800 s a loop). The night fixes them (`NIGHT.md`).
- **The relation of windings.** `fox.py --relations K` finds the K first relations among the
  winding numbers of single turns that the translations break, in the order of the turns; which
  four turns it names, and with which coefficients, depends on the export: on the drafts' old
  export `male6` it named turn 18 of way 0 and turns 22, 101 and 65 of ways 0, 4 and 5 (the drafts'
  w18 = w22 + w101 + w65); on the export of v0.7.0, `--relations 2` finds none.
- **Other models.** Section "Borders and handles" (Suzanne, Jerry, Bob, part, cage, a dome; the
  314 and 586 sides holding a border, the 1,076 sides, the 660 turns, the 40 collars, Bob's pairs),
  the 40 random graphs of the reduction of Theorem "Choosing the turns is NP-hard" and the
  subdivided octahedra and icosahedra of Appendix "Rotations of other orders" do not come from
  the male body and are not scripted here. The parity of the closed loops of the output meshes
  (Theorem "Parity of a turn on any surface") is not either.

## Long runs

Times on an Intel Core i7-7700K (4 cores, 8 threads, 2017, 62 GB), loaded by other jobs (load 4 to
9) and the scripts under `nice`, one HiGHS thread:

| Script | On the drafts' old export (`male6`) |
|---|---|
| `census.py`, `combs.py`, `pairs.py` (rows of 2 to 4 turns) | seconds |
| `conflicts.py` | about 2 minutes for the eight ways (way 7: 50 s) |
| `lattice.py` | seconds for ways 0 to 6; way 7 stops at `--seconds` |
| `holonomy.py --no-annuli` | 2.5 minutes for the eight ways; the pairs of turns about 1 minute per 400 pairs: about an hour more for all eight ways (with `--jobs 4`, a quarter of that) |
| `fox.py` | 10 to 18 s a way; `--relations` adds about 4 minutes (the windings of every turn, then a linear program each) |
| `conjugacy.py` | not run there; on the export of v0.7.0, 626 s at load 5 to 9, most of it on rows 20, 21, 25 and 28 |
| `gadget.py` | not run there (it reads no export); 352 s for its 60 random spheres at load 15 to 17 |
| `strict.py` | 8 s (configuration A, in the cone) to 75 s (F, separated) a set; the sets of four and more, minutes each |
| `forced.py --steps bounds` | 75 s for the nine families (way 7: 45 s) |
| `forced.py` (cap and size) | up to `--budget` (1,800 s) a family for the cap and up to 6 × `--seconds` (900 s) for the size: hours; ways 0 and 2 take 15 s |

## Checked on 2026-10-28

On the drafts' old export (`male6`: the engine before `c8bf2be`, 8 ways, 1,299 turns; its way files
have the SHA-256 listed in `../lean/Check/certificates/male-body.claims.json`), the scripts give
back the drafts' numbers: every number of "Data" and the columns "turns" and "left
shifted by the engine" of `tab:forced` (`census.py`); every count of "On the male body" of Section
"Turns and singularities" but the three that rest on pairs of turns (30,148, 294, ten), whose code
was only run on the first 400 pairs of way 0 (`holonomy.py`); every row of `tab:iis`, with the same
multipliers, bounded arcs and irreducibility (the last row closes without each of its 15 turns, as
the Lean check found), the wrist and the right eye (`conflicts.py`); the six configurations of
`tab:pairs`, with the same singular vertices, staircases, lengths and mechanisms, the winding
separatrix of the wrist, the right eye's staircase and the left hand's multipliers (`pairs.py`);
the comb lemma, 2,046, arc 1676 and the odd parts (`combs.py`); the Fox–Burgers formula and the
checkerboard rule on all 1,299 turns and on every set of the table (the set
of 15 turns included), the twisted windings 10 ℓ1805 at the left hand, 518 and 517 (`fox.py`), and
the relation w18 = w22 + w101 + w65 (`relations` of `fox.py`, run on windings read from a cache to
stay within today's time); E and F separated at −2.9967 and −1.9973 in exact arithmetic, and A
inside the cone (`strict.py`); the dimensions 517 and 363 to 469
and Euclid's steps (`lattice.py`); the column "bounds" of `tab:forced` and its 21 cores, eight
disjoint, in way 7; exactly one with the cap and the window in ways 0 and 2; at least 5 in whole
lengths in way 3 (`forced.py`, short limits). Not run: the other cells of the columns with the cap
and the size, which need the night's limits.

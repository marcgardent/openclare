# Research

openclare's work on edge loops, as machine-checked proofs and measurements. The two papers that
came out of it were withdrawn on 2026-12-16: they will be written again from the Lean sources.
Their last text is in the git history, at commit `954cce7`.

| Folder | What it holds |
|---|---|
| [`turns-of-a-t-mesh/lean/`](turns-of-a-t-mesh/lean/) | The Lean 4 proofs of the algebraic cores (turns, shifts, holonomy, conflicts, forced shifts), and the program that checks them against the engine's exports (`Check/`) |
| [`turns-of-a-t-mesh/experiments/`](turns-of-a-t-mesh/experiments/) | The measurements on the export of the male body, and the property tests on T-meshes made without the engine (`property/`) |
| [`closing-loops/experiments/`](closing-loops/experiments/) | How the engine closes edge loops, measured on the bench and on the male body |
| [`closing-loops/figures/`](closing-loops/figures/) | The renders of the male body with and without closing, and the scripts that make them |

Check the proofs with `make proofs`, and the T-mesh of the proofs against the engine's exports
with `make lean-check`. The experiments run as jobs of the lab (`lab/jobs.toml`).

# Research

<p class="subtitle">This work began as a programming project, openclare, an open-source quad remesher, and became research when engineering alone could no longer tell which results could be guaranteed and which computations could be saved.</p>

## The method

The author of this work comes from software engineering, and did not change habits on moving to research: a statement is treated there like code, written, tested and attacked before it is believed. Each of the five steps below takes up a practice of that trade, and continuous integration replays them all at every change.

<div class="method-grid">
<section class="rule"><p class="rule-step">Step 1</p><h3>Lean first</h3><p><b>Why</b> Formal code is the only source of truth; the prose only explains it.</p><p><b>How</b> Each statement is written and proved in Lean 4 with Mathlib, with Lean's three standard axioms only and no proof left open.</p><p class="origin"><b>From software engineering</b> The source is authoritative, the documentation follows it.</p></section>
<section class="rule"><p class="rule-step">Step 2</p><h3>Known cases and edge cases</h3><p><b>Why</b> A statement must hold where the answer is known, and at its limits.</p><p><b>How</b> Examples whose answer is known, such as the cube and the sphere, and degenerate cases, checked by computation in Lean itself.</p><p class="origin"><b>From software engineering</b> Unit tests.</p></section>
<section class="rule"><p class="rule-step">Step 3</p><h3>Random tests</h3><p><b>Why</b> Chance finds the cases nobody thought of.</p><p><b>How</b> T-meshes drawn at random, built without the engine, checked against the Lean definitions statement by statement.</p><p class="origin"><b>From software engineering</b> Property-based testing.</p></section>
<section class="rule"><p class="rule-step">Step 4</p><h3>Screening</h3><p><b>Why</b> A test that cannot fail is blind, and a theorem that constrains nothing proves nothing.</p><p><b>How</b> Alter a definition: the theorem that certifies it must break. Remove a hypothesis: the proof must break, or the hypothesis was not needed.</p><p class="origin"><b>From software engineering</b> Mutation testing.</p></section>
<section class="rule"><p class="rule-step">Step 5</p><h3>The prose</h3><p><b>Why</b> The paper is an interface: it makes the proof readable, it adds nothing.</p><p><b>How</b> Each statement of the paper is written from its Lean source and points to the theorem that carries it.</p><p class="origin"><b>From software engineering</b> Documentation generated from the code.</p></section>
<section class="rule"><p class="rule-step">At every change</p><h3>Continuous integration</h3><p><b>Why</b> Infrastructure replaces trust: a regression shows at once, without anyone looking for it.</p><p><b>How</b> Every change rebuilds the proofs on a pinned Mathlib and runs the tests again; a step that breaks blocks the merge.</p><p class="origin"><b>From software engineering</b> Continuous integration.</p></section>
</div>

## The papers

The two drafts that came out of this work, *Closing Edge Loops at Quantization Time* (applied) and *Turns of a T-Mesh* (theory), were withdrawn on 16 December 2026. They will be written again from the Lean sources, as step 5 asks. Until then the results stand in the [Lean proofs](../../docs/research/turns-of-a-t-mesh/lean/README.md) and in the [experiments](../../docs/research/README.md) that measure them on the engine.

## AI assistance

The proofs, the experiments and the software were made by a human author working with AI systems, which are not authors. Following the practice recommended by ACM and by Nature, this section states how the work was divided.

**The human author made his method a process of doubt.** An AI writes fast and with confidence, including what is false. Rather than believe the text, the author required every statement to pass the five steps of [the method](#the-method): written in Lean, tried on known cases and then at random, attacked by screening, and only then told in prose. He also chose the problem and its aims: edge loops that close into rings, the quad sphere with the eight poles of a cube as a target and, as an artist, few singular vertices rather than perfectly square quads. He set the order of the work, decided which results to pursue and which changes to merge into the engine, and judged the results through the measurements, pictures and drafts.

**The AI systems**, Claude Opus 5.5 and Claude Fable 5.1 (Anthropic), used through Claude Code with several sub-agents in parallel, did the rest: the changes to the engine and the experiment scripts, the experiments and the bench, the exact computations, the search of the literature, the statements and proofs, the Lean formalization and the drafts of the text.

**What was checked, and how.** The algebraic cores are machine-checked in Lean, with Lean's standard axioms only. The topological hypotheses Lean takes as given, and the proofs given only on paper, were checked by AI agents rereading them and testing them on the data, not by a human expert. Every measured figure can be reproduced from the scripts of the experiments. Nothing here has been peer reviewed; errors remain possible, and the author, who publishes it, is responsible for its content.

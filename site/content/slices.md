# The Slice Method

<p class="subtitle">Cut a shape in every direction, and let the cuts vote.</p>

The shape is cut by stacks of planes in 64 orientations. Where one direction gives short, well-aligned rings, that is the direction of the limb. From these rings comes a subdivision cage, in a few seconds. As a basis for retopology, the bench ruled it out. It stays here as a curiosity, with a lead: at very high resolution, reducing a sculpt of several million faces before the main engine.

<figure class="plate sl-hero">
<svg viewBox="0 0 1000 230" role="img" aria-label="The five steps on a bent arm: cut in every direction, vote, height, rings, cage">
<defs>
<linearGradient id="sl-height" x1="0" x2="1"><stop offset="0" stop-color="#0A8F8A" stop-opacity=".15"/><stop offset="1" stop-color="#0A8F8A" stop-opacity=".85"/></linearGradient>
<path id="sl-arm" d="M18 150 C40 120 60 92 92 78 C120 66 150 66 176 60 L182 96 C156 102 132 102 112 112 C90 124 74 146 56 172 Z"/>
<marker id="sl-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" style="fill:var(--b)"/></marker>
</defs>
<g><use href="#sl-arm" fill="#E8F1F2" stroke="currentColor" stroke-width="2"/>
<g stroke="#8796A8" stroke-width="1.2"><line x1="10" y1="60" x2="70" y2="200"/><line x1="40" y1="50" x2="100" y2="190"/><line x1="70" y1="40" x2="130" y2="180"/><line x1="100" y1="30" x2="160" y2="170"/><line x1="130" y1="25" x2="190" y2="160"/></g>
<g style="stroke:var(--a)" stroke-width="1.2"><line x1="0" y1="120" x2="195" y2="40"/><line x1="0" y1="150" x2="195" y2="70"/><line x1="0" y1="180" x2="195" y2="100"/></g></g>
<g transform="translate(200,0)"><use href="#sl-arm" fill="#E8F1F2" stroke="currentColor" stroke-width="2"/>
<g style="stroke:var(--b)" stroke-width="3" fill="none" stroke-linecap="round" marker-end="url(#sl-arrow)"><path d="M40 150 L62 122"/><path d="M80 112 L104 92"/><path d="M122 86 L150 78"/><path d="M150 82 L176 76"/></g></g>
<g transform="translate(400,0)"><use href="#sl-arm" fill="url(#sl-height)" stroke="currentColor" stroke-width="2"/></g>
<g transform="translate(600,0)"><use href="#sl-arm" fill="#E8F1F2" stroke="currentColor" stroke-width="2"/>
<g style="stroke:var(--b)" stroke-width="2.4" fill="none"><path d="M30 132 C40 140 52 152 46 162"/><path d="M52 106 C64 116 76 126 72 136"/><path d="M80 86 C90 96 98 108 96 116"/><path d="M110 72 C116 84 120 94 118 106"/><path d="M140 66 C144 78 146 90 144 100"/><path d="M168 62 C171 74 172 86 170 98"/></g></g>
<g transform="translate(800,0)"><use href="#sl-arm" fill="#E8F1F2" stroke="currentColor" stroke-width="2"/>
<g style="stroke:var(--b)" stroke-width="2" fill="none"><path d="M30 132 C40 140 52 152 46 162"/><path d="M52 106 C64 116 76 126 72 136"/><path d="M80 86 C90 96 98 108 96 116"/><path d="M110 72 C116 84 120 94 118 106"/><path d="M140 66 C144 78 146 90 144 100"/><path d="M168 62 C171 74 172 86 170 98"/><path d="M30 132 L52 106 L80 86 L110 72 L140 66 L168 62"/><path d="M40 146 L62 120 L88 100 L114 88 L142 82 L170 80"/><path d="M46 162 L72 136 L96 116 L118 106 L144 100 L170 98"/></g>
<g style="fill:var(--a)"><circle cx="30" cy="132" r="4"/><circle cx="46" cy="162" r="4"/></g></g>
</svg>
<div class="sl-steps">
<div><b>1. Cut</b>Stacks of planes in 64 directions: each plane gives closed contours.</div>
<div><b>2. Vote</b>Each triangle keeps the direction whose contour is short and slides little from one plane to the next.</div>
<div><b>3. Height</b>A value on the surface that rises along the voted direction.</div>
<div><b>4. Rings</b>The lines of equal height, smoothed into Bézier curves.</div>
<div><b>5. Cage</b>Quads from ring to ring; the corners of the curves become creases.</div>
</div>
</figure>

<div class="sl-verdict">
<div class="bad"><big>11 of 25</big><p>models clean at 3,000 quads, against 20 for openclare's Draft.</p></div>
<div class="good"><big>3.6 times</big><p>faster than the Draft at the median at 3,000 quads; on the ogre, 9.9 s against 255 s.</p></div>
<div class="bad"><big>29 %</big><p>of the sharp edges kept, against 67 % for the Draft.</p></div>
</div>

## The vote

Any retopology must know which way the loops run. Field-guided methods read that direction in the curvature, which changes at every wart or scale of a sculpt. Skeleton-based ones first compute a skeleton. The slices read it in sections as wide as the whole limb.

The vote scores each contour by its length and by its **drift**: how far it slides sideways from one plane to the next. The drift does all the work. On a tube cut slightly at a slant, the ring barely gets longer, but it drifts a lot.

<div class="sl-cols">
<figure class="sl-chart">
<p class="sl-legend">A tube cut at a slant: how much worse the score gets <i class="sl-key"></i>length alone <i class="sl-key teal"></i>vote score</p>
<div class="sl-bars">
<p class="sl-group">tilted by 5°</p>
<div class="sl-bar"><span>length</span><span class="sl-track"><span class="sl-fill" style="width:1.0%"></span><span class="sl-value">0.19 %</span></span></div>
<div class="sl-bar"><span>vote score</span><span class="sl-track"><span class="sl-fill teal" style="width:10.9%"></span><span class="sl-value">9.0 %</span></span></div>
<p class="sl-group">tilted by 10°</p>
<div class="sl-bar"><span>length</span><span class="sl-track"><span class="sl-fill" style="width:1.0%"></span><span class="sl-value">0.77 %</span></span></div>
<div class="sl-bar"><span>vote score</span><span class="sl-track"><span class="sl-fill teal" style="width:22.4%"></span><span class="sl-value">18.5 %</span></span></div>
<p class="sl-group">tilted by 15°</p>
<div class="sl-bar"><span>length</span><span class="sl-track"><span class="sl-fill" style="width:2.1%"></span><span class="sl-value">1.77 %</span></span></div>
<div class="sl-bar"><span>vote score</span><span class="sl-track"><span class="sl-fill teal" style="width:35.1%"></span><span class="sl-value">29.0 %</span></span></div>
<p class="sl-group">tilted by 20°</p>
<div class="sl-bar"><span>length</span><span class="sl-track"><span class="sl-fill" style="width:3.9%"></span><span class="sl-value">3.23 %</span></span></div>
<div class="sl-bar"><span>vote score</span><span class="sl-track"><span class="sl-fill teal" style="width:49.4%"></span><span class="sl-value">40.8 %</span></span></div>
<p class="sl-group">tilted by 30°</p>
<div class="sl-bar"><span>length</span><span class="sl-track"><span class="sl-fill" style="width:9.5%"></span><span class="sl-value">7.87 %</span></span></div>
<div class="sl-bar"><span>vote score</span><span class="sl-track"><span class="sl-fill teal" style="width:85.0%"></span><span class="sl-value">70.2 %</span></span></div>
</div>
<figcaption>A tube of radius 1. At 10°, the ring is only 0.77 % longer, but the score gets 18.5 % worse, 24 times as much.</figcaption>
</figure>
<figure class="sl-chart">
<p class="sl-legend">On the ogre: share of the triangles that vote within 25° of the axis of their limb</p>
<div class="sl-bars">
<div class="sl-bar"><span>left forearm</span><span class="sl-track"><span class="sl-fill teal" style="width:71.8%"></span><span class="sl-value">84.5 %</span></span></div>
<div class="sl-bar"><span>right forearm</span><span class="sl-track"><span class="sl-fill teal" style="width:75.1%"></span><span class="sl-value">88.3 %</span></span></div>
<div class="sl-bar"><span>belly</span><span class="sl-track"><span class="sl-fill teal" style="width:66.5%"></span><span class="sl-value">78.2 %</span></span></div>
<div class="sl-bar"><span>left foot</span><span class="sl-track"><span class="sl-fill teal" style="width:59.8%"></span><span class="sl-value">70.4 %</span></span></div>
<div class="sl-bar"><span>right foot</span><span class="sl-track"><span class="sl-fill teal" style="width:60.9%"></span><span class="sl-value">71.6 %</span></span></div>
<div class="sl-bar"><span>left leg</span><span class="sl-track"><span class="sl-fill teal" style="width:54.6%"></span><span class="sl-value">64.2 %</span></span></div>
<div class="sl-bar"><span>right leg</span><span class="sl-track"><span class="sl-fill teal" style="width:55.0%"></span><span class="sl-value">64.7 %</span></span></div>
<div class="sl-bar"><span>at random</span><span class="sl-track"><span class="sl-fill" style="width:8.0%"></span><span class="sl-value">9.4 %</span></span></div>
</div>
<figcaption>Measured by <a href="../../crates/openclare-slices/check_parts.py"><code>check_parts.py</code></a> (199,764 triangles). A direction drawn at random gets there 9.4 % of the time. The head and the shoulders vote least clearly.</figcaption>
</figure>
</div>

## What the bench says: not a basis for retopology

A bench of 25 models (organic, mechanical parts, mills with thin parts), at 1,000, 3,000 and 8,000 quads, against openclare's two chains, Draft and Refined. A result is called **clean** if it is closed like the source, with no flipped face, and no vertex with more than 6 edges. It is a criterion of topology, not of beauty: the cube below is "clean" and yet a failure.

<figure class="sl-bench">
<div class="sl-colhead"><span>source</span><b>slices</b><span>Draft</span></div>
<div class="sl-rows">
<img src="../assets/curiosities/banc.jpg" alt="Four models at 3,000 quads: source, slices, Draft. The bumpy torus is good; the cube has jagged edges; the mill is torn; the ogre is coarse." width="900" height="1146" loading="lazy" decoding="async">
<ol><li>bob: good</li><li>cube: jagged edges</li><li>mill: torn</li><li>ogre: coarse, face lost</li></ol>
</div>
<figcaption>At 3,000 quads. The bumpy torus (bob) is the typical success: a smooth, compact shape. On the cube, the rings cut across the sharp edges instead of following them.</figcaption>
</figure>

<div class="sl-cols">
<figure class="sl-chart">
<p class="sl-legend">Clean models, out of 25 <i class="sl-key teal"></i>slices <i class="sl-key"></i>Draft</p>
<div class="sl-bars">
<p class="sl-group">1,000 quads</p>
<div class="sl-bar"><span>slices</span><span class="sl-track"><span class="sl-fill teal" style="width:40.8%"></span><span class="sl-value">12</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:68.0%"></span><span class="sl-value">20</span></span></div>
<p class="sl-group">3,000 quads</p>
<div class="sl-bar"><span>slices</span><span class="sl-track"><span class="sl-fill teal" style="width:37.4%"></span><span class="sl-value">11</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:68.0%"></span><span class="sl-value">20</span></span></div>
<p class="sl-group">8,000 quads</p>
<div class="sl-bar"><span>slices</span><span class="sl-track"><span class="sl-fill teal" style="width:30.6%"></span><span class="sl-value">9</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:64.6%"></span><span class="sl-value">19</span></span></div>
</div>
<figcaption>The more quads are asked for, the less the slices succeed in this range: 12, then 11, then 9.</figcaption>
</figure>
<figure class="sl-chart">
<p class="sl-legend">Total time of the 25 models, in seconds <i class="sl-key teal"></i>slices <i class="sl-key"></i>Draft</p>
<div class="sl-bars">
<p class="sl-group">1,000 quads</p>
<div class="sl-bar"><span>slices</span><span class="sl-track"><span class="sl-fill teal" style="width:8.0%"></span><span class="sl-value">245 s</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:19.9%"></span><span class="sl-value">612 s</span></span></div>
<p class="sl-group">3,000 quads</p>
<div class="sl-bar"><span>slices</span><span class="sl-track"><span class="sl-fill teal" style="width:8.1%"></span><span class="sl-value">248 s</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:52.0%"></span><span class="sl-value">1,596 s</span></span></div>
<p class="sl-group">8,000 quads</p>
<div class="sl-bar"><span>slices</span><span class="sl-track"><span class="sl-fill teal" style="width:9.6%"></span><span class="sl-value">295 s</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:85.0%"></span><span class="sl-value">2,610 s</span></span></div>
</div>
<figcaption>The slices stay at almost the same time; the Draft's is multiplied by four. Indicative times: a shared machine, three computations at once.</figcaption>
</figure>
</div>

### Where it breaks

- **Sharp edges.** Nothing follows them: the rings cut them into a jagged line (29 % kept against 67 %).
- **Open meshes.** The four models with holes (suzanne, jerry, bridge, venturi) lose their borders; venturi, a car, comes out as 4 quads.
- **Thin parts.** No mill is clean; the water mill has 42 vertices with more than 6 edges at 3,000 quads.
- **Fingers** come out as tubes of 4 quads, which the subdivision makes pointed; under 1,500 quads, the hands are cut off and capped as mittens.
- **Closed loops** (a torus, a handle): a height cannot rise all the way round, so poles remain where it starts again.
- **Poles with 7 edges**, a known defect of the assembly at the junctions, which the prototype has not fixed.

The speed gain is not everywhere: at 3,000 quads, the slices are slower than the Draft on 3 models (bob, blob, spot).

## Why keep it: reducing very large meshes

With few quads, the method loses the face, the fingers and the edges: the bench showed it. With many quads, these losses become smaller than a quad. The ogre asked for at 120,000 quads keeps its warts, its belt and the scales of its trousers: there the cage becomes usable.

Hence the lead: a **reduction step before the main engine**. A sculpt of 2 million faces would first go through the slices to become a clean cage of about 100,000 quads, which openclare's engine would then process. Above a million faces, that engine collapses today.

The cost of the slices comes from the source (cutting, voting), hardly from the number of quads asked for. On the ogre: 10.0 s at 1,000 quads, 9.9 s at 3,000, 11.8 s at 8,000; the Draft goes from 101 s to 389 s. But on the very dense version of the bench's ogre, the slices already take 159 s: at 2 million faces, it is the time of the vote that will need watching.

<div class="sl-cols">
<figure class="sl-ogre">
<img src="../assets/curiosities/ogre-120000.jpg" alt="The ogre's cage at 120,000 quads, at the top on the source, at the bottom under a subdivision: warts, belt and the scales of the trousers are there." width="450" height="1100" loading="lazy" decoding="async">
<figcaption>The ogre asked for at 120,000 quads: at the top the cage on the source (creases in red), at the bottom the subdivided cage. A render of the prototype, not measured.</figcaption>
</figure>
<div>
<div class="sl-note hot"><p><b>Not measured yet.</b> The bench stops at 8,000 quads, on sources much smaller than 2 million faces. Nothing is measured beyond: neither validity, nor time, nor distance to the source. The picture beside it is a render, not a bench result.</p></div>
<div class="sl-note"><p><b>The test that would decide.</b> A few sculpts of 1 to 2 million faces, reduced by the slices to 50,000, 100,000 and 200,000 quads: time, validity and distance to the source. Then the main engine on these cages, compared with the same engine on a source decimated the usual way.</p><p>What the bench already tells: sharp edges, holes and thin parts will remain weak points at any density, since nothing in the method follows them.</p></div>
</div>
</div>

## Its family

Drawing the rings of a mesh from the level lines of a single function on the surface has been known since 1999 (Morse and Reeb methods). The closest cousin, PAM (2014), already grows rings of quads and closes the limbs with caps, but starts from poles placed by hand.

The slices follow the same scheme; they differ only in how the direction of the function is chosen, by the vote of the planes, with no skeleton and no placed pole.

## Trying it

The prototype lives in its own crate, [`openclare-slices`](../../crates/openclare-slices/README.md); the engine does not depend on it. The command line plugs it in with an option:

```sh
openclare remesh model.obj cage.obj --chain slices --quads 8000 --creases-out creases.txt
```

The chain is frozen: it will only move on if the densification test proves it right.

## Where the numbers come from

Bench of 13 December 2026, engine of main at commit `87012bc` (PRs 497 and 499), measured with `openclare measure` and `openclare detail`. Vote on the ogre: README of the crate [`openclare-slices`](../../crates/openclare-slices/README.md).

- Bommes et al., *Quad-Mesh Generation and Processing: A Survey*, Computer Graphics Forum, 2013.
- Usai, Livesu, Puppo, Tarini, Scateni, [Extraction of the Quad Layout of a Triangle Mesh Guided by its Curve-Skeleton](https://vcg.isti.cnr.it/Publications/2015/ULPTS15), ACM TOG, 2015.
- Dong, Bremer, Garland, Pascucci, Hart, [Spectral Surface Quadrangulation](https://mgarland.org/papers/ssq.pdf), SIGGRAPH 2006.

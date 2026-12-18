# Arrimer un point à une face

*[English version](CURVES_IN_MESH.md)*

<p class="subtitle">Comment openclare arrime un point d'une courbe sur une face. Lu dans le code au commit <code>c552d2f</code>.</p>

## Ce que stocke un point

Un point garde les **trois sommets d'un triangle** et **deux de ses trois poids**.

| Propriété | Type | Sens |
|---|---|---|
| `co` | 3 flottants | Position dans l'espace de l'objet |
| `anchor_vertices` | 3 entiers | Indices a, b, c des sommets d'un triangle |
| `anchor_weights` | 2 flottants | u (poids de b), v (poids de c) ; a reçoit 1 − u − v |
| `anchor_face` | entier | Le numéro caché de la face, `.openclare_face`, qui sert seulement à savoir si la face a été supprimée. 0 si inconnu |

Les points de contrôle ajoutent `left_frame` et `right_frame` pour leurs poignées. La courbe stocke `anchored`, une clé de la topologie. Source : [courbes.py, lignes 79–107](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/loops.py#L79-L107).

## Les trois poids

Il y a **un poids par sommet**. Le point est la moyenne pondérée des trois coins, et les poids font 1 à eux trois :

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Notation mathématique" aria-label="Notation mathématique">∫</button><button type="button" data-view="code" aria-pressed="false" title="Notation code" aria-label="Notation code">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mtable><mtr><mtd><mi>P</mi><mo>=</mo><msub><mi>w</mi><mi>A</mi></msub><mi>A</mi><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mi>B</mi><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mi>C</mi></mtd></mtr><mtr><mtd><mn>1</mn><mo>=</mo><msub><mi>w</mi><mi>A</mi></msub><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub></mtd></mtr></mtable></math></div><pre class="notation-code">P = wA·A + wB·B + wC·C
1 = wA + wB + wC</pre></div>

Pour les trouver, on relie P aux trois coins. Cela découpe le triangle en trois petits triangles. Le poids d'un sommet est l'aire du petit triangle qui lui fait face (celui qui ne le touche pas), divisée par l'aire totale. Ci-dessous, chaque sommet et son petit triangle ont la même couleur.

<figure id="demo" class="plate" data-words='{"areas": "aires en face de A, B, C :", "total": "total", "stored": "stocké", "with": "avec"}'>
<svg id="bary" viewBox="0 -30 520 450" role="img" aria-label="Triangle interactif : glisse les sommets A, B, C ou le point P, ou bouge les trois curseurs de poids ; les poids et les trois aires se mettent à jour">
<defs><marker id="arB" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse" markerWidth="13" markerHeight="13" orient="auto"><path d="M0,0L10,5L0,10z" style="fill:var(--b)"/></marker><marker id="arC" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse" markerWidth="13" markerHeight="13" orient="auto"><path d="M0,0L10,5L0,10z" style="fill:var(--c)"/></marker></defs>
<polygon id="tA" opacity=".28" style="fill:var(--a)"/><polygon id="tB" opacity=".28" style="fill:var(--b)"/><polygon id="tC" opacity=".28" style="fill:var(--c)"/>
<polygon id="tri" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path id="spokes" stroke="currentColor" fill="none"/>
<g id="vec" style="display:none">
<marker id="arF" viewBox="0 0 10 10" refX="16" refY="5" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="12" orient="auto"><path d="M0,0L10,5L0,10z" fill="currentColor"/></marker><path id="fAB" stroke="currentColor" stroke-dasharray="5 4" opacity=".5" fill="none" marker-end="url(#arF)"/><path id="fAC" stroke="currentColor" stroke-dasharray="5 4" opacity=".5" fill="none" marker-end="url(#arF)"/>
<path id="dAQ" style="stroke:var(--b)" stroke-width="3.5" fill="none" marker-end="url(#arB)"/>
<path id="dQP" style="stroke:var(--c)" stroke-width="3.5" fill="none" marker-end="url(#arC)"/>
<text id="mB" text-anchor="middle" style="fill:var(--b)"></text><text id="mC" text-anchor="middle" style="fill:var(--c)"></text>
</g>
<text id="aA" text-anchor="middle"></text><text id="aB" text-anchor="middle"></text><text id="aC" text-anchor="middle"></text>
<g id="vA" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--a)"/></g>
<g id="vB" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--b)"/></g>
<g id="vC" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--c)"/></g>
<g id="pp" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="6" fill="currentColor"/></g>
<text id="lA" text-anchor="middle"></text><text id="lB" text-anchor="middle"></text><text id="lC" text-anchor="middle"></text>
<text id="wA" text-anchor="middle" style="font-size:17px;font-weight:700;fill:var(--a)"></text>
<text id="wB" text-anchor="middle" style="font-size:17px;font-weight:700;fill:var(--b)"></text>
<text id="wC" text-anchor="middle" style="font-size:17px;font-weight:700;fill:var(--c)"></text>
</svg>
<div style="display:grid;grid-template-columns:auto 1fr 3.5em;gap:4px 10px;align-items:center;margin-top:10px">
<label for="sA" style="color:var(--a)"><b>wA</b></label><input id="sA" type="range" min="0" max="1" step="0.01"><span id="nA"></span>
<label for="sB" style="color:var(--b)"><b>wB</b></label><input id="sB" type="range" min="0" max="1" step="0.01"><span id="nB"></span>
<label for="sC" style="color:var(--c)"><b>wC</b></label><input id="sC" type="range" min="0" max="1" step="0.01"><span id="nC"></span>
</div>
<div style="margin-top:10px"><button id="mVec" type="button" aria-pressed="true" style="font-weight:700">Vecteurs</button> <button id="mAreas" type="button" aria-pressed="false">Aires</button></div>
<div class="notation" data-view="math" style="margin:10px 0 0"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Notation mathématique" aria-label="Notation mathématique">∫</button><button type="button" data-view="code" aria-pressed="false" title="Notation code" aria-label="Notation code">&lt;/&gt;</button></div><div class="notation-math" id="calcMath"></div><pre class="notation-code" id="calc"></pre></div>
<button id="reset" type="button" style="margin-top:8px">Réinitialiser</button>
<figcaption>Deux vues du même point : Vecteurs (P = A + wB·AB + wC·AC : depuis A, on avance de wB le long de AB, puis de wC le long de AC) et Aires (un poids est une part d'aire). Glisse les sommets, glisse P, ou bouge un curseur (les deux autres poids suivent, la somme reste 1). Quand un sommet bouge, les poids restent et P suit. Quand P bouge, les poids changent. Les poids sont sur les sommets ; les nombres dans le triangle sont des aires, une simple façon de les calculer. Aucun poids n'appartient à une arête.</figcaption>
</figure>

openclare n'en stocke que deux, u = wB et v = wC. Le troisième n'est pas nécessaire : wA = 1 − u − v = 1 − 0,50 − 0,25 = 0,25. Le code obtient u et v avec des produits scalaires plutôt qu'avec des aires ; pour un point du triangle, le résultat est le même.

## Arrimer un point

1. Un arbre BVH donne le point le plus proche de la surface, et sa **face**.
2. openclare liste les triangles de cette face d'après les `loop_triangles` de Blender, groupés par `polygon_index`.
3. Pour chaque triangle il calcule (u, v), le point étant projeté sur le plan du triangle, et garde celui où `min(1−u−v, u, v)` est le plus grand : le triangle où le point est le plus à l'intérieur.
4. Le point est ramené à cet endroit : `co = a·(1−u−v) + b·u + c·v`. Les poids ne sont pas bornés.

**Aucun coin n'est choisi.** a, b, c sont les sommets du triangle gagnant, dans l'ordre que donne Blender. Source : [places()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L174-L213), [barycentrics() et located()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L275-L298), [cut_surface()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/draw.py#L171-L187).

<figure class="plate">
<svg viewBox="0 0 520 260" role="img" aria-label="Un quad convexe est coupé selon les sommets 0 et 2 ; un quad concave au sommet 3 est coupé selon les sommets 1 et 3">
<polygon points="40,220 200,220 200,60" style="fill:var(--b)" opacity=".2"/>
<polygon points="40,220 200,220 200,60 40,60" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M40,220L200,60" stroke="currentColor"/>
<circle cx="160" cy="180" r="5" style="fill:var(--a)"/>
<text x="168" y="178">P</text><text x="24" y="238">0</text><text x="204" y="238">1</text><text x="204" y="52">2</text><text x="24" y="52">3</text>
<text x="40" y="256">convexe : diagonale 0–2</text>
<polygon points="300,220 460,220 460,60 420,180" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M460,220L420,180" stroke="currentColor"/>
<path d="M300,220L460,60" stroke="currentColor" stroke-dasharray="4 4" opacity=".5"/>
<text x="284" y="238">0</text><text x="464" y="238">1</text><text x="464" y="52">2</text><text x="398" y="176">3</text>
<text x="310" y="256">concave en 3 : diagonale 1–3</text>
</svg>
<figcaption>La coupe d'un quad par Blender, vérifiée dans Blender 5.3.1. À gauche, avec le sommet 0 en (0,0) et le sommet 2 en (4,4), P = (3,1) donne u = 0,50 et v = 0,25 dans le triangle (0,1,2). Dans le triangle (0,2,3) il donne v = −0,50 : (0,1,2) l'emporte. Les n-gones suivent les mêmes étapes, avec plus de triangles.</figcaption>
</figure>

## Dans l'autre sens : du clic aux poids

Le dessin part d'une position, pas de poids. La position est **projetée sur la surface**, puis écrite dans les poids du triangle où elle tombe. Glisser P dans la figure ci-dessus est cette seconde étape.

<figure class="plate">
<svg viewBox="0 0 520 250" role="img" aria-label="Vue de profil : un point X au-dessus du plan d'un triangle est projeté perpendiculairement sur le plan en P, qui est ensuite écrit en poids">
<path d="M60,200L460,120" style="stroke:var(--b)" stroke-width="3"/>
<text x="150" y="238" style="fill:var(--b)">le plan du triangle ABC, vu de profil</text>
<path d="M260,50L281.1,155.8" stroke="currentColor" stroke-dasharray="5 4"/>
<path d="M269.3,158.2L267.1,146.4L278.8,144.2" fill="none" stroke="currentColor" opacity=".6"/>
<circle cx="260" cy="50" r="6" style="fill:var(--c)"/><circle cx="281.1" cy="155.8" r="6" style="fill:var(--a)"/>
<text x="274" y="46">X : le clic</text>
<text x="296" y="182" style="fill:var(--a)">P : le plus proche</text>
<text x="52" y="222">A</text><text x="460" y="108">B</text>
</svg>
<figcaption>X est projeté perpendiculairement sur le plan. Seul P, sur la surface, est écrit en poids.</figcaption>
</figure>

1. Un arbre BVH donne le point P de la surface le plus proche de X, et sa face. Les triangles de cette face sont alors essayés un à un.
2. Dans un triangle, on pose d = P − A, e1 = AB, e2 = AC. Résoudre d = wB·e1 + wC·e2 au sens des moindres carrés (la projection sur le plan vient avec) donne :

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Notation mathématique" aria-label="Notation mathématique">∫</button><button type="button" data-view="code" aria-pressed="false" title="Notation code" aria-label="Notation code">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mrow><mo>[</mo><mtable><mtr><mtd><msub><mi>e</mi><mn>1</mn></msub><mo>·</mo><msub><mi>e</mi><mn>1</mn></msub></mtd><mtd><msub><mi>e</mi><mn>1</mn></msub><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd></mtr><mtr><mtd><msub><mi>e</mi><mn>1</mn></msub><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd><mtd><msub><mi>e</mi><mn>2</mn></msub><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd></mtr></mtable><mo>]</mo></mrow><mrow><mo>[</mo><mtable><mtr><mtd><msub><mi>w</mi><mi>B</mi></msub></mtd></mtr><mtr><mtd><msub><mi>w</mi><mi>C</mi></msub></mtd></mtr></mtable><mo>]</mo></mrow><mo>=</mo><mrow><mo>[</mo><mtable><mtr><mtd><mi>d</mi><mo>·</mo><msub><mi>e</mi><mn>1</mn></msub></mtd></mtr><mtr><mtd><mi>d</mi><mo>·</mo><msub><mi>e</mi><mn>2</mn></msub></mtd></mtr></mtable><mo>]</mo></mrow><mspace width="2em"/><msub><mi>w</mi><mi>A</mi></msub><mo>=</mo><mn>1</mn><mo>−</mo><msub><mi>w</mi><mi>B</mi></msub><mo>−</mo><msub><mi>w</mi><mi>C</mi></msub></math></div><pre class="notation-code">[ e1·e1  e1·e2 ] [wB]   [ d·e1 ]
[ e1·e2  e2·e2 ] [wC] = [ d·e2 ]       wA = 1 − wB − wC</pre></div>

On garde le triangle où le plus petit des poids wA, wB, wC est le plus grand. Pour un triangle plat (déterminant nul), les deux poids valent 0. La position est ensuite recalculée à partir des poids : le point stocké est exactement sur son triangle. Source : [barycentrics()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L275-L291).

## Suivre une déformation

Tant que les faces restent les mêmes (sculpt sans Dyntopo, Grab, shape key, armature), rien n'est cherché : la nouvelle position se lit à partir des sommets et des poids stockés.

<figure class="plate">
<svg viewBox="0 0 600 250" role="img" aria-label="Le triangle se déforme ; le point garde les mêmes poids et sa poignée tourne avec le triangle">
<polygon points="40,200 240,200 170,60" style="fill:var(--b)" opacity=".18" stroke="currentColor"/>
<polygon points="330,170 560,215 420,40" style="fill:var(--b)" opacity=".18" stroke="currentColor"/>
<path d="M86.5,193L258.5,137" style="stroke:var(--c)" stroke-width="2"/>
<path d="M380.5,172.5L554.5,147.5" style="stroke:var(--c)" stroke-width="2"/>
<circle cx="172.5" cy="165" r="5" style="fill:var(--a)"/><circle cx="467.5" cy="160" r="5" style="fill:var(--a)"/>
<circle cx="258.5" cy="137" r="3.5" style="fill:var(--c)"/><circle cx="86.5" cy="193" r="3.5" style="fill:var(--c)"/>
<circle cx="554.5" cy="147.5" r="3.5" style="fill:var(--c)"/><circle cx="380.5" cy="172.5" r="3.5" style="fill:var(--c)"/>
<path d="M265,95H315" stroke="currentColor"/><polygon points="322,95 312,90 312,100" fill="currentColor"/>
<text x="26" y="216">a</text><text x="242" y="216">b</text><text x="166" y="50">c</text>
<text x="314" y="168">a</text><text x="564" y="230">b</text><text x="416" y="30">c</text>
<text x="60" y="240">mêmes u, v</text><text x="360" y="240">mêmes u, v ; poignée tournée</text>
</svg>
<figcaption>Le point (orange) et ses poignées (violet). Une poignée est stockée en trois coefficients sur les axes b−a, c−a et n/√|n|, avec n = (b−a)×(c−a).</figcaption>
</figure>

Source : [frame()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L161-L171), [follow()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L646-L678).

Stocker des sommets plutôt qu'un indice de triangle fait qu'un changement de diagonale ne déplace pas l'arrimage vers un autre triangle.

<figure class="plate">
<svg viewBox="0 0 520 260" role="img" aria-label="Après une déformation Blender coupe le quad selon 1-3, mais l'arrimage utilise toujours le triangle 0 1 2">
<polygon points="100,200 330,230 420,70" style="fill:var(--b)" opacity=".22"/>
<polygon points="100,200 330,230 420,70 250,150" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M330,230L250,150" stroke="currentColor"/>
<path d="M100,200L420,70" stroke="currentColor" stroke-dasharray="4 4"/>
<circle cx="295" cy="182.5" r="5" style="fill:var(--a)"/>
<text x="82" y="214">0</text><text x="334" y="248">1</text><text x="426" y="66">2</text><text x="240" y="140">3</text><text x="304" y="186">P</text>
</svg>
<figcaption>Blender coupe maintenant le quad selon 1–3 (trait plein). P reste défini sur les sommets 0, 1, 2 (en teinte). Sur un quad non plan, il peut alors se trouver un peu hors de la surface affichée. C'est lu dans le code, pas mesuré.</figcaption>
</figure>

## Quand la topologie change

La clé est `sommets:faces:coins:crc(sommets des coins):crc(tailles des faces)`. Une clé différente veut dire que les indices de sommets stockés ne sont plus fiables, et la courbe est arrimée de nouveau à partir de ses positions. Cela arrive à la fin d'une action en mode Édition, ou de retour en mode Objet après le mode Sculpt.

Chaque face porte un entier caché, `.openclare_face`, que Blender copie sur les faces qui en sont découpées. Il distingue une face coupée d'une face supprimée. Ci-dessous, un *pas* vaut 1 % de la diagonale de la boîte englobante de l'objet.

| Cas | Sort du point |
|---|---|
| Le numéro de sa face existe encore (Subdivide, Knife), ou la surface est à moins de 0,25 pas | Gardé |
| Numéro disparu, et aucune surface orientée pareil à moins de 10 pas | Disparaît |
| Numéro disparu, et le plus proche endroit de ce genre est au bord d'un trou | Disparaît |
| Numéro disparu, une face orientée pareil passe dessous (Dissolve) | Gardé |
| Pas de numéros de faces (ancien fichier, source remaillée) : à plus de 2 pas, et plus proche endroit au bord d'un trou | Disparaît |

Là où des points disparaissent, la courbe est coupée et chaque morceau finit sur le bord. Un morceau de moins de deux points est supprimé. Les points gardés sont posés sur le plus proche endroit, puis arrimés de nouveau comme ci-dessus.

<figure class="plate">
<svg viewBox="0 0 560 200" role="img" aria-label="Des faces sont supprimées sous une courbe ; la courbe est coupée et chaque morceau finit sur le bord du trou">
<path d="M20,40H250V160H20ZM20,80H250M20,120H250M77,40V160M135,40V160M192,40V160" fill="none" stroke="currentColor" opacity=".45"/>
<path d="M30,140C90,40 170,40 240,130" fill="none" style="stroke:var(--a)" stroke-width="3"/>
<path d="M310,40H540V160H310ZM310,80H540M310,120H540M367,40V160M482,40V160" fill="none" stroke="currentColor" opacity=".45"/>
<rect x="367" y="40" width="115" height="80" style="fill:var(--card)" stroke="currentColor" stroke-dasharray="5 4"/>
<path d="M320,140C334,117 350,97 367,84M482,89C498,99 514,113 530,130" fill="none" style="stroke:var(--a)" stroke-width="3"/>
<circle cx="367" cy="84" r="4.5" style="fill:var(--a)"/><circle cx="482" cy="89" r="4.5" style="fill:var(--a)"/>
<path d="M262,100H292" stroke="currentColor"/><polygon points="300,100 290,95 290,105" fill="currentColor"/>
<text x="20" y="188">une courbe</text><text x="310" y="188">faces supprimées : deux courbes</text>
</svg>
<figcaption>Supprimer les faces enlève la partie de la courbe dessinée dessus.</figcaption>
</figure>

Source : [topology_key()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L87-L99), [number_faces()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L250-L272), [reanchor()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L388-L573), [PR 469](https://github.com/marcgardent/openclare/pull/469).

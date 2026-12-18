# Arrimer un point à une face

*[English version](CURVES_IN_MESH.md)*

<p class="subtitle">Comment openclare arrime un point d'une courbe sur une face. Lu dans le code au commit <code>c552d2f</code>.</p>

## En bref

| La question | La réponse |
|---|---|
| Que garde un point arrimé ? | Les **trois sommets** d'un triangle et **deux poids**, u et v. Le troisième poids vaut 1 − u − v. |
| Comment passer d'un point 3D à un point arrimé ? | On projette le point sur la surface, ce qui donne la face qu'il touche. Dans cette face, on prend le triangle qui le contient, puis on calcule ses poids dans ce triangle. |
| Et dans l'autre sens ? | Rien n'est cherché : P = wA·A + wB·B + wC·C, avec les positions actuelles des trois sommets. |
| Pourquoi des sommets plutôt qu'un numéro de triangle ? | Pour qu'un changement de diagonale d'un quad ne déplace pas l'arrimage. |

## Ce que stocke un point

Un point garde les **trois sommets d'un triangle** et **deux de ses trois poids**.

| Propriété | Type | Sens |
|---|---|---|
| `co` | 3 flottants | Position dans l'espace de l'objet |
| `anchor_vertices` | 3 entiers | Indices a, b, c des sommets d'un triangle |
| `anchor_weights` | 2 flottants | u (poids de b), v (poids de c) ; a reçoit 1 − u − v |
| `anchor_face` | entier | Le numéro caché de la face, `.openclare_face`, qui sert seulement à savoir si la face a été supprimée. 0 si inconnu |

Les points de contrôle ajoutent `left_frame` et `right_frame` pour leurs poignées. La courbe stocke `anchored`, une clé de la topologie. Source : [courbes.py, lignes 79–107](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/loops.py#L79-L107).

## Les coordonnées barycentriques

Nous établissons trois sommets A, B et C, pris dans l'ordre du tableau des sommets de Blender, et affectons à chacun un poids : wA, wB et wC. Le point G est le centre de gravité des trois sommets ainsi pesés :

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Notation mathématique" aria-label="Notation mathématique">∫</button><button type="button" data-view="code" aria-pressed="false" title="Notation code" aria-label="Notation code">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mtable><mtr><mtd><msub><mi>w</mi><mi>A</mi></msub><mover><mrow><mi>GA</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mover><mrow><mi>GB</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mover><mrow><mi>GC</mi></mrow><mo>→</mo></mover><mo>=</mo><mn>0</mn></mtd></mtr><mtr><mtd><mover><mrow><mi>AG</mi></mrow><mo>→</mo></mover><mo>=</mo><mstyle displaystyle="true"><mfrac><mrow><msub><mi>w</mi><mi>B</mi></msub><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover></mrow><mrow><msub><mi>w</mi><mi>A</mi></msub><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub></mrow></mfrac></mstyle></mtd></mtr></mtable></math></div><pre class="notation-code">wA*GA + wB*GB + wC*GC = 0
AG = (wB*AB + wC*AC) / (wA + wB + wC)</pre></div>

On normalise en prenant wA + wB + wC = 1, et donc :

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Notation mathématique" aria-label="Notation mathématique">∫</button><button type="button" data-view="code" aria-pressed="false" title="Notation code" aria-label="Notation code">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mtable><mtr><mtd><mover><mrow><mi>AG</mi></mrow><mo>→</mo></mover><mo>=</mo><msub><mi>w</mi><mi>B</mi></msub><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover></mtd></mtr></mtable></math></div><pre class="notation-code">AG = wB*AB + wC*AC</pre></div>

Autrement dit, on établit un repère UV d'origine A, avec AB et AC comme vecteurs de base normés : wB et wC sont les coordonnées u et v de G dans ce repère.

Voici la figure géométrique interactive, où vous pouvez déplacer les points.

<figure id="demo" class="plate" data-words='{"stored": "stocké", "with": "avec", "same": "le même point à partir des trois poids"}'>
<svg id="bary" viewBox="0 -30 520 450" role="img" aria-label="Triangle interactif : glisse les sommets A, B, C ou le point G ; les poids se mettent à jour">
<defs><marker id="arB" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse" markerWidth="13" markerHeight="13" orient="auto"><path d="M0,0L10,5L0,10z" style="fill:var(--b)"/></marker><marker id="arC" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse" markerWidth="13" markerHeight="13" orient="auto"><path d="M0,0L10,5L0,10z" style="fill:var(--c)"/></marker></defs>
<polygon id="tri" fill="none" stroke="currentColor" stroke-width="1.6"/>
<g id="vec">
<marker id="arF" viewBox="0 0 10 10" refX="16" refY="5" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="12" orient="auto"><path d="M0,0L10,5L0,10z" fill="currentColor"/></marker><path id="fAB" stroke="currentColor" stroke-dasharray="5 4" opacity=".5" fill="none" marker-end="url(#arF)"/><path id="fAC" stroke="currentColor" stroke-dasharray="5 4" opacity=".5" fill="none" marker-end="url(#arF)"/>
<path id="dAQ" style="stroke:var(--b)" stroke-width="3.5" fill="none" marker-end="url(#arB)"/>
<path id="dAG" stroke="currentColor" stroke-width="1.6" stroke-dasharray="6 5" fill="none"/>
<path id="dQP" style="stroke:var(--c)" stroke-width="3.5" fill="none" marker-end="url(#arC)"/>
<text id="mB" text-anchor="middle" style="fill:var(--b)"></text><text id="mC" text-anchor="middle" style="fill:var(--c)"></text><path id="hB" fill="none" stroke-width="1.3" style="stroke:var(--b)"/><path id="hC" fill="none" stroke-width="1.3" style="stroke:var(--c)"/>
</g>
<g id="vA" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--a)"/></g>
<g id="vB" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--b)"/></g>
<g id="vC" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="7" style="fill:var(--c)"/></g>
<text id="lG" style="font-weight:700">G</text>
<g id="pp" style="cursor:grab"><circle r="16" fill="transparent"/><circle r="6" fill="currentColor"/></g>
<text id="lA" text-anchor="middle"></text><text id="lB" text-anchor="middle"></text><text id="lC" text-anchor="middle"></text>
<text id="wA" text-anchor="middle" style="font-size:17px;font-weight:700;fill:var(--a)"></text>
<text id="wB" text-anchor="middle" style="font-size:17px;font-weight:700;fill:var(--b)"></text>
<text id="wC" text-anchor="middle" style="font-size:17px;font-weight:700;fill:var(--c)"></text>
</svg>
</figure>

Pour rappel :

<ul>
<li>A est le premier sommet du tableau, l'origine O du repère ;</li>
<li>B est le deuxième sommet : <math><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>=</mo><mover><mrow><mi>u</mi></mrow><mo>→</mo></mover></math>, le premier vecteur de base normé ;</li>
<li>C est le dernier sommet : <math><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>=</mo><mover><mrow><mi>v</mi></mrow><mo>→</mo></mover></math>, le second vecteur de base normé.</li>
</ul>

## Du point 3D vers le point arrimé

On a un point G = (x, y, z) et un triangle ABC. On cherche u et v tels que :

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Notation mathématique" aria-label="Notation mathématique">∫</button><button type="button" data-view="code" aria-pressed="false" title="Notation code" aria-label="Notation code">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mover><mrow><mi>AG</mi></mrow><mo>→</mo></mover><mo>=</mo><mi>u</mi><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>+</mo><mi>v</mi><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover></math></div><pre class="notation-code">AG = u * AB + v * AC</pre></div>

D'où :

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Notation mathématique" aria-label="Notation mathématique">∫</button><button type="button" data-view="code" aria-pressed="false" title="Notation code" aria-label="Notation code">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mtable><mtr><mtd><mi>u</mi><mo>=</mo><mstyle displaystyle="true"><mfrac><mrow><mo>(</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>(</mo><mover><mrow><mi>AG</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>−</mo><mo>(</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>(</mo><mover><mrow><mi>AG</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>)</mo></mrow><mrow><mo>(</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>(</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>−</mo><msup><mrow><mo>(</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>)</mo></mrow><mn>2</mn></msup></mrow></mfrac></mstyle></mtd></mtr><mtr><mtd><mi>v</mi><mo>=</mo><mstyle displaystyle="true"><mfrac><mrow><mo>(</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>(</mo><mover><mrow><mi>AG</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>−</mo><mo>(</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>(</mo><mover><mrow><mi>AG</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>)</mo></mrow><mrow><mo>(</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>(</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>)</mo><mo>−</mo><msup><mrow><mo>(</mo><mover><mrow><mi>AB</mi></mrow><mo>→</mo></mover><mo>·</mo><mover><mrow><mi>AC</mi></mrow><mo>→</mo></mover><mo>)</mo></mrow><mn>2</mn></msup></mrow></mfrac></mstyle></mtd></mtr></mtable></math></div><pre class="notation-code">den = dot(AB, AB) * dot(AC, AC) - dot(AB, AC) ** 2
u = (dot(AC, AC) * dot(AG, AB) - dot(AB, AC) * dot(AG, AC)) / den
v = (dot(AB, AB) * dot(AG, AC) - dot(AB, AC) * dot(AG, AB)) / den</pre></div>

Si le point est hors du plan du triangle, c'est un point G′ parmi l'infinité de points qui se projettent sur le même G, et ce système donne directement les poids de G.

<figure class="plate">
<svg viewBox="0 0 520 250" role="img" aria-label="Vue de profil : un point G′ au-dessus du plan d'un triangle est projeté perpendiculairement sur le plan en G, qui est ensuite écrit en poids">
<path d="M60,200L460,120" style="stroke:var(--b)" stroke-width="3"/>
<text x="150" y="238" style="fill:var(--b)">le plan du triangle ABC, vu de profil</text>
<path d="M260,50L281.1,155.8" stroke="currentColor" stroke-dasharray="5 4"/>
<path d="M269.3,158.2L267.1,146.4L278.8,144.2" fill="none" stroke="currentColor" opacity=".6"/>
<circle cx="260" cy="50" r="6" style="fill:var(--c)"/><circle cx="281.1" cy="155.8" r="6" style="fill:var(--a)"/>
<text x="274" y="46">G′ : le point 3D</text>
<text x="296" y="182" style="fill:var(--a)">G : le plus proche</text>
<text x="52" y="222">A</text><text x="460" y="108">B</text>
</svg>
<figcaption>G′ est projeté perpendiculairement sur le plan.</figcaption>
</figure>

Quand l'utilisateur clique dans le viewport, le triangle n'est pas encore connu, donc :

1. Un arbre BVH donne le point G de la surface le plus proche de G′, et sa **face**.
2. openclare liste les triangles de cette face d'après les `loop_triangles` de Blender, groupés par `polygon_index`, et résout le système dans chacun.
3. On garde le triangle où le plus petit des poids wA, wB, wC est le plus grand : celui où le point est le plus à l'intérieur. Pour un triangle plat (déterminant nul), les deux poids valent 0.
4. La position est recalculée à partir des poids : le point stocké est exactement sur son triangle. Les poids ne sont pas bornés.

## Quand la face est un quad ou un n-gone, comment trouver le triangle ?

**Aucun coin n'est choisi.** A, B, C sont les sommets du triangle gagnant, dans l'ordre que donne Blender. Source : [places()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L174-L213), [barycentrics() et located()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L275-L298), [cut_surface()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/draw.py#L171-L187).

<figure class="plate">
<svg viewBox="0 0 520 260" role="img" aria-label="Un quad convexe est coupé selon les sommets 0 et 2 ; un quad concave au sommet 3 est coupé selon les sommets 1 et 3">
<polygon points="40,220 200,220 200,60" style="fill:var(--b)" opacity=".2"/>
<polygon points="40,220 200,220 200,60 40,60" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M40,220L200,60" stroke="currentColor"/>
<circle cx="160" cy="180" r="5" style="fill:var(--a)"/>
<text x="168" y="178">G</text><text x="24" y="238">0</text><text x="204" y="238">1</text><text x="204" y="52">2</text><text x="24" y="52">3</text>
<text x="40" y="256">convexe : diagonale 0–2</text>
<polygon points="300,220 460,220 460,60 420,180" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M460,220L420,180" stroke="currentColor"/>
<path d="M300,220L460,60" stroke="currentColor" stroke-dasharray="4 4" opacity=".5"/>
<text x="284" y="238">0</text><text x="464" y="238">1</text><text x="464" y="52">2</text><text x="398" y="176">3</text>
<text x="310" y="256">concave en 3 : diagonale 1–3</text>
</svg>
<figcaption>La coupe d'un quad par Blender, vérifiée dans Blender 5.3.1. À gauche, avec le sommet 0 en (0,0) et le sommet 2 en (4,4), G = (3,1) donne u = 0,50 et v = 0,25 dans le triangle (0,1,2). Dans le triangle (0,2,3) il donne v = −0,50 : (0,1,2) l'emporte. Les n-gones suivent les mêmes étapes, avec plus de triangles.</figcaption>
</figure>

## Du point arrimé vers le point 3D

Dans ce sens, c'est gratuit : la position se lit dans les trois sommets stockés, à leurs positions actuelles, et les deux poids stockés.

<div class="notation" data-view="math"><div class="notation-switch"><button type="button" data-view="math" aria-pressed="true" title="Notation mathématique" aria-label="Notation mathématique">∫</button><button type="button" data-view="code" aria-pressed="false" title="Notation code" aria-label="Notation code">&lt;/&gt;</button></div><div class="notation-math"><math display="block"><mtable><mtr><mtd><mi>P</mi><mo>=</mo><msub><mi>w</mi><mi>A</mi></msub><mi>A</mi><mo>+</mo><msub><mi>w</mi><mi>B</mi></msub><mi>B</mi><mo>+</mo><msub><mi>w</mi><mi>C</mi></msub><mi>C</mi></mtd></mtr><mtr><mtd><msub><mi>w</mi><mi>B</mi></msub><mo>=</mo><mi>u</mi><mo>,</mo><mspace width="1em"/><msub><mi>w</mi><mi>C</mi></msub><mo>=</mo><mi>v</mi><mo>,</mo><mspace width="1em"/><msub><mi>w</mi><mi>A</mi></msub><mo>=</mo><mn>1</mn><mo>−</mo><mi>u</mi><mo>−</mo><mi>v</mi></mtd></mtr></mtable></math></div><pre class="notation-code">def located(vertices, weights, positions):
    a, b, c = (positions[vertices[:, k]] for k in range(3))
    u, v = weights[:, :1], weights[:, 1:]
    return a * (1.0 - u - v) + b * u + c * v</pre></div>

Source : [located()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L275-L298).

# Les géodésiques

*[English version](GEODESICS.md)*

<p class="subtitle">Ce qu'est une géodésique, comment on la trouve sur un maillage en dépliant des triangles, en quoi elle diffère d'un plus court chemin, ce que la courbure lui fait, et où openclare s'en sert. Le code est lu au commit <code>f684acc</code>.</p>

## La réponse courte

| La question | La réponse |
|---|---|
| Qu'est-ce qu'une géodésique ? | La ligne la plus droite que l'on puisse tracer **sur** une surface, sans la quitter et sans tourner ni à gauche ni à droite. Sur un plan, une droite. Sur une sphère, un grand cercle. |
| Est-ce le plus court chemin ? | **Localement** oui : un petit morceau est le plus court chemin entre ses bouts. Sur une longue distance, pas toujours (plus bas). |
| Comment la trouve-t-on sur un maillage ? | En **dépliant** : chaque triangle traversé est tourné autour de l'arête qu'il partage avec le précédent, jusqu'à ce que les deux soient dans un même plan. Dans ce plan, la géodésique est une droite. |
| Que change la courbure ? | Les droites ne se comportent plus comme sur le papier : sur une sphère deux géodésiques parties parallèles se rejoignent, sur une selle elles s'écartent. Sur un maillage la courbure est dans les **sommets**. |
| Où openclare s'en sert-il ? | Dans les **pas** d'un segment de Bezier roulé ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)). Chaque pas est une géodésique ; la courbe faite des pas n'en est pas une. |

## Droit sur une surface

Prends un crayon et un compas. Sur une feuille plane, le compas trace un cercle, et le plus court chemin du centre au cercle suit un rayon, une droite. Trace le même cercle sur la peau d'un ballon : c'est toujours un cercle, son rayon est toujours le plus court chemin depuis le centre, et ce rayon est une **géodésique**. Un marcheur qui avance sans jamais tourner le volant suit une géodésique. Un fil tendu sur une surface lisse aussi, tant qu'il ne passe pas par-dessus une arête vive.

La définition utilisable par un ordinateur est celle du marcheur : une courbe dont l'**accélération le long de la surface est nulle**. La courbe peut encore se courber dans l'espace, parce que la surface se courbe ; elle ne se courbe pas *sur* la surface. La taille de ce virage de côté, mesurée dans la surface, est la **courbure géodésique**. Une géodésique est une courbe où elle est nulle partout. Un parallèle du globe n'est pas une géodésique (sauf l'équateur) : qui le suit doit tourner sans cesse vers le pôle.

## Déplier les triangles

Un pas est une **longueur** `L` à marcher, dans une **direction** `d` située dans le plan du triangle courant. Dans un triangle la marche est une droite. À une arête elle continue dans le triangle suivant, sans rien ajouter ni perdre : la longueur déjà marchée est retranchée de `L`, et le reste est marché plus loin. Le code est [trace()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/crates/openclare/src/surface.rs#L177-L240). Pour un triangle de normale `n`, de point courant `p`, et `left` la longueur restant à marcher :

1. **Quelle arête est touchée.** Pour chaque arête de `a` à `b`, on prend son vecteur sortant unitaire `o = (b − a) × n`, normalisé. La marche sort par elle si `d · o > 0`, et atteint l'arête après `t = ((a − p) · o) / (d · o)`. L'arête de plus petit `t` est celle touchée.
2. **S'arrêter ou traverser.** Si `t ≥ left`, le pas finit dans le triangle : `p ← p + left · d`. Sinon `p ← p + t · d`, `left ← left − t`, et la marche traverse.
3. **Traverser l'arête.** Soit `n'` la normale du triangle suivant et `e` le vecteur unitaire de l'arête commune. L'angle entre les deux triangles est `α = atan2((n × n') · e, n · n')`. On tourne `d` (et le repère transporté avec) de `α` autour de `e`. La position ne bouge pas : elle est sur l'arête. Puis on aplatit `d` dans le plan du triangle suivant, et on retourne en 1 avec le nouveau triangle.

La longueur du pas n'est donc jamais recalculée : le point avance seulement le long de `d` de `t`, et à l'arête seule la **direction** tourne, de l'angle entre les faces. Tourner le triangle suivant de `α` le met dans le plan du premier, donc `d` garde le même angle avec l'arête des deux côtés : c'est une droite sur la feuille. Sur une partie plate `α = 0` et rien ne tourne.

<figure class="plate">
<svg viewBox="0 0 640 220" role="img" aria-label="Les deux mêmes faces vues par la tranche : marche pliée à gauche, marche droite après avoir mis la face 2 à plat à droite">
<text x="20" y="26" style="font-weight:700">tranche : la marche se plie</text>
<path d="M30,170L190,170" stroke="currentColor" stroke-width="3"/><path d="M190,170L282,93" stroke="currentColor" stroke-width="3" opacity=".6"/>
<polyline points="70,170 190,170 251,119" fill="none" style="stroke:var(--a)" stroke-width="4" stroke-linejoin="round"/>
<circle cx="190" cy="170" r="5" style="fill:var(--b)"/>
<path d="M222,170A32,32 0 0 0 215,150" fill="none" stroke="currentColor"/><text x="228" y="158">α</text>
<text x="80" y="196">face 1</text><text x="250" y="84">face 2</text><text x="170" y="196">arête</text>
<text x="340" y="26" style="font-weight:700">face 2 à plat : elle est droite</text>
<path d="M360,170L500,170" stroke="currentColor" stroke-width="3"/><path d="M500,170L620,170" stroke="currentColor" stroke-width="3" opacity=".6"/>
<path d="M500,170L592,93" stroke="currentColor" stroke-dasharray="4 4" opacity=".5"/>
<path d="M552,170A52,52 0 0 0 541,138" fill="none" stroke="currentColor" marker-end="none"/><text x="558" y="152">α</text>
<polyline points="400,170 500,170 580,170" fill="none" style="stroke:var(--a)" stroke-width="4"/>
<circle cx="500" cy="170" r="5" style="fill:var(--b)"/>
<text x="400" y="196">face 1</text><text x="560" y="196">face 2</text><text x="480" y="196">arête</text>
</svg>
<figcaption>Les deux mêmes faces et la même marche (orange), dessinées deux fois, pas quatre triangles. À gauche : vue par la tranche, les faces se rejoignent à l'arête avec un angle α entre elles, donc la marche s'y plie. À droite : la face 2 tournée autour de l'arête de α jusqu'à être à plat. La marche est maintenant une seule droite. Seule sa direction a tourné à l'arête, de α.</figcaption>
</figure>

## Plus court chemin ou ligne droite

Les deux idées sont voisines et ne sont pas les mêmes.

- Le **plus court chemin** entre deux points est la moins longue de toutes les courbes de la surface qui les joignent. C'est une question de *longueur*.
- Une **géodésique** est une courbe qui va droit en chacun de ses points. C'est une question de *direction*.

Tout plus court chemin est une géodésique, sauf là où il doit contourner un sommet. Toute géodésique n'est pas un plus court chemin. Fais le tour de la Terre par l'équateur : géodésique d'un bout à l'autre, mais le retour est plus court passé un demi-tour. Deux points d'une sphère ont deux géodésiques entre eux, le petit et le grand arc du grand cercle, et une seule est la plus courte.

Sur un maillage il y a un cas de plus. Autour d'un sommet, les faces se déplient en un coin. Si le coin fait **moins d'un demi-tour** entre les deux points, la droite tient dedans : c'est une géodésique, et le plus court chemin. S'il fait **plus d'un demi-tour**, la droite sortirait du coin, il n'y a donc pas de droite de ce côté : le plus court chemin se plie et passe **par le sommet**. Ce chemin plié est le plus court, et n'est pas une géodésique.

<figure id="geo" class="plate" data-words='{"side":"côté","side1":"côté 1, un bord du sommet","side2":"côté 2, l autre bord","angle":"coin","straight":"une géodésique","bent":"pas de droite : se plie au sommet","length":"longueur","geodesics":"géodésiques entre A et B","longer":"deux droites de longueurs différentes : la plus longue est une géodésique et n est pas la plus courte","none":"le plus court chemin passe par le sommet","total":"angle total autour du sommet","sphere":"moins d un tour : comme un sommet de sphère","saddle":"plus d un tour : comme une selle","flat":"un tour : plat"}'>
<div class="roll-views">
<svg viewBox="0 0 300 260" role="img" aria-label="Le premier côté du sommet, déplié en un coin du plan, avec la droite de A à B ou le chemin plié par le sommet">
<path id="pW" style="fill:var(--b)" opacity=".16" stroke="currentColor"/>
<text id="t_side1" x="10" y="20" style="font-weight:700"></text>
<polyline id="pOff" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="3 4" opacity=".6"/>
<polyline id="pPath" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<circle cx="150" cy="130" r="4" fill="currentColor"/>
<text id="pAng" font-size="13">0</text>
<g id="pA"><circle r="6" style="fill:var(--a)"/><text x="-4" y="20">A</text></g>
<g id="pB"><circle r="6" style="fill:var(--a)"/><text x="8" y="-8">B</text></g>
<text id="pShort" x="10" y="248">chemin le plus court</text>
</svg>
<svg viewBox="0 0 300 260" role="img" aria-label="Le second côté du sommet, déplié en un coin du plan, avec la droite de A à B ou le chemin plié par le sommet">
<path id="qW" style="fill:var(--b)" opacity=".16" stroke="currentColor"/>
<text id="t_side2" x="10" y="20" style="font-weight:700"></text>
<polyline id="qOff" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="3 4" opacity=".6"/>
<polyline id="qPath" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<circle cx="150" cy="130" r="4" fill="currentColor"/>
<text id="qAng" font-size="13">0</text>
<g id="qA"><circle r="6" style="fill:var(--a)"/><text x="-4" y="20">A</text></g>
<g id="qB"><circle r="6" style="fill:var(--a)"/><text x="8" y="-8">B</text></g>
<text id="qShort" x="10" y="248">chemin le plus court</text>
</svg>
</div>
<div class="roll-controls">
<label for="inTotal">angle total</label><input id="inTotal" type="range" min="200" max="420" step="1"><span id="gTotal"></span>
<label for="inPhi">A à B, côté 1</label><input id="inPhi" type="range" min="20" max="280" step="1"><span id="gPhi"></span>
</div>
<div id="gOut" class="roll-out"></div>
<button id="gReset" type="button" style="margin-top:8px">Réinitialiser</button>
<figcaption>Un sommet de maillage avec deux points A et B de part et d'autre, ouvert le long d'une couture et mis à plat. Les angles de toutes les faces autour du sommet font le total du premier curseur ; le second dit ce qui s'en trouve entre A et B du premier côté, et le reste est du second. Chaque côté est un coin du plan. Tant qu'un coin fait moins de 180°, la droite de A à B (orange) reste dedans et c'est une géodésique. Au-delà de 180° la droite (pointillée) sort de la feuille, et le chemin (orange) se plie au sommet. Mets le total à 300° (un sommet de sphère) et bouge le second curseur : sur une partie de la course les deux côtés sont droits, et le plus court des deux est le plus court chemin. Le coin est dessiné enroulé au-delà d'un tour.</figcaption>
</figure>

## La courbure : la sphère et la selle

Sur un plan les angles d'un triangle font 180° et deux droites parallèles ne se rejoignent jamais. Une surface courbe casse les deux règles, et une géodésique le montre.

| Surface | Angles d'un triangle géodésique | Deux géodésiques parties parallèles | Angles autour d'un sommet du maillage |
|---|---|---|---|
| Plan, cylindre, cône loin de sa pointe | exactement 180° | restent à la même distance | exactement 360° |
| **Sphère** (courbure positive) | **plus** de 180° | **se rejoignent** (deux méridiens se rejoignent au pôle) | **moins** de 360° |
| **Selle** (courbure négative) | **moins** de 180° | **s'écartent** | **plus** de 360° |

Sur un maillage toute la courbure d'une zone est concentrée dans ses sommets, sous la forme du **défaut angulaire** de chacun : 360° moins la somme des angles des faces autour de lui. Un cube a huit coins, chacun avec trois angles droits, donc un défaut de 90° à chaque coin, et huit fois 90° font 720°, la courbure totale d'une sphère (Gauss et Bonnet). Dans une face et à travers une arête il n'y a aucune courbure : c'est pourquoi le dépliage y est exact. Les deux curseurs de la figure font un sommet avec un défaut (total sous 360°) ou un excès (au-dessus de 360°) et montrent ce qui arrive aux deux côtés.

C'est aussi pourquoi deux points peuvent avoir plusieurs géodésiques entre eux, et pourquoi une marche qui passe **exactement** par un sommet est ambiguë : avec plus ou moins de 360° autour de lui, « tout droit » n'a pas de sens unique. La règle de Polthier et Schmies est de partager l'angle total en deux parts égales de chaque côté. [trace()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/crates/openclare/src/surface.rs#L177-L240) n'a pas de cas particulier pour cela : lu dans le code, une marche qui atteint un sommet repart par l'arête qu'elle rencontre en premier. Le saut que cela provoque fait partie de ce que le roulage corrige ensuite ([Les courbes sur le maillage](CURVES_ROLLED.fr.md), le tir et ce qui reste).

## Où openclare s'en sert

Un segment de Bezier tracé entre deux points d'un maillage n'est pas une géodésique. Une cubique se courbe : elle a une poignée à chaque bout, et les poignées servent à la courber. Sa courbure géodésique n'est pas nulle. Seul le segment entre deux points *sans* poignées, une droite de la feuille, serait une géodésique.

Ce que fait openclare ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)) :

1. La cubique est tracée dans le plan du premier triangle, sur une feuille.
2. La cubique est coupée en petits pas, chacun presque droit.
3. Chaque pas est **marché sur le maillage comme une géodésique**, depuis l'endroit où le précédent s'est arrêté, par `trace()` : à chaque arête traversée le dépliage ci-dessus, avec un repère transporté pour que le pas suivant sache de quel côté est la « gauche ».

Les **pas** sont donc des géodésiques et la **courbe** est la Bezier de la feuille roulée sur le maillage. Plus il y a de pas, plus les deux sont proches. Sur une zone qui se déplie à plat (deux faces d'un cube) le résultat est exactement la Bezier de la feuille dépliée, parce que rouler sur une zone plate ne change ni les longueurs ni les angles. Sur une zone courbe c'est ce qui s'en rapproche le plus, car une sphère ne se met pas à plat sans se déchirer : c'est pourquoi la marche doit être corrigée par le tir (étape 4 du roulage) et pourquoi un sommet avec un défaut angulaire laisse un petit reste.

<figure class="plate">
<svg viewBox="0 0 560 180" role="img" aria-label="Une courbe qui se plie, coupée en petits pas droits ; chaque pas est droit, la courbe ne l'est pas">
<path d="M30,140C110,20 230,20 290,100S440,150 530,50" fill="none" stroke="currentColor" opacity=".4" stroke-width="2"/>
<polyline points="30,140 70,86 110,53 150,38 190,36 230,52 262,76 290,100 330,128 370,139 410,137 450,118 490,86 530,50" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<g style="fill:var(--a)"><circle cx="70" cy="86" r="3"/><circle cx="110" cy="53" r="3"/><circle cx="150" cy="38" r="3"/><circle cx="190" cy="36" r="3"/><circle cx="230" cy="52" r="3"/><circle cx="262" cy="76" r="3"/><circle cx="330" cy="128" r="3"/><circle cx="370" cy="139" r="3"/><circle cx="410" cy="137" r="3"/><circle cx="450" cy="118" r="3"/><circle cx="490" cy="86" r="3"/></g>
<text x="30" y="168">une courbe tracée sur la feuille, coupée en pas ; chaque pas, marché sur le maillage, est une géodésique</text>
</svg>
<figcaption>Le segment de Bezier n'est pas une géodésique, ses pas le sont. La courbe grise est la Bezier de la feuille, la ligne orange les pas. Chaque morceau droit est posé sur le maillage en dépliant les triangles qu'il traverse.</figcaption>
</figure>

Un point de contrôle déplacé par l'utilisateur avance par petits pas, chacun dans le plan de la surface où il se trouve ([Édition](CURVES_ROLLED.fr.md)) : la même idée à l'échelle d'un geste.

## Non vérifié ici

- Le texte sur les géodésiques les plus droites de Polthier et Schmies est le principe nommé dans l'en-tête du code ; le partage égal de l'angle total à un sommet est la règle publiée, pas quelque chose lu dans `trace()` (qui n'a pas ce cas).
- La figure montre **un seul** sommet, avec des rayons de 1 et 1,2. Elle montre le principe du coin et du chemin plié, pas la marche sur un maillage, où des triangles d'angles différents se suivent.
- Ce qui est dit de la sphère et de la selle (somme des angles d'un triangle, parallèles qui se rejoignent ou s'écartent, Gauss et Bonnet) est classique en géométrie différentielle, pas une mesure d'openclare.
- Que chaque pas soit une géodésique est lu dans `trace()` : une marche droite dans chaque triangle, dépliée à chaque arête. Rien ici ne mesure à quel point une marche est proche d'une vraie géodésique sur un sculpt donné.

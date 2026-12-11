# Les géodésiques

*[English version](GEODESICS.md)*

<p class="subtitle">Ce qu'est une géodésique sur un maillage de triangles plats : une droite du plan euclidien obtenue en dépliant les triangles, les angles discrets des sommets étant le seul endroit où ce n'est pas plat. Le code est lu au commit <code>f684acc</code>.</p>

## La réponse courte

| La question | La réponse |
|---|---|
| Quelle est notre surface ? | Des **triangles** plats dans l'espace 3D, collés par leurs arêtes. Rien d'autre : ni sphère parfaite, ni tore. |
| Qu'est-ce qu'une géodésique dessus ? | Une ligne **droite dans le plan euclidien** une fois dépliés dans ce plan les triangles qu'elle traverse. |
| Que coûte le dépliage ? | Rien à travers une **arête** : deux triangles posés dans un même plan gardent toutes leurs longueurs et leurs angles. |
| Où la surface n'est-elle pas plate ? | Seulement aux **sommets**, où les angles des faces ne font pas 360°. L'angle qui manque ou qui est en trop est toute la courbure qu'il y a. |
| Où openclare s'en sert-il ? | Dans les **pas** d'un segment de Bezier roulé ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)). Chaque pas est une géodésique ; la courbe faite des pas n'en est pas une. |

## Des polygones 3D au plan euclidien

Un triangle du maillage est un morceau de plan, posé quelque part en 3D. Dans son propre plan on sait tout faire : longueurs, angles, droites sont la géométrie de l'école, celle d'Euclide. Toute la méthode consiste à **ramener les triangles dans un seul plan** pour s'en servir.

Deux triangles qui partagent une arête se posent dans un même plan en tournant l'un autour de l'arête. Cela garde toutes les longueurs et tous les angles dans chaque triangle, et l'arête ne bouge pas. Les deux triangles ensemble sont donc aussi un morceau du plan euclidien. Une bande de triangles, chacun tourné sur le précédent, est une bande de papier à plat : c'est une **carte** du maillage, et sur une carte une droite est simplement une droite.

Une **géodésique** du maillage est alors : une ligne droite sur la carte des triangles qu'elle traverse. La marcher est un problème de plan.

### Le pas à travers une arête

Un pas est une **longueur** `L` à marcher, dans une **direction** `d` située dans le plan du triangle courant. Dans un triangle la marche est droite. À une arête elle continue dans le triangle suivant, et la longueur déjà marchée est retranchée de `L`. Le code est [trace()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/crates/openclare/src/surface.rs#L177-L240). Pour un triangle de normale `n`, de point courant `p`, et `left` la longueur restant à marcher :

1. **Quelle arête est touchée.** Pour chaque arête de `a` à `b`, on prend son vecteur sortant unitaire `o = (b − a) × n`, normalisé. La marche sort par elle si `d · o > 0`, et atteint l'arête après `t = ((a − p) · o) / (d · o)`. L'arête de plus petit `t` est celle touchée.
2. **S'arrêter ou traverser.** Si `t ≥ left`, le pas finit dans le triangle : `p ← p + left · d`. Sinon `p ← p + t · d`, `left ← left − t`, et la marche traverse.
3. **Traverser l'arête.** Soit `n'` la normale du triangle suivant et `e` le vecteur unitaire de l'arête commune. L'angle entre les deux triangles est `α = atan2((n × n') · e, n · n')`. On tourne `d` (et le repère transporté avec) de `α` autour de `e` : c'est tourner le triangle suivant dans le plan du premier. La position ne bouge pas, elle est sur l'arête. On aplatit `d` dans le plan du triangle suivant, et on retourne en 1.

La longueur du pas n'est jamais recalculée : le point avance le long de `d` de `t`, et à l'arête seule la **direction** tourne, de l'angle entre les faces. Sur une partie plate `α = 0` et rien ne tourne.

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

## Autour d'un sommet : les angles discrets

Les arêtes sont faciles : deux faces, un angle `α`, la carte est exacte. Un **sommet** est différent. Autour de lui se rejoignent plusieurs faces, chacune avec un angle au sommet, et ces **angles font un total `Θ`**. Sur une feuille plate `Θ = 360°`. Les faces autour du sommet se déplient alors en un disque complet et tout va bien.

Sur un maillage `Θ` n'est en général pas 360° :

- `Θ < 360°` : un sommet **convexe** (le coin d'un cube : trois angles droits, `Θ = 270°`). Les faces ne se mettent pas à plat tout autour : il reste un trou.
- `Θ > 360°` : un sommet de **selle**. Les faces se chevauchent à plat : il y en a trop.

La différence `360° − Θ` est le **défaut angulaire** du sommet, et toute la courbure du maillage est là, dans les sommets, en degrés entiers que l'on lit sur les faces. Il n'y a aucune courbure dans une face ni à travers une arête. Un cube a huit coins de défaut 90° : 720° en tout, ce que dit le théorème de Gauss–Bonnet pour toute surface fermée de la topologie d'une sphère. Il n'y a pas besoin d'une sphère parfaite : le compte se fait sur les polygones.

Pour mettre un sommet en carte, on **ouvre les faces le long d'une arête** (une couture) et on les met à plat : elles forment un **coin** du plan d'angle `Θ`. Entre deux points A et B il y a deux chemins autour du sommet, un de chaque côté de la couture, chacun un coin. La figure montre les deux.

<figure id="geo" class="plate" data-words='{"side":"côté","side1":"côté 1, un bord du sommet","side2":"côté 2, l autre bord","angle":"coin","straight":"une géodésique","bent":"pas de droite : se plie au sommet","length":"longueur","geodesics":"géodésiques entre A et B","longer":"deux droites de longueurs différentes : la plus longue est une géodésique et n est pas la plus courte","none":"le plus court chemin passe par le sommet","total":"angle total autour du sommet","sphere":"moins d un tour : sommet convexe","saddle":"plus d un tour : sommet de selle","flat":"un tour : plat"}'>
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
<figcaption>Un sommet de maillage avec deux points A et B de part et d'autre, ouvert le long d'une couture et mis à plat. Les angles de toutes les faces autour du sommet font le total du premier curseur ; le second dit ce qui s'en trouve entre A et B du premier côté, et le reste est du second. Chaque côté est un coin du plan. Tant qu'un coin fait moins de 180°, la droite de A à B (orange) reste dedans et c'est une géodésique. Au-delà de 180° la droite (pointillée) sort de la feuille, et le chemin (orange) se plie au sommet. Mets le total à 300° (un sommet convexe) et bouge le second curseur : sur une partie de la course les deux côtés sont droits, et le plus court des deux est le plus court chemin. Le coin est dessiné enroulé au-delà d'un tour.</figcaption>
</figure>

Sur un coin de moins de 180° entre A et B, la droite reste dans le coin : c'est une géodésique et le plus court chemin de ce côté. Au-delà de 180°, la droite sortirait du coin. Il n'y a pas de droite de ce côté : le plus court chemin se plie et passe par le sommet, et ce chemin plié n'est pas une géodésique. Essaie le total à 300° en bougeant le second curseur, puis 420° et 210° pour voir les deux côtés pliés.

Une marche qui arrive **exactement** sur un sommet est ambiguë pour la même raison : quand `Θ ≠ 360°`, « tout droit » n'a pas de sens unique. La règle de Polthier et Schmies, que nomme l'en-tête du code, partage `Θ` en deux parts égales. `trace()` n'a pas de cas particulier pour cela : lu dans le code, une marche qui atteint un sommet repart par l'arête qu'elle rencontre en premier.

## Géodésique et plus court chemin

Des idées voisines, pas les mêmes. Le **plus court chemin** entre deux points est une question de longueur. Une **géodésique** est une question de direction : droite en chaque point de la carte. Un plus court chemin est une géodésique sauf là où il se plie à un sommet avec `Θ > 180°` de son côté, comme dans la figure. Une géodésique n'est pas toujours un plus court chemin : entre A et B la figure peut montrer deux droites de longueurs différentes, et seule la plus courte est le plus court chemin.

## Où openclare s'en sert

Un segment de Bezier entre deux points du maillage n'est pas une géodésique : une cubique se courbe, ses poignées servent à la courber. Seul un segment sans poignées, droit sur la carte, en serait une.

Ce que fait openclare ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)) :

1. La cubique est tracée dans le plan du premier triangle, sur une feuille.
2. La cubique est coupée en petits pas, chacun presque droit.
3. Chaque pas est **marché sur le maillage** par `trace()` comme ci-dessus, depuis l'endroit où le précédent s'est arrêté, avec un repère transporté pour que le pas suivant sache de quel côté est la « gauche ».

Les **pas** sont des géodésiques et la **courbe** est la Bezier de la feuille roulée sur le maillage. Plus il y a de pas, plus les deux sont proches. Sur une zone qui se déplie à plat (deux faces d'un cube, `Θ = 360°` à chaque sommet intérieur) le résultat est exactement la Bezier de la feuille dépliée. Près d'un sommet à défaut angulaire la feuille ne peut pas être exacte, c'est pourquoi la marche est corrigée par le tir et laisse un petit reste ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)). Un point de contrôle déplacé par l'utilisateur avance par petits pas dans le plan de la surface où il se trouve : la même idée à l'échelle d'un geste.

<figure class="plate">
<svg viewBox="0 0 560 180" role="img" aria-label="Une courbe qui se plie, coupée en petits pas droits ; chaque pas est droit, la courbe ne l'est pas">
<path d="M30,140C110,20 230,20 290,100S440,150 530,50" fill="none" stroke="currentColor" opacity=".4" stroke-width="2"/>
<polyline points="30,140 70,86 110,53 150,38 190,36 230,52 262,76 290,100 330,128 370,139 410,137 450,118 490,86 530,50" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<g style="fill:var(--a)"><circle cx="70" cy="86" r="3"/><circle cx="110" cy="53" r="3"/><circle cx="150" cy="38" r="3"/><circle cx="190" cy="36" r="3"/><circle cx="230" cy="52" r="3"/><circle cx="262" cy="76" r="3"/><circle cx="330" cy="128" r="3"/><circle cx="370" cy="139" r="3"/><circle cx="410" cy="137" r="3"/><circle cx="450" cy="118" r="3"/><circle cx="490" cy="86" r="3"/></g>
<text x="30" y="168">une courbe tracée sur la feuille, coupée en pas ; chaque pas, marché sur le maillage, est une géodésique</text>
</svg>
<figcaption>Le segment de Bezier n'est pas une géodésique, ses pas le sont. La courbe grise est la Bezier de la feuille, la ligne orange les pas. Chaque morceau droit est posé sur le maillage en dépliant les triangles qu'il traverse.</figcaption>
</figure>

## Non vérifié ici

- Le partage égal de `Θ` à un sommet est la règle publiée, pas quelque chose dans `trace()`, qui n'a pas ce cas.
- La figure montre **un seul** sommet, avec des rayons de 1 et 1,2. Elle montre le coin et le chemin plié, pas une marche sur un maillage où beaucoup de sommets se suivent.
- Le compte de Gauss–Bonnet (720° pour un cube) est un résultat classique de géométrie discrète, pas une mesure d'openclare.
- Que chaque pas soit une géodésique est lu dans `trace()` : une marche droite dans chaque triangle, dépliée à chaque arête. Rien ici ne mesure à quel point une marche est proche d'une vraie géodésique sur un sculpt donné.

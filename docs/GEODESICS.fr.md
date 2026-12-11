# Les géodésiques

*[English version](GEODESICS.md)*

<p class="subtitle">Ce qu'est une géodésique sur un maillage de triangles plats : une droite du plan, obtenue en dépliant les triangles. Les angles des sommets sont le seul endroit où le maillage n'est pas plat. Le code est lu au commit <code>f684acc</code>.</p>

## En bref

Une **géodésique** est le chemin le plus droit que l'on puisse suivre sur une surface sans la quitter : on avance sans jamais tourner à gauche ni à droite *sur la surface*. Sur un plan, c'est une droite. Sur un maillage, c'est ce que cette page explique.

| La question | La réponse |
|---|---|
| Quelle est notre surface ? | Des **triangles** plats dans l'espace 3D, collés par leurs arêtes. Rien d'autre : ni sphère parfaite, ni tore. |
| Qu'est-ce qu'une géodésique sur ce maillage ? | Une ligne qui devient une **droite** quand on déplie dans un plan les triangles qu'elle traverse. |
| Que perd-on en dépliant ? | Rien quand on passe une **arête** : deux triangles mis dans un même plan gardent toutes leurs longueurs et tous leurs angles. |
| Où le maillage n'est-il pas plat ? | Seulement aux **sommets**, quand les angles des faces autour du sommet ne font pas 360°. L'angle qui manque ou qui dépasse est toute la courbure. |
| À quoi sert-elle dans openclare ? | Aux **pas** d'un segment de Bezier posé sur le maillage ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)). Chaque pas est une géodésique ; la courbe formée par les pas n'en est pas une. |

## Des polygones 3D au plan

Un triangle du maillage est un morceau de plan, placé quelque part dans l'espace. Dans son plan, la géométrie est la plus simple qui soit : la géométrie euclidienne ordinaire, avec ses longueurs, ses angles et ses droites. L'idée est donc de **mettre les triangles dans un seul plan**, pour y calculer avec elle.

Deux triangles qui ont une arête commune se mettent dans un même plan en faisant pivoter l'un autour de cette arête. Les longueurs et les angles de chaque triangle ne changent pas, et l'arête reste en place. Les deux triangles forment alors un morceau de plan. Une bande de triangles, chacun rabattu sur le précédent, donne une bande de papier à plat : c'est le **patron** du maillage. Sur ce patron, une droite est une vraie droite.

Une **géodésique** du maillage est une ligne qui est droite sur le patron des triangles qu'elle traverse. La suivre revient à tracer une droite dans un plan.

### Ce n'est pas un dépliage UV

Si tu as l'habitude des UV, oublie le réflexe « on ne peut pas mettre une surface 3D à plat sans la déformer ». Il est vrai pour une carte UV, qui met **tout** un objet à plat d'un coup. Ici, c'est autre chose :

- On ne déplie **que la bande de triangles que le trajet traverse**, un triangle à la fois, jamais l'objet entier.
- Chaque rabattement (un triangle tourné autour de son arête commune avec le précédent) est une **rotation** : elle ne déforme rien, ni longueur ni angle. Le patron est **exact**, pas approché, et on n'optimise ni étirement ni distorsion.
- La seule chose qui empêche de mettre un maillage entier à plat, c'est la courbure, et elle est dans les **sommets** (voir plus bas). Une bande de triangles qui évite de tourner autour d'un sommet se met à plat sans problème.
- Le patron n'est pas conservé : on le recalcule à mesure que le trajet avance, et on n'en garde que le résultat, des points sur le maillage.

### Le pas à travers une arête

Un pas a une **longueur** `L` à parcourir et une **direction** `d`, située dans le plan du triangle où l'on est. Dans un triangle, on avance en ligne droite. Arrivé à une arête, on continue dans le triangle suivant, avec la longueur qui reste : `L` moins ce qu'on a déjà parcouru. Le code est [trace()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/crates/openclare/src/surface.rs#L177-L240). Quelques mots de notation. La **normale** `n` d'un triangle est le vecteur unitaire (de longueur 1) perpendiculaire à son plan. Le **produit vectoriel** `u × v` est le vecteur perpendiculaire à `u` et à `v`. Dans un triangle de normale `n`, avec `p` le point courant et `left` la longueur qui reste :

1. **Quelle arête est atteinte ?** Pour chaque arête de `a` à `b`, on prend son vecteur unitaire dirigé vers l'extérieur, `o = (b − a) × n`, normalisé. `o` pointe hors du triangle, perpendiculairement à l'arête. Le produit scalaire `d · o` mesure à quelle vitesse on s'en approche : on sort par cette arête si `d · o > 0`, et on l'atteint après `t = ((a − p) · o) / (d · o)`. L'arête au plus petit `t` est la bonne.
2. **S'arrêter ou traverser ?** Si `t ≥ left`, le pas finit dans ce triangle : `p ← p + left · d`. Sinon, on avance jusqu'à l'arête (`p ← p + t · d`), il reste `left ← left − t`, et on traverse.
3. **Traverser.** Soit `n'` la normale du triangle suivant et `e` le vecteur unitaire de l'arête commune. L'angle entre les deux triangles (l'angle dièdre, celui du pli) est `α = atan2((n × n') · e, n · n')` : `atan2` donne l'angle à partir de son sinus et de son cosinus, avec le bon signe. On fait tourner `d` (et le repère transporté avec lui) de `α` autour de `e` : cela revient à rabattre le triangle suivant dans le plan du premier. Le point ne bouge pas, il est sur l'arête. On projette `d` dans le plan du nouveau triangle, et on recommence en 1.

On ne recalcule donc jamais la longueur du pas : on avance de `t` le long de `d`, et à l'arête seule la **direction** tourne, de l'angle entre les deux faces. Sur une partie plate, `α = 0` et rien ne tourne.

<figure class="plate">
<svg viewBox="0 0 640 220" role="img" aria-label="Les deux mêmes faces vues par la tranche : trajet plié à gauche, trajet droit à droite après avoir mis la face 2 à plat">
<text x="20" y="26" style="font-weight:700">tranche : le trajet se plie</text>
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
<figcaption>Les deux mêmes faces et le même trajet (en orange), dessinés deux fois : il n'y a pas quatre triangles. À gauche, vu par la tranche : les faces se rejoignent à l'arête en faisant un angle α, et le trajet se plie à cet endroit. À droite : on a tourné la face 2 de α autour de l'arête jusqu'à la mettre à plat. Le trajet est maintenant une seule droite. À l'arête, seule sa direction a tourné, de α.</figcaption>
</figure>

## Autour d'un sommet : des angles discrets

C'est ici, et seulement ici, qu'un maillage ne se met pas à plat : un sommet dont les angles ne font pas 360°.

Une arête, c'est simple : deux faces, un angle `α`, le patron est exact. Un **sommet** est différent. Plusieurs faces s'y rejoignent, chacune avec un angle au sommet, et la somme de ces angles est un **total `Θ`**. Sur une feuille plate, `Θ = 360°` : les faces se déplient en un disque complet et il n'y a pas de problème.

Sur un maillage, `Θ` est souvent différent de 360° :

- `Θ < 360°` : sommet **convexe** (le coin d'un cube : trois angles droits, `Θ = 270°`). On ne peut pas mettre les faces à plat tout autour : il reste un vide.
- `Θ > 360°` : sommet **en selle**. À plat, les faces se chevauchent : il y en a trop.

La différence `360° − Θ` est le **défaut angulaire** du sommet. Toute la courbure du maillage est là, dans les sommets, en degrés qu'on lit directement sur les faces. Il n'y en a aucune à l'intérieur d'une face ni à travers une arête. Un cube a huit coins de 90° de défaut, soit 720° au total : c'est ce que dit le théorème de Gauss–Bonnet : sur toute surface fermée de la forme d'une sphère, les défauts angulaires font 720° en tout, quelle que soit la forme. Pas besoin d'une sphère parfaite : le compte se fait sur les polygones.

Pour mettre un sommet à plat, on **ouvre les faces le long d'une arête** (une couture) : elles forment un **secteur** du plan, d'angle `Θ`. Entre deux points A et B, il y a deux trajets autour du sommet, un de chaque côté de la couture, chacun dans un secteur. La figure montre les deux.

<figure id="geo" class="plate" data-words='{"side":"trajet","side1":"trajet 1, d un côté du sommet","side2":"trajet 2, de l autre côté","angle":"secteur","straight":"une géodésique","bent":"pas de droite : le trajet se plie au sommet","length":"longueur","geodesics":"géodésiques entre A et B","longer":"deux droites de longueurs différentes : la plus longue est une géodésique, mais pas le plus court chemin","none":"le plus court chemin passe par le sommet","total":"angle total autour du sommet","sphere":"moins d un tour : sommet convexe","saddle":"plus d un tour : sommet de selle","flat":"un tour : plat"}'>
<div class="roll-views">
<svg viewBox="0 0 300 260" role="img" aria-label="Premier trajet autour du sommet, déplié en secteur du plan, avec la droite de A à B ou le trajet plié au sommet">
<path id="pW" style="fill:var(--b)" opacity=".16" stroke="currentColor"/>
<text id="t_side1" x="10" y="20" style="font-weight:700"></text>
<polyline id="pOff" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="3 4" opacity=".6"/>
<polyline id="pPath" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<circle cx="150" cy="130" r="4" fill="currentColor"/>
<text id="pAng" font-size="13">0</text>
<g id="pA"><circle r="6" style="fill:var(--a)"/><text x="-4" y="20">A</text></g>
<g id="pB"><circle r="6" style="fill:var(--a)"/><text x="8" y="-8">B</text></g>
<text id="pShort" x="10" y="248">plus court</text>
</svg>
<svg viewBox="0 0 300 260" role="img" aria-label="Second trajet autour du sommet, déplié en secteur du plan, avec la droite de A à B ou le trajet plié au sommet">
<path id="qW" style="fill:var(--b)" opacity=".16" stroke="currentColor"/>
<text id="t_side2" x="10" y="20" style="font-weight:700"></text>
<polyline id="qOff" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="3 4" opacity=".6"/>
<polyline id="qPath" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<circle cx="150" cy="130" r="4" fill="currentColor"/>
<text id="qAng" font-size="13">0</text>
<g id="qA"><circle r="6" style="fill:var(--a)"/><text x="-4" y="20">A</text></g>
<g id="qB"><circle r="6" style="fill:var(--a)"/><text x="8" y="-8">B</text></g>
<text id="qShort" x="10" y="248">plus court</text>
</svg>
</div>
<div class="roll-controls">
<label for="inTotal">angle total</label><input id="inTotal" type="range" min="200" max="420" step="1"><span id="gTotal"></span>
<label for="inPhi">A à B, trajet 1</label><input id="inPhi" type="range" min="20" max="280" step="1"><span id="gPhi"></span>
</div>
<div id="gOut" class="roll-out"></div>
<button id="gReset" type="button" style="margin-top:8px">Réinitialiser</button>
<figcaption>Un sommet du maillage, avec deux points A et B de part et d'autre. On ouvre les faces le long d'une couture et on les met à plat. Le premier curseur règle l'angle total autour du sommet (la somme des angles des faces). Le second règle la part de cet angle qui se trouve entre A et B d'un côté ; le reste est de l'autre côté. Chaque côté est un secteur du plan. Tant qu'un secteur fait moins de 180°, la droite de A à B (en orange) reste dedans : c'est une géodésique. Au-delà de 180°, la droite (en pointillés) sort du patron, et le trajet (en orange) se plie au sommet. Essaie un total de 300° (sommet convexe) en bougeant le second curseur : sur une partie de la course les deux côtés sont droits, et le plus court des deux est le plus court chemin. Au-delà d'un tour complet, le secteur est dessiné enroulé.</figcaption>
</figure>

Si le secteur entre A et B fait moins de 180°, la droite reste dans le secteur : c'est une géodésique, et le plus court chemin de ce côté. S'il fait plus de 180°, la droite sortirait du secteur. Il n'y a donc pas de droite de ce côté : le plus court chemin se plie et passe par le sommet, et ce trajet plié n'est pas une géodésique. Essaie un total de 300° en bougeant le second curseur, puis 420° avec 210° pour voir les deux côtés pliés.

Un trajet qui tombe **exactement** sur un sommet pose le même problème : quand `Θ ≠ 360°`, « tout droit » ne veut plus rien dire de précis. Pour ce cas, Polthier et Schmies (des chercheurs en géométrie discrète, cités dans l'en-tête du code) proposent de partager `Θ` en deux parts égales de chaque côté. `trace()` ne traite pas ce cas : d'après le code, un trajet qui atteint un sommet repart par la première arête qu'il rencontre.

## Géodésique ou plus court chemin

Les deux notions sont proches, sans être identiques. Le **plus court chemin** entre deux points concerne la longueur. La **géodésique** concerne la direction : droite en chaque point du patron. Un plus court chemin est une géodésique, sauf quand il se plie à un sommet dont l'angle de son côté dépasse 180°, comme dans la figure. Une géodésique n'est pas toujours un plus court chemin : entre A et B, la figure peut montrer deux droites de longueurs différentes, et seule la plus courte est le plus court chemin.

## Dans openclare

Un segment de Bezier entre deux points du maillage n'est pas une géodésique : une cubique se courbe, c'est le rôle de ses poignées. Seul un segment sans poignées, droit sur le patron, en serait une.

Voici ce que fait openclare ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)) :

1. La cubique est tracée sur une feuille, dans le plan du premier triangle.
2. Elle est découpée en petits pas, chacun presque droit.
3. Chaque pas est **posé sur le maillage** par `trace()`, comme ci-dessus, à partir de l'endroit où le précédent s'est arrêté. Un repère suit le trajet, pour que le pas suivant sache où est la gauche.

Les **pas** sont des géodésiques ; la **courbe** est la Bezier de la feuille, roulée sur le maillage. Plus il y a de pas, plus les deux sont proches. Sur une zone qui se déplie à plat (deux faces d'un cube, avec `Θ = 360°` à chaque sommet intérieur), le résultat est exactement la Bezier de la feuille dépliée. Près d'un sommet avec un défaut angulaire, la feuille ne peut pas être exacte : c'est pourquoi le tracé est corrigé par le tir et laisse un petit reste ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)). Quand l'utilisateur déplace un point de contrôle, il avance aussi par petits pas, dans le plan de la surface où il se trouve : c'est la même idée, à l'échelle d'un geste.

<figure class="plate">
<svg viewBox="0 0 560 180" role="img" aria-label="Une courbe qui se plie, coupée en petits pas droits ; chaque pas est droit, la courbe ne l'est pas">
<path d="M30,140C110,20 230,20 290,100S440,150 530,50" fill="none" stroke="currentColor" opacity=".4" stroke-width="2"/>
<polyline points="30,140 70,86 110,53 150,38 190,36 230,52 262,76 290,100 330,128 370,139 410,137 450,118 490,86 530,50" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<g style="fill:var(--a)"><circle cx="70" cy="86" r="3"/><circle cx="110" cy="53" r="3"/><circle cx="150" cy="38" r="3"/><circle cx="190" cy="36" r="3"/><circle cx="230" cy="52" r="3"/><circle cx="262" cy="76" r="3"/><circle cx="330" cy="128" r="3"/><circle cx="370" cy="139" r="3"/><circle cx="410" cy="137" r="3"/><circle cx="450" cy="118" r="3"/><circle cx="490" cy="86" r="3"/></g>
<text x="30" y="168">une courbe tracée sur la feuille, coupée en pas ; chaque pas, posé sur le maillage, est une géodésique</text>
</svg>
<figcaption>Le segment de Bezier n'est pas une géodésique, mais ses pas le sont. La courbe grise est la Bezier du patron plat, la ligne orange les pas. Chaque morceau droit est posé sur le maillage en dépliant les triangles qu'il traverse.</figcaption>
</figure>

## Ce qui n'est pas vérifié ici

- Le partage égal de `Θ` à un sommet est la règle publiée, pas ce que fait `trace()`, qui ne traite pas ce cas.
- La figure montre **un seul** sommet, avec des rayons de 1 et 1,2. Elle montre le secteur et le trajet plié, pas un parcours sur un maillage où de nombreux sommets se suivent.
- Le compte de Gauss–Bonnet (720° pour un cube) est un résultat classique de géométrie discrète, pas une mesure faite sur openclare.
- Que chaque pas soit une géodésique se lit dans `trace()` : un trajet droit dans chaque triangle, déplié à chaque arête. Rien ici ne mesure à quel point un trajet est proche d'une vraie géodésique sur un sculpt donné.

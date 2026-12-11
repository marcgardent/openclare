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

Un triangle du maillage est un morceau de plan, placé quelque part dans l'espace. Dans son plan, la géométrie est la plus simple qui soit : la géométrie euclidienne ordinaire, avec ses longueurs, ses angles et ses droites. L'idée est de **mettre bout à bout les triangles que le trajet traverse**, en faisant pivoter chacun autour de l'arête qu'il partage avec le précédent, jusqu'à ce que tous soient dans un même plan. Le trajet y est une droite, et une **géodésique** est justement un trajet qui devient une droite une fois les triangles dépliés ainsi.

Ce n'est pas un dépliage UV. Le réflexe « une surface 3D ne se met pas à plat sans déformation » vaut pour une carte UV, qui aplatit tout l'objet d'un coup. Ici on ne déplie que la bande traversée, et chaque pivotement est une rotation : ni longueur ni angle ne changent, le patron est exact. Ce qui empêche de mettre un maillage entier à plat, c'est la courbure, et elle est dans les sommets (plus bas). Le patron n'est pas conservé : on le recalcule au fil du trajet.

### Le pas à travers une arête

Un pas a une **longueur** `L` à parcourir et une **direction** `d`, dans le plan du triangle où l'on est. On avance en ligne droite jusqu'à une arête : la distance parcourue est `t`. On passe alors dans le triangle suivant et on continue avec ce qui reste, `L − t`. Le code est [trace()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/crates/openclare/src/surface.rs#L177-L240).

<figure class="plate">
<svg viewBox="0 0 660 290" font-size="13" role="img" aria-label="Une flèche droite sur quatre triangles d'un solide fermé en 3D, et les mêmes quatre triangles dépliés à plat, où la flèche est une seule droite avec la distance t jusqu'à la première arête">
<text x="20" y="22" style="font-weight:700">sur le maillage, en 3D</text><text x="350" y="22" style="font-weight:700">les triangles traversés, dépliés</text>
<polygon points="182.2,56.7 142.8,187.8 320.0,172.9" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,253.3 320.0,172.9 142.8,187.8" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,56.7 20.0,157.4 142.8,187.8" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,253.3 142.8,187.8 20.0,157.4" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,56.7 320.0,172.9 306.7,133.3" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,253.3 306.7,133.3 320.0,172.9" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,56.7 121.3,123.7 20.0,157.4" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,253.3 20.0,157.4 121.3,123.7" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,56.7 306.7,133.3 121.3,123.7" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="182.2,253.3 121.3,123.7 306.7,133.3" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polyline points="192.8,80.6 161.9,79.0 53.8,146.1 74.1,189.3 115.0,199.5" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<polygon points="115.0,199.5 104.5,191.7 102.1,201.4" style="fill:var(--a)"/>
<circle cx="192.8" cy="80.6" r="5" style="fill:var(--a)"/><text x="178.8" y="96.6">p</text>
<circle cx="161.9" cy="79.0" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<circle cx="53.8" cy="146.1" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<circle cx="74.1" cy="189.3" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<polygon points="470.5,250.0 585.9,250.0 528.2,150.0" style="fill:var(--b)" opacity="0.2" stroke="currentColor"/>
<polygon points="470.5,250.0 528.2,150.0 412.7,150.0" style="fill:var(--b)" opacity="0.38" stroke="currentColor"/>
<polygon points="470.5,50.0 412.7,150.0 528.2,150.0" style="fill:var(--b)" opacity="0.2" stroke="currentColor"/>
<polygon points="470.5,50.0 355.0,50.0 412.7,150.0" style="fill:var(--b)" opacity="0.38" stroke="currentColor"/>
<polyline points="499.3,233.3 489.7,216.7" fill="none" style="stroke:var(--a)" stroke-width="6"/>
<polyline points="489.7,216.7 451.2,150.0 432.0,116.7 412.7,83.3" fill="none" style="stroke:var(--a)" stroke-width="3.5"/>
<polygon points="412.7,83.3 414.4,96.2 423.1,91.2" style="fill:var(--a)"/>
<circle cx="499.3" cy="233.3" r="5" style="fill:var(--a)"/><text x="485.3" y="249.3">p</text>
<circle cx="489.7" cy="216.7" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<circle cx="451.2" cy="150.0" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<circle cx="432.0" cy="116.7" r="5" fill="none" style="stroke:var(--b)" stroke-width="2"/>
<text x="506.5" y="229.0" style="font-weight:700;fill:var(--a)">t</text>
<text x="465.2" y="154.0">reste = L − t</text>
<text x="20" y="284" opacity=".8">○ : passage d'une arête</text></svg>
<figcaption>À gauche, le trajet (la flèche) sur un solide fermé en 3D, qui se plie aux arêtes. À droite, les mêmes triangles dépliés à plat : le trajet est une seule droite. Les ronds sont les passages d'arête, <code>p</code> le départ, <code>t</code> la distance jusqu'à la première arête.</figcaption>
</figure>

Deux calculs suffisent :

1. **La distance `t` jusqu'à l'arête.** Pour chaque arête de `a` à `b`, on prend `o`, le vecteur unitaire perpendiculaire à l'arête et dirigé hors du triangle (`o = (b − a) × n`, normalisé, où la normale `n` est le vecteur unitaire perpendiculaire au triangle). On sort par cette arête si `d · o > 0`, et on l'atteint après `t = ((a − p) · o) / (d · o)`. L'arête au plus petit `t` est la bonne. Si `t ≥ left`, le pas finit dans ce triangle : `p ← p + left · d`. Sinon on avance de `t`, il reste `left − t`, et on traverse.
2. **L'angle du pli.** Passer à plat dans le triangle suivant revient à tourner `d` autour de l'arête, de l'angle `α` entre les deux triangles, c'est-à-dire entre leurs normales `n` et `n'` : `α = atan2((n × n') · e, n · n')`, avec `e` le vecteur unitaire de l'arête (`atan2` donne l'angle à partir de son sinus et de son cosinus, avec le bon signe). Le point ne bouge pas, il est sur l'arête. Sur une partie plate, `α = 0` et rien ne tourne.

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

### Quand le trajet tombe sur un sommet

Un trajet qui arrive **exactement** sur un sommet ne traverse aucune arête : on ne sait plus dans quel triangle il continue. Déplier les triangles autour du sommet ne tranche pas : quand l'angle total `Θ` n'est pas 360°, « tout droit » dépend du côté d'où l'on déplie. L'algorithme ci-dessous n'a pas besoin de déplier. Il utilise la **normale du sommet** `n`, calculée une fois pour le maillage : la somme des normales des triangles qui se rejoignent au sommet, chacune pondérée par son angle au sommet, puis normalisée.

1. **Tout droit.** On prend la direction `d` d'arrivée du trajet et on retire sa part le long de `n` : `d' = d − (d · n) n`, puis on normalise. C'est la direction « tout droit » au sommet.
2. **Quel triangle.** Pour chaque arête `e` qui part du sommet, on retire aussi sa part le long de `n` : `e' = e − (e · n) n`. Le triangle de sortie est celui dont les deux arêtes `e'₁`, `e'₂` vérifient `d' = x e'₁ + y e'₂` avec `x ≥ 0` et `y ≥ 0` : `d'` est entre les deux.
3. **On repart.** On aplatit `d'` dans le plan de ce triangle, comme à chaque arête, et on parcourt la longueur qui reste.

Pour se le représenter : la normale du sommet sort du sommet comme un mât ; le plan perpendiculaire est le plan tangent ; les étapes 1 et 2 regardent le sommet d'en haut, le long du mât, et vont tout droit dans cette vue.

<figure class="plate">
<svg viewBox="0 0 660 300" font-size="13" role="img" aria-label="Un solide fermé en 3D avec une ligne qui arrive à un sommet ; la normale du sommet et le plan tangent sont dessinés, la direction tout droit dans ce plan, et la ligne qui continue dans le triangle vers lequel cette direction pointe">
<polygon points="346.0,95.0 269.2,223.5 454.0,218.0" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,285.0 454.0,218.0 269.2,223.5" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,95.0 190.5,182.7 269.2,223.5" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,285.0 269.2,223.5 190.5,182.7" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,95.0 454.0,218.0 489.5,173.8" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,285.0 489.5,173.8 454.0,218.0" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,95.0 326.7,152.0 190.5,182.7" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,95.0 489.5,173.8 326.7,152.0" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,285.0 190.5,182.7 326.7,152.0" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="346.0,285.0 326.7,152.0 489.5,173.8" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="302.7,72.5 287.2,74.7 273.5,77.5 262.1,80.8 253.1,84.5 247.0,88.6 243.9,92.8 243.9,97.2 247.0,101.4 253.1,105.5 262.1,109.2 273.5,112.5 287.2,115.3 302.7,117.5 319.5,118.9 337.0,119.7 354.9,119.7 372.5,118.9 389.3,117.5 404.7,115.3 418.4,112.5 429.9,109.2 438.8,105.5 444.9,101.4 448.0,97.2 448.0,92.8 444.9,88.6 438.8,84.5 429.9,80.8 418.4,77.5 404.7,74.7 389.3,72.5 372.5,71.1 354.9,70.3 337.0,70.3 319.5,71.1" fill="none" stroke="currentColor" stroke-dasharray="4 3" opacity=".7"/>
<line x1="346.0" y1="95.0" x2="346.0" y2="13.7" stroke="currentColor" stroke-width="2"/>
<polygon points="346.0,13.7 341.0,25.7 351.0,25.7" fill="currentColor"/>
<text x="354.0" y="17.7">normale du sommet n</text>
<text x="306.7" y="68.5" opacity=".85">plan tangent</text>
<line x1="346.0" y1="95.0" x2="278.1" y2="113.6" stroke="currentColor" stroke-width="2.5"/><polygon points="278.1,113.6 291.0,115.2 288.3,105.6" fill="currentColor"/>
<text x="128.1" y="105.6">tout droit dans le plan</text>
<polyline points="435.0,167.9 346.0,95.0 274.0,211.2" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<polygon points="274.0,211.2 284.6,203.6 276.1,198.4" style="fill:var(--a)"/>
<circle cx="435.0" cy="167.9" r="5" style="fill:var(--a)"/><text x="441.0" y="159.9">A</text>
<circle cx="346.0" cy="95.0" r="5" fill="currentColor"/><text x="286.0" y="111.0">sommet</text></svg>
<figcaption>Une ligne arrive au sommet du haut d'un solide fermé (cinq triangles s'y rejoignent). Pour se représenter l'algorithme : la normale du sommet <code>n</code>, et le plan perpendiculaire (le plan tangent) ; <code>d'</code> est la direction tout droit dans ce plan. Le trajet continue dans le triangle en foncé, celui qu'encadre <code>d'</code> une fois les arêtes projetées sur le plan. Ici la sortie est à 58,7° de l'arête de ce triangle, là où le partage égal de l'angle total (300°) donne 50° : même triangle, 8,7° d'écart.</figcaption>
</figure>

C'est une approximation, car regarder le long de `n` déforme les angles entre les arêtes quand le sommet est très pointu ou très en selle. Sur un sommet plat (`Θ = 360°`), c'est la droite ordinaire. Polthier et Schmies (des chercheurs en géométrie discrète, cités dans l'en-tête du code) donnent la règle de référence, qui partage `Θ` en deux parts égales de chaque côté.

**Ce que fait `trace()` aujourd'hui.** Il n'a pas de règle propre au sommet, mais il utilise bien la géométrie. À un sommet, le trajet atteint au même instant les deux arêtes du triangle qui s'y rejoignent. Le code garde la première dans l'ordre des coins du triangle, car son test `distance < best` ne départage pas deux distances égales. Le trajet passe dans le triangle voisin, où il est encore au sommet, et recommence : de proche en proche il déplie les triangles autour du sommet **d'un seul côté**, jusqu'à ce que sa direction tombe dans un triangle (il s'arrête après 64 passages qui n'avancent pas). Le côté est donc choisi par la numérotation du maillage, pas par la forme. Quand `Θ ≠ 360°`, l'autre côté donnerait une autre sortie : avec `Θ = 300°` dans la figure, 200° d'un côté et 140° de l'autre, au lieu de 170°. C'est lu dans le code, pas testé. La normale du sommet est une proposition pour le remplacer.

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

- La règle de la normale du sommet est une proposition, pas dans `trace()`. Sur le sommet de la figure elle choisit le même triangle que le partage égal de `Θ`, mais pas la même direction (58,7° contre 50° depuis l'arête, calculé) ; les deux ne coïncident exactement que pour des directions symétriques, comme le long d'une arête ou de la bissectrice d'un triangle. Ce que `trace()` fait à un sommet est lu dans son code, pas exécuté sur un maillage.
- La figure montre **un seul** sommet, avec des rayons de 1 et 1,2. Elle montre le secteur et le trajet plié, pas un parcours sur un maillage où de nombreux sommets se suivent.
- Le compte de Gauss–Bonnet (720° pour un cube) est un résultat classique de géométrie discrète, pas une mesure faite sur openclare.
- Que chaque pas soit une géodésique se lit dans `trace()` : un trajet droit dans chaque triangle, déplié à chaque arête. Rien ici ne mesure à quel point un trajet est proche d'une vraie géodésique sur un sculpt donné.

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

Un trajet qui arrive **exactement** sur un sommet pose une question : dans quel triangle continue-t-il ? Si l'on déplie l'éventail de triangles autour du sommet, la réponse dépend du côté d'où l'on déplie. Ici l'angle total est 300° (cinq triangles de 60° se rejoignent au sommet). On ne dessine que les triangles utiles, quatre sur cinq, jamais l'objet entier. « Tout droit » en partant d'un côté de la ligne d'arrivée place la sortie à 200°, en partant de l'autre côté à 140° : deux triangles différents. Quand `Θ ≠ 360°`, « tout droit » n'a pas un sens unique.

<figure class="plate">
<svg viewBox="0 0 660 290" font-size="13" role="img" aria-label="Une ligne qui arrive à un sommet d'un solide fermé en 3D, et les triangles utiles autour de ce sommet, dépliés à plat : tout droit depuis un côté ou l'autre donne deux directions différentes, le partage égal choisit le bon triangle">
<text x="20" y="22" style="font-weight:700">sur le maillage, en 3D</text><text x="350" y="22" style="font-weight:700">les triangles utiles, dépliés</text>
<polygon points="176.0,68.3 98.9,220.2 284.4,209.6" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.0,241.7 284.4,209.6 98.9,220.2" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.0,68.3 20.0,140.8 98.9,220.2" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="176.0,68.3 284.4,209.6 320.0,123.5" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.0,241.7 98.9,220.2 20.0,140.8" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.0,241.7 320.0,123.5 284.4,209.6" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.0,68.3 156.6,81.0 20.0,140.8" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.0,68.3 320.0,123.5 156.6,81.0" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.0,241.7 20.0,140.8 156.6,81.0" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.0,241.7 156.6,81.0 320.0,123.5" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polyline points="265.3,109.7 176.0,68.3 86.5,202.3" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<polygon points="86.5,202.3 97.3,195.1 89.0,189.6" style="fill:var(--a)"/>
<circle cx="265.3" cy="109.7" r="5" style="fill:var(--a)"/><text x="271.3" y="101.7">A</text>
<circle cx="176.0" cy="68.3" r="5" fill="currentColor"/><text x="184.0" y="60.3">sommet</text>
<polygon points="480.0,165.0 605.0,165.0 542.5,56.7" style="fill:var(--b)" opacity="0.16" stroke="currentColor"/>
<polygon points="480.0,165.0 542.5,56.7 417.5,56.7" style="fill:var(--b)" opacity="0.16" stroke="currentColor"/>
<polygon points="480.0,165.0 417.5,56.7 355.0,165.0" style="fill:var(--b)" opacity="0.38" stroke="currentColor"/>
<polygon points="480.0,165.0 355.0,165.0 417.5,273.3" style="fill:var(--b)" opacity="0.16" stroke="currentColor"/>
<line x1="480" y1="165" x2="371.9" y2="204.3" stroke="currentColor" stroke-dasharray="5 4" opacity=".6"/>
<text x="319.9" y="218.3" opacity=".85">tout droit, vu d'un côté</text>
<line x1="480" y1="165" x2="391.9" y2="91.1" stroke="currentColor" stroke-dasharray="5 4" opacity=".6"/>
<text x="391.9" y="85.1" opacity=".85">depuis l'autre côté</text>
<polyline points="585.7,126.5 480.0,165.0 369.2,145.5" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<polygon points="369.2,145.5 380.2,152.5 381.9,142.6" style="fill:var(--a)"/>
<circle cx="585.7" cy="126.5" r="5" style="fill:var(--a)"/><text x="591.7" y="120.5">A</text><circle cx="480" cy="165" r="5" fill="currentColor"/>
<text x="347.2" y="133.5" style="font-weight:700;fill:var(--a)">partage égal : celui-ci</text></svg>
<figcaption>Une ligne arrive à un sommet où se rejoignent cinq triangles équilatéraux (angle total 300°). À gauche : la ligne sur un solide fermé en 3D. À droite : seulement les triangles utiles autour du sommet, dépliés à plat. Tout droit depuis un côté tombe à 200°, depuis l'autre à 140°. Le partage égal place la sortie à 170°, dans le triangle en foncé, et c'est dans celui-là que le trajet continue.</figcaption>
</figure>

La règle de Polthier et Schmies (des chercheurs en géométrie discrète, cités dans l'en-tête du code) lève le doute : on **partage l'angle total `Θ` en deux parts égales** de chaque côté du trajet. Ici chaque côté reçoit `Θ / 2 = 150°`, le trajet repart donc à 20° + 150° = 170°, et le triangle qui contient cette direction dans l'éventail à plat est celui où il continue. Sur un sommet plat (`Θ = 360°`), on retrouve la droite ordinaire, à 180°.

C'est la règle publiée, pas ce que fait `trace()` : il n'a pas de cas particulier, et un trajet qui atteint un sommet repart par la première arête qu'il rencontre.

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

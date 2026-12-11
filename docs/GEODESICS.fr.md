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
| Qu'est-ce qui demande une règle ? | Un trajet qui tombe exactement sur un **sommet** : plusieurs triangles s'y rejoignent, et il faut dire dans lequel il continue (plus bas). |
| À quoi sert-elle dans openclare ? | Aux **pas** d'un segment de Bezier posé sur le maillage ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)). Chaque pas est une géodésique ; la courbe formée par les pas n'en est pas une. |

## Des polygones 3D au plan

Un triangle du maillage est un morceau de plan, placé quelque part dans l'espace. Dans son plan, la géométrie est la plus simple qui soit : la géométrie euclidienne ordinaire, avec ses longueurs, ses angles et ses droites. L'idée est de **mettre bout à bout les triangles que le trajet traverse**, en faisant pivoter chacun autour de l'arête qu'il partage avec le précédent, jusqu'à ce que tous soient dans un même plan. Le trajet y est une droite, et une **géodésique** est justement un trajet qui devient une droite une fois les triangles dépliés ainsi.

Ce n'est pas un dépliage UV. Le réflexe « une surface 3D ne se met pas à plat sans déformation » vaut pour une carte UV, qui aplatit tout l'objet d'un coup. Ici on ne déplie que la bande traversée, et chaque pivotement est une rotation : ni longueur ni angle ne changent, le patron est exact. Ce qui empêche de mettre un maillage entier à plat, ce sont ses sommets (chapitre suivant). Le patron n'est pas conservé : on le recalcule au fil du trajet.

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

## Traverser un sommet

Un trajet qui arrive **exactement** sur un sommet ne traverse aucune arête. Plusieurs faces s'y rejoignent, et rien ne dit d'avance dans laquelle il repart, ni dans quelle direction. Ce chapitre donne la règle sur laquelle on s'est mis d'accord, avec les chiffres d'un cas travaillé.

### Ce qu'il y a autour d'un sommet

On fait le tour du sommet sur les faces qui s'y rejoignent, dans l'ordre. Chaque face a un coin au sommet, d'angle `θᵢ = acos(uᵢ · uᵢ₊₁)`, où `uᵢ` et `uᵢ₊₁` sont les vecteurs unitaires de ses deux arêtes qui partent du sommet. Leur somme est l'**angle total** `Θ = Σ θᵢ`.

- Sur une partie plate, `Θ = 360°`.
- Au coin d'un cube, trois angles droits : `Θ = 270°`.
- Sur une selle, `Θ > 360°`.

Il n'en faut pas plus. On ne met pas les faces à plat : on n'utilise que ces angles.

### « Tout droit » à un sommet

Sur une partie plate, aller tout droit veut dire que l'angle à gauche du trajet est égal à l'angle à droite : 180° de chaque côté. À un sommet, on garde exactement cette phrase : **l'angle à gauche est égal à l'angle à droite**, et comme les deux font ensemble `Θ`, chacun vaut `Θ / 2`. C'est le *chemin le plus droit* de Polthier et Schmies (des chercheurs en géométrie discrète, cités dans l'en-tête du code). Sur un sommet plat, on retrouve la droite ordinaire.

### Le calcul, pas à pas

1. **Où le trajet arrive.** Il arrive dans la face `a`, et le rayon qui revient vers d'où il vient fait l'angle `φ` avec l'arête `uₐ`. Sa position autour du sommet est `α_in = θ₀ + … + θₐ₋₁ + φ`.
2. **Où il repart.** `α_out = α_in + Θ / 2`, modulo `Θ`. La face de sortie `m` est celle où `θ₀ + … + θₘ₋₁ ≤ α_out < θ₀ + … + θₘ`, et `ψ = α_out − (θ₀ + … + θₘ₋₁)` est l'angle à l'intérieur.
3. **La direction.** Dans la face `m`, on tourne l'arête `uₘ` de `ψ` vers l'arête suivante, dans le plan de la face : `d_out = cos ψ · uₘ + sin ψ · wₘ`, où `wₘ` est le vecteur unitaire de ce plan perpendiculaire à `uₘ` et dirigé vers l'intérieur de la face. Le trajet continue le long de `d_out` pour la longueur qui lui reste.

**Cas travaillé.** Cinq faces de 60° se rejoignent au sommet du haut d'un solide fermé : `Θ = 300°`. Le trajet arrive dans la face 0 à `φ = 20°` : `α_in = 20°`. Il repart à `α_out = 20° + 150° = 170°`. La face 2 couvre de 120° à 180° : la sortie est dans la face 2, à `ψ = 170° − 120° = 50°` de son arête.

<figure class="plate">
<svg viewBox="0 0 660 300" font-size="13" role="img" aria-label="Un solide fermé en 3D avec une ligne qui arrive à un sommet et repart dans un autre triangle, et une règle des angles autour du sommet : cinq faces de 60° font 300°, la ligne arrive à 20° et repart à 20° plus la moitié du total, 170°, ce qui tombe dans la troisième face">
<text x="20" y="22" style="font-weight:700">sur le maillage, en 3D</text><text x="350" y="22" style="font-weight:700">les angles autour du sommet</text>
<polygon points="176.2,65.4 96.6,222.4 288.2,211.4" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,244.6 288.2,211.4 96.6,222.4" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,65.4 15.0,140.3 96.6,222.4" style="fill:var(--b)" opacity="0.38" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,65.4 288.2,211.4 325.0,122.4" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,244.6 96.6,222.4 15.0,140.3" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,244.6 325.0,122.4 288.2,211.4" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,65.4 156.2,78.5 15.0,140.3" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,65.4 325.0,122.4 156.2,78.5" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,244.6 15.0,140.3 156.2,78.5" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polygon points="176.2,244.6 156.2,78.5 325.0,122.4" style="fill:var(--b)" opacity="0.13" stroke="currentColor" stroke-width="1"/>
<polyline points="268.5,108.1 176.2,65.4 83.7,203.9" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<polygon points="83.7,203.9 94.5,196.7 86.2,191.2" style="fill:var(--a)"/>
<circle cx="268.5" cy="108.1" r="5" style="fill:var(--a)"/><text x="274.5" y="100.1">A</text>
<circle cx="176.2" cy="65.4" r="5" fill="currentColor"/><text x="186.2" y="57.4">sommet</text>
<rect x="360.0" y="150" width="54.0" height="34" style="fill:var(--b)" opacity="0.16" stroke="currentColor"/>
<text x="383.0" y="172">0</text>
<rect x="414.0" y="150" width="54.0" height="34" style="fill:var(--b)" opacity="0.16" stroke="currentColor"/>
<text x="437.0" y="172">1</text>
<rect x="468.0" y="150" width="54.0" height="34" style="fill:var(--b)" opacity="0.38" stroke="currentColor"/>
<text x="491.0" y="172">2</text>
<rect x="522.0" y="150" width="54.0" height="34" style="fill:var(--b)" opacity="0.16" stroke="currentColor"/>
<text x="545.0" y="172">3</text>
<rect x="576.0" y="150" width="54.0" height="34" style="fill:var(--b)" opacity="0.16" stroke="currentColor"/>
<text x="599.0" y="172">4</text>
<text x="360" y="206">0°</text><text x="604" y="206">300°</text>
<polygon points="486.0,186 481.0,196 491.0,196" fill="currentColor" opacity=".55"/>
<polygon points="540.0,186 535.0,196 545.0,196" fill="currentColor" opacity=".55"/>
<text x="462.0" y="212" opacity=".85">140° / 200° : un seul côté</text>
<text x="360" y="232" opacity=".85">angles des faces 0 à 4, bout à bout</text>
<circle cx="378.0" cy="150" r="5" style="fill:var(--a)"/><text x="372.0" y="138">arrivée 20°</text>
<path d="M378.0,116Q445.5,76 513.0,116" fill="none" stroke="currentColor" stroke-width="2"/><polygon points="513.0,116.0 504.9,105.9 500.1,114.6" fill="currentColor"/>
<text x="419.5" y="84">+ Θ/2 = 150°</text>
<circle cx="513.0" cy="150" r="5" style="fill:var(--a)"/><text x="493.0" y="138" style="font-weight:700;fill:var(--a)">sortie 170°</text>
<text x="360" y="252" style="fill:var(--a);font-weight:700">sortie : 50° dans la face 2</text></svg>
<figcaption>Cinq faces de 60° se rejoignent au sommet du haut d'un solide fermé (Θ = 300°). Le trajet arrive dans la face 0 à 20°, donc α_in = 20°. Il repart à α_out = 20° + 150° = 170°, ce qui tombe dans la face 2 (elle couvre de 120° à 180°), à ψ = 50° de l'arête de cette face. La barre de droite est une règle d'angles, pas un dessin de la surface. Les deux repères gris sous la règle, à 140° et 200°, sont les sorties que donnerait le code actuel, d'un seul côté (voir la dernière section).</figcaption>
</figure>

Les deux côtés donnent la même réponse : en faisant le tour dans l'autre sens, `α_in − Θ / 2 = 20° − 150° = −130°`, soit `170°` modulo `300°`. Il n'y a donc pas de gauche ou de droite à choisir, et rien ne dépend de la numérotation du maillage.

### Pourquoi pas la normale du sommet

Une idée vient tout de suite : prendre la normale `n` du sommet (la moyenne des normales de ses faces), aplatir la direction sur le plan perpendiculaire à `n`, et repartir dans la face vers laquelle pointe cette direction aplatie. C'est une bonne image mentale, le plan tangent. Comme calcul, ce n'est pas exact. Sur le solide de la figure, il sort aussi dans la face 2, mais à 58,7° de son arête au lieu de 50°, soit 8,7° d'écart. Il ne tombe juste que pour des directions symétriques, le long d'une arête ou de la bissectrice d'une face. Le partage égal utilise les angles eux-mêmes : il n'a pas cette erreur.

### Ce que fait `trace()` aujourd'hui

`trace()` n'a pas de règle propre au sommet, mais il utilise bien la géométrie. À un sommet, le trajet atteint au même instant les deux arêtes du triangle qui s'y rejoignent. Le code garde la première dans l'ordre des coins du triangle, car son test `distance < best` ne départage pas deux distances égales. Le trajet passe dans le triangle voisin, où il est encore au sommet, et recommence : de proche en proche il déplie les triangles autour du sommet **d'un seul côté**, jusqu'à ce que sa direction tombe dans un triangle (il s'arrête après 64 passages qui n'avancent pas). Le côté est donc choisi par la numérotation du maillage, pas par la forme. Quand `Θ ≠ 360°`, l'autre côté donnerait une autre sortie : avec `Θ = 300°` dans la figure, 200° d'un côté et 140° de l'autre, au lieu de 170°. C'est lu dans le code, pas testé. La règle ci-dessus est ce qu'il devrait faire.

## Géodésique ou plus court chemin

Deux idées voisines, pas les mêmes. Le **plus court chemin** entre deux points est une question de longueur. La **géodésique** est une question de direction : droite en chaque point du patron. Un morceau assez court de géodésique est toujours un plus court chemin. Sur une longue distance, pas toujours : sur un cube, d'un point d'une face à un point de la face opposée, il y a plusieurs chemins droits, et seul le plus court d'entre eux est le plus court chemin.

## Dans openclare

Un segment de Bezier entre deux points du maillage n'est pas une géodésique : une cubique se courbe, c'est le rôle de ses poignées. Seul un segment sans poignées, droit sur le patron, en serait une.

Voici ce que fait openclare ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)) :

1. La cubique est tracée sur une feuille, dans le plan du premier triangle.
2. Elle est découpée en petits pas, chacun presque droit.
3. Chaque pas est **posé sur le maillage** par `trace()`, comme ci-dessus, à partir de l'endroit où le précédent s'est arrêté. Un repère suit le trajet, pour que le pas suivant sache où est la gauche.

Les **pas** sont des géodésiques ; la **courbe** est la Bezier de la feuille, roulée sur le maillage. Plus il y a de pas, plus les deux sont proches. Sur une zone qui se déplie à plat (deux faces d'un cube, avec `Θ = 360°` à chaque sommet intérieur), le résultat est exactement la Bezier de la feuille dépliée. Près d'un sommet dont les angles ne font pas 360°, la feuille ne peut pas être exacte : c'est pourquoi le tracé est corrigé par le tir et laisse un petit reste ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)). Tout n'est pas géodésique dans le greffon. La marche géodésique n'est que dans le moteur Rust (`trace()`), que le greffon Python appelle par l'interface C. Quand l'utilisateur déplace un point de contrôle, le code Python (`walk()` dans [bezier.py](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/bezier.py#L216-L226)) avance par petits pas dans le plan de la surface où se trouve le point, et remet le point sur la surface après chaque pas. C'est une projection, pas une géodésique.

<figure class="plate">
<svg viewBox="0 0 560 180" role="img" aria-label="Une courbe qui se plie, coupée en petits pas droits ; chaque pas est droit, la courbe ne l'est pas">
<path d="M30,140C110,20 230,20 290,100S440,150 530,50" fill="none" stroke="currentColor" opacity=".4" stroke-width="2"/>
<polyline points="30,140 70,86 110,53 150,38 190,36 230,52 262,76 290,100 330,128 370,139 410,137 450,118 490,86 530,50" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<g style="fill:var(--a)"><circle cx="70" cy="86" r="3"/><circle cx="110" cy="53" r="3"/><circle cx="150" cy="38" r="3"/><circle cx="190" cy="36" r="3"/><circle cx="230" cy="52" r="3"/><circle cx="262" cy="76" r="3"/><circle cx="330" cy="128" r="3"/><circle cx="370" cy="139" r="3"/><circle cx="410" cy="137" r="3"/><circle cx="450" cy="118" r="3"/><circle cx="490" cy="86" r="3"/></g>
<text x="30" y="168">une courbe tracée sur la feuille, coupée en pas ; chaque pas, posé sur le maillage, est une géodésique</text>
</svg>
<figcaption>Le segment de Bezier n'est pas une géodésique, mais ses pas le sont. La courbe grise est la Bezier du patron plat, la ligne orange les pas. Chaque morceau droit est posé sur le maillage en dépliant les triangles qu'il traverse.</figcaption>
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

Ce qui se passe quand un trajet tombe pile sur un sommet est renvoyé au dernier chapitre, le plus difficile.

## Ce qui n'est pas vérifié ici

- La règle du partage égal est la règle publiée (Polthier et Schmies) et n'est pas dans `trace()`. Les chiffres de la figure (170°, 50°) sont calculés à la main à partir des angles de faces du solide (60° chacun), et aucun code n'applique encore la règle. Qu'on puisse faire le tour d'un sommet avec la table de voisinage du maillage n'est pas vérifié. Ce que `trace()` fait à un sommet est lu dans son code, pas exécuté sur un maillage.
- Que chaque pas soit une géodésique se lit dans `trace()` : un trajet droit dans chaque triangle, déplié à chaque arête. Rien ici ne mesure à quel point un trajet est proche d'une vraie géodésique sur un sculpt donné.

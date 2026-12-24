# Rouler une courbe sur le maillage

*[English version](CURVES_ROLLED.md)*

<p class="subtitle">Comment openclare pose un segment de Bezier sur le maillage entre deux points de contrôle : roulé dessus, ni projeté, ni géodésique. Lu dans le code au commit <code>4de02b2</code>.</p>

## La réponse courte

| L'idée | Ce que fait le code |
|---|---|
| Une [géodésique](GEODESICS.fr.md) ? | Seulement les **pas**. Chaque petit pas de la courbe est la ligne la plus droite possible à travers les triangles. La courbe elle-même n'est pas une géodésique : seul un segment droit en serait une. |
| La Bezier 3D, projetée sur la surface ? | **Non.** Rien n'est déposé sur un point le plus proche. C'est l'ancienne méthode, gardée en secours (plus bas). |
| Une interpolation dans l'espace des arrimages (faces et poids) ? | **Non.** Un arrimage dit seulement où se trouve un point de contrôle. Rien n'est interpolé entre deux arrimages. |
| Échantillonnée, puis reprojetée ? | La courbe plane est découpée en pas, mais chaque pas est **marché** sur le maillage, depuis l'endroit où le précédent s'est arrêté. |

Un segment est une courbe de Bezier dessinée sur une feuille de papier, et la feuille est **roulée** sur le maillage sans glisser, comme une roue sur une route. Sur une partie du maillage qui se déplie à plat, comme deux faces d'un cube, le résultat est exactement la Bezier dessinée sur les faces dépliées. Sur un maillage courbe, c'est ce qui s'en approche le mieux. Source : [surface.rs, en-tête](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/crates/openclare/src/surface.rs#L1-L18), [docs/SURFACE_BEZIER.md](SURFACE_BEZIER.md).

## De quoi est fait un segment

Deux points de contrôle, chacun avec :

- une **place** sur le maillage : un triangle, deux poids barycentriques et la position qu'ils donnent ([Arrimer un point à une face](CURVES_IN_MESH.fr.md)). Le greffon ne passe au moteur que des positions, et le moteur arrime chacune sur la place la plus proche à chaque appel ([curve_at()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/crates/openclare-capi/src/lib.rs#L3075)) ;
- deux **poignées**, stockées par le greffon comme des points de l'espace et données au moteur comme des vecteurs partant du point de contrôle (`left − co`, `right − co`), puis **aplaties dans le plan du triangle du point de contrôle** : ce sont des vecteurs tangents ;
- un drapeau **angle** : désactivé, les deux poignées restent opposées.

Les quatre points d'une cubique sont alors : le départ, le départ plus sa poignée droite, l'arrivée plus sa poignée gauche, l'arrivée.

## Rouler un segment

[segment()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/crates/openclare/src/surface.rs#L343-L415) et [roll()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/crates/openclare/src/surface.rs#L313-L338) :

1. **Une feuille.** Un repère (e1, e2) est pris dans le plan du triangle de départ. Les quatre contrôles de la cubique y sont écrits : le départ à l'origine, la première poignée aplatie, et une première estimation de l'arrivée et de la poignée lointaine. L'estimation de l'arrivée est la corde posée dans le plan. Quand la corde part le long de la normale (l'arrivée est derrière un pli, comme de l'autre côté d'une boîte), elle vise à la place le point sous le milieu du segment tracé dans l'espace avec ses poignées, qui dit de quel côté l'artiste l'entendait.
2. **Des pas.** La cubique plane est découpée en pas à peu près aussi longs que le `step` demandé, au moins 8 et au plus 4096. Le nombre est fixé après le premier tour, pour qu'une arrivée qui bouge ne le fasse pas sauter.
3. **La marche.** Chaque pas est une marche droite de cette longueur, dans la direction qu'a le pas dans le repère *transporté*, depuis l'endroit où le précédent s'est arrêté ([trace()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/crates/openclare/src/surface.rs#L177-L240)). À chaque arête franchie, le triangle suivant est tourné autour de l'arête commune de l'angle entre les deux, et la direction et le repère tournent avec lui. Les franchissements d'arête sont gardés dans la ligne.
4. **Le tir.** La marche manque en général le point de contrôle suivant. Le manque est lu dans le repère transporté jusqu'à l'arrivée et ajouté à l'arrivée plane ; la poignée lointaine est lue dans le repère transporté plus loin jusqu'au point de contrôle. Le segment est roulé de nouveau, jusqu'à 40 tours, jusqu'à finir à moins de 1e-9 de la distance entre ses deux points de contrôle de son point et à arriver le long de sa poignée. Le meilleur tour est gardé ; après trois tours sans amélioration, on s'arrête.
5. **Ce qui reste.** Un sommet du maillage dont les angles ne font pas un tour (tous ceux d'une sphère) fait sauter un peu la marche selon qu'elle passe d'un côté ou de l'autre, si bien que le manque cesse de baisser vers 1e-4. Ce qui reste est réparti le long du segment, chaque place marchée sur le maillage de sa part. Le segment est **déchiré** si le manque reste au-dessus de 1 % de cette distance, ou si un bord a arrêté la marche.

Un maillage plat n'a pas besoin de tir. Sur une charnière entre deux faces, la courbe roulée est la courbe plane pliée, ce que dessine la figure.

<figure class="plate">
<svg viewBox="0 0 560 230" role="img" aria-label="Deux triangles forment un angle ; vus de profil, un trajet se plie à l'arête ; dépliés, il est droit">
<path d="M40,170L200,170L290,110" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M60,170L200,170L260,130" fill="none" style="stroke:var(--a)" stroke-width="4"/>
<circle cx="200" cy="170" r="5" style="fill:var(--b)"/>
<path d="M170,170A30,30 0 0 1 176,153" fill="none" stroke="currentColor"/>
<text x="150" y="150">α</text><text x="40" y="196">triangle 1</text><text x="236" y="112">triangle 2</text><text x="60" y="30" style="font-weight:700">vu de profil : le trajet se plie</text>
<path d="M310,170L520,170" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M330,170L500,170" fill="none" style="stroke:var(--a)" stroke-width="4"/>
<circle cx="420" cy="170" r="5" style="fill:var(--b)"/>
<path d="M330,150L370,150M330,150L330,110" stroke="currentColor" marker-end="none"/>
<path d="M450,150L490,150M450,150L450,110" stroke="currentColor" opacity=".55"/>
<text x="334" y="106">repère</text><text x="454" y="106" opacity=".55">repère transporté</text><text x="326" y="196">triangle 1</text><text x="452" y="196">triangle 2</text><text x="310" y="30" style="font-weight:700">déplié : il est droit</text>
</svg>
<figcaption>Un pas de la marche à travers une arête. Le deuxième triangle est tourné autour de l'arête commune de l'angle α entre les deux, et les deux se retrouvent dans un même plan ; la direction de la marche et le repère transporté tournent avec lui. Dans la feuille, la marche continue tout droit.</figcaption>
</figure>

## La figure

<figure id="roll" class="plate" data-words='{"sheet":"la feuille, dépliée","folded":"la même, pliée","hinge":"arête","face1":"face 1","face2":"face 2","rolled":"courbe roulée","length":"longueur","chart":"telle que dessinée sur la feuille","shortest":"plus court chemin entre les bouts","gap":"courbe projetée, écart maximal à la roulée","ofchord":"× le plus court chemin","hidden":"masquée"}'>
<div class="roll-views">
<svg id="rsvg" viewBox="0 0 380 370" role="img" aria-label="Feuille interactive : déplace les deux extrémités et les deux bouts de poignée d'un segment de Bezier tracé à travers l'arête entre deux faces mises à plat">
<polygon id="rsL" style="fill:var(--b)" opacity=".16" stroke="currentColor"/><polygon id="rsR" style="fill:var(--b)" opacity=".28" stroke="currentColor"/>
<text id="t_face1" x="30" y="362"></text><text id="t_face2" x="236" y="362"></text><text id="t_sheet" x="30" y="24" style="font-weight:700"></text>
<polyline id="rGeo" fill="none" style="stroke:var(--b)" stroke-width="2" stroke-dasharray="6 4"/>
<path id="rHandles" stroke="currentColor" opacity=".5" fill="none"/>
<polyline id="rLine" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<g id="rDots" style="fill:var(--a)"></g><g id="rCross" fill="none" style="stroke:var(--a)" stroke-width="2"></g>
<g id="gc0" style="cursor:grab"><circle r="18" fill="transparent"/><circle r="7" style="fill:var(--a)"/></g>
<g id="gc3" style="cursor:grab"><circle r="18" fill="transparent"/><circle r="7" style="fill:var(--a)"/></g>
<g id="gh1" style="cursor:grab"><circle r="18" fill="transparent"/><rect x="-5.5" y="-5.5" width="11" height="11" style="fill:var(--c)"/></g>
<g id="gh2" style="cursor:grab"><circle r="18" fill="transparent"/><rect x="-5.5" y="-5.5" width="11" height="11" style="fill:var(--c)"/></g>
</svg>
<svg id="fsvg" viewBox="0 0 400 370" role="img" aria-label="Les deux faces pliées le long de leur arête, avec la courbe roulée, la courbe 3D projetée et le plus court chemin">
<polygon id="fL" style="fill:var(--b)" opacity=".16" stroke="currentColor"/><polygon id="fR" style="fill:var(--b)" opacity=".28" stroke="currentColor"/>
<path id="fHinge" stroke="currentColor" stroke-width="2.5" fill="none"/>
<text x="30" y="24" id="t_folded" style="font-weight:700"></text>
<polyline id="fCtrl" fill="none" style="stroke:var(--c)" opacity=".55" stroke-dasharray="3 4"/>
<g id="fCtrlDots" style="fill:var(--c)"></g>
<polyline id="fProj" fill="none" style="stroke:var(--c)" stroke-width="2" opacity=".85"/>
<g id="fProjDots" style="fill:var(--c)"></g>
<polyline id="fGeo" fill="none" style="stroke:var(--b)" stroke-width="2" stroke-dasharray="6 4"/>
<polyline id="fLine" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-linejoin="round"/>
<g id="fE0"><circle r="6" style="fill:var(--a)"/></g><g id="fE3"><circle r="6" style="fill:var(--a)"/></g>
</svg>
</div>
<div class="roll-legend"><span><i style="background:var(--a)"></i> <b>roulée</b> : ce que dessine openclare</span> <span id="rLegendP"><i style="background:var(--c)"></i> <b>projetée</b> : la Bezier 3D des mêmes quatre points, chaque échantillon déposé sur la face la plus proche</span> <span id="rLegendG"><i style="background:var(--b)"></i> <b>plus court chemin</b> entre les deux bouts</span></div>
<div class="roll-controls">
<label for="inTheta">angle de pliage</label><input id="inTheta" type="range" min="0" max="110" step="1"><span id="rTheta"></span>
<label for="inSteps">pas</label><input id="inSteps" type="range" min="2" max="40" step="1"><span id="rSteps"></span>
</div>
<div style="margin-top:10px"><label><input id="inProj" type="checkbox" checked> courbe projetée</label> &nbsp; <label><input id="inGeo" type="checkbox" checked> plus court chemin</label></div>
<div id="rOut" class="roll-out"></div>
<button id="rReset" type="button" style="margin-top:8px">Réinitialiser</button>
<figcaption>Deux faces d'une boîte articulées le long d'une arête. À gauche : la feuille à plat, où se dessinent les quatre contrôles d'un segment (rond : point, carré : bout de poignée) ; déplace-les. À droite : les mêmes faces pliées de l'angle du curseur. La ligne orange est la Bezier plane de la feuille, pliée : à 90° c'est le segment qui franchit l'arête d'un cube. La ligne violette est ce qu'on obtient en traçant dans l'espace la Bezier des mêmes quatre points et en déposant chaque échantillon sur la face la plus proche (l'ancienne méthode du greffon, ici sans sa fermeture des trous) : elle quitte la surface entre ses bouts et retombe sur les deux faces. À 0° les faces sont à plat et les lignes orange et violette sont les mêmes. Le nombre de pas ne change que la découpe de la ligne orange : les anneaux sont les endroits où un pas franchit l'arête.</figcaption>
</figure>

## Ce que faisait l'ancienne méthode, et où elle reste

Avant la 0.38.0, un segment était la Bezier de ses quatre points **dans l'espace**, poignées libres dans l'espace, et chaque échantillon était posé sur la place la plus proche du maillage. À travers l'arête d'une boîte, cette courbe passe dans le vide, et deux échantillons voisins peuvent tomber sur deux faces éloignées. L'ancien code fermait ces trous par dichotomie, et quand elle échouait en coupant le maillage par un plan (au plus quatre coupes par ligne). Dans la sonde de [SURFACE_BEZIER.md](https://github.com/marcgardent/openclare/blob/89efdcf2bf600d8506e90e7c1860073ce30ca5aa/docs/SURFACE_BEZIER.md), au-dessus de l'arête d'un cube, l'ancienne courbe était à 0,31 de la Bezier des faces dépliées, la roulée à 0,017. Cette sonde est un prototype Python sur des surfaces analytiques, pas le code Rust.

L'ancienne méthode reste le **secours** : là où la courbe roulée est déchirée (un trou du maillage, deux morceaux séparés, aucune marche ne passe), [laying()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/blender/openclare/base/mesh_surface.py#L120) pose le segment comme avant, pour qu'aucune courbe ne se perde.

## D'un trait aux contrôles

Un trait dessiné est une liste de points sur la surface. [fitted()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/blender/openclare/mesh_overlay/loops.py#L319-L332) et [fit_on()](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/blender/openclare/base/bezier.py#L195-L213) :

1. Le trait est lissé légèrement, coupé à ses angles, et ajusté par la méthode de Schneider (moindres carrés le long des tangentes d'extrémité, pas de Newton sur les paramètres), recoupé là où un point est plus loin que la tolérance. Cela se fait **en 3D**, sur les points du trait.
2. Chaque point de contrôle est posé sur la place la plus proche de la surface, ses poignées tournées comme tourne la surface.
3. La courbe est **roulée** comme ci-dessus et sa ligne comparée au trait. Si le trait est plus loin que la tolérance, l'ajustement est refait avec la moitié de la tolérance, jusqu'à cinq essais.
4. Si la meilleure courbe est encore plus loin que deux fois la tolérance, ou déchirée, le trait est gardé **tel que dessiné**, en points, pour qu'aucun trait ne se perde.

Le trait est donc ajusté dans l'espace et le résultat est vérifié sur la surface : c'est la ligne roulée qui est jugée, pas l'ajustement.

## L'édition

Un point de contrôle déplacé avance par petits pas, chacun dans le plan de la surface où il se trouve (`walk()`), et ses poignées tournent comme tourne la surface. Ces gestes sont encore en Python ([bezier.py](https://github.com/marcgardent/openclare/blob/4de02b2fa0c7d77faf632931d1e3a14e13eb5799/blender/openclare/base/bezier.py#L216-L255)) ; seule la pose est dans la bibliothèque. Le greffon repose toute la courbe à chaque mouvement : ne reposer que les deux segments du point déplacé est prévu dans SURFACE_BEZIER.md, pas fait.

## Non vérifié ici

- La courbe est roulée depuis le début de son segment : sur une surface courbe, le segment lu de l'autre bout peut différer un peu. Lu dans le code, pas mesuré.
- La figure dessine une charnière plate, où le roulage est exact. Sur une sculpture, le tir et les sommets à défaut d'angle comptent, ce qu'une figure à deux faces ne peut pas montrer. Les chiffres des tests sont dans [SURFACE_BEZIER.md](SURFACE_BEZIER.md) : sur une icosphère de 20480 triangles, tous les points sur le maillage et chaque segment arrivant le long de sa poignée à moins de 3°.
- La ligne violette de la figure est l'ancienne méthode **sans** sa fermeture des trous ni ses coupes par un plan : elle montre l'idée, pas ce que renvoie le secours.

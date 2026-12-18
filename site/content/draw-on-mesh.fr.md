# Introduction à Draw on Mesh

*[English version](draw-on-mesh.md)*

<p class="subtitle">Dessiner une courbe sur un modèle 3D : trois idées, dans l'ordre où elles s'emboîtent. Cette page les relie ; chaque idée a sa page.</p>

## Introduction

<aside class="author-note" style="display:flex;gap:16px;align-items:flex-start;border-left:3px solid var(--teal);padding:12px 16px;margin:1.5rem 0;background:var(--surface)"><img src="../assets/avatars/marc-gardent.webp" alt="Marc Gardent" width="64" height="64" style="border-radius:50%;flex:none"><div><strong>Marc Gardent</strong><p style="margin:.4em 0 0">J'ai toujours apprécié l'outil de peinture des couleurs de sommets (vertex color). Il a ses défauts, qu'un maillage dense peut compenser. Cette idée de s'arrimer dans la face pour apporter des solutions m'a toujours paru une piste à creuser pour faire des outils vectoriels non destructifs. Je suis particulièrement sensible au pipeline non destructif : c'est lui qui fait une bonne UX.</p><p style="margin:.6em 0 0">Aujourd'hui, je vous présente une implémentation pour les besoins de la retopologie. Elle arrime des courbes sur les faces pour tracer la structure de la retopologie imposée par l'artiste.</p></div></aside>

## Ce qui existe

Aucune des solutions proposées par Blender ne prend le parti de s'arrimer sur une face de manière naturelle et résiliente.

Dans Blender, trois voies permettent aujourd'hui de dessiner une courbe sur un modèle. Pour un moteur de remaillage, ce qu'elles produisent suffit : des courbes à peu près sur la surface. Ce qui pèche, c'est l'expérience de l'artiste, pour les dessiner et surtout pour les reprendre.

### [Grease Pencil v3](https://docs.blender.org/manual/fr/latest/grease_pencil/index.html)

Un point de Grease Pencil est une position dans l'espace. On peut le poser sur la surface au moment du tracé, mais il n'y est pas attaché : quand le maillage est sculpté, le point reste où il était, dans le vide ou à l'intérieur. Entre deux points, la cubique passe dans l'espace, pas sur la surface. Le détail est sur la page [Mesh Overlay et Grease Pencil](../../docs/CURVES_GP3.fr.md).

<figure class="dom-hub"><svg viewBox="0 0 260 200" style="max-width:340px" role="img" aria-label="Les mêmes points : la courbe de Grease Pencil dans l'espace, celle de Mesh Overlay roulée sur les faces"><g><g transform="translate(0,10)"><g transform="translate(20,52) scale(0.55)"><polygon points="0.0,40.0 100.0,40.0 164.3,-28.9 164.3,71.1 100.0,140.0 0.0,140.0" fill="none" stroke="currentColor" opacity=".5"/><path d="M100 40V140" stroke="currentColor" opacity=".5" stroke-dasharray="4 3"/><polyline points="10.0,110.0 13.8,105.1 17.6,100.7 21.4,97.0 25.3,93.8 29.2,91.0 33.2,88.8 37.2,87.0 41.2,85.6 45.3,84.6 49.4,84.0 53.5,83.6 57.7,83.6 61.9,83.8 66.2,84.2 70.5,84.8 74.8,85.5 79.2,86.4 83.6,87.3 88.0,88.3 92.5,89.4 97.0,90.4 101.0,90.3 104.0,88.0 106.9,85.6 109.9,83.1 113.0,80.3 116.0,77.3 119.1,74.1 122.2,70.5 125.3,66.7 128.5,62.5 131.6,57.8 134.8,52.8 138.0,47.3 141.3,41.3 144.5,34.8 147.8,27.8 151.1,20.1 154.5,11.9 157.9,3.0" fill="none" style="stroke:var(--teal)" stroke-width="3"/><path d="M10 110C60 80 120 50 157.9 3" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="6 4"/></g><path d="M150 40h14" stroke="currentColor" stroke-dasharray="4 3"/><text x="168" y="44" class="s">GP</text><path d="M150 60h14" style="stroke:var(--teal)" stroke-width="3"/><text x="168" y="64" class="s">MO</text><text x="12" y="150" class="s">Grease Pencil : dans l'espace</text><text x="12" y="165" class="s">Mesh Overlay : roulée sur les faces</text><text x="12" y="178" class="s">mêmes points, autre ligne</text></g></g>
</svg></figure>

### Les [annotations](https://docs.blender.org/manual/fr/latest/interface/annotate_tool.html)

L'outil Annotate trace à main levée, en ligne ou en polygone. Avec le placement *Surface*, le trait est posé sur l'objet sous la souris au moment où on le dessine. Ensuite, il ne bouge plus avec le modèle. Et il ne s'édite pas : la seule reprise possible est la gomme, puis un nouveau trait.

### Une courbe plaquée par [Shrinkwrap](https://docs.blender.org/manual/fr/latest/modeling/modifiers/deform/shrinkwrap.html)

Une courbe de Bezier ordinaire, plaquée sur le modèle par le modificateur Shrinkwrap, est ramenée à la surface à chaque évaluation, au point le plus proche ou par projection. La projection est fragile : sur une partie fine ou creuse, le point le plus proche saute d'une face à l'autre. Et la courbe est difficile à éditer : on édite la courbe d'avant la projection, si bien que ses points de contrôle et ses poignées ne sont pas là où l'on voit le trait. Le point glisse quand la surface glisse sous lui ; il n'est pas porté par elle.

Mesh Overlay part de là : chaque point est arrimé à une face, et on édite la courbe là où on la voit, sur la surface.

## L'idée

Un trait dessiné sur un modèle doit rester **sur la surface** et suivre le modèle quand il bouge. Pour cela, openclare répond à trois questions, chacune s'appuyant sur la précédente.

<figure class="dom-hub"><style>.dom-hub{background:var(--surface);border:1px solid var(--rule);border-radius:8px;padding:12px;color:var(--ink)}.dom-hub figcaption{color:var(--slate)}.dom-hub svg .n{font:14px system-ui;fill:currentColor}.dom-hub svg .s{font:12px system-ui;fill:var(--slate)}.dom-hub svg .h{font:600 14px system-ui;fill:var(--teal)}.dom-hub svg{width:100%;max-width:760px;height:auto;display:block;margin:0 auto}</style>
<svg viewBox="0 0 780 215" role="img" aria-label="Trois cases : un point arrimé par trois poids sur un triangle ; deux triangles dépliés où le trajet est une droite ; une feuille plane portant une courbe, roulée sur deux faces">
<defs><marker id="dom-ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0,0L10,5L0,10z" fill="currentColor"/></marker></defs>
<g transform="translate(0,0)"><text x="10" y="16" class="h">1. Arrimer un point</text><g transform="translate(0,10)"><polygon points="30,150 174,150 30,42" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M66,114L30,150M66,114L174,150M66,114L30,42" stroke="currentColor" stroke-dasharray="4 3" opacity=".6"/>
<circle cx="66" cy="114" r="5" fill="currentColor"/>
<text x="26" y="166" class="n">A</text><text x="170" y="166" class="n">B</text><text x="12" y="46" class="n">C</text>
<text x="74" y="108" class="n">P</text>
<text x="20" y="178" class="s">wA=0.42  wB=0.25  wC=0.33  (somme 1.00)</text></g></g>

<g transform="translate(260,0)"><text x="10" y="16" class="h">2. La géodésique</text><g transform="translate(0,10)"><polygon points="20.0,150.0 120.0,150.0 60.0,40.0" fill="none" stroke="currentColor" stroke-width="1.6"/>
<polygon points="120.0,150.0 60.0,40.0 170.0,60.0" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M30 125L160 75" style="stroke:var(--teal)" stroke-width="3"/>
<text x="12" y="178" class="s">triangles traversés dépliés → une droite</text></g></g>

<g transform="translate(520,0)"><text x="10" y="16" class="h">3. Rouler une courbe</text><g transform="translate(0,10)"><g transform="translate(10,20) scale(0.55)">
<polygon points="0.0,0.0 100.0,0.0 200.0,0.0 200.0,100.0 100.0,100.0 0.0,100.0" fill="none" stroke="currentColor" opacity=".5"/>
<polyline points="10.0,70.0 13.8,65.1 17.6,60.7 21.4,57.0 25.3,53.8 29.2,51.0 33.2,48.8 37.2,47.0 41.2,45.6 45.3,44.6 49.4,44.0 53.5,43.6 57.7,43.6 61.9,43.8 66.2,44.2 70.5,44.8 74.8,45.5 79.2,46.4 83.6,47.3 88.0,48.3 92.5,49.4 97.0,50.4 101.6,51.4 106.2,52.3 110.8,53.1 115.5,53.7 120.2,54.2 124.9,54.5 129.7,54.6 134.5,54.3 139.4,53.8 144.3,53.0 149.2,51.8 154.2,50.1 159.2,48.1 164.2,45.6 169.3,42.6 174.4,39.1 179.6,35.0 184.8,30.3 190.0,25.0" fill="none" style="stroke:var(--teal)" stroke-width="3"/></g>
<path d="M130 70h18" stroke="currentColor" marker-end="url(#dom-ar)"/>
<g transform="translate(155,50) scale(0.55)">
<polygon points="0.0,40.0 100.0,40.0 164.3,-28.9 164.3,71.1 100.0,140.0 0.0,140.0" fill="none" stroke="currentColor" opacity=".5"/>
<path d="M100 40V140" stroke="currentColor" opacity=".5" stroke-dasharray="4 3"/>
<polyline points="10.0,110.0 13.8,105.1 17.6,100.7 21.4,97.0 25.3,93.8 29.2,91.0 33.2,88.8 37.2,87.0 41.2,85.6 45.3,84.6 49.4,84.0 53.5,83.6 57.7,83.6 61.9,83.8 66.2,84.2 70.5,84.8 74.8,85.5 79.2,86.4 83.6,87.3 88.0,88.3 92.5,89.4 97.0,90.4 101.0,90.3 104.0,88.0 106.9,85.6 109.9,83.1 113.0,80.3 116.0,77.3 119.1,74.1 122.2,70.5 125.3,66.7 128.5,62.5 131.6,57.8 134.8,52.8 138.0,47.3 141.3,41.3 144.5,34.8 147.8,27.8 151.1,20.1 154.5,11.9 157.9,3.0" fill="none" style="stroke:var(--teal)" stroke-width="3"/></g>
<text x="12" y="178" class="s">feuille plane → roulée sur deux faces</text></g></g>

</svg>
<figcaption>Les poids de la case 1 sont calculés, pour un triangle A(0,0) B(4,0) C(0,3) et un point P(1,1) : wA·A + wB·B + wC·C redonne bien P. Dans la case 3, la courbe de la feuille est repliée sans être déformée.</figcaption>
</figure>

| La question | La réponse | La page |
|---|---|---|
| 1. Où est un point ? | Sur un triangle, repéré par trois poids. | [Arrimer un point à une face](../../docs/CURVES_IN_MESH.fr.md) |
| 2. Comment avancer tout droit sur la surface ? | En dépliant à plat les triangles que l'on traverse. | [Les géodésiques](../../docs/GEODESICS.fr.md) |
| 3. Quelle ligne entre deux points ? | Une courbe de Bezier dessinée à plat, puis roulée sur le maillage par des pas géodésiques. | [Rouler une courbe sur le maillage](../../docs/CURVES_ROLLED.fr.md) |
| Et quand le maillage change ? | openclare voit si la surface a été supprimée ou refaite, puis coupe la courbe ou la reprojette. | [Quand les arrimages disparaissent](../../docs/LOST_ANCHORS.fr.md) |
| Et ensuite ? | Les courbes découpent la surface en régions ; une région fermée et petite est un patch, rempli de quads. | [Des courbes aux patchs](../../docs/PATCHES.fr.md) |

## 1. Arrimer un point

Un point de la courbe ne mémorise pas seulement sa position dans l'espace : il retient **un triangle** du maillage et **trois poids** qui placent le point dans ce triangle. Si le triangle bouge, le point le suit. C'est la brique de base : tout le reste parle de points ainsi posés.

## 2. La géodésique

Pour avancer tout droit sur la surface, openclare déplie à plat seulement les triangles traversés : le trajet devient une droite. C'est une **géodésique**, la ligne la plus droite possible sur la surface. Jamais l'objet entier : ce n'est pas un dépliage UV.

## 3. Rouler une courbe

Entre deux points arrimés, openclare dessine une courbe de Bezier *sur une feuille plane*, puis roule la feuille sur le maillage, comme une roue sur une route, par beaucoup de petits pas géodésiques. Là où le maillage est plat, la courbe est exactement celle de la feuille. Ailleurs, elle s'en approche au mieux. La courbe obtenue, elle, n'est pas une géodésique ; seuls ses pas le sont.

## Conclusion

Voici le processus expliqué point par point, en détail :

SERIES_CARDS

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

Un trait dessiné sur un modèle doit rester **sur la surface** et suivre le modèle quand il bouge. Voici comment openclare s'y prend, étape par étape. Chaque étape s'appuie sur la précédente et a son article.

### 1. Arrimer un point à une face

Un point de la courbe ne mémorise pas seulement sa position dans l'espace : il retient **un triangle** du maillage et **trois poids** qui placent le point dans ce triangle. Si le triangle bouge, le point le suit. C'est la brique de base : tout le reste parle de points ainsi posés.

CARD_anchor

### 2. Les géodésiques

Pour avancer tout droit sur la surface, openclare déplie à plat seulement les triangles traversés : le trajet devient une droite. C'est une **géodésique**, la ligne la plus droite possible sur la surface. Jamais l'objet entier : ce n'est pas un dépliage UV.

CARD_geodesics

### 3. Rouler une courbe sur le maillage

Entre deux points arrimés, openclare dessine une courbe de Bezier *sur une feuille plane*, puis roule la feuille sur le maillage, comme une roue sur une route, par beaucoup de petits pas géodésiques. Là où le maillage est plat, la courbe est exactement celle de la feuille. Ailleurs, elle s'en approche au mieux. La courbe obtenue n'est pas une géodésique ; seuls ses pas le sont.

CARD_rolled

### 4. Quand le maillage se déforme

Tant que les faces restent les mêmes (sculpt sans Dyntopo, Grab, shape key, armature), rien n'est cherché : chaque point se relit à partir de ses sommets et de ses poids, et suit le maillage.

CARD_deform

### 5. Quand la topologie change

openclare voit le changement à une clé de la topologie. Un numéro caché sur chaque face distingue une face coupée d'une face supprimée : les points dont la face existe encore restent, les autres disparaissent.

CARD_topology

### 6. Quand les arrimages disparaissent

Là où la surface est supprimée, la courbe est coupée et chaque morceau finit sur le bord du trou. Là où elle est refaite, la courbe est reprojetée sur la surface proche.

CARD_lost

### 7. Des courbes aux patchs

Les courbes découpent la surface en régions. Une région fermée, d'un seul morceau et assez petite est un patch, rempli d'une grille de quads.

CARD_patches

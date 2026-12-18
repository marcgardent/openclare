# Mesh Overlay dans openclare et Blade : notes d'implémentation

*[English version](MESH_OVERLAY_IMPLEMENTATION.md)*

<p class="subtitle">Où chaque cas de la proposition Mesh Overlay se trouve dans le code d'openclare et de Blade, ce que chaque programme fait à sa façon, et la preuve de concept derrière la proposition.</p>

[MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md) ([anglais](MESH_OVERLAY.md)) est la proposition elle-même : la structure et
l'interaction de Draw On Mesh, sans aucun programme dedans. Ce fichier garde ce qui est propre aux programmes qui
l'implémentent : où chaque cas se trouve dans leur code et dans leurs propres cas d'utilisation, ce qu'ils ajoutent ou
nomment autrement, et la preuve de concept derrière la proposition.

Documents liés : [UX_USE_CASES.md](UX_USE_CASES.md) (ce que fait le greffon, cas par cas, au même format Unified
Process), `docs/ux/draw-on-mesh-use-cases.md` de Blade (la même chose pour Blade),
[UX_COMPARISON_BLADE.fr.md](UX_COMPARISON_BLADE.fr.md) (ce que fait chaque programme aujourd'hui, et pourquoi chaque
choix de la proposition a été fait), [PINS.fr.md](PINS.fr.md) (les pins d'openclare, la spécification que suit son
code), [DRAW_ON_MESH.fr.md](DRAW_ON_MESH.fr.md) (l'étude de conception), [SURFACE_BEZIER.fr.md](SURFACE_BEZIER.fr.md)
(les courbes sur la surface).

## Noms

- Le Mesh Overlay s'est d'abord appelé **GP3.1** (les courbes de Grease Pencil v3, plus les arrimages et les pins),
  puis **DOM**, Draw On Mesh, le nom que gardent ses gestes.
- Dans openclare, un Mesh Overlay, ou calque, est une donnée du maillage (`Mesh.mesh_overlays`, plusieurs par
  maillage), où dessine l'outil *Draw on Mesh* de la barre d'outils du mode Objet de Blender. Ses courbes s'appelaient
  déjà des courbes avant le découpage du greffon en modules. Dans Blade, *Draw On Mesh* est un mode à part entière,
  où l'on entre par Ctrl Tab.

## Les cas dans chaque programme

| Id | Cas | openclare aujourd'hui | Blade aujourd'hui |
|---|---|---|---|
| DOM-01 | Commencer à dessiner sur un maillage | `LOOPS-TOOL` | `UC-DOM-01`, `UC-DOM-02` |
| DOM-02 | Choisir un outil | `LOOPS-TOOL` | `UC-DOM-04` |
| DOM-03 | Dessiner une courbe | `LOOPS-DRAW` | `UC-DOM-24` |
| DOM-04 | Garder un trait sur un pli ou une arête vive | `LOOPS-DRAW-SNAP`, `LOOPS-RADIUS` | — |
| DOM-05 | Faire le tour d'un membre | `LOOPS-RING` | — |
| DOM-06 | Sélectionner | `KEYS-SELECT` | `UC-DOM-05` à `UC-DOM-09` |
| DOM-07 | Sélectionner au lasso | PINS.md (#414) | `UC-DOM-08` (rectangle) |
| DOM-08 | Déplacer, tourner, mettre à l'échelle la sélection | `LOOPS-EDIT`, `KEYS-DRAG`, `KEYS-TRANSFORM` | `UC-DOM-10` à `UC-DOM-12` |
| DOM-09 | Remodeler un segment | `LOOPS-EDIT` | `UC-DOM-13` |
| DOM-10 | Faire glisser une courbe | `LOOPS-SLIDE` | — |
| DOM-11 | Régler le type de poignée | `LOOPS-HANDLE-TYPE` | `UC-DOM-21`, `UC-DOM-22` |
| DOM-12 | Insérer un point | `LOOPS-ADD-POINT`, `KEYS-ADD` | `UC-DOM-23` |
| DOM-13 | Extruder | `KEYS-ADD`, `KEYS-EXTRUDE`, PINS UC4 | `UC-DOM-14`, `UC-DOM-17` |
| DOM-14 | Joindre, fermer | PINS UC3 | `UC-DOM-18`, `UC-DOM-19` |
| DOM-15 | Supprimer, dissoudre | `KEYS-DELETE`, `KEYS-DISSOLVE`, `LOOPS-DELETE-POINT`, `LOOPS-DELETE` | `UC-DOM-20`, `UC-DOM-25`, `UC-DOM-26` |
| DOM-16 | Simplifier une courbe | `LOOPS-SIMPLIFY` | — |
| DOM-17 | Épingler en glissant un point | PINS UC1 | `UC-DOM-28` |
| DOM-18 | Épingler un croisement | PINS UC2, UC9 | `UC-DOM-16`, `UC-DOM-29` |
| DOM-19 | Épingler au lasso | PINS UC2 | `UC-DOM-29` |
| DOM-20 | Désépingler, séparer | PINS UC6 | `UC-DOM-30`, `UC-DOM-31` |
| DOM-21 | Glisser un point épinglé | PINS UC8 | `UC-DOM-10` |
| DOM-22 | Les courbes suivent le maillage | `LOOPS-FOLLOW` | `UC-DOM-33` |
| DOM-23 | Gérer les calques de courbes | `LIST-*` | `UC-DOM-03`, `UC-DOM-34` |
| DOM-24 | Dessiner avec un miroir | `LOOPS-MIRROR` | — |
| DOM-25 | Choisir ce qu'on sélectionne | `KEYS-FILTER` (en-tête *Points*, *Curves*, *Pins* ; 1, 2, 3) | — |

## Ce qu'openclare fait à sa façon

- **Le mode clavier.** Les outils de la proposition sont les modes de la colonne de l'outil Draw on Mesh. Le *Select*
  de la proposition est le mode clavier de l'outil (`keyboard.py`) : le premier bouton de la colonne, allumé quand on
  prend l'outil. Shift Espace liste les modes de la colonne, *Select* en tête, et un clic en prend un (DOM-02).
  L'« en-tête » du tableau *Clavier et stylet* de la proposition est l'en-tête de ce mode clavier.
- **Le miroir** (M1, DOM-24) est le plan de la *Symmetry* du remaillage : un seul réglage pour les deux, le même bouton
  dans l'en-tête de l'outil et dans le panneau *Remesh*.
- **Des réglages par courbe** hors de la proposition (DOM-23) : les marques d'openclare, le miroir et *Locked* pour le
  remaillage. Les marques *Sharp* et *Seam* se posent sur les courbes de la sélection par le menu *Curve* > *Mark* de
  l'en-tête de *Select*, ou par Ctrl E, comme le menu Edge de Blender ; une courbe à la fois dans le panneau *Curve*.
- **Alt+clic et Emulate 3 Button Mouse** (DOM-12, DOM-18). Dans Blender, *Emulate 3 Button Mouse* sur Alt change
  Alt+clic en clic du milieu avant qu'aucun outil ne le voie. openclare prend ce clic du milieu, sur une ligne ou un pin
  mou, pour l'Alt+clic ; un Alt+glisser, ou un appui ailleurs, fait toujours tourner la vue. Avec l'émulation sur la
  touche du système, Alt+clic arrive tel quel.
- **L'arrimage** (Q1) garde les indices des trois sommets du triangle, indépendamment de la triangulation.
- **Les segments de Bézier** sont la cubique plane roulée sur le maillage à travers ses triangles, les poignées
  terminées sur le modèle par l'application exponentielle ([SURFACE_BEZIER.fr.md](SURFACE_BEZIER.fr.md)).
- **Les courbes sont des propriétés du maillage**, pas des données à elles. Écrites comme attributs avec une fonction
  de mise à jour, ou par `foreach_set`, elles font prendre à Blender chaque écriture pour un changement de la géométrie
  du maillage, et il évalue l'objet de nouveau : un quart de seconde pour un Multires de 680 000 faces, à chaque
  mouvement de la souris. Les outils les écrivent comme les propriétés d'ID où elles sont rangées (`loops.put`), et
  Blender n'est prévenu de rien ; `bench/dom_profile.py` compte les évaluations de chaque geste. Dans Blender, les
  courbes sont un `CurvesGeometry` à part : une écriture marque les courbes, pas la surface.
- **Le pin T de Blade** laisse un bout épinglé sur une courbe glisser le long d'elle, là où un pin de la proposition ne
  tient que des points (Q7).

## Preuve de concept : openclare

openclare (GPL-3, [github.com/marcgardent/openclare](https://github.com/marcgardent/openclare)) implémente le Mesh
Overlay comme un greffon au-dessus de ses propres données de courbes, la géométrie en Rust (`openclare::surface`) :

- l'arrimage par point, les poignées dans le repère du triangle, une clé de topologie, le suivi du mode Sculpt et du
  mode Édition, le réarrimage après un changement de faces et le retrait des points dont les faces sont parties
  (greffon 0.39.0, PR #402 et #406), avec des tests : une sphère tordue emporte les courbes à 2,5e-4 près, sur la
  surface à 1e-7 près ;
- les segments de Bézier roulés sur le maillage, les poignées terminées sur le modèle par l'application exponentielle
  ([SURFACE_BEZIER.fr.md](SURFACE_BEZIER.fr.md)) ;
- `at` et `along` sur un segment (PR #409), et les pins eux-mêmes (jalon G1 bis de [DRAW_ON_MESH.fr.md](DRAW_ON_MESH.fr.md),
  PR #414 et #421) : des identifiants de points stables, des pins de deux points ou plus rangés en cycle d'attributs de
  point, jamais deux points d'une même courbe ; un point épinglé sur une courbe par un point de contrôle posé là sur la
  courbe ; une seule règle de connexion (P3) derrière chaque geste qui rapproche deux points (F, Ctrl P, la fin d'un
  trait de Draw, le glisser-déposer, le lasso, Alt+clic, Ctrl+clic ou E qui tombe sur un point), vérifiée par un test
  qui croise chaque geste avec chaque cas ; F et les autres touches des courbes dans tous les modes de l'outil (R2) ; dans
  Draw, l'endroit où le trait se connectera allumé sous la souris avec « Pin » ou « Fuse » ; des pins mous montrés aux
  croisements qu'aucun pin ne tient ; les pins imposés de nouveau après chaque édition, sculpture et réarrimage ;
- le miroir (DOM-24) : la coupe dessinée sur le maillage, chaque geste rogné là par la seule fonction qui écrit une
  courbe, les pins de miroir imposés avec les autres pins, vérifiés par un test qui croise chaque geste avec la coupe.

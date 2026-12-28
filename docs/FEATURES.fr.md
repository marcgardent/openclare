# Fonctionnalités

*[English version](FEATURES.md)*

Les fonctionnalités stables d'openclare, dans le greffon Blender, en ligne de commande et en
bibliothèque. Les expérimentales, et ce qui reste à faire, sont dans la
[feuille de route](../ROADMAP.fr.md).

État au 18 décembre 2026, greffon 0.44.0. Le greffon a deux parties : *openclare*, qui remaille,
et *Mesh Overlay*, qui dessine des courbes sur un maillage. Dans le greffon, les fonctions expérimentales
portent l'icône d'une fiole, en rouge pour les Alpha, et *Experimental Features*, dans ses préférences,
montre les fonctions stables seules, ou jusqu'à *Beta*, ou jusqu'à *Alpha*.

## Stable

Une fonction est **stable** quand tout ce qui suit est vrai :

- elle est sur `main`, et donc dans la prochaine version ;
- un test la couvre, celui du moteur ou celui du greffon lancé dans Blender ;
- elle fait ce qu'elle dit sur le banc, ou sur un cas dont on connaît la réponse ;
- aucune issue de sévérité *high* ou *medium* n'est ouverte contre elle.

Les autres sont **expérimentales** : des curiosités aux niveaux de maturité très inégaux, listées
dans la [feuille de route](../ROADMAP.fr.md) avec ce qui manque à chacune. Les issues qui portent
sur toute la chaîne plutôt que sur une fonction (petits morceaux, poches profondes, sculptures de
millions de triangles) sont à part, dans [Limites de la chaîne](#limites-de-la-chaîne) : elles
bornent toutes les fonctions.

## Le greffon : le remaillage

Les panneaux *Density*, *openclare* et *Shading* de l'éditeur Properties, dans l'onglet des modificateurs :
*Density* dit quelles faces sont faites et de quelle taille ([DENSITY.fr.md](DENSITY.fr.md)) ;
*openclare* a les blocs *Input* et *Remesh*, puis le bouton ; *Shading*, dessous, dit comment les faces du
résultat sont ombrées ([SHADING.fr.md](SHADING.fr.md)). Un objet qui n'utilise pas openclare
n'en montre rien à cet endroit : l'entrée *openclare* du menu *Add Modifier* le démarre. *Show
openclare In*, dans les préférences du greffon, met le panneau dans l'onglet du maillage (*Object
Data*) ou dans la barre latérale de la vue 3D (N, onglet *openclare*) ; il y est toujours affiché. *Threads*, au même endroit, borne les fils sur lesquels openclare calcule,
pour laisser la machine à d'autres travaux : 0, par défaut, est automatique, tous ; les maillages sont les
mêmes, et se font plus longtemps.
La croix de l'en-tête du panneau retire openclare de l'objet, avec ses réglages et ses modèles : le
maillage et les courbes dessinées dessus restent.

| Nom | Ce que c'est | Remarques |
|---|---|---|
| **Remaillage** | *Remesh to Quads*, *Remesh Again*, *Stop* (ou Échap, qui garde les meilleures boucles trouvées jusque-là), *Select Original* |  |
| **Brouillon** | *Draft*, à côté de *Remesh to Quads* : le même calcul avec ses boucles laissées comme elles viennent, pour essayer des réglages vite ; *Remesh to Quads* montre d'abord le brouillon, puis ferme les boucles ; un brouillon que l'objet a déjà est gardé, et seul le maillage raffiné est calculé | nouveau le 7 décembre 2026 |
| **Remesh en modificateur Blender** | Les modèles dans l'objet : *Source*, *Forms* quand un *Detail Size* est réglé, *Draft* et *Refined* sous les réglages, montrés par le modificateur *openclare Show*, dernier de la pile ; le maillage de l'objet n'est jamais touché, et *Apply* fait du modèle montré son maillage ; un objet dupliqué garde les modèles et les montre là où il est, et ce qui est ensuite fait sur l'un laisse ceux de l'autre tels quels | nouveaux le 7 décembre 2026 |
| **Progression** | Ce qu'un calcul montre pendant qu'il tourne : ses étapes dessinées sur l'objet (le champ de croix et ses pôles, les tracés, la grille qu'il cherche), et un schéma des étapes dans un coin de la vue, avec ses boucles : les passes, les recherches de la quantification, et les essais d'une pièce refaite là où sa carte a lâché une ligne, chacun avec sa raison | nouveau les 14 et 16 décembre 2026 ; les essais le 18 décembre 2026 |
| **Rapports d'erreur** | Une erreur du greffon attrapée, dite une fois dans l'en-tête de la vue 3D, avec *Copy Report* et *Report on GitHub* | nouveau le 10 décembre 2026 |
| **Courbes suivies** | *Input › Curves* : les *Mesh Overlays* dont le remaillage suit les courbes, cochés un à un, plusieurs à la fois | nouveau le 16 décembre 2026 ; plusieurs le 20 décembre 2026 |
| **Arêtes en courbes** | *Computed Mesh Overlay*, un panneau à part que *Add Modifier* ajoute et que la croix de son en-tête retire ; ajouté une fois l'objet configuré. Trois sources, chacune avec son *Follow* : *Marked Edges* (sharp, seams), *Degrees* (plus vives qu'un angle, mesuré sur la source ou sur ses *Forms*) et *Materials* (entre deux matériaux). *Compute* trouve les courbes sans bloquer Blender et peut être arrêté ; le panneau les compte et dit quand elles sont périmées ; elles sont dessinées en pointillés, et aucun outil ne les édite. *Apply* en fait un nouveau Mesh Overlay, à éditer. Le remaillage les suit, et les calcule d'abord quand elles sont périmées. Les questions de *Enable Remesh Project* ajoutent ce panneau et *Forms* selon leurs réponses, et n'écrivent aucune courbe ; *Skip* à la première étape n'en ajoute aucun | le panneau, nouveau le 25 décembre 2026 ; les arêtes faites courbes, le 20 décembre 2026, à la place des réglages *Hard Edges*, *Marked Sharp* et *Marked Seams*, qu'un fichier d'avant garde et dont le panneau dit qu'ils ne sont plus lus ; une frontière entre deux matériaux est le plus souvent lâchée sur un vrai modèle (#47) |
| **Courbes lâchées** | Un remaillage qui ne peut pas tenir ses courbes Strict le dit dans le bloc *Input* jusqu'au suivant : *Too many constraints for this quad size*, avec quoi faire et les noms des courbes ; *Openclare Inspect › Let Go* les dessine sur une bande rouge, ainsi que les courbes Loose le long desquelles un remaillage n'a fait aucune arête | nouveau le 20 décembre 2026 |
| **Arêtes vives montrées** | *Openclare Inspect › Inputs › Hard Edges*, avec son *Angle* : les arêtes que la conversion ferait courbes, et celles laissées de côté | déplacé du bloc *Input* le 20 décembre 2026 |
| **Forms** | Un panneau à part : *Add Modifier* l'ajoute une fois l'objet configuré, la croix de son en-tête l'enlève, sa case désactive les Forms en les gardant. Avec son *Detail Size* : les arêtes vives cherchées sur les formes de l'objet, sa forme dont les détails plus petits sont lissés, puis reposées sur lui ; les formes faites par le bouton *Forms* dans un thread à part, que *Stop Forms* interrompt, et montrées par le menu *Show* ; *Edit Forms* les sculpte à la main ([INSPECT.fr.md](INSPECT.fr.md)) | nouveau le 20 décembre 2026 ; sculptées à la main depuis le 21 décembre 2026 |
| **Densité** | *Density*, un panneau à part qui vient avec *openclare* : le type des faces, choisi dans son en-tête, leur nombre ou leur taille, et *Adaptive*, qui les fait plus petites là où la forme le demande (*Auto*) ou là où un groupe de sommets est peint (*Manual*) | le panneau, nouveau le 25 décembre 2026 |
| **Densité montrée** | *Show Density* : la taille visée, sur l'objet, dans les couleurs de Weight Paint, mesurée sans bloquer Blender | nouveau le 25 décembre 2026 |
| **Densité à éditer** | *Make Editable* : la densité d'*Auto* écrite dans un nouveau groupe de sommets, à peindre par-dessus ; sa flèche prend un groupe de l'objet ; *Back to Auto* revient à la forme | stable par décision de Marc, 25 décembre 2026 |
| **Densité peinte** | *Manual* : un groupe de sommets peint en Weight Paint, les faces les plus petites là où son poids vaut 1 ; par nombre, *Factor* dit combien de fois plus de faces reçoit un poids de 1 |  |
| **Symétrie** | *Symmetry* : les quads identiques des deux côtés d'un plan de l'objet, X, Y ou Z |  |
| **Taille adaptative** | *Adaptive Size* : par nombre, combien la taille des faces suit la courbure, plus petites là où la forme se plie, plus grandes là où elle est plate |  |
| **Parties fines** | *Quads Around Thin Parts* : le moins de quads autour d'un doigt ou d'un bout d'oreille, pour qu'il garde son volume | stable par décision de Marc, 25 décembre 2026 ; la borne sur la taille a des limites connues (#38) ; des parties plus fines qu'un quad à petit budget (#18) |
| **Quads** | *Quad Polycount*, *Quad Size* : des quads seulement, avec des boucles d'arêtes qui suivent la forme, pour modeler, sculpter et animer |  |
| **Triangles réguliers** | *Triangle Polycount*, *Triangle Size* : des triangles faits par openclare, proches de l'équilatéral, pour la simulation | stables par décision de Marc, 25 décembre 2026 ; quelques triangles en traversent un autre sur 3 modèles sur 12 ([TRIANGLES.fr.md](TRIANGLES.fr.md), #449) |
| **Triangles décimés** | *Decimate* : moins de triangles, au plus près de la forme, faits par le *Decimate* (Collapse) de Blender | ne suit ni arête vive, ni courbe, ni matériau, comme le panneau le dit |
| **Nombre de quads** | Les types *Polycount* : le nombre de quads demandé, ou sa part des faces de l'objet |  |
| **Tailles de quads** | Les types *Size* (*Largest*, *Smallest* en pourcentage de lui), avec *Quads per Turn* | stable par décision de Marc, 2 décembre 2026 : le plus grand quad est celui de l'utilisateur et les doigts sont gardés (#253 ; batch `analyse-sizes`, 7 décembre 2026 : 6,3 à 6,8 quads autour des parties fines en médiane, sur les deux corps et l'ogre) ; un cylindre à couvercles plats reçoit environ les deux tiers des quads demandés autour avec *Quads per Turn* (tous avec *N-gons*) |
| **Pipette de quad** | *Quad Picker*, la pipette à côté de *Largest* : un carré dessiné sur la face pressée, sa taille réglée en glissant, son côté devient *Largest* au relâché | stable avec les tailles, par décision de Marc, 2 décembre 2026 |
| **Matériaux** | Chaque face du résultat prend le matériau de la surface où elle repose, quel que soit le type | stable par décision de Marc, 25 décembre 2026 |
| **Arêtes vives reportées** | Les arêtes le long d'une courbe marquée *Sharp* sont marquées vives, rien d'autre ; une arête marquée vive sur l'objet est reportée par la courbe qu'en fait *Marked Edges* ; aucun poids de crease | pas avec *Decimate*, qui ne suit aucune courbe |
| **Ombrage** | *Shading*, un panneau à part : *By Angle*, *Smooth* ou *Flat*, vu aussitôt sur le brouillon et le maillage affiné, gardé au remaillage suivant, écrit dans le maillage par *Apply* | le panneau, nouveau le 26 décembre 2026 ; d'une *SubD Cage*, une arête vive seulement à l'intérieur d'une face de la cage ne l'est plus une fois appliquée |
| **Préréglages de forme** | *Shape Presets*, dans l'en-tête du panneau : les réglages de la forme enregistrés sous un nom : ceux livrés, *Default*, *Organic*, *Hard Surface*, *Animation*, *Scan* et *Low Poly*, et les siens | valeurs de ceux livrés choisies en raisonnant sur l'effet de chaque réglage, pas réglées sur le banc (#13) ; nouveaux le 18 décembre 2026 |

## Le greffon : Mesh Overlay

Des courbes dessinées sur un maillage, qui le suivent ([MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md)) :
l'outil *Draw on Mesh* de la vue 3D, en Object Mode, et le panneau *Mesh Overlays* de l'éditeur
Properties, dans l'onglet du maillage.

| Nom | Ce que c'est | Remarques |
|---|---|---|
| **Plusieurs calques** | Plusieurs Mesh Overlays par maillage : la liste, *Add Overlay*, *Remove Overlay*, renommer par double clic, un œil qui cache les courbes de l'un ; les outils dessinent dans l'actif | nouveau le 16 décembre 2026 |
| **Arêtes sélectionnées en courbes** | En Edit Mode, le menu *Edge* (Ctrl+E) et le clic droit : *New Overlay from Edges* et *Add Edges to Overlay* font des courbes *Strict* des arêtes sélectionnées, une par chaîne, avec leurs marques *Sharp* et *Seam*. Blender 5.3 ou plus récent | nouveau le 25 décembre 2026 |
| **Miroir du calque** | Le *Mirror* d'un Mesh Overlay, X, Y ou Z : la coupe sur le maillage, chaque geste gardé d'un côté, des pins dessus ; *Draw Curve* montre le côté où commence un trait et ce que la coupe retire | nouveau les 5 et 11 décembre 2026 |
| **Draw on Mesh** | L'outil *Draw on Mesh* (T), un bouton dans la barre d'outils, ses modes dans une colonne à côté, en quatre blocs : *Select* ; *Draw Curve* (*Snap to Hard Edges* tient le trait sur les arêtes vives, celles des *Forms* quand l'objet en a, son rayon dans l'en-tête ; depuis un bout de courbe pour la reprendre), *Edit Curve* (points de contrôle, poignées, ou la ligne qu'on plie ; *Snap to Hard Edges* pose un point sur une arête vive ; V règle le type de ses poignées), *Ring Curve* à travers un membre, *Slide Curve*, *Pull to Hard Edges* (expérimental Alpha, dans la colonne seulement quand celles-ci sont montrées : une brosse qui tire les courbes sous elle sur les arêtes vives), *Simplify Curve*, *Delete Curve* ; *Add Point*, *Extrude Point*, *Delete Point* ; *Pin*, *Split*. *Points*, *Curves* et *Pins* (1, 2, 3) montrent les modes de ce sur quoi ils agissent. Les courbes sont des courbes de Bézier posées sur la surface ([MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md)) | aucun outil ne retrace encore un bout de courbe ni ne prend une courbe d'une boucle d'arêtes du résultat ; les courbes ne comptent pas dans les tailles et le budget (#196) ; pas gardées partout (#44). Stable par décision de Marc, 1er décembre 2026, les issues nommées restant ouvertes |
| **Mode Select** | *Select*, le premier mode : les touches des courbes de Blender (clic, Shift+clic, lasso, A, G, R, S, E, X et Suppr coupent la courbe aux points choisis, Ctrl+X les dissout, Ctrl+clic extrude, V règle les poignées) ; un glisser sélectionne ce qu'il déplace, comme le tweak de Blender ; 1, 2, 3 choisissent ce que prend un clic ou un lasso, des points, des courbes entières ou des pins, comme Vertex, Edge, Face ; *Shortcuts* liste les touches | stable par décision de Marc, 6 décembre 2026 |
| **Pins** | Les pins : des points de courbes tenus ensemble là où elles se rencontrent, par un lasso après P, le mode *Pin* ou un trait qui finit sur une courbe ; F joint deux bouts ; *Split* (Y) ou Alt+P les désépingle ; là où des courbes se croisent sans pin, un pin souple ([MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md)) | stables par décision de Marc, 6 décembre 2026 |
| **Courbes ancrées** | Les courbes suivent le maillage : ancrées sur ses faces, elles suivent une sculpture et une édition ; les faces supprimées en Edit Mode emportent ce qui est dessiné dessus, coupé au bord, tandis que *Dissolve*, *Subdivide* et *Knife* le gardent | stable par décision de Marc, 6 décembre 2026 ([MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md)) |
| **Liste des courbes** | La liste des courbes du Mesh Overlay actif, comme celle de l'outliner : par courbe *Remesh With*, qui la sort du remaillage quand elle est décochée, son nom (renommer par double clic), un œil qui la cache ; en dessous, la courbe choisie : *Follow* (*Strict* ou *Loose*), *Mark*, *Mirror* X, Y, Z à travers les plans de l'objet ; *Clear* ; les objets courbes d'un openclare plus ancien signalés sous la liste, avec *Convert Old Curves* |  |
| **Marques des courbes** | Les marques *Sharp* et *Seam* : posées dans l'en-tête des outils qui dessinent, avant de tracer une courbe, ou sur les courbes choisies avec *Curve* > *Mark* ou Ctrl E ; une courbe prend la couleur de sa marque, et les arêtes du résultat le long d'elle sont marquées |  |
| **Rangées de quads** | Les quads le long des courbes, sur un objet qui a un projet de remaillage : une rangée de chaque côté, à la taille de quad du projet telle que le moteur la lit sur la forme, plus petite dans les virages et autour des parties fines (une seule taille tant qu'elle n'est pas lue : le *Largest* par taille, l'arête d'autant de carrés que de *Quads* par nombre) ; le nombre d'arêtes autour d'une courbe fermée ; rouge là où un virage est plus serré qu'un quad ou qu'une courbe, un bord ou la courbe elle-même passe à côté à moins d'un quad ; un point à chaque bout ouvert ; sur un résultat, les courbes ne sont dessinées que comme des lignes | les arêtes dures ne rendent pas une rangée rouge, le moteur ne reçoit pas la demande de quads plus petits qu'une rangée rouge appelle (#196). Stables par décision de Marc, 1er décembre 2026, les issues nommées restant ouvertes |

## Plateformes

| Nom | Ce que c'est | Remarques |
|---|---|---|
| **Linux** | Le greffon sous Linux |  |
| **Windows** | Le greffon sous Windows | installé et lancé dans un Blender pour Windows le 31 octobre 2026 ; l'arrêt d'un calcul par Échap n'y a pas été essayé |

## La ligne de commande

`openclare remesh` et les autres commandes ([USAGE.md](../USAGE.md)).

| Nom | Ce que c'est | Remarques |
|---|---|---|
| **Remaillage** | `remesh` : un OBJ remaillé en quads, `--quads` d'entre eux ; `--seed` un autre tirage des choix au hasard du moteur, pour une autre disposition des quads (deux graines peuvent donner le même maillage), `--notes` ce que les étapes remarquent |  |
| **Brouillon** | `--draft` : un calcul qui finit vite, la première disposition gardée, comme *Draft* | comme *Draft* |
| **Fichiers de réglages** | `--preset`, `--config`, `--save-config` : partir d'un préréglage livré ou d'une configuration enregistrée, et enregistrer celle utilisée |  |
| **Réglages de forme** | `--adaptivity`, `--crease-angle`, `--density`, `--density-contrast`, `--symmetry` |  |
| **Groupes** | `--groups` : un groupe par triangle d'entrée (son matériau par exemple), et le groupe de chaque quad écrit à côté du résultat |  |
| **Mesures** | `measure` la qualité d'un maillage de quads, `layout` ses patchs, `primitive` une forme de test (tore, sphère, cube…) |  |

## Bibliothèques

| Nom | Ce que c'est | Remarques |
|---|---|---|
| **Bibliothèque C** | La bibliothèque C, `openclare-capi`, dans chaque version publiée | `quality = slow` y donne la qualité standard |

## Limites de la chaîne

Ce qui borne toutes les fonctions, et qu'aucune ne peut régler seule. Sévérité *high* d'abord.

- Petits morceaux séparés : quelques-uns passent encore par la chaîne de repli, ou n'en
  sortent pas (#34).
- Les poches profondes et les cavités sont refermées par le maillage (#36).
- Sculptures de millions de triangles : l'essentiel du temps part dans le prétraitement (#45).
- Le maillage de travail a des triangles d'une seule taille : ce qui est plus fin est perdu en
  premier (#48).
- Des bandes étroites de quads là où des arcs restent ouverts (#5), et un complexe de base
  doublé par les jonctions en T (#20).
- Inversions : deux des trois lignes de défense ne sont pas écrites (#10).
- Aucune borne sur le temps de calcul pour des entrées faites pour le casser (#27).

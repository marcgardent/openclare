# Fonctionnalités

*[English version](FEATURES.md)*

Les fonctionnalités stables d'openclare, dans le greffon Blender, en ligne de commande et en
bibliothèque. Les expérimentales, et ce qui reste à faire, sont dans la
[feuille de route](../ROADMAP.fr.md).

État au 18 décembre 2026, greffon 0.44.0. Le greffon a deux parties : *openclare*, qui remaille,
et *Mesh Overlay*, qui dessine des courbes sur un maillage. Dans le greffon, les fonctions expérimentales
portent l'icône d'une fiole, et *Experimental Features*, dans ses préférences, les cache toutes.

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

Le panneau *openclare* de l'éditeur Properties, dans l'onglet des modificateurs, au-dessus de la
pile : les blocs *Input*, *Remesh* et *Output*, puis le bouton.

| Nom | Ce que c'est | Remarques |
|---|---|---|
| **Remaillage** | *Remesh to Quads*, *Remesh Again*, *Stop* (ou Échap, qui garde les meilleures boucles trouvées jusque-là), *Select Original* |  |
| **Brouillon** | *Draft*, à côté de *Remesh to Quads* : le même calcul avec ses boucles laissées comme elles viennent, pour essayer des réglages vite ; *Remesh to Quads* montre d'abord le brouillon, puis ferme les boucles | nouveau le 7 décembre 2026 |
| **Remesh en modificateur Blender** | Les modèles dans l'objet : *Source*, *Draft* et *Refined* sous les réglages, montrés par le modificateur *openclare Show*, dernier de la pile ; le maillage de l'objet n'est jamais touché, et *Apply* fait du modèle montré son maillage | nouveaux le 7 décembre 2026 |
| **Progression** | Ce qu'un calcul montre pendant qu'il tourne : ses étapes dessinées sur l'objet (le champ de croix et ses pôles, les tracés, la grille qu'il cherche), et un schéma des étapes dans un coin de la vue | nouveau les 14 et 16 décembre 2026 |
| **Rapports d'erreur** | Une erreur du greffon attrapée, dite une fois dans l'en-tête de la vue 3D, avec *Copy Report* et *Report on GitHub* | nouveau le 10 décembre 2026 |
| **Courbes suivies** | *Input* : le *Mesh Overlay* dont le remaillage suit les courbes | nouveau le 16 décembre 2026 |
| **Arêtes vives** | *Hard Edges*, *Angle*, et l'œil qui montre dans la vue les arêtes qu'ils trouvent |  |
| **Arêtes marquées** | *Marked Sharp* : les arêtes marquées vives sur l'objet, suivies par les quads et gardées dures, quel que soit leur angle |  |
| **Densité peinte** | *Density* et *Factor* : un groupe de sommets peint en Weight Paint, les quads les plus petits là où son poids vaut 1 ; *Factor* dit combien de fois plus de quads reçoit un poids de 1 |  |
| **Symétrie** | *Symmetry* : les quads identiques des deux côtés d'un plan de l'objet, X, Y ou Z |  |
| **Taille adaptative** | *Adaptive Size* : avec un nombre de quads, combien leur taille suit la courbure, plus petits là où la forme se plie, plus grands là où elle est plate |  |
| **Quads** | *Output: Quads* : des quads seulement, avec des boucles d'arêtes qui suivent la forme, pour modeler, sculpter et animer |  |
| **Triangles décimés** | *Output: Triangles*, pour *Shape* : moins de triangles, au plus près de la forme, faits par le *Decimate* (Collapse) de Blender | ne suit ni arête vive, ni courbe, ni matériau, comme le panneau le dit |
| **Nombre de quads** | *Ask For: Number* : le nombre de quads demandé, ou sa part des faces de l'objet |  |
| **Tailles de quads** | *Ask For: Sizes* (*Largest*, *Smallest* en pourcentage de lui), avec *Quads per Turn* | stable par décision de Marc, 2 décembre 2026 : le plus grand quad est celui de l'utilisateur et les doigts sont gardés (#253), pas encore mesuré sur le banc (batch `analyse-sizes`) ; un cylindre à couvercles plats reçoit environ les deux tiers des quads demandés autour avec *Quads per Turn* (tous avec *Output: N-gons*) |
| **Pipette de quad** | *Quad Picker*, la pipette à côté de *Largest* : un carré dessiné sur la face pressée, sa taille réglée en glissant, son côté devient *Largest* au relâché | stable avec *Ask For: Sizes*, par décision de Marc, 2 décembre 2026 |
| **Matériaux** | *Carry* : *Materials*, chaque quad prend le matériau sous lui |  |
| **Arêtes vives reportées** | *Carry* : *Sharp*, les arêtes que l'utilisateur a marquées vives et les courbes marquées *Sharp*, rien d'autre ; aucun poids de crease |  |
| **Ombrage** | *Shading* : les faces du résultat lisses, plates, ou lisses jusqu'à l'angle des arêtes vives |  |
| **Préréglages de forme** | *Shape Presets*, dans l'en-tête du panneau : les réglages de la forme enregistrés sous un nom, *Default* et les siens |  |

## Le greffon : Mesh Overlay

Des courbes dessinées sur un maillage, qui le suivent ([MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md)) :
l'outil *Draw on Mesh* de la vue 3D, en Object Mode, et le panneau *Mesh Overlays* de l'éditeur
Properties, dans l'onglet du maillage.

| Nom | Ce que c'est | Remarques |
|---|---|---|
| **Plusieurs calques** | Plusieurs Mesh Overlays par maillage : la liste, *Add Overlay*, *Remove Overlay*, renommer par double clic, un œil qui cache les courbes de l'un ; les outils dessinent dans l'actif | nouveau le 16 décembre 2026 |
| **Miroir du calque** | Le *Mirror* d'un Mesh Overlay, X, Y ou Z : la coupe sur le maillage, chaque geste gardé d'un côté, des pins dessus ; *Draw Curve* montre le côté où commence un trait et ce que la coupe retire | nouveau les 5 et 11 décembre 2026 |
| **Draw on Mesh** | L'outil *Draw on Mesh* (T), un bouton dans la barre d'outils, ses modes dans une colonne à côté, en quatre blocs : *Select* ; *Draw Curve* (avec l'aimantation, *Ridge*, *Valley*, *Edge* sur les arêtes vives, rayon sur F ; depuis un bout de courbe pour la reprendre), *Edit Curve* (points de contrôle, poignées, ou la ligne qu'on plie ; *Edge Snap* pose un point sur une arête vive ; V règle le type de ses poignées), *Ring Curve* à travers un membre, *Slide Curve*, *Simplify Curve*, *Delete Curve* ; *Add Point*, *Extrude Point*, *Delete Point* ; *Pin*, *Split*. *Points*, *Curves* et *Pins* (1, 2, 3) montrent les modes de ce sur quoi ils agissent. Les courbes sont des courbes de Bézier posées sur la surface ([CURVE_EDITING.fr.md](CURVE_EDITING.fr.md)) | aucun outil ne retrace encore un bout de courbe ni ne prend une courbe d'une boucle d'arêtes du résultat ; les courbes ne comptent pas dans les tailles et le budget (#196) ; pas gardées partout (#44). Stable par décision de Marc, 1er décembre 2026, les issues nommées restant ouvertes |
| **Mode Select** | *Select*, le premier mode : les touches des courbes de Blender (clic, Shift+clic, lasso, A, G, R, S, E, X et Suppr coupent la courbe aux points choisis, Ctrl+X les dissout, Ctrl+clic extrude, V règle les poignées) ; un glisser sélectionne ce qu'il déplace, comme le tweak de Blender ; 1, 2, 3 choisissent ce que prend un clic ou un lasso, des points, des courbes entières ou des pins, comme Vertex, Edge, Face ; *Shortcuts* liste les touches | stable par décision de Marc, 6 décembre 2026 |
| **Pins** | Les pins : des points de courbes tenus ensemble là où elles se rencontrent, par un lasso après P, le mode *Pin* ou un trait qui finit sur une courbe ; F joint deux bouts ; *Split* (Y) ou Alt+P les désépingle ; là où des courbes se croisent sans pin, un pin souple ([PINS.fr.md](PINS.fr.md)) | stables par décision de Marc, 6 décembre 2026 |
| **Courbes ancrées** | Les courbes suivent le maillage : ancrées sur ses faces, elles suivent une sculpture et une édition ; les faces supprimées en Edit Mode emportent ce qui est dessiné dessus, coupé au bord, tandis que *Dissolve*, *Subdivide* et *Knife* le gardent | stable par décision de Marc, 6 décembre 2026 ([DRAW_ON_MESH.md](DRAW_ON_MESH.md)) |
| **Liste des courbes** | La liste des courbes du Mesh Overlay actif, comme celle de l'outliner : par courbe *Remesh With*, qui la sort du remaillage quand elle est décochée, son nom (renommer par double clic), un œil qui la cache ; en dessous, la courbe choisie : *Locked*, *Mark*, *Mirror* X, Y, Z à travers les plans de l'objet ; *Clear* ; les objets courbes d'un openclare plus ancien signalés sous la liste, avec *Convert Old Curves* |  |
| **Marques des courbes** | Les marques *Sharp* et *Seam* : posées dans l'en-tête des outils qui dessinent, avant de tracer une courbe, ou sur les courbes choisies avec *Curve* > *Mark* ou Ctrl E ; une courbe prend la couleur de sa marque, et les arêtes du résultat le long d'elle sont marquées |  |
| **Rangées de quads** | Les quads le long des courbes : une rangée de chaque côté, à la taille de quad du projet (une seule taille : le *Largest* avec *Sizes*, l'arête d'autant de carrés que de *Quads*) ; le nombre d'arêtes autour d'une courbe fermée ; rouge là où un virage est plus serré qu'un quad ou qu'une courbe, un bord ou la courbe elle-même passe à côté à moins d'un quad ; un point à chaque bout ouvert ; sur un résultat, les courbes ne sont dessinées que comme des lignes | les arêtes dures ne rendent pas une rangée rouge, le moteur ne reçoit pas la demande de quads plus petits qu'une rangée rouge appelle (#196). Stables par décision de Marc, 1er décembre 2026, les issues nommées restant ouvertes |

## Mesure : le contrôle des reflets

Une mesure de la qualité d'un remaillage : là où une cage fera un mauvais reflet une fois subdivisée. Le banc la relève pour chaque modèle (`bench/run.py`, les colonnes marquées (R)), pour suivre le remaillage d'une version à l'autre. Le même contrôle se voit dans le greffon, sur le panneau *Reflection Check* de l'éditeur de propriétés, onglet du maillage, pour un objet sous un *Subdivision Surface* Catmull-Clark, en Edit Mode.

| Nom | Ce que c'est | Remarques |
|---|---|---|
| **Mesure des reflets** | `openclare measure` : le contrôle des reflets d'une cage, sorte par sorte, `--creases` | un OBJ ne porte aucun crease : sans `--creases`, seuls les bords sont vifs |
| **Fautes de la cage** | Les fautes de la cage, la pire d'abord, un angle chacune : n-gones hors de leur plan, triangles et n-gones qui pincent, pôles sur une zone courbe, quads de coin qui se replient ou s'étirent ; *Show the N Worst*, les tolérances, une ligne sélectionne sa face ou son sommet | nouveau au 16 novembre 2026, pas encore essayé sur une carrosserie modelée à la main ; les angles sont mesurés sur la cage, pas sur la surface subdivisée |
| **Surimpression des fautes** | La surimpression des N pires dans la vue 3D, une couleur par sorte | la même chose ; rien de dessiné pendant qu'on édite la cage, jusqu'à ce qu'elle soit immobile depuis 0,2 s ; une cage de plus de 25 000 faces environ se contrôle à la demande, avec *Check* ; rien n'est lu tant qu'un déplacement, un glissement ou un autre opérateur modal est en cours, seulement une fois fini ; hors X-ray un défaut n'est caché que par la cage (ses faces cachées en Edit Mode mises à part), pas par un autre objet ni par ce qu'ajoute un modificateur, l'autre moitié d'un Mirror par exemple |

## Plateformes

| Nom | Ce que c'est | Remarques |
|---|---|---|
| **Linux** | Le greffon sous Linux |  |
| **Windows** | Le greffon sous Windows | installé et lancé dans un Blender pour Windows le 31 octobre 2026 ; l'arrêt d'un calcul par Échap n'y a pas été essayé |

## La ligne de commande

`openclare remesh` et les autres commandes ([USAGE.md](../USAGE.md)).

| Nom | Ce que c'est | Remarques |
|---|---|---|
| **Remaillage** | `remesh` : un OBJ remaillé en quads, `--quads` d'entre eux ; `--seed` la graine du hasard, `--notes` ce que les étapes remarquent |  |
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

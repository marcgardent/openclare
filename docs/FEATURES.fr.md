# Fonctions

*[English version](FEATURES.md)*

Chaque fonction d'openclare, dans le greffon Blender, en ligne de commande et en bibliothèque, et
jusqu'où on peut s'y fier. Ce qui reste à faire pour chacune est dans la
[feuille de route](../ROADMAP.fr.md).

État au 18 décembre 2026, greffon 0.44.0. Le greffon a deux parties : *openclare*, qui remaille,
et *Mesh Overlay*, qui dessine des courbes sur un maillage. Les fonctions expérimentales portent
l'icône d'une fiole, et *Experimental Features*, dans les préférences du greffon, les cache toutes.

## Stable ou expérimental

Une fonction est **stable** quand tout ce qui suit est vrai :

- elle est sur `main`, et donc dans la prochaine version ;
- un test la couvre, celui du moteur ou celui du greffon lancé dans Blender ;
- elle fait ce qu'elle dit sur le banc, ou sur un cas dont on connaît la réponse ;
- aucune issue de sévérité *high* ou *medium* n'est ouverte contre elle.

Sinon elle est **expérimentale** : une curiosité, aux niveaux de maturité très inégaux. L'issue
citée à côté dit ce qui lui manque. Les issues qui portent sur toute la chaîne plutôt
que sur une fonction (petits morceaux, poches profondes, sculptures de millions de triangles)
sont à part, dans [Limites de la chaîne](#limites-de-la-chaîne) : elles bornent toutes les
fonctions.

## Le greffon : le remaillage

Le panneau *openclare* de l'éditeur Properties, dans l'onglet des modificateurs, au-dessus de la
pile : les blocs *Input*, *Remesh* et *Output*, puis le bouton.

| Nom | Ce que c'est | État | Ce qui lui manque |
|---|---|---|---|
| **Remaillage** | *Remesh to Quads*, *Remesh Again*, *Stop* (ou Échap, qui garde les meilleures boucles trouvées jusque-là), *Select Original* | stable | |
| **Brouillon** | *Draft*, à côté de *Remesh to Quads* : le même calcul avec ses boucles laissées comme elles viennent, pour essayer des réglages vite ; *Remesh to Quads* montre d'abord le brouillon, puis ferme les boucles | stable | nouveau le 7 décembre 2026 |
| **Remesh en modificateur Blender** | Les modèles dans l'objet : *Source*, *Draft* et *Refined* sous les réglages, montrés par le modificateur *openclare Show*, dernier de la pile ; le maillage de l'objet n'est jamais touché, et *Apply* fait du modèle montré son maillage | stable | nouveaux le 7 décembre 2026 |
| **Progression** | Ce qu'un calcul montre pendant qu'il tourne : ses étapes dessinées sur l'objet (le champ de croix et ses pôles, les tracés, la grille qu'il cherche), et un schéma des étapes dans un coin de la vue | stable | nouveau les 14 et 16 décembre 2026 |
| **Rapports d'erreur** | Une erreur du greffon attrapée, dite une fois dans l'en-tête de la vue 3D, avec *Copy Report* et *Report on GitHub* | stable | nouveau le 10 décembre 2026 |
| **Courbes suivies** | *Input* : le *Mesh Overlay* dont le remaillage suit les courbes | stable | nouveau le 16 décembre 2026 |
| **Arêtes vives** | *Hard Edges*, *Angle*, et l'œil qui montre dans la vue les arêtes qu'ils trouvent | stable | |
| **Arêtes marquées** | *Marked Sharp* | stable | |
| **Densité peinte** | *Density* (un groupe de sommets) et *Factor* | stable | |
| **Densité par la forme** | *Density from Shape* | expérimental | lit la forme avec les tailles (#253) |
| **Symétrie** | *Symmetry* | stable | |
| **Taille adaptative** | *Adaptive Size* | stable | |
| **Parties fines** | *Quads Around Thin Parts* | expérimental | la borne sur la taille a des limites connues (#38) ; des parties plus fines qu'un quad à petit budget (#18) |
| **Courbure** | *Follow Curvature* | expérimental | scans bruités et terrains (#21, #33) |
| **Moins de pôles** | *Fewer Irregular Vertices* | expérimental | une portée entre 3,2 et 3,7 replie un quad sur le corps d'homme (#72) |
| **Ajustement du volume** | *Volume Fit* | expérimental | le volume après subdivision n'est pas gardé ; `--fitter limit-surface` le garde, pas encore dans le greffon (#448) |
| **Quads** | *Output: Quads* | stable | |
| **Triangles décimés** | *Output: Triangles*, pour *Shape* (le *Decimate* de Blender) | stable | ne suit ni arête vive, ni courbe, ni matériau, comme le panneau le dit |
| **Triangles de simulation** | *Output: Triangles*, pour *Simulation* | expérimental | quelques triangles en traversent un autre sur 3 modèles sur 12 ([TRIANGLES.fr.md](TRIANGLES.fr.md)) |
| **N-gones** | *Output: N-gons* | expérimental | les parties plates en faces à nombreux côtés, pliées sur tout leur bord ; mesuré sur six formes mécaniques et un demi-cylindre, à trois niveaux de subdivision ; sans courbes, pôles ni symétrie pour les parties qui ne prennent aucun quad |
| **Cage SubD** | *Output: SubD Cage* | expérimental | une chaîne prototype (`openclare-slices`) : une cage pour un Subdivision Surface, ses boucles le long des anneaux que des plans coupent en travers de la forme, pliée là où un anneau tourne un coin, livrée avec son modificateur ; ne suit ni arête vive, ni courbe, ni pôle, ni symétrie, ni matériau ; une boucle fermée (un tore, une anse) a des pôles là où sa hauteur culmine ; les doigts sortent en pointe et les visages perdent leur détail |
| **Nombre de quads** | *Ask For: Number* | stable | |
| **Tailles de quads** | *Ask For: Sizes* (*Largest*, *Smallest* en pourcentage de lui), avec *Quads per Turn* | stable | stable par décision de Marc, 2 décembre 2026 : le plus grand quad est celui de l'utilisateur et les doigts sont gardés (#253), pas encore mesuré sur le banc (batch `analyse-sizes`) ; un cylindre à couvercles plats reçoit environ les deux tiers des quads demandés autour avec *Quads per Turn* (tous avec *Output: N-gons*) |
| **Pipette de quad** | *Quad Picker*, la pipette à côté de *Largest* : un carré dessiné sur la face pressée, sa taille réglée en glissant, son côté devient *Largest* au relâché | stable | stable avec *Ask For: Sizes*, par décision de Marc, 2 décembre 2026 |
| **Matériaux** | *Carry* : *Materials*, chaque quad prend le matériau sous lui | stable | |
| **Bords de matériaux** | *Carry* : *Materials*, une ligne d'arêtes entre deux | expérimental | le plus souvent lâchée sur un vrai modèle (#47) |
| **Arêtes vives reportées** | *Carry* : *Sharp*, les arêtes que l'utilisateur a marquées vives et les courbes marquées *Sharp*, rien d'autre ; aucun poids de crease | stable | |
| **Ombrage** | *Shading* | stable | |
| **Préréglages de forme** | *Shape Presets* : *Default* et les siens | stable | |
| **Patchs en direct** | *Live Patches*, sous le bouton : les patchs que ferment les courbes, remplis de quads à mesure qu'on les dessine, et *Make Mesh* | expérimental | cassé sur beaucoup de formes en pratique ([PATCHES.fr.md](PATCHES.fr.md)) |
| **Pôles** | Les pôles du dernier résultat, gardés et dessinés sur lui (un pôle du maillage par ses propres arêtes, un pôle déplacé ou ajouté à la main par un cercle avec un rayon par arête) ; ceux qu'on touche imposés au remaillage suivant ; le bloc *Poles* sur un résultat | expérimental | ni mesurés sur le banc ni essayés par des artistes ; les pôles que le moteur ajoute ou retire pour équilibrer ceux posés à la main ne sont pas montrés (#450) |
| **Outil des pôles** | L'outil *Poles*, sur le résultat : glisser, ajouter (3, 5), épingler (P), retirer (X), *Free All*, *Clear* | expérimental | la même chose (#450) |

## Le greffon : Mesh Overlay

Des courbes dessinées sur un maillage, qui le suivent ([MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md)) :
l'outil *Draw on Mesh* de la vue 3D, en Object Mode, et le panneau *Mesh Overlays* de l'éditeur
Properties, dans l'onglet du maillage.

| Nom | Ce que c'est | État | Ce qui lui manque |
|---|---|---|---|
| **Plusieurs calques** | Plusieurs Mesh Overlays par maillage : la liste, *Add Overlay*, *Remove Overlay*, renommer par double clic, un œil qui cache les courbes de l'un ; les outils dessinent dans l'actif | stable | nouveau le 16 décembre 2026 |
| **Miroir du calque** | Le *Mirror* d'un Mesh Overlay, X, Y ou Z : la coupe sur le maillage, chaque geste gardé d'un côté, des pins dessus ; *Draw Curve* montre le côté où commence un trait et ce que la coupe retire | stable | nouveau les 5 et 11 décembre 2026 |
| **Draw on Mesh** | L'outil *Draw on Mesh* (T), un bouton dans la barre d'outils, ses modes dans une colonne à côté, en quatre blocs : *Select* ; *Draw Curve* (avec l'aimantation, *Ridge*, *Valley*, *Edge* sur les arêtes vives, rayon sur F ; depuis un bout de courbe pour la reprendre), *Edit Curve* (points de contrôle, poignées, ou la ligne qu'on plie ; *Edge Snap* pose un point sur une arête vive ; V règle le type de ses poignées), *Ring Curve* à travers un membre, *Slide Curve*, *Simplify Curve*, *Delete Curve* ; *Add Point*, *Extrude Point*, *Delete Point* ; *Pin*, *Split*. *Points*, *Curves* et *Pins* (1, 2, 3) montrent les modes de ce sur quoi ils agissent. Les courbes sont des courbes de Bézier posées sur la surface ([CURVE_EDITING.fr.md](CURVE_EDITING.fr.md)) | stable | aucun outil ne retrace encore un bout de courbe ni ne prend une courbe d'une boucle d'arêtes du résultat ; les courbes ne comptent pas dans les tailles et le budget (#196) ; pas gardées partout (#44). Stable par décision de Marc, 1er décembre 2026, les issues nommées restant ouvertes |
| **Mode Select** | *Select*, le premier mode : les touches des courbes de Blender (clic, Shift+clic, lasso, A, G, R, S, E, X et Suppr coupent la courbe aux points choisis, Ctrl+X les dissout, Ctrl+clic extrude, V règle les poignées) ; un glisser sélectionne ce qu'il déplace, comme le tweak de Blender ; 1, 2, 3 choisissent ce que prend un clic ou un lasso, des points, des courbes entières ou des pins, comme Vertex, Edge, Face ; *Shortcuts* liste les touches | stable | stable par décision de Marc, 6 décembre 2026 |
| **Pins** | Les pins : des points de courbes tenus ensemble là où elles se rencontrent, par un lasso après P, le mode *Pin* ou un trait qui finit sur une courbe ; F joint deux bouts ; *Split* (Y) ou Alt+P les désépingle ; là où des courbes se croisent sans pin, un pin souple ([PINS.fr.md](PINS.fr.md)) | stable | stables par décision de Marc, 6 décembre 2026 |
| **Courbes ancrées** | Les courbes suivent le maillage : ancrées sur ses faces, elles suivent une sculpture et une édition ; les faces supprimées en Edit Mode emportent ce qui est dessiné dessus, coupé au bord, tandis que *Dissolve*, *Subdivide* et *Knife* le gardent | stable | stable par décision de Marc, 6 décembre 2026 ([DRAW_ON_MESH.md](DRAW_ON_MESH.md)) |
| **Liste des courbes** | La liste des courbes du Mesh Overlay actif, comme celle de l'outliner : par courbe *Remesh With*, qui la sort du remaillage quand elle est décochée, son nom (renommer par double clic), un œil qui la cache ; en dessous, la courbe choisie : *Locked*, *Mark*, *Mirror* X, Y, Z à travers les plans de l'objet ; *Clear* ; les objets courbes d'un openclare plus ancien signalés sous la liste, avec *Convert Old Curves* | stable | |
| **Marques des courbes** | Les marques *Sharp* et *Seam* : posées dans l'en-tête des outils qui dessinent, avant de tracer une courbe, ou sur les courbes choisies avec *Curve* > *Mark* ou Ctrl E ; une courbe prend la couleur de sa marque, et les arêtes du résultat le long d'elle sont marquées | stable | |
| **Rangées de quads** | Les quads le long des courbes : une rangée de chaque côté, à la taille de quad du projet (une seule taille : le *Largest* avec *Sizes*, l'arête d'autant de carrés que de *Quads*) ; le nombre d'arêtes autour d'une courbe fermée ; rouge là où un virage est plus serré qu'un quad ou qu'une courbe, un bord ou la courbe elle-même passe à côté à moins d'un quad ; un point à chaque bout ouvert ; sur un résultat, les courbes ne sont dessinées que comme des lignes | stable | les arêtes dures ne rendent pas une rangée rouge, le moteur ne reçoit pas la demande de quads plus petits qu'une rangée rouge appelle (#196). Stables par décision de Marc, 1er décembre 2026, les issues nommées restant ouvertes |

## Le greffon : le contrôle des reflets

Le panneau *Reflection Check* de l'éditeur de propriétés, sur l'onglet du maillage, pour un objet sous un *Subdivision Surface* Catmull-Clark, en Edit Mode.

| Nom | Ce que c'est | État | Ce qui lui manque |
|---|---|---|---|
| **Fautes de la cage** | Les fautes de la cage, la pire d'abord, un angle chacune : n-gones hors de leur plan, triangles et n-gones qui pincent, pôles sur une zone courbe, quads de coin qui se replient ou s'étirent ; *Show the N Worst*, les tolérances, une ligne sélectionne sa face ou son sommet | expérimental | nouveau au 16 novembre 2026, pas encore essayé sur une carrosserie modelée à la main ; les angles sont mesurés sur la cage, pas sur la surface subdivisée |
| **Surimpression des fautes** | La surimpression des N pires dans la vue 3D, une couleur par sorte | expérimental | la même chose ; rien de dessiné pendant qu'on édite la cage, jusqu'à ce qu'elle soit immobile depuis 0,2 s ; une cage de plus de 25 000 faces environ se contrôle à la demande, avec *Check* ; rien n'est lu tant qu'un déplacement, un glissement ou un autre opérateur modal est en cours, seulement une fois fini ; hors X-ray un défaut n'est caché que par la cage (ses faces cachées en Edit Mode mises à part), pas par un autre objet ni par ce qu'ajoute un modificateur, l'autre moitié d'un Mirror par exemple |
| **Réparation sur place** | *Repair in Place* : des sommets déplacés pour aplanir les n-gones et redresser les quads de coin repliés ou étirés, chaque sommet, arête et face gardés ; des creases proposés sur les arêtes pliées de *Sharp From* (30°) ou plus, posés seulement avec *Apply the Proposed Creases* ; aucun sommet déplacé de plus de *Bound* (10 % de sa plus courte arête) ; chaque réparation gardée seulement si le score s'améliore ; les faces sélectionnées, ou toute la cage ; une seule étape d'annulation ; le score avant et après par sorte, et ce qui reste avec sa raison | expérimental | nouveau au 16 novembre 2026, pas encore essayé sur une carrosserie modelée à la main ; « réparé » l'est au sens du contrôle, dont les angles sont mesurés sur la cage, pas sur la surface subdivisée ; un n-gone ou un pôle sur une zone courbe est listé, pas réparé |

## Plateformes

| Nom | Ce que c'est | État | Ce qui lui manque |
|---|---|---|---|
| **Linux** | Le greffon sous Linux | stable | |
| **Windows** | Le greffon sous Windows | stable | installé et lancé dans un Blender pour Windows le 31 octobre 2026 ; l'arrêt d'un calcul par Échap n'y a pas été essayé |
| **macOS** | Le greffon sous macOS | expérimental | compilé et testé comme bibliothèque, jamais lancé dans Blender ; signé ad hoc, pas notarisé (#110) |

## La ligne de commande

`openclare remesh` et les autres commandes ([USAGE.md](../USAGE.md)).

| Nom | Ce que c'est | État | Ce qui lui manque |
|---|---|---|---|
| **Remaillage** | `remesh` avec `--quads`, `--seed`, `--notes` | stable | |
| **Brouillon** | `--draft` | stable | comme *Draft* |
| **Fichiers de réglages** | `--preset`, `--config`, `--save-config` | stable | |
| **Préréglages livrés** | Les préréglages livrés, `organic`, `animation`, `hard-surface` (`presets`) | expérimental | mesurées sur 22 modèles, pas réglées |
| **Réglages de forme** | `--adaptivity`, `--crease-angle`, `--density`, `--density-contrast`, `--symmetry` | stable | |
| **Quads par tour** | `--quads-a-turn` | expérimental | comme *Quads per Turn* |
| **Alignement** | `--alignment` | expérimental | comme *Follow Curvature* (#21, #33) |
| **Moins de pôles** | `--singularity-reach`, `--singularity-tolerance` | expérimental | comme *Fewer Irregular Vertices* (#72) |
| **Ajustement du volume** | `--volume-fit` | expérimental | comme *Volume Fit* (#448) |
| **Ajustement à la surface limite** | `--fitter limit-surface` | expérimental | désactivé par défaut, en ligne de commande seulement ; les plis (creases) ne sont pas pris en compte (#448) |
| **Parties fines** | `--quads-around` | expérimental | comme *Quads Around Thin Parts* (#38, #18) |
| **Tailles de quads** | `--largest`, `--smallest`, `--most-quads`, `analyse` | expérimental | comme *Ask For: Sizes* (#253) |
| **Longueur d'arête** | `--edge-length` | expérimental | plus ancien que les tailles, hors du banc |
| **Groupes** | `--groups` : le groupe de chaque quad | stable | |
| **Bords de groupes** | `--groups` : une ligne d'arêtes entre deux | expérimental | comme *Materials* (#47) |
| **Courbes** | `--curves` | expérimental | comme les courbes (#196, #44) |
| **Pôles** | `--poles`, `--poles-out` | expérimental | comme les pôles du greffon (#450) |
| **N-gones** | `--faces ngons`, `--creases-out` | expérimental | comme *Output: N-gons* |
| **Cage SubD** | `--chain slices` | expérimental | comme *Output: SubD Cage* |
| **Arêtes vives de travail** | `--edge-angle` | expérimental | arêtes vives du maillage de travail, désactivé par défaut, pas encore dans le greffon |
| **Triangles** | `--method triangles` | expérimental | comme *Output: Triangles*, pour *Simulation* (#449) |
| **Autres chaînes** | `--method integer-grid`, `--method instant-meshes` | expérimental | autres chaînes, gardées pour comparer (#9) |
| **Qualité lente** | `--quality slow`, `--slow-work-limit`, `--slow-time-limit` | expérimental | une piste de recherche, en ligne de commande seulement (#138, #144) |
| **Borne de fermeture** | `--closing-work` | expérimental | une borne au travail de fermeture des boucles, en millions d'états |
| **Inspection d'un calcul** | `--skip-pieces-under`, `--no-close-loops` | expérimental | des outils pour regarder dans un calcul |
| **Pôles fusionnés** | `--merge-singularities` | expérimental | un 3 et un 5 fusionnés à travers une bande sans largeur, désactivé par défaut ; mesuré sur 13 modèles, moins d'arcs tenus ouverts et aucun maillage cassé |
| **Mesures** | `measure`, `layout`, `primitive` | stable | |
| **Base Multires** | `detail`, `level` : ce qu'un niveau de subdivision manque de sa source, et un niveau placé sur sa source | expérimental | la mesure et la projection du Multires d'openclare PRO ([USAGE.md](../USAGE.md)) |
| **Réparation des reflets** | `repair` : la réparation des reflets d'une cage sur place, `--bound`, `--crease-fold`, `--apply-creases`, `--creases`, `--creases-out` | expérimental | comme *Repair in Place* |
| **Contrôle des reflets** | `measure` : le contrôle des reflets, `--creases` | expérimental | comme *Reflection Check* ; un OBJ ne porte aucun crease : sans `--creases`, seuls les bords sont vifs |
| **Étapes** | `field`, `parametrize`, `tmesh`, `quantize`, `preprocess` | expérimental | les étapes de la chaîne une à une : leurs options suivent la chaîne |
| **Enregistrement** | `--record`, `--record-still`, `openclare-view` (Rerun) | expérimental | une version de Rerun en retard, des étapes non montrées (#35) |

## Bibliothèques

| Nom | Ce que c'est | État | Ce qui lui manque |
|---|---|---|---|
| **Bibliothèque C** | La bibliothèque C, `openclare-capi`, dans chaque version publiée | stable | `quality = slow` y donne la qualité standard |
| **Bibliothèque Rust** | La bibliothèque Rust, `openclare` | expérimental | version 0 : son interface change d'une version à l'autre |
| **Fichiers Blender** | La bibliothèque Rust `blendfile` : les objets maillages d'un fichier Blender lus et écrits, sans Blender | expérimental | nouvelle le 17 décembre 2026, version 0 |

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

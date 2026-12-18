# Fonctions

*[English version](FEATURES.md)*

Chaque fonction d'openclare, dans le greffon Blender, en ligne de commande et en bibliothèque, et
jusqu'où on peut s'y fier. Ce qui reste à faire pour chacune est dans la
[feuille de route](../ROADMAP.fr.md).

État au 6 décembre 2026, greffon 0.41.0. Dans le greffon, les fonctions expérimentales portent
l'icône d'une fiole, et *Experimental Features*, dans ses préférences, les cache toutes.

## Stable ou expérimental

Une fonction est **stable** quand tout ce qui suit est vrai :

- elle est sur `main`, et donc dans la prochaine version ;
- un test la couvre, celui du moteur ou celui du greffon lancé dans Blender ;
- elle fait ce qu'elle dit sur le banc, ou sur un cas dont on connaît la réponse ;
- aucune issue de sévérité *high* ou *medium* n'est ouverte contre elle.

Sinon elle est **expérimentale** : elle tourne et on peut s'en servir, mais elle peut changer,
et l'issue citée à côté dit ce qui lui manque. Les issues qui portent sur toute la chaîne plutôt
que sur une fonction (petits morceaux, poches profondes, sculptures de millions de triangles)
sont à part, dans [Limites de la chaîne](#limites-de-la-chaîne) : elles bornent toutes les
fonctions.

## Le greffon : le remaillage

Le panneau *openclare* de l'éditeur Properties, dans l'onglet des modificateurs, au-dessus de la pile.

| Fonction | État | Ce qui lui manque |
|---|---|---|
| *Remesh to Quads*, *Remesh Again*, *Stop*, *Select Original* | stable | |
| *Output: Quads* | stable | |
| *Output: Triangles*, pour *Simulation* | expérimental | quelques triangles en traversent un autre sur 3 modèles sur 12 ([TRIANGLES.fr.md](TRIANGLES.fr.md), #226) |
| *Output: Triangles*, pour *Shape* (le *Decimate* de Blender) | stable | ne suit ni arête vive, ni courbe, ni matériau, comme le panneau le dit |
| *Output: N-gons* | expérimental | les parties plates en faces à nombreux côtés, pliées sur tout leur bord ; mesuré sur six formes mécaniques et un demi-cylindre, à trois niveaux de subdivision ; sans courbes, pôles ni symétrie pour les parties qui ne prennent aucun quad |
| *Output: SubD Cage* | expérimental | une chaîne prototype (`openclare-slices`) : une cage pour un Subdivision Surface, ses courbes le long des anneaux que des plans coupent en travers de la forme, pliée là où un anneau tourne un coin, livrée avec son modificateur ; ne suit ni arête vive, ni courbe, ni pôle, ni symétrie, ni matériau ; une boucle fermée (un tore, une anse) a des pôles là où sa hauteur culmine ; les doigts sortent en pointe et les visages perdent leur détail |
| *Ask For: Number* | stable | |
| *Ask For: Sizes* (*Largest*, *Smallest* en pourcentage de lui), avec *Quads per Turn* | stable | stable par décision de Marc, 2 décembre 2026 : le plus grand quad est celui de l'utilisateur et les doigts sont gardés (#253), pas encore mesuré sur le banc (batch `analyse-sizes`) ; un cylindre à couvercles plats reçoit environ les deux tiers des quads demandés autour avec *Quads per Turn* (tous avec *Output: N-gons*). *Analyse* et *Show Sizes*, qui mesuraient et coloraient les tailles avant un remaillage, retirés en 0.34.0 : leur usage n'était pas clair |
| *Density from Shape* | expérimental | lit la forme avec ces tailles (#253) |
| *Adaptive Size* | stable | |
| *Quads Around Thin Parts* | expérimental | la borne sur la taille a des limites connues (#38) ; parties plus fines qu'un quad aux petits budgets (#18) |
| *Hard Edges*, *Angle* | stable | |
| *Marked Sharp* | stable | |
| *Marked Seams* : les suites d'arêtes marquées seam suivies comme des courbes marquées *Seam*, lâchées là où les quads ne peuvent pas les suivre | expérimental | nouveau le 18 décembre 2026 ; éteint par défaut |
| *Shading* | stable | |
| *Follow Curvature* | expérimental | valeur par défaut pas réglée sur le corpus (#13) ; scans bruités et terrains (#21, #33) |
| *Fewer Irregular Vertices* | expérimental | une portée entre 3,2 et 3,7 plie un quad sur le corps d'homme (#72) |
| *Volume Fit* | expérimental | le volume après subdivision n'est pas gardé ; `--fitter limit-surface` le garde, pas encore dans le greffon (#39) |
| *Density* (un groupe de sommets) et *Factor* | stable | |
| *Symmetry* | stable | |
| *Materials* : chaque quad prend le matériau sous lui | stable | |
| *Materials* : une ligne d'arêtes entre deux | expérimental | presque toutes lâchées sur un vrai modèle (#47) |
| *Sharp* sur le résultat : les arêtes marquées sharp et les courbes *Sharp* seulement | stable | |
| *Shape Presets* : *Default* et ceux de l'utilisateur | stable | |

## Le greffon : courbes et pôles

Les outils de la vue 3D, en Object Mode.

| Fonction | État | Ce qui lui manque |
|---|---|---|
| L'outil *Draw on Mesh*, un bouton dans la barre d'outils, ses modes dans une colonne à côté, groupés selon ce sur quoi ils agissent : *Draw Curve* (avec l'aimantation, *Ridge*, *Valley*, *Edge* sur les arêtes vives, rayon sur F ; depuis un bout de courbe pour la reprendre), *Ring Curve* à travers un membre, *Edit Curve* (points de contrôle, poignées, ou la ligne qu'on plie ; *Edge Snap* pose un point sur une arête vive ; V règle le type de ses poignées), *Slide Curve* (toute la courbe le long de la surface), *Simplify Curve*, *Delete Curve* ; *Add Point*, *Extrude Point*, *Delete Point* ; les courbes sont des courbes de Bézier posées sur la surface ; marques et suppression par courbe dans le panneau *Curves* (jalon 3 et section 3 de [CURVE_EDITING.fr.md](CURVE_EDITING.fr.md)) | stable | aucun outil ne retrace encore un bout de courbe ni ne prend une courbe d'une boucle d'arêtes du résultat ; des lignes tracées sur un cube ne laissent aucune arête (#195) ; les lignes ne comptent pas dans les tailles et le budget (#196) ; pas gardées partout (#44). Stables par décision de Marc, 1er décembre 2026, les issues nommées restant ouvertes |
| *Select*, le premier mode de l'outil *Draw on Mesh* : les touches des courbes de Blender (clic, Maj+clic, lasso, A, G, R, S, E, X et Suppr coupent la courbe aux points choisis, Ctrl+X les dissout, Ctrl+clic extrude, V règle les poignées) ; un glisser sélectionne ce qu'il déplace, comme le tweak de Blender ; 1, 2, 3 choisissent ce que prend un clic ou un lasso, des points, des courbes entières ou des pins, comme Vertex, Edge, Face ; *Curve* > *Mark* ou Ctrl E marque les courbes choisies *Sharp* ou *Seam* ; *Shortcuts* liste les touches | stable | nouveau en décembre 2026 ([MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md)) ; stable par décision de Marc, 6 décembre 2026 |
| Les pins : des points de courbes tenus ensemble là où elles se rencontrent, par un lasso après P, le mode *Pin* ou un trait qui finit sur une courbe ; F joint deux bouts ; *Split* (Y) ou Alt+P les désépingle ; là où des courbes se croisent sans pin, un pin souple ([PINS.fr.md](PINS.fr.md)) | stable | nouveaux en décembre 2026 ; stables par décision de Marc, 6 décembre 2026 |
| Les courbes suivent le maillage : ancrées sur ses faces, elles suivent une sculpture et une édition ; les faces supprimées coupent les courbes qui passaient dessus ; l'œil d'un calque cache ses courbes, leurs points et leurs pins | stable | nouveau en décembre 2026 ([DRAW_ON_MESH.md](DRAW_ON_MESH.md)) ; stable par décision de Marc, 6 décembre 2026 |
| *Mesh*, *Sharp*, *Seam* d'une courbe | expérimental | une marque ne vaut que si la ligne d'arêtes qui la porte est là (#195) |
| La liste *Curves*, comme celle de l'outliner : par courbe une case qui la sort du remesh, un œil qui la cache dans la vue, renommer par double clic, la courbe choisie montre ses poignées et son panneau *Curve* (nom, *Locked*, marques, *Mirror* X, Y, Z à travers les plans de l'objet, pas à travers un plan que la courbe traverse) ; *Draw Curve*, *Cut Volume*, les objets courbes qu'ils faisaient, le bloc *Curves* et *Select Curves* retirés : un remesh ne lit que les courbes, et les objets courbes d'un openclare plus ancien sont signalés sous la liste avec *Convert Old Curves* | stable | nouvelle au 3 décembre 2026 |
| Les courbes de l'objet, gardées sur son maillage et dessinées sur lui et ses résultats ; *Convert Old Curves*, *Clear* ; envoyées au moteur avec les courbes | stable | nouvelles au 27 novembre 2026, jalon 1 de [CURVE_EDITING.fr.md](CURVE_EDITING.fr.md) : elles ne sont pas mieux tenues que les courbes (#195, #196, #44). Stables par décision de Marc, 1er décembre 2026, les issues nommées restant ouvertes |
| Les quads le long des courbes : une rangée de chaque côté, à la taille de quad du projet (une seule taille : le *Largest* avec *Sizes*, l'arête d'autant de carrés que de *Quads*) ; le nombre d'arêtes autour d'une courbe fermée ; rouge là où un virage est plus serré qu'un quad ou qu'une courbe, un bord ou la courbe elle-même passe à côté à moins d'un quad ; un point à chaque bout ouvert ; sur un résultat, les courbes ne sont dessinées que comme des lignes | stable | nouveaux au 27 novembre 2026, jalon 2 de [CURVE_EDITING.fr.md](CURVE_EDITING.fr.md) : une seule taille pour toute la surface depuis le retrait d'*Analyse* (0.34.0), les arêtes dures ne rendent pas une rangée rouge, le moteur ne reçoit pas la demande de quads plus petits qu'une rangée rouge appelle (#196). Stables par décision de Marc, 1er décembre 2026, les issues nommées restant ouvertes |
| Les pôles du dernier résultat, gardés et dessinés sur le résultat (un pôle du maillage par ses propres arêtes, un pôle déplacé ou ajouté à la main par un cercle avec un rayon par arête) ; ceux qu'on touche imposés au remaillage suivant | expérimental | nouveaux au 31 octobre 2026, ni mesurés sur le banc ni essayés par des artistes (#249) |
| L'outil *Poles*, sur le résultat : glisser, ajouter (3, 5), épingler (P), retirer (X), *Free All*, *Clear* | expérimental | la même chose (#249) |
| *Quad Picker*, la pipette à côté de *Largest* : un carré dessiné sur la face pressée, sa taille réglée en glissant, son côté devient *Largest* au relâché | stable | nouveau le 1er décembre 2026 ; stable avec *Ask For: Sizes*, par décision de Marc, 2 décembre 2026 |

## Le greffon : le contrôle des reflets

Le panneau *Reflection Check* de l'éditeur de propriétés, sur l'onglet du maillage, pour un objet sous un *Subdivision Surface* Catmull-Clark, en Edit Mode.

| Fonction | État | Ce qui lui manque |
|---|---|---|
| Les fautes de la cage, la pire d'abord, un angle chacune : n-gones hors de leur plan, triangles et n-gones qui pincent, pôles sur une zone courbe, quads de coin qui se replient ou s'étirent ; *Show the N Worst*, les tolérances, une ligne sélectionne sa face ou son sommet | expérimental | nouveau au 16 novembre 2026, pas encore essayé sur une carrosserie modelée à la main ; les angles sont mesurés sur la cage, pas sur la surface subdivisée (#328) |
| La surimpression des N pires dans la vue 3D, une couleur par sorte | expérimental | la même chose ; rien de dessiné pendant qu'on édite la cage, jusqu'à ce qu'elle soit immobile depuis 0,2 s ; une cage de plus de 25 000 faces environ se contrôle à la demande, avec *Check* (#328) ; rien n'est lu tant qu'un déplacement, un glissement ou un autre opérateur modal est en cours, seulement une fois fini ; hors X-ray un défaut n'est caché que par la cage (ses faces cachées en Edit Mode mises à part), pas par un autre objet ni par ce qu'ajoute un modificateur, l'autre moitié d'un Mirror par exemple |
| *Repair in Place* : des sommets déplacés pour aplanir les n-gones et redresser les quads de coin repliés ou étirés, chaque sommet, arête et face gardés ; des creases proposés sur les arêtes pliées de *Sharp From* (30°) ou plus, posés seulement avec *Apply the Proposed Creases* ; aucun sommet déplacé de plus de *Bound* (10 % de sa plus courte arête) ; chaque réparation gardée seulement si le score s'améliore ; les faces sélectionnées, ou toute la cage ; une seule étape d'annulation ; le score avant et après par sorte, et ce qui reste avec sa raison | expérimental | nouveau au 16 novembre 2026, pas encore essayé sur une carrosserie modelée à la main ; « réparé » l'est au sens du contrôle, dont les angles sont mesurés sur la cage, pas sur la surface subdivisée ; un n-gone ou un pôle sur une zone courbe est listé, pas réparé (#329) |

## Plateformes

| Fonction | État | Ce qui lui manque |
|---|---|---|
| Le greffon sous Linux | stable | |
| Le greffon sous Windows | stable | installé et lancé dans un Blender pour Windows le 31 octobre 2026 ; l'arrêt d'un calcul par Échap n'y a pas été essayé |
| Le greffon sous macOS | expérimental | compilé et testé comme bibliothèque, jamais lancé dans Blender ; signé ad hoc, pas notarisé (#110) |

## La ligne de commande

`openclare remesh` et les autres commandes ([USAGE.md](../USAGE.md)).

| Fonction | État | Ce qui lui manque |
|---|---|---|
| `remesh` avec `--quads`, `--seed`, `--notes` | stable | |
| `--preset`, `--config`, `--save-config` | stable | |
| Les préréglages livrés, `organic`, `animation`, `hard-surface` (`presets`) | expérimental | leurs valeurs ne sont pas réglées sur le corpus (#13) |
| `--adaptivity`, `--crease-angle`, `--density`, `--density-contrast`, `--symmetry` | stable | |
| `--quads-a-turn` | expérimental | comme *Quads per Turn* |
| `--alignment` | expérimental | comme *Follow Curvature* (#13, #21, #33) |
| `--singularity-reach`, `--singularity-tolerance` | expérimental | comme *Fewer Irregular Vertices* (#72) |
| `--volume-fit` | expérimental | comme *Volume Fit* (#39) |
| `--fitter limit-surface` | expérimental | désactivé par défaut, en ligne de commande seulement ; les plis (creases) ne sont pas pris en compte (#39) |
| `--quads-around` | expérimental | comme *Quads Around Thin Parts* (#38, #18) |
| `--largest`, `--smallest`, `--most-quads`, `analyse` | expérimental | comme *Ask For: Sizes* (#253) |
| `--edge-length` | expérimental | plus ancien que les tailles, hors du banc |
| `--groups` : le groupe de chaque quad | stable | |
| `--groups` : une ligne d'arêtes entre deux | expérimental | comme *Materials* (#47) |
| `--curves` | expérimental | comme les courbes (#195, #196, #44) |
| `--poles`, `--poles-out` | expérimental | comme les pôles du greffon (#249) |
| `--faces ngons`, `--creases-out` | expérimental | comme *Output: N-gons* |
| `--chain slices` | expérimental | comme *Output: SubD Cage* |
| `--edge-angle` | expérimental | arêtes vives du maillage de travail, désactivé par défaut, pas encore dans le greffon |
| `--method triangles` | expérimental | comme *Output: Triangles* (#226) |
| `--method integer-grid`, `--method instant-meshes` | expérimental | autres chaînes, gardées pour comparer (#9) |
| `--quality slow`, `--slow-work-limit`, `--slow-time-limit` | expérimental | une piste de recherche, en ligne de commande seulement (#138, #144) |
| `--skip-pieces-under`, `--no-close-loops` | expérimental | des outils pour regarder dans un calcul |
| `--merge-singularities` | expérimental | un 3 et un 5 fusionnés à travers une bande sans largeur, désactivé par défaut (#171) |
| `measure`, `layout`, `primitive` | stable | |
| `repair` : la réparation des reflets d'une cage sur place, `--bound`, `--crease-fold`, `--apply-creases`, `--creases`, `--creases-out` | expérimental | comme *Repair in Place* (#329) |
| `measure` : le contrôle des reflets, `--creases` | expérimental | comme *Reflection Check* ; un OBJ ne porte aucun crease : sans `--creases`, seuls les bords sont vifs (#328) |
| `field`, `parametrize`, `tmesh`, `quantize`, `preprocess` | expérimental | les étapes de la chaîne une à une : leurs options suivent la chaîne |
| `--record`, `--record-still`, `openclare-view` (Rerun) | expérimental | une version de Rerun en retard, des étapes non montrées (#35) |

## Bibliothèques

| Fonction | État | Ce qui lui manque |
|---|---|---|
| La bibliothèque C, `openclare-capi`, dans chaque version publiée | stable | `quality = slow` y donne la qualité standard |
| La bibliothèque Rust, `openclare` | expérimental | version 0 : son interface change d'une version à l'autre |

## Limites de la chaîne

Ce qui borne toutes les fonctions, et qu'aucune ne peut régler seule. Sévérité *high* d'abord.

- Petits morceaux séparés : quelques-uns passent encore par la chaîne de repli, ou n'en
  sortent pas (#34).
- Les poches profondes et les cavités sont refermées par le maillage (#36).
- Sculptures de millions de triangles : l'essentiel du temps part dans le prétraitement (#45).
- Le maillage de travail a des triangles d'une seule taille : ce qui est plus fin est perdu en
  premier (#48).
- Des triangles de presque aucune aire laissés par le prétraitement (#31).
- Des bandes étroites de quads là où des arcs restent ouverts (#5), et un complexe de base
  doublé par les jonctions en T (#20).
- Inversions : deux des trois lignes de défense ne sont pas écrites (#10).
- Aucune borne sur le temps de calcul pour des entrées faites pour le casser (#27).

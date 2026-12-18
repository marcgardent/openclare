# Feuille de route

*[English version](ROADMAP.md)*

Les fonctionnalités expérimentales, et ce qui reste à faire. Les fonctionnalités stables sont dans
[Fonctionnalités](docs/FEATURES.fr.md) ; les tickets sont les
[issues](https://github.com/marcgardent/openclare/issues), citées par leur numéro.

## 1. Fonctionnalités expérimentales

Des curiosités aux niveaux de maturité très inégaux : elles tournent et on peut les essayer, mais
elles peuvent changer. Dans le greffon, elles portent l'icône d'une fiole, et *Experimental
Features*, dans ses préférences, les cache toutes. Chacune dit ce qui lui manque.

### Le greffon : le remaillage

Le panneau *openclare* de l'éditeur Properties, dans l'onglet des modificateurs, au-dessus de la
pile : les blocs *Input*, *Remesh* et *Output*, puis le bouton.

| Nom | Ce que c'est | Ce qui lui manque |
|---|---|---|
| **Densité par la forme** | *Density from Shape* : une densité peinte d'après la forme, des quads plus petits là où elle les demande | lit la forme avec les tailles (#253) |
| **Parties fines** | *Quads Around Thin Parts* : le moins de quads autour d'un doigt ou d'un bout d'oreille, pour qu'il garde son volume | la borne sur la taille a des limites connues (#38) ; des parties plus fines qu'un quad à petit budget (#18) |
| **Courbure** | *Follow Curvature* : combien les arêtes suivent les directions où la forme se plie, contre la douceur de leur cours | marche en apparence, demande des tests approfondis ; sur une forme symétrique, le résultat n'est pas tout à fait en miroir sans *Symmetry* ; scans bruités et terrains (#21, #33) |
| **Moins de pôles** | *Fewer Irregular Vertices* : les sommets irréguliers proches d'un sommet de l'autre sorte annulés avec lui, pour les maillages qui se déforment | une portée entre 3,2 et 3,7 replie un quad sur le corps d'homme (#72) |
| **Ajustement du volume** | *Volume Fit* : les sommets écartés de la surface à la fin, pour que le maillage garde le volume de la forme | le volume après subdivision n'est pas gardé ; `--fitter limit-surface` le garde, pas encore dans le greffon (#448) |
| **Triangles de simulation** | *Output: Triangles*, pour *Simulation* : des triangles de taille et de forme régulières, pour la simulation, l'impression 3D et les collisions | quelques triangles en traversent un autre sur 3 modèles sur 12 ([TRIANGLES.fr.md](docs/TRIANGLES.fr.md)) |
| **N-gones** | *Output: N-gons* : les parties plates en faces à nombreux côtés, pour moins de faces qui se subdivisent pareil | les parties plates en faces à nombreux côtés, pliées sur tout leur bord ; mesuré sur six formes mécaniques et un demi-cylindre, à trois niveaux de subdivision ; sans courbes, pôles ni symétrie pour les parties qui ne prennent aucun quad |
| **Cage SubD** | *Output: SubD Cage* : une cage basse pour un Subdivision Surface, livrée avec son modificateur | une chaîne prototype (`openclare-slices`) : une cage pour un Subdivision Surface, ses boucles le long des anneaux que des plans coupent en travers de la forme, pliée là où un anneau tourne un coin, livrée avec son modificateur ; ne suit ni arête vive, ni courbe, ni pôle, ni symétrie, ni matériau ; une boucle fermée (un tore, une anse) a des pôles là où sa hauteur culmine ; les doigts sortent en pointe et les visages perdent leur détail |
| **Bords de matériaux** | *Carry* : *Materials*, une ligne d'arêtes entre deux | le plus souvent lâchée sur un vrai modèle (#47) |
| **Patchs en direct** | *Live Patches*, sous le bouton : les patchs que ferment les courbes, remplis de quads à mesure qu'on les dessine, et *Make Mesh* | les grands patchs ne marchent pas ; cassé sur beaucoup de formes en pratique ([PATCHES.fr.md](docs/PATCHES.fr.md)) |
| **Pôles** | Les pôles du dernier résultat, gardés et dessinés sur lui (un pôle du maillage par ses propres arêtes, un pôle déplacé ou ajouté à la main par un cercle avec un rayon par arête) ; ceux qu'on touche imposés au remaillage suivant ; le bloc *Poles* sur un résultat | ni mesurés sur le banc ni essayés par des artistes ; les pôles que le moteur ajoute ou retire pour équilibrer ceux posés à la main ne sont pas montrés (#450) |
| **Outil des pôles** | L'outil *Poles*, sur le résultat : glisser, ajouter (3, 5), épingler (P), retirer (X), *Free All*, *Clear* | le glissement des pôles essayé par Marc ; demande des stress tests ; les pôles que le moteur ajoute ou retire ne sont pas montrés (#450) |

### Le greffon : le contrôle des reflets

Le panneau *Reflection Check* de l'éditeur de propriétés, sur l'onglet du maillage, pour un objet sous un *Subdivision Surface* Catmull-Clark, en Edit Mode.

| Nom | Ce que c'est | Ce qui lui manque |
|---|---|---|
| **Fautes de la cage** | Les fautes de la cage, la pire d'abord, un angle chacune : n-gones hors de leur plan, triangles et n-gones qui pincent, pôles sur une zone courbe, quads de coin qui se replient ou s'étirent ; *Show the N Worst*, les tolérances, une ligne sélectionne sa face ou son sommet | nouveau au 16 novembre 2026, pas encore essayé sur une carrosserie modelée à la main ; les angles sont mesurés sur la cage, pas sur la surface subdivisée |
| **Surimpression des fautes** | La surimpression des N pires dans la vue 3D, une couleur par sorte | la même chose ; rien de dessiné pendant qu'on édite la cage, jusqu'à ce qu'elle soit immobile depuis 0,2 s ; une cage de plus de 25 000 faces environ se contrôle à la demande, avec *Check* ; rien n'est lu tant qu'un déplacement, un glissement ou un autre opérateur modal est en cours, seulement une fois fini ; hors X-ray un défaut n'est caché que par la cage (ses faces cachées en Edit Mode mises à part), pas par un autre objet ni par ce qu'ajoute un modificateur, l'autre moitié d'un Mirror par exemple |
| **Réparation sur place** | *Repair in Place* : des sommets déplacés pour aplanir les n-gones et redresser les quads de coin repliés ou étirés, chaque sommet, arête et face gardés ; des creases proposés sur les arêtes pliées de *Sharp From* (30°) ou plus, posés seulement avec *Apply the Proposed Creases* ; aucun sommet déplacé de plus de *Bound* (10 % de sa plus courte arête) ; chaque réparation gardée seulement si le score s'améliore ; les faces sélectionnées, ou toute la cage ; une seule étape d'annulation ; le score avant et après par sorte, et ce qui reste avec sa raison | ne marche pas, d'après l'essai de Marc ; nouveau au 16 novembre 2026, pas encore essayé sur une carrosserie modelée à la main ; « réparé » l'est au sens du contrôle, dont les angles sont mesurés sur la cage, pas sur la surface subdivisée ; un n-gone ou un pôle sur une zone courbe est listé, pas réparé |

### Plateformes

| Nom | Ce que c'est | Ce qui lui manque |
|---|---|---|
| **macOS** | Le greffon sous macOS | compilé et testé comme bibliothèque, jamais lancé dans Blender ; signé ad hoc, pas notarisé (#110) |

### La ligne de commande

`openclare remesh` et les autres commandes ([USAGE.md](USAGE.md)).

| Nom | Ce que c'est | Ce qui lui manque |
|---|---|---|
| **Préréglages livrés** | Les préréglages livrés, `organic`, `animation`, `hard-surface` (`presets`) | mesurées sur 22 modèles, pas réglées |
| **Quads par tour** | `--quads-a-turn` : les quads qui font le tour d'un cylindre, quel que soit son rayon | comme *Quads per Turn* |
| **Alignement** | `--alignment` : l'attraction des arêtes vers les directions de courbure | comme *Follow Curvature* (#21, #33) |
| **Moins de pôles** | `--singularity-reach`, `--singularity-tolerance` : les sommets irréguliers opposés plus proches qu'une portée annulés, et ce que cela peut coûter | comme *Fewer Irregular Vertices* (#72) |
| **Ajustement du volume** | `--volume-fit` : combien les sommets quittent la surface pour garder le volume | comme *Volume Fit* (#448) |
| **Ajustement à la surface limite** | `--fitter limit-surface` : le volume gardé par rapport à la surface vers laquelle converge une subdivision Catmull-Clark du maillage | désactivé par défaut, en ligne de commande seulement ; les plis (creases) ne sont pas pris en compte (#448) |
| **Parties fines** | `--quads-around` : le moins de quads autour d'une partie fine | comme *Quads Around Thin Parts* (#38, #18) |
| **Tailles de quads** | `--largest`, `--smallest`, `--most-quads` : la taille des quads plutôt que leur nombre ; `analyse` la propose | comme *Ask For: Sizes* (#253) |
| **Longueur d'arête** | `--edge-length` : une longueur d'arête plutôt qu'un nombre de quads | plus ancien que les tailles, hors du banc |
| **Bords de groupes** | `--groups` : une ligne d'arêtes entre deux | comme *Materials* (#47) |
| **Courbes** | `--curves` : des lignes le long desquelles le maillage de quads a des arêtes, lues dans un fichier | comme les courbes (#196, #44) |
| **Pôles** | `--poles`, `--poles-out` : des pôles posés à la main, lus dans un fichier, et les pôles du résultat écrits | comme les pôles du greffon (#450) |
| **N-gones** | `--faces ngons`, `--creases-out` : les parties plates en faces à nombreux côtés, et les plis à leur poser | comme *Output: N-gons* |
| **Cage SubD** | `--chain slices` : la chaîne prototype d'*Output: SubD Cage* | comme *Output: SubD Cage* |
| **Arêtes vives de travail** | `--edge-angle` : les arêtes vives du maillage de travail | arêtes vives du maillage de travail, désactivé par défaut, pas encore dans le greffon |
| **Triangles** | `--method triangles` : des triangles réguliers plutôt que des quads | comme *Output: Triangles*, pour *Simulation* (#449) |
| **Autres chaînes** | `--method integer-grid`, `--method instant-meshes` : d'autres chaînes de remaillage | autres chaînes, gardées pour comparer (#9) |
| **Qualité lente** | `--quality slow`, `--slow-work-limit`, `--slow-time-limit` | une piste de recherche, en ligne de commande seulement (#138, #144) |
| **Borne de fermeture** | `--closing-work` : le plus de travail que la fermeture des boucles d'un morceau peut faire | une borne au travail de fermeture des boucles, en millions d'états |
| **Inspection d'un calcul** | `--skip-pieces-under`, `--no-close-loops` : les petits morceaux laissés de côté, les boucles laissées comme elles viennent | des outils pour regarder dans un calcul |
| **Pôles fusionnés** | `--merge-singularities` : un 3 et un 5 fusionnés au lieu d'être tenus à un quad l'un de l'autre | un 3 et un 5 fusionnés à travers une bande sans largeur, désactivé par défaut ; mesuré sur 13 modèles, moins d'arcs tenus ouverts et aucun maillage cassé |
| **Base Multires** | `detail`, `level` : ce qu'un niveau de subdivision manque de sa source, et un niveau placé sur sa source | la mesure et la projection du Multires d'openclare PRO ([USAGE.md](USAGE.md)) |
| **Réparation des reflets** | `repair` : la réparation des reflets d'une cage sur place, `--bound`, `--crease-fold`, `--apply-creases`, `--creases`, `--creases-out` | comme *Repair in Place* |
| **Contrôle des reflets** | `measure` : le contrôle des reflets, `--creases` | comme *Reflection Check* ; un OBJ ne porte aucun crease : sans `--creases`, seuls les bords sont vifs |
| **Étapes** | `field`, `parametrize`, `tmesh`, `quantize`, `preprocess` : les étapes de la chaîne lancées une à une | les étapes de la chaîne une à une : leurs options suivent la chaîne |
| **Enregistrement** | `--record`, `--record-still`, `openclare-view` : ce que fait chaque étape enregistré, à ouvrir dans la visionneuse Rerun | une version de Rerun en retard, des étapes non montrées (#35) |

### Bibliothèques

| Nom | Ce que c'est | Ce qui lui manque |
|---|---|---|
| **Bibliothèque Rust** | La bibliothèque Rust `openclare` : le moteur, pour un programme en Rust | version 0 : son interface change d'une version à l'autre |
| **Fichiers Blender** | La bibliothèque Rust `blendfile` : les objets maillages d'un fichier Blender lus et écrits, sans Blender | nouvelle le 17 décembre 2026, version 0 |

## 2. D'expérimental à stable

Chaque ligne est faite quand sa fonction remplit la règle de [FEATURES.fr.md](docs/FEATURES.fr.md) :
testée, juste sur le banc ou sur un cas connu, plus aucune issue *high* ou *medium* ouverte
contre elle. Dans cet ordre :

| Ordre | Fonctions | Fait quand | Issues |
|---|---|---|---|
| 1 | *Density from Shape* ; `--largest`, `--smallest`, `analyse` | les tailles proposées viennent de l'utilisateur ou d'une règle mesurée, pas d'une constante ; les doigts d'un corps gardent autour d'eux les quads que demande *Quads Around Thin Parts* | #253 |
| 2 | Les courbes dans les tailles et le budget ; `--curves` | les tailles et le budget comptent les courbes ; une courbe tracée là où des quads peuvent la suivre est gardée, à chaque fois | #196, #44 |
| 3 | *Quads Around Thin Parts* ; `--quads-around` | les parties fines du banc gardent leur volume aux trois budgets sans que la borne sur la taille dérape | #38, #18 |
| 4 | Les pôles du projet et l'outil *Poles* ; `--poles`, `--poles-out` | mesurés sur le banc, essayés par des artistes, leurs remarques réglées ; les pôles que le moteur ajoute ou retire montrés | #450 |
| 5 | *Follow Curvature*, *Fewer Irregular Vertices*, *Volume Fit* ; les préréglages livrés | valeurs par défaut réglées sur le corpus ; aucune portée ne plie de quad ; le volume gardé après subdivision | #21, #33, #72, #448 |
| 6 | *Output: Triangles*, pour *Simulation* ; `--method triangles` | aucun triangle n'en traverse un autre sur les modèles de [TRIANGLES.fr.md](docs/TRIANGLES.fr.md) | #449 |
| 7 | *Materials*, les lignes entre eux ; `--groups` | les frontières entre matériaux gardées sur un vrai modèle, la voiture de l'auteur d'abord | #47 |
| 8 | Le greffon sous macOS | lancé dans Blender, notarisé | #110 |

Les autres fonctions expérimentales sont des outils pour regarder dans la chaîne (`field`,
`tmesh`, `quantize`, Rerun et les autres) ou des pistes de recherche (`--quality slow`) : elles
restent expérimentales, et changent avec la chaîne.

## 3. Limites de la chaîne

Ce qui borne toutes les fonctions (la liste est dans
[FEATURES.fr.md](docs/FEATURES.fr.md#limites-de-la-chaîne)). Les vrais modèles ressemblent à ces
entrées plus souvent qu'à une sculpture propre.

| Ordre | Piste | Fait quand | Issues |
|---|---|---|---|
| 1 | **Petits morceaux** | chaque morceau du banc passe par la chaîne principale, aucun vide | #34 |
| 2 | **Ce qu'un maillage perd encore de la forme** : poches profondes, détails plus fins que le maillage de travail | la distance de Hausdorff de l'ogre à 3000 quads sous 10 pour mille | #36, #48 |
| 3 | **Sculptures denses** | une sculpture de millions de triangles remaillée dans un temps qu'un artiste attend | #45 |
| 4 | **Robustesse** : triangles plats, inversions, borne sur le temps | aucune entrée du banc, ou faite pour le casser, ne donne un maillage invalide ni ne dépasse une limite annoncée | #10, #27, #194 |
| 5 | **Structure** : bandes étroites, complexe de base | moins de patchs et de sommets irréguliers aux trois budgets | #5, #20 |

## 4. Nouvelles fonctions

Chacune à spécifier et valider quand son tour vient.

| Fonction | Ce que c'est | Issues |
|---|---|---|
| **Menu Quad Shape** | une sphère, un cylindre ou un disque en quads avec leurs pôles idéaux | #159 |
| **Améliorer un maillage à partir d'un premier essai** | un essai noté, le meilleur de plusieurs gardé, une partie refaite là où elle a raté | #40 |
| **Triangles propres pour l'impression 3D** | la même chaîne avec des étoiles à six branches au lieu de croix | #70 |

## 5. Recherche

Les papiers, les preuves Lean et les expériences derrière la quantification sont sur la
[page recherche](site/content/research.fr.md) et dans leurs issues (étiquette *research-note*).
Ce qu'ils trouvent entre dans la chaîne par la section 1 ou 2, mesuré d'abord sur le banc.

## Ce qui n'est pas prévu

- La chaîne de patchs pour les surfaces dures (QuadWild) : les murs du T-mesh font le travail
  (#30).
- Une carte exacte sur grille entière et son extraction : la route directe depuis le T-mesh
  l'a remplacée (#1).
- Embarquer la visionneuse Rerun dans ce qui est distribué : elle reste un outil pour ceux qui
  travaillent sur la chaîne.
- Cuire la sculpture sur le résultat (carte de normales, hauteur, occlusion ambiante) : cela
  fait partie de la chaîne de production de l'édition PRO, avec les UV et l'export.

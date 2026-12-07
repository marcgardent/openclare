# Cas d'usage

À quoi sert openclare, noté au fur et à mesure : qui en a besoin, ce que l'usage demande à
l'outil, ce qui y répond, et où cela en est. L'édition Community est l'outil de retopologie ;
l'édition PRO est le pipeline bâti dessus, du remaillage à l'export.
La version anglaise est [USE_CASES.md](USE_CASES.md).

**État :** *fait* est dans le greffon de `main`, *expérimental* quand [FEATURES.fr.md](FEATURES.fr.md) le
dit ; *revue* est dans une pull request ; *prévu* a un ticket.

## Retopologie

| Usage | Qui | Ce qu'il demande | Ce qui y répond | Édition | État |
|---|---|---|---|---|---|
| Une sculpture faite maillage à animer | artistes de personnages | des quads, peu de sommets irréguliers, des boucles autour des yeux, de la bouche, des articulations | le remaillage ; les loops tracées sur le modèle avec les outils des loops (tracer, anneau autour d'un membre, déplacer, pousser, lisser, supprimer), les quads le long affichés, chaque loop verrouillée (jamais lâchée : les arêtes vives lui cèdent) ou lâchable, listées comme l'outliner liste les collections : chacune cachée dans la vue, sortie du remesh pour essayer sans elle, ou mise en miroir sur X, Y, Z ([LOOP_EDITING.fr.md](LOOP_EDITING.fr.md)) | Community | fait ; les loops expérimentales, les couper et les prendre sur le résultat en cours |
| Une pièce mécanique en quads propres | modeleurs hard surface | ses arêtes vives gardées comme lignes d'arêtes | Hard Edges, Marked Sharp | Community | fait |
| Un maillage prêt pour la subdivision | modeleurs | les arêtes vives qui restent vives sous un Subdivision Surface | des poids de crease sur les arêtes vives, et sur les arêtes le long d'une loop selon la loop | Community | retiré le 2026-12-06 : la retopologie fait le low poly, qui n'est pas subdivisé ; les creases restent pour les N-gons et le Multires PRO |
| Un maillage qui garde la forme une fois subdivisé | modeleurs, artistes de personnages | que le maillage subdivisé, pas le maillage de quads, garde le volume et suive la forme | `--fitter limit-surface` : la surface limite de la subdivision ajustée à la forme | Community | expérimental, en ligne de commande seulement (#39) |
| Des loops gardées pendant le sculpt | artistes de personnages, sculpteurs | des loops tracées tôt qui restent où elles ont été tracées pendant qu'on continue de sculpter | chaque point d'une loop ancré sur le triangle où il se trouve ([DRAW_ON_MESH.md](DRAW_ON_MESH.md), G0) : il suit un sculpt qui garde les faces, ses poignées tournent avec elles | Community | fait (G0) ; un changement des faces (Dyntopo, mode Édition) pas encore (G5) |
| Un tracé de loops qui tient ensemble | artistes de personnages, de retopologie | des loops qui finissent sur d'autres et les croisent, et le restent quand on en bouge une, comme les bords des patchs d'un tracé | les pins (GP3.1, [DOM.md](DOM.md)) : un point tiré et lâché sur un point ou une loop dans le mode Pin de l'outil Loops, ou un lasso là ou après P dans son mode clavier, épingle des points ensemble, deux ou plus de loops différentes : des points, un point et une loop (un point posé sur la loop là), deux loops à leur croisement ; deux bouts fusionnent plutôt ; Alt+clic pose un point sur une loop, E depuis un point à l'intérieur d'une loop part une nouvelle loop épinglée à lui ; gardés à travers les éditions, une sculpture et le réancrage ; F joint deux points (ferme une loop, ou complète une loop jusqu'à l'autre et épingle) ; croisements sans pin montrés en soft pins, durcis par un lasso ; Draw Loop épingle un tracé à ses croisements, et ses bouts sur les loops où ils commencent ou finissent | Community | fait (G1 bis) |
| Des coutures où l'artiste les veut | textureurs | des UV coupées le long de lignes choisies | les loops marquées Seam : les arêtes qui les suivent marquées comme coutures | Community | fait |
| Un scan ou un maillage généré par IA rendu utilisable | numérisation, génération | une surface fermée et propre en quads, à partir d'une surface bruitée | le remaillage, qui répare les bords déchirés et les arêtes à plus de deux faces | Community | fait |
| Plus de détail là où il compte | tous | des quads plus petits sur le visage, les mains | densité peinte ; Density from Shape, tailles analysées et montrées | Community | fait ; Density from Shape expérimental (#253) |
| Un maillage plus léger qui se subdivise pareil | modeleurs hard-surface | moins de faces sur les parties plates, rien de perdu sous un Subdivision Surface | Output: N-gons : les parties plates en faces à nombreux côtés, pliées sur tout leur bord | Community | fait, expérimental |
| Une cage dont les reflets restent propres une fois subdivisée | modeleurs hard-surface (une carrosserie, un packshot) | où la cage fera pincer ou onduler un reflet sous un Subdivision Surface, le pire d'abord | Reflection Check, en Edit Mode sous un Subdivision Surface Catmull-Clark : les fautes listées et dessinées, un angle chacune, mesuré sur la cage et non sur la surface subdivisée ; `measure` donne le même score | Community | fait, expérimental (#328) |
| Une cage faite à la main nettoyée pour ses reflets, sa topologie gardée | modeleurs hard-surface (une carrosserie) | n-gones aplanis, quads de coin repliés ou étirés redressés, creases proposés là où une arête est déjà vive ; ce qui demande de changer la topologie listé, pas caché | Repair in Place, dans le panneau Reflection Check (les faces sélectionnées, ou toute la cage, une seule étape d'annulation) ; `openclare repair` : chaque réparation gardée seulement si le score du contrôle s'améliore, aucun sommet déplacé de plus d'une part de sa plus courte arête ; « réparé » l'est au sens du contrôle, mesuré sur la cage et non sur la surface subdivisée | Community | fait, expérimental (#329) |
| Des parties rondes au nombre de côtés choisi | modeleurs, artistes de personnages | un tuyau, un membre, une colonne : tant de quads autour, quel que soit le rayon | Quads per Turn, avec des tailles demandées | Community | fait, expérimental |
| Des réglages essayés vite sur un sculpt dense | tous | voir les quads en quelques secondes, pas en minutes, pendant qu'on essaie tailles, loops et pôles | Draft : le remaillage avec ses loops laissées comme elles viennent, hélices comprises ; Remesh to Quads montre d'abord ce brouillon, puis le maillage raffiné une fois les loops fermées, Esc garde le brouillon ; les deux restent dans l'objet remaillé, dont le modificateur « openclare Show » (panneau Modifiers, épinglé en dernier) montre Source, Draft ou Refined, Apply faisant du modèle montré son maillage ; aucun objet n'est ajouté, et les outils qui dessinent sur l'objet lisent sa propre forme | Community | en revue |
| La taille des quads choisie à l'œil | tous | voir un quad sur le modèle à sa vraie taille avant de remailler, plutôt que deviner une longueur ou un nombre | la pipette à côté de Largest | Community | en revue, expérimental |
| Un maillage où peindre des couleurs de sommets | textureurs, artistes de jeu | des sommets répartis régulièrement, pour que la peinture ait la même résolution partout plutôt que des taches là où la sculpture est grossière et du gaspillage là où elle est dense | le remaillage en quads d'une seule taille (Adaptive Size à 0), ou Output : Triangles, For : Simulation, pour des triangles réguliers | Community | fait |
| Des pôles où l'artiste les veut | artistes de personnages | un pôle écarté d'une articulation ou du visage, épinglé, les autres placés autour | les pôles du dernier résultat gardés sur l'objet, dessinés et édités sur le résultat, ceux touchés donnés au remaillage suivant ; l'outil pour les déplacer | Community | fait, expérimental (#249) |
| Un modèle symétrique | artistes de personnages | les mêmes quads des deux côtés | Symmetry | Community | fait |
| Des matériaux tenus à part | tous | chaque quad du matériau qu'il recouvre, une ligne d'arêtes entre deux | Materials | Community | fait |
| Des primitives aux bons pôles | modeleurs | une sphère, un cylindre ou un disque en quads | menu Quad Shape | Community | prévu (#159) |

## Triangles

| Usage | Qui | Ce qu'il demande | Ce qui y répond | Édition | État |
|---|---|---|---|---|---|
| Simulation (tissu, corps mous) | animateurs, VFX | des triangles d'une même taille, proches de l'équilatéral | Output : Triangles, For : Simulation, les triangles d'openclare | Community | fait, expérimental (#226) ; comparés : [TRIANGLES.fr.md](TRIANGLES.fr.md) |
| Impression 3D | makers | une surface de triangles fermée, propre, fidèle à la source | Output : Triangles, For : Shape, le Decimate de Blender (Collapse), le plus fidèle ; croisements signalés | Community | fait ; comparés : [TRIANGLES.fr.md](TRIANGLES.fr.md) |
| Maillages de collision | développeurs de jeux | une surface de triangles légère, fidèle à la forme | Output : Triangles, For : Shape, le Decimate de Blender (Collapse) | Community | fait ; comparés : [TRIANGLES.fr.md](TRIANGLES.fr.md) |

## Pipeline

| Usage | Qui | Ce qu'il demande | Ce qui y répond | Édition | État |
|---|---|---|---|---|---|
| Un asset prêt pour le jeu d'un seul geste | artistes de jeu | quads, UV, cartes cuites, niveaux de détail, export | le pipeline bâti sur le remaillage | PRO | prévu |
| Une sculpture reportée sur un Multires | sculpteurs | le remaillage comme base d'une pile Multires reconstruite depuis la source | Multires depuis la source ; sa base de comparaison, le Shrinkwrap de Blender niveau par niveau, mesurée par `openclare detail` (batch lab `multires-baseline`) ; la projection gardée d'un niveau par le moteur, `openclare level` et `engine.project_level` (batch lab `multires-projection`) ; Add Level et Remove Level dans le greffon PRO, sur les points d'extension de Community (plis exigés, avertissement avant Remesh Again), un clic chronométré par le batch lab `multires-click` ; chaque niveau mesuré face de cage par face de cage, avec un conseil (fini, un niveau de plus, plus dense ici), `cage_face` et `previous_missing` dans le moteur (batch lab `multires-advice`), le rapport et la carte dans le panneau PRO ; Refine the Cage, la mesure changée en densité peinte et en quads de plus, la cage remaillée et ses niveaux remis (batch lab `multires-refine`) | PRO | en cours ; base, projection, Add/Remove Level, conseil et carte dans main, Refine the Cage en revue |
| Beaucoup d'objets à la fois | studios | une collection remaillée en une fois | remaillage par lot | PRO | prévu |

## Hors de Blender

| Usage | Qui | Ce qu'il demande | Ce qui y répond | Édition | État |
|---|---|---|---|---|---|
| Le moteur dans un autre programme | développeurs | une bibliothèque à l'interface stable | la bibliothèque C et son en-tête, dans chaque version publiée | open source | fait |
| Remaillage par script ou par lot | pipelines, recherche | une ligne de commande | `openclare remesh` et les autres commandes ([USAGE.md](../USAGE.md)) | open source | fait |
| Essayer le remaillage sans rien installer | quiconque découvre openclare | déposer un modèle sur une page, obtenir les quads, le modèle restant sur la machine | openclare LITE, la page `try.html` : le moteur en WebAssembly ([WEB_REMESH.fr.md](WEB_REMESH.fr.md)) | open source | fait ; en ligne à l'ouverture de la page |
| Un fichier Blender remaillé sans Blender | qui a le fichier mais pas le logiciel, ou pas cette machine | les objets maillés d'un `.blend`, à leur place, remaillés dans le navigateur | openclare LITE et `crates/openclare-blend` : un objet ou tous, avec les modificateurs Mirror par lesquels ils commencent | open source | fait ; les autres modificateurs, les shape keys et les fichiers liés ne sont pas lus |

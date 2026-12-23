# Openclare Inspect

Ce que la vue 3D montre d'un projet de retopologie, et quand.

## La règle

Un outil montre ce qu'il édite tant qu'il est l'outil actif : Draw on Mesh dessine toutes les courbes
et la coupe de leur miroir sur l'objet où il dessine, l'outil Poles dessine les pôles sur le résultat.
Hors de son outil, chacun n'est dessiné que si sa case est cochée dans le panneau *Openclare Inspect*.
Une fois le modèle montré appliqué comme maillage de l'objet, le projet est fini : les courbes, les
pôles et la coupe ne sont plus dessinés que par leurs outils, case cochée ou non.

## Le panneau

Dans la barre latérale de la vue 3D (N), onglet *openclare*. Les cases appartiennent à la scène et
sont gardées dans le fichier ; toutes sont décochées au départ, sauf Hard Edges, qui appartient au
gestionnaire de fenêtres et n'est pas enregistrée. Elles forment deux sections : les entrées du
remaillage, ce qu'il lit sur l'objet, et ses sorties, ce qu'il a fait.

| Section | Case | Dessine, hors des outils |
|---|---|---|
| Inputs | Curves | les courbes, sur l'objet et ses résultats |
| Inputs | Strict, Loose | parmi elles, les courbes dont le *Follow* est Strict, que les quads tiennent, ou Loose, que les quads suivent là où ils peuvent ; leurs marques se voient à leur couleur |
| Inputs | Let Go | les courbes que le dernier remaillage a lâchées, sur une bande rouge, quoi que disent Strict et Loose, et leur nombre : les Strict qu'il n'a pas pu tenir quand il n'a rien fait, ou les Loose le long desquelles il n'a fait aucune arête ; cochée par défaut |
| Inputs | Symmetry | la coupe du miroir des courbes sur l'objet |
| Inputs | Hard Edges | les arêtes plus vives que son *Angle*, montré dessous tant qu'elle est cochée, que suivraient les quads demandés (en plein), et celles laissées comme trop petites pour eux (en pâle), et leur nombre : ce que *Convert to Mesh Overlay* ferait courbes |
| Inputs | Marked Sharp | les arêtes du maillage de l'objet marquées sharp, de la couleur d'une courbe marquée Sharp |
| Inputs | Marked Seams | les arêtes marquées seam, de la couleur d'une courbe marquée Seam |
| Outputs | Poles | les pôles du dernier résultat, sur lui ; pas tant qu'un outil des courbes est actif, où on les prendrait pour ses points |
| Outputs | Helices | les arêtes du maillage que montre l'objet actif qui sont sur des hélices, en rouge, et leur nombre |
| Outputs | Patches | le T-mesh du dernier remaillage, sur l'objet : ses rectangles, les patchs où sont posés les quads, chacun d'une couleur douce, avec leurs bords et les coupes de la disposition, tels que le calcul les a montrés ; gardé dans le fichier, sur l'objet, pour qu'un fichier rouvert les montre : quelque 35 Ko pour une Suzanne de 800 quads, ses lignes allégées au millième de sa taille |

Les arêtes marquées sont dessinées de la couleur des courbes qu'en fait *Convert to Mesh Overlay*.

## Convert to Mesh Overlay

Les arêtes de l'objet n'arrivent au remaillage que sous forme de courbes qui appartiennent à
l'artiste : vues, éditées, abandonnées. Les réglages *Hard Edges*, *Marked Sharp* et *Marked Seams*,
qui les faisaient lire sans qu'on les voie, sont retirés ; un fichier d'avant qui en avait un allumé
le voit dit dans le bloc Input, qui précise qu'il n'est plus lu. Le bouton *Convert to Mesh
Overlay*, dans le panneau *Mesh Overlays* de l'onglet Data, sous la liste des calques, ouvre une
fenêtre :

- **Source**, une des trois : Hard Edges, les arêtes plus vives que l'*Angle* donné dans la fenêtre
  que suivraient les quads demandés maintenant, trouvées sur l'objet avec ses modificateurs ; Marked
  Sharp ; Marked Seams. Les arêtes sont réunies en suites, une courbe chacune, coupées là où elles se
  ramifient, avec les points de contrôle qui servent à l'éditer : un à chaque bout et à chaque coin,
  et autant d'autres qu'il en faut pour la tenir.
- **Destination** : New Overlay, au nom de la source sauf si un autre nom est tapé ; ou un Mesh
  Overlay du maillage, les courbes ajoutées après les siennes (Append) ou à leur place (Replace).

Marked Sharp donne des courbes marquées Sharp, Marked Seams des courbes marquées Seam, Hard Edges des
courbes simples : le résultat ne porte que les marques Sharp posées par l'artiste. Les courbes
sont toutes *Strict* : les quads tiennent chacune, ou le remaillage dit celle qu'il n'a pas pu suivre,
et l'artiste la retouche ou la passe en *Loose*. Avec un miroir,
seules les courbes qui atteignent le côté dessiné sont gardées : le miroir donne les autres. Le
calque écrit est suivi par le remaillage aussitôt.

*Enable Remesh Project* convertit de même les arêtes que ses réponses suivent, vives ou marquées
sharp, chaque sorte dans un calque à elle. *Start Default* n'en convertit aucune : c'est à l'artiste de le faire,
et les arêtes vives d'un sculpt sont des milliers de détails, cherchés pendant des minutes. Les questions les
cherchent sur un fil à part, le panneau disant *Finding the hard edges…* pendant ce temps.

Le remaillage suit plusieurs calques, une case chacun dans le bloc Input : décoché, un calque est
gardé et n'est plus lu ; supprimé, ses courbes s'en vont. Les arêtes vives converties sont celles de
la taille des quads de ce moment : un changement de taille ultérieur ne les convertit pas à nouveau.

## Forms

Les arêtes vives d'une sculpture sont à la fois ses formes et son grain : les marches d'un remesh
voxel, les pores, les rayures sont aussi des arêtes plus vives que l'angle. *Detail Size*, dans le
bloc Input, est la taille sous laquelle un détail est du grain : réglée, les arêtes vives sont
cherchées sur les **Forms** de l'objet, sa forme dont les détails plus petits sont lissés, et ce qui
y est trouvé est reposé sur l'objet. 0, la valeur par défaut, laisse l'objet tel quel.

Une face dont l'arête la plus courte est aussi longue que Detail Size ou plus ne peut pas porter un
détail plus petit : elle reste telle quelle, mesurée sur les faces de l'objet, quads et n-gones, pas
sur leurs triangles. Un cube de six faces est ses propres formes ; une sculpture, toute en petites
faces, est lissée partout dans son grain, et un maillage dense partout sans grain est aussi ses propres
formes, voir plus bas. Le
moteur fait les formes du reste (`openclare::forms`), tenu à son bord par les grandes faces : décimé,
puis remaillé régulièrement sur lui-même en arêtes d'un tiers de Detail Size, comme le maillage de travail d'un remesh, puis lissé par
un filtre guidé de ses normales, comme le fait le débruitage de maillages. Chaque face prend pour guide
la normale moyenne de la pièce la plus régulière d'une demi-Detail Size autour d'elle, sa normale
devient la moyenne de celles à moins de Detail Size dont le guide tourne peu du sien, et les sommets
sont déplacés pour suivre les normales. Les marches et le grain se moyennent dans chaque pièce ; une
arête plus grande que les pièces garde une pièce régulière de chaque côté, et reste vive. La chaleur,
essayée d'abord, arrondissait toutes les arêtes, celles d'un cube comprises.

Là où une arête de l'objet ne longe pas les triangles des formes, le filtre laisse une bande large
d'un triangle tournée à moitié : deux plis de la moitié de l'angle côte à côte, trouvés chacun comme
une arête vive, et des arêtes coupées en morceaux. Les plis sont donc lus ensuite, chacun comme la
ligne où se coupent les plans de ses deux côtés, trois à un coin ; ils sont découpés dans les formes
en lignes d'arêtes, comme une courbe l'est dans le maillage de travail, et les formes sont remaillées
une seconde fois sur leur forme aux bandes pliées net, les lignes tenues sur les plis. Sur un cube
granuleux, les petits bouts de courbe sont passés de 35 à 42 à 2 à 9.

Enfin, les formes sont ramenées dans une enveloppe autour de l'objet, aussi épaisse que son grain
(`preprocess::envelope`). Autour de chaque point, les faces à moins d'une demi-Detail Size sont
réparties par leurs normales en un, deux ou trois côtés, écartés d'une arête vive, comme sur une face,
une arête ou un coin ; chaque côté est ajusté par une quadrique, et l'épaisseur est la hauteur du coin
le plus haut au-dessus de son ajustement plus celle du plus bas en dessous, au plus une demi-Detail
Size. Une forme plus grande que le détail, plate ou courbe, une arête vive, un coin, suit ses
quadriques : son épaisseur est nulle, et les formes s'y tiennent. Un objet sans grain nulle part est ses
propres formes, ses propres triangles : un cube ou une sphère propres, là où le filtre seul coupait
les coins du cube de 0,029 à une Detail Size de 0,2. Sur les douze modèles du banc, à 0,5 et 1 % de la
diagonale, l'écart le plus grand d'un sommet des formes à l'objet a baissé à chaque fois,
entre 0,4 et 0,98 de ce qu'il était, à zéro sur le modèle part à 0,5 % ; les formes d'un cube ou d'une sphère granuleux étaient déjà dedans. Les formes sont
ramenées une fois faites : ramenés après chaque passe du filtre, les sommets autour d'un coin se
rejoignaient dessus et leurs triangles se retournaient.

Chaque sommet des formes garde le point de l'objet le plus proche, où les arêtes trouvées sont
dessinées et changées en courbes. Les formes sont gardées comme un modèle de l'objet, comme le
brouillon et le maillage raffiné : le menu *Show* de son modificateur les propose entre Source et
Draft.

Régler Detail Size ne fait rien. Le bouton *Make Forms* dessous, ou *Forms*, avant *Draft* sous les réglages, fait les formes,
dans un thread à part, Blender restant libre, et les montre une fois faites. Pendant qu'elles se font
il devient *Stop Forms*, qui interrompt le moteur : les formes faites avant, s'il y en a, restent. Une
autre Detail Size réglée pendant ce temps les arrête aussi, et n'en lance pas. Sous Detail Size, le
bloc Input compte le temps pendant qu'elles se font, puis dit combien elles ont pris, avec *Show
Forms* et *Show Source* à côté ; il dit quand il n'y en a pas encore, ou quand celles gardées sont
périmées, faites d'une autre forme, d'une autre échelle ou d'une autre Detail Size : on peut encore
les montrer, et rien ne les lit. Plus Detail Size est petite, plus c'est long : la moitié de la taille
donne jusqu'à quatre fois plus de triangles. La pipette à côté de Detail Size la choisit sur l'objet,
comme le Quad Picker choisit Largest : un disque tiré sur une face, aussi large que les détails à
lisser.

Convert to Mesh Overlay, les questions d'*Enable Remesh Project* et les Hard Edges d'Openclare
Inspect lisent les formes quand Detail Size est réglé. Les deux premiers les font quand aucune n'est
gardée. Les Hard Edges d'Openclare Inspect n'en font jamais : ils disent de faire les Forms, et se
montrent une fois les formes faites. La densité peinte sur l'objet n'y est pas lue.

Le remesh se décide lui aussi sur les formes (`RemeshConfig::remesh_on_forms`) : la chaîne tourne
sur elles, si bien que les tailles tirées de la forme et les directions des rangées s'y lisent, et
non sur le grain. Aucune arête des formes n'est lue par son angle : les arêtes vives n'atteignent le
remesh que comme les courbes dessinées sur l'objet, celles trouvées sur les formes une fois
converties. Ce qui a été peint ou dessiné sur l'objet est reporté : la densité au point de l'objet le
plus proche de chaque sommet des formes, le matériau du triangle de l'objet le plus proche de chacun
de leurs triangles ; les courbes et les pôles sont des points, posés sur les formes comme sur toute
surface. Les quads faits sont ensuite posés sur l'objet, chaque sommet au point le plus proche dont
la face regarde du même côté, pour qu'aucun sommet ne passe à travers une paroi fine ; un bake de
normales ou de déplacement lit la sculpture, pas ses formes. Remesh fait les formes quand aucune
n'est tenue, et les garde ; arrêté pendant ce temps, par son bouton ou Esc, il les arrête. Sur une boule de blocs, les quads décidés sur les formes ont 8 pôles,
ceux décidés sur les blocs 12. La ligne de commande prend la même chose avec `--detail-size`, une
longueur ou une part de la diagonale de la boîte autour du modèle, comme `0.5%`.

### Sculpter les formes

L'artiste finit à la main ce que le filtre a laissé : un coin de grain gardé, une arête arrondie, une
bosse que le remesh ne doit pas suivre. Sous *Show Forms*, **Edit Forms** copie les formes dans un
objet à part, *Forms of* suivi du nom de l'objet, là où est l'objet ; il cache l'objet et passe la
copie en Sculpt Mode. Tous les outils de Blender y marchent, Dyntopo et Voxel Remesh compris, et son
undo. **Done**, dans le panneau de la copie ou l'en-tête de la vue, ou un autre objet rendu actif,
range la copie comme les formes de l'objet : coupée en triangles, chaque sommet reprenant le point de
l'objet le plus proche, la copie retirée et l'objet montré de nouveau avec ses formes. **Cancel**, ou
la copie supprimée, ne range rien. Le maillage de l'objet n'est jamais touché
(`remesh/forms_sculpt.py`).

Les formes sculptées appartiennent à l'artiste : elles ne sont jamais refaites d'elles-mêmes. Une
sculpture de l'objet les laisse telles quelles, le panneau disant *Forms sculpted; the source changed
since*, et les points où elles tombent sur l'objet sont recherchés à leur prochaine lecture. Un autre
Detail Size, ou aucun, les laisse aussi. **Make Forms Again** lisse l'objet de nouveau au Detail Size
du moment, après avoir demandé, puisque la sculpture est perdue. Le bouton Forms de la rangée Source,
Forms, Draft, Refined prend l'icône du Sculpt Mode tant que les formes sont sculptées. Tout ce qui lit
les formes lit les formes sculptées ; les quads restent posés sur l'objet.

## Courbes lâchées

Un remaillage qui ne peut pas tenir ses courbes Strict ne fait rien et les nomme. Les noms restent
sur les courbes (la propriété ID `openclare_let_go`) jusqu'au remaillage suivant, et le bloc Input du
panneau openclare le dit dans un cadre : *Too many constraints for this quad size*, puis *Make the
quads smaller*, ou *Ask for more quads* quand un nombre est demandé, *or simplify the curves let go*,
avec leurs noms, et que *Openclare Inspect > Let Go* les montre. Un remaillage qui fait un maillage
marque à la place les courbes Loose le long desquelles il n'a fait aucune arête, et le cadre dit
combien.

## Hélices

Une hélice est une boucle d'arêtes qui revient à côté d'elle-même, dans le même sens, sur un tour
entier, à quelque nombre de quads que ce soit : les boucles que compte la mesure *Helix loop edges*
([GLOSSARY.fr.md](GLOSSARY.fr.md)). Le moteur les trouve sur tout maillage de quads
(`openclare::metrics::helix_edges`, `openclare_helix_edges` dans l'interface C), une fois par forme :
sur le modèle du remaillage que montre l'objet, ou sur son propre maillage, résultat appliqué compris.
Un maillage de triangles n'en a pas et n'est pas transmis.

## Code

- `blender/openclare/base/inspect.py` : les cases, et l'outil actif.
- `blender/openclare/bridge/inspect.py` : le panneau, Inputs et Outputs ; les courbes triées par leurs marques
  (`curve_inspected`) et la fin du projet (`ended`), données aux courbes par leurs crochets.
- `blender/openclare/mesh_overlay/overlay.py` : `parts_drawn`, les courbes et la coupe.
- `blender/openclare/remesh/preview.py` : les arêtes vives ; `blender/openclare/remesh/marked_drawn.py` :
  les arêtes marquées.
- `crates/openclare/src/on_forms.rs` : le remesh décidé sur les formes et posé sur la source.
- `blender/openclare/remesh/forms.py` : les formes, faites, gardées et lues.
- `blender/openclare/remesh/convert.py` : les arêtes d'une source, réunies en suites ;
  `blender/openclare/mesh_overlay/convert.py` : la fenêtre, et les courbes écrites dans le calque,
  depuis les sources que `blender/openclare/bridge/__init__.py` lui donne par le crochet `convert_sources`.
- `blender/openclare/remesh/poles.py` : `drawn`.
- `blender/openclare/remesh/helices.py`, `blender/openclare/remesh/tmesh.py` (le T-mesh gardé par `watching.stop`).
- Tests : `blender/test_inspect.py`, `blender/test_convert_overlay.py`.

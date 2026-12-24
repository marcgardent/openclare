# Éditer les courbes : cahier des charges

*[English version](CURVE_EDITING.md)*

**État (B1 à B4 de la section 6 bis : *Move*, *Push* et *Smooth* n'existent plus) :** validé le 27 novembre 2026 ; jalons 1 à 3 écrits (greffon 0.29.0) ; puis, à la demande de Marc, un outil par action, avec Move et Delete avancés et Smooth ajouté (0.30.0), et Push, un pinceau là où Move attrape (0.31.0) ; les autres pas encore. Le jalon 2 s'écarte des sections 1 et 5 sur deux points, pour l'instant : avec *Sizes*, la taille unique d'avant l'analyse est le *Largest* ; les arêtes dures ne rendent pas une rangée rouge.

Aujourd'hui, une courbe se demande en traçant une courbe : *Draw Curve* ou *Cut Volume* crée un
objet courbe, enfant du maillage et tenu dessus par un Shrinkwrap, que le moteur pose dans le
maillage de travail comme une ligne d'arêtes (`GuideCurve`). L'artiste la modifie comme une
courbe de Blender, par ses points de contrôle, et ne voit qu'après un remesh si le maillage de
quads l'a suivie. Ce cahier des charges décrit un outil qui édite les courbes elles-mêmes : les
mettre où l'artiste les veut, sur le modèle, voir les quads le long d'elles pendant le tracé, et
les déplacer jusqu'à ce que le résultat soit juste.

## 1. Le quad et sa taille

Un **quad** est une face à quatre sommets du résultat. Sa **taille** est la longueur de ses
arêtes, `h`.

Le projet de retopologie d'une source demande une taille en chaque point de sa surface,
`h(p)` : celle avec laquelle le moteur maille. Elle découle
des réglages du projet, par l'analyse du moteur (`engine.Analysis`) :

- avec *Sizes*, de *Largest*, de *Smallest* et de la forme (`Analysis.at_vertices`) ;
- avec *Quads*, du nombre demandé et de la forme (`Analysis.at_vertices_for`).

`h(p)` se lit aux sommets de la source et se prend entre eux le long de la surface. L'analyse
est gardée tant que la forme et les réglages de la forme ne changent pas (`shape_sizes`) : elle
se mesure une fois ; sur une sculpture de millions de faces cela prend des secondes, faites dans
un fil à part, hors de la vue 3D, comme chaque lecture pour un nombre ou pour des tailles. Tant
qu'elle n'est pas prête, la taille est une seule pour toute la surface, l'arête d'autant de
carrés égaux que de quads demandés, `sqrt(aire / quads)`, ou le *Largest* avec *Sizes*
(décision D1) ; le panneau dit laquelle. Le greffon 0.34.0, qui a retiré *Analyse*, dessinait les
rangées à cette seule taille : sur l'appareil photo du banc, une surface dure, elle n'était à un
cinquième près de `h(p)` que sur 45 % de la surface. Les rangées reprennent `h(p)`, mesurée
d'elle-même.

`h(p)` est ce que le projet demande, pas ce que le moteur fait : les quads du résultat sont
proches de cette taille, pas de cette taille.

## 2. Ce qu'est une courbe

Une **courbe** est une ligne sur la surface de la **source** (la sculpture), ouverte ou fermée, le
long de laquelle le maillage de quads doit avoir une ligne d'arêtes. Elle porte les marques
d'une courbe d'aujourd'hui : *Sharp*, *Crease*, *Seam*. C'est une contrainte dure, comme un bord
ou un changement de matériau : un remesh la tient, ou dit, pour cette courbe, qu'il ne l'a pas
tenue (section 5).

La courbe vit sur la source, parce que le résultat est refait à chaque remesh et que la source est
ce que lit le moteur. Elle est **vue et prise sur les deux** :

- sur la source, dessinée en bande de quads (section 5) ;
- sur le résultat, dessinée en simple ligne, et prise sur lui : une courbe d'arêtes du maillage de
  quads devient une courbe de la source en un clic (geste *Pick*, section 3). La bande de quads n'y
  est pas dessinée : elle a la taille des quads de la source, que ceux du résultat peuvent ne pas
  avoir.

L'outil pose tout point sur la source, même quand l'artiste regarde le résultat : les rayons
partent vers l'arbre de la source, affichée ou non. Les deux surfaces sont proches, le point
tombe sous la souris.

**Stockage (décision D2).** Les courbes sont des données du maillage source, dans ses
calques (`mesh.mesh_overlays`, les outils dessinant dans le calque actif), comme les pôles (`poles.py`) : chaque courbe une liste de points dans
l'espace de l'objet, posés sur la surface, `closed`, ses marques et l'état du dernier remesh.
Pas d'objets courbes : dix courbes ne font pas dix objets dans l'outliner, aucun Shrinkwrap n'est
évalué contre une sculpture de millions de faces, et l'outil édite des points, pas des poignées
de Bézier. Des points écartés de la surface parce que l'artiste a sculpté ensuite y sont reposés
au remesh suivant (point le plus proche). L'annulation de Blender couvre ces données en Object
Mode : chaque geste est un pas.

Les courbes déjà tracées marchent toujours : le greffon les lit encore (`curves_of`) et les
envoie avec les courbes. *Convert Old Curves* les change en courbes, une par tronçon, marques
gardées.

## 3. Les gestes

Un seul outil dans la barre d'outils (T) en Object Mode, *Draw on Mesh*, sur le maillage sélectionné et
actif. Quand il est l'outil actif, une colonne à côté de la barre porte ses modes, un par action, en
trois blocs : tracer (*Draw Curve*, *Ring Curve*, *Delete Curve*), déformer (*Edit Curve*, *Slide
Courbe*), points (*Add Point*, *Delete Point*, *Simplify Curve*). Un clic y choisit ce que fait un
appui ; la souris sur un mode donne son nom et son aide. La colonne et ses icônes sont dessinées en
GPU (`column.py`, `glyphs.py`), comme Blender dessine les pinceaux de Sculpt Mode à côté de sa
barre ; le mode est gardé sur l'outil, un par espace de travail.

Le bouton de l'outil est son mode clavier, *Select* (`keyboard.py`), premier bouton de la colonne,
allumé quand on prend l'outil : un clic sur le bouton de l'outil, sur *Select*, ou sur le mode allumé
de la colonne, y ramène. *Shortcuts*, dans l'en-tête de
l'outil, liste ses touches par groupes, lues dans le keymap de l'outil : une touche changée dans
les Préférences s'y voit telle quelle (`shortcuts.py`). Les courbes s'éditent alors avec les
touches des courbes de Blender en Edit Mode, le keymap de l'outil passant avant celui de l'Object
Mode : un clic choisit un point de contrôle (Shift+clic ajoute ou retire), la ligne toute la courbe,
le vide aucun ; A tout, Alt+A rien ; un glisser déplace ce qu'il presse, comme *Edit Curve*. G
déplace les points choisis sur la surface, R les tourne autour de leur milieu, S les met à l'échelle
depuis lui (un point seul : ses poignées) ; chaque point est reposé sur la surface sous sa place à
l'écran, et reste où il était en dernier sur l'objet quand il en sort. Un clic ou Entrée garde,
Échap ou le clic droit remet. X ou Suppr supprime les points choisis, une courbe réduite à moins de
deux s'en va. Ctrl+clic, comme dans Blender : rien de choisi, un point
nouveau seul là où on clique ; un point choisi, une extrusion de lui jusqu'au clic (depuis un bout, la
courbe continue ; depuis l'intérieur d'une courbe, une nouvelle courbe épinglée à lui) ; tombé sur un point
ou sur la ligne d'une autre courbe, la règle de connexion s'applique.
Alt+clic pose un point sur la courbe cliquée, ou épingle les courbes sur un soft pin cliqué, quoi qu'il
y ait de choisi. E extrude
depuis le point choisi, le nouveau point suivant la souris (depuis l'intérieur d'une courbe, une
nouvelle courbe épinglée à lui). Les pins : [MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md), PIN-01 à PIN-12.
V règle les poignées. Un glisser depuis le vide trace un lasso : les points dedans sont choisis,
Shift les ajoute, Ctrl les retire. P puis un lasso épingle ce que le lasso prend
([MESH_OVERLAY.md](MESH_OVERLAY.md), `pins.py`). Seuls des points sont épinglés, deux ou plus, jamais deux
d'une même courbe : un seul endroit, cerclés de bleu, en glisser un glisse les autres. Le lasso
épingle les points dedans et un point de contrôle posé sur chaque autre courbe qui le traverse ; sans
point dedans, là où deux courbes s'y croisent. Deux bouts de ligne pris seuls fusionnent, sans pin :
les deux courbes n'en font qu'une, ou une courbe se ferme. Alt+P désépingle les points choisis.
F joint deux points choisis, dans tous les modes sauf *Draw Curve* et *Pull to Hard Edges*, où F règle le
rayon du cercle autour de la souris comme en Sculpt Mode et Ctrl P joint : les deux bouts d'une courbe la ferment ; de deux courbes, la courbe de l'un
est complétée d'un nouveau point à l'endroit de l'autre, épinglé avec lui ([MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md) CON-15). Ce sont des **hard
pins**, déclarés et gardés dans le fichier ; là où des courbes se croisent sans hard pin, c'est un
**soft pin**, un point pâle retrouvé quand les courbes bougent et qui disparaît quand elles ne se
croisent plus ; un lasso autour le durcit. Un
pin nomme ses points par des numéros à eux, jamais par une position : il survit aux points ajoutés
ou retirés, à une sculpture et au réancrage après un changement de faces, les pins étant imposés
de nouveau ensuite. Les modes de la colonne restent pour le stylet et les gestes plus rares. Dans
ceux-ci, aucune touche de modification, aucun raccourci à apprendre au-delà de ceux
des outils de Blender (F pour un rayon, Échap pour défaire un glisser). Ce qu'un appui ferait se
voit avant d'être fait : le cercle d'accroche de *Draw Curve*, la brosse de *Pull to Hard Edges*, le point, la poignée ou la ligne que prendraient *Edit Curve* et les autres,
entouré, la courbe en rouge sous la souris pour *Delete Curve*.

| Outil | Entrée | Ce qu'il fait |
|---|---|---|
| **Draw Curve** | glisser | une nouvelle curve le long du trait, avec tout ce qu'a *Draw Curve* : la corde, le retour le long du trait pour défaire, *Snap to Hard Edges* et son rayon, réglés dans l'en-tête (les touches restent celles des courbes, docs/MESH_OVERLAY.md GES-04) : le trait suit les arêtes vives du maillage, comme celles d'un cube, et tourne à leurs coins ; les arêtes vives sont celles qu'openclare trouve sur les *Forms* quand l'objet en a, comme *Openclare Inspect › Hard Edges* les montre, sinon là où les faces du maillage se plient ; les arêtes marquées vives et les bords toujours. Depuis un bout d'une courbe ouverte, la reprend. Lâché avec la souris sur son départ (pas le point au bout de la corde, qui traîne) : fermée ; un anneau autour du départ se remplit tant que lâcher la fermerait. Marques des courbes à venir dans l'en-tête. Le tracé fini est épinglé à chaque croisement avec une autre courbe, et un bout qui commence ou finit sur une courbe s'y accroche et y est épinglé. |
| **Ring Curve** | glisser à travers un membre | une curve fermée tout autour, comme la fait *Cut Volume*. Marques dans l'en-tête. |
| **Edit Curve** | glisser un point, une poignée, ou la ligne | le point de contrôle suit la souris sur la surface ; une poignée finit sur le modèle (parcourue depuis son point le long de la surface, `docs/SURFACE_BEZIER.md`) et s'y glisse, tournant la courbe à son point, l'autre poignée reste alignée sauf à un coin ; la ligne entre deux points se plie par la souris. Avec *Snap to Hard Edges* coché dans l'en-tête (Ctrl tenu pendant le glisser l'inverse), un point de contrôle glissé se pose sur l'arête vive près de la souris, les mêmes arêtes vives que *Draw Curve*, sur un coin d'abord, dans le rayon réglé dans l'en-tête. Le dernier point de contrôle pressé est en orange ; V (ou *Handle Type* dans l'en-tête) règle ses poignées : *Automatic*, *Vector*, *Aligned*, *Free*, comme dans Blender. Une courbe convertie des arêtes du maillage a tout de suite ses points de contrôle, un coin à chaque coin des arêtes. Une courbe qui n'en a pas encore, comme celle convertie par une version plus ancienne, montre ses deux bouts comme des points : on les clique, les glisse et les prend au lasso comme les autres, et la courbe reçoit ses points de contrôle quand on la prend, sa ligne restant en place tant qu'on ne la glisse pas. |
| **Slide Curve** | glisser une courbe | toute la courbe glisse sur la surface avec la souris ; une courbe autour d'un membre ne va que le long du membre. |
| **Pull to Hard Edges** | brosser les courbes | une fonction expérimentale Alpha, dans la colonne seulement quand celles-ci sont montrées. Une brosse : sous son cercle, chaque courbe va vers l'arête vive la plus proche, les mêmes arêtes vives que *Draw Curve*, plus au centre, de *Strength* à chaque passage ; une partie assez proche est posée sur l'arête. La partie déplacée est ajustée de nouveau, avec un coin là où les arêtes se rejoignent. Les points de contrôle hors du cercle et les points épinglés restent. *Radius* et *Strength* dans l'en-tête ; un coup de brosse est un pas d'annulation, Échap remet les courbes. |
| **Add Point**, **Delete Point** | clic | un point de contrôle là où l'on clique ; celui qu'on clique s'en va, une courbe en garde deux. |
| **Simplify Curve** | cliquer une courbe | moins de points de contrôle, la forme un peu lissée. |
| **Pin** | tirer un point, ou un lasso | un point tiré et lâché sur un autre point : les deux épinglés là (deux bouts : fusionnés) ; lâché sur une autre courbe : un point posé sur la courbe là, et les deux épinglés. Appuyé ailleurs, un lasso épingle ce qu'il prend, comme P puis un lasso dans le mode clavier. |
| **Delete Curve** | clic sur une courbe | la courbe s'en va. |
| **Cut Curve** | clic sur une courbe | une courbe ouverte en devient deux ; une fermée s'ouvre là. Un tronçon s'en va en coupant deux fois et en supprimant le milieu. |
| **Redraw Curve** | glisser d'une courbe jusqu'à elle | le tronçon entre les deux endroits est remplacé par le trait. |
| **Pick Curve** | clic sur une arête du résultat | la courbe d'arêtes du maillage de quads par cette arête devient une courbe : parcourue par les sommets à quatre arêtes, arrêtée à un pôle ou à un bord, fermée si elle revient. Chaque clic au-delà d'un pôle la prolonge jusqu'au suivant. |
| **Join, Close** | un trait ou un Move qui finit sur un bout | un bout lâché sur le bout d'une autre courbe joint les deux ; sur le départ de la courbe elle-même, la ferme. |

Là où la ligne ne peut pas être posée sur la surface, la courbe reste où elle était et l'en-tête le dit.
Échap ou le clic droit la remet en place. Chaque action est une étape d'annulation. Le panneau *Curves*
liste les courbes comme l'outliner liste les collections, une ligne chacune : une case qui sort la courbe du remesh (gardée,
dessinée en gris, sans quads le long), son nom (double clic pour le changer), son compte d'arêtes, et un œil qui la
cache dans la vue (toujours remaillée, aucun outil ne la prend). La courbe choisie dans la liste montre ses poignées, et
le panneau *Curve* sous la liste règle le reste : son nom, *Follow*, *Strict* ou *Loose* (voir la section 4), ses marques (*Sharp*, *Seam*,
*Crease*), et *Mirror* X, Y, Z : des copies de la courbe de l'autre côté de ces plans de l'objet, par son origine, comme
les fait le modificateur Mirror, dessinées et suivies par le remesh avec les marques de la courbe ; pas à travers un plan
que la courbe traverse, où elle est son propre miroir. La croix à côté de la liste supprime la courbe choisie, *Clear* les
supprime toutes. Les marques *Sharp* et *Seam* se posent aussi d'un coup sur chaque courbe qui porte un
point choisi : le menu *Curve* > *Mark* de l'en-tête de *Select*, ou Ctrl E, comme le menu Edge de
Blender marque les arêtes choisies (*Mark Sharp*, *Clear Sharp*, *Mark Seam*, *Clear Seam*). Les objets courbes d'un openclare plus ancien, qu'un remesh ne lit plus, sont
signalés sous la liste avec *Convert Old Curves*.

Les règles de ces gestes (où un trait se joint, ce que Redraw remplace, ce que Cut laisse, où
tombent les quads le long d'une courbe) vont dans un module qui ignore Blender, comme `trace.py`
pour un trait, pour être testées sans fenêtre. La surface, l'arbre BVH gardé tant que la forme ne
change pas, la corde, l'accroche, le ruban et le découpeur de *Cut Volume* sont ceux de
`draw.py`, déplacés là où les deux outils les atteignent.

**Décision D3.** Les outils des curves reprennent *Draw Curve* et *Cut Volume* : *Draw Curve* et
*Ring Curve* sont les leurs. Les deux outils quittent la barre d'outils dès que les courbes se
tracent (jalon 3), et les objets courbes restent lus.

## 4. Ce qui va au moteur

Rien de neuf d'abord. Une courbe est une `GuideCurve` (`points`, `closed`, `sharp`) dans
`Guides::curves`, comme une courbe aujourd'hui ; le crease et le seam restent des marques que le
greffon pose sur le résultat d'après l'indice de la courbe de chaque arête (`curve_edges`). Le
greffon envoie courbes et objets courbes dans une seule liste, dans cet ordre, et garde l'indice
de chacun. La taille de la section 1 est celle du moteur ; l'outil la lit et n'envoie rien de
plus.

Deux ajouts au rapport, petits et dans le moteur :

- par courbe, les endroits où la ligne est rompue (`Laid::gaps` compte aujourd'hui pour toutes
  les courbes ; `Laid::curve` connaît déjà la courbe de chaque tronçon) ;
- par courbe, si elle a été lâchée, et pourquoi (`guides_let_go` et `line_causes` comptent
  aujourd'hui des morceaux, pas des courbes).

Ce que le moteur fait d'une courbe n'est pas dans ce cahier : tenir toute courbe, toujours, est le
travail de #44, #47 et #196 et de la branche `claude/curve-on-edges` (une courbe par un sommet du
maillage de travail). La part de l'outil est de ne jamais laisser une courbe se perdre sans le
dire.

**Verrouillée ou lâchable (0.35.0, #389).** Chaque courbe est verrouillée ou lâchable
(`GuideCurve::free`, le drapeau `OPENCLARE_CURVE_FREE` de l'interface C, le cadenas de sa
ligne). Une courbe verrouillée, par défaut, n'est jamais lâchée : là où la carte se plie avec
elle, les arêtes vives trouvées par leur angle près du pli cèdent d'abord ; si elle est encore
lâchée, celles à moins de deux quads d'elle sont lâchées, puis toutes, chaque fois aussi sur les
autres maillages de travail. Une courbe verrouillée que rien ne tient ne donne aucun maillage : le
remesh échoue et nomme la courbe. Une courbe lâchable est essayée sur le premier maillage de travail
et lâchée là où elle ne peut être suivie, comme toutes les courbes avant. Une courbe n'est donnée
qu'au morceau du maillage où elle est posée (une courbe autour d'une tête qui passe sur les yeux y
est coupée), et un essai qui lâche une courbe verrouillée s'arrête avant la quantification, où
partait le temps.

## 5. Ce qui est montré

**Les quads le long d'une curve.** Chaque courbe est dessinée comme une rangée de quads de chaque
côté, posée sur la surface : des arêtes le long de la courbe, sur elle et à `h` de part et d'autre,
des arêtes en travers tous les `h`, `h` lu là où elles tombent. L'artiste voit, pendant le
tracé, combien de quads la courbe prend et à quelle distance passe la ligne d'arêtes voisine. Le
nombre d'arêtes autour d'une courbe fermée n'est plus que dans la liste *Curves*, plus écrit dans la
vue (Marc, 6 décembre 2026).

Sur une arête vive, là où un sol rencontre un mur, la rangée se plie sur l'arête : un côté sur
chaque face, chacun large de `h`, en marchant sur la surface. Le sens de la surface en un point de
la courbe est la moyenne des faces autour, pour que la face trouvée la plus proche, l'une ou
l'autre au hasard, ne choisisse pas le côté.

Là où les quads ne peuvent pas se poser, ils sont dessinés en rouge :

- un virage plus serré que `h` (la rangée intérieure se replie) ;
- deux courbes, ou une courbe et un bord ou une arête dure, à moins de `h` (leurs rangées se
  chevauchent) : le moteur y demanderait un quad plus petit, ce que #196 doit demander ;
- un bout ouvert, qui demande un pôle là où la ligne s'arrête, marqué d'un point.

Ces quads sont ce que demande la taille, pas ceux du moteur : après un remesh, ce sont les arêtes
du résultat le long de la courbe qui disent si elle a été tenue.

**L'état de chaque curve**, après un remesh, dans le panneau *Courbes* (une ligne par courbe : nom,
marques, état) et sur la bande : **tenue** (n arêtes le long), **rompue** (k endroits, en points
rouges là où la ligne casse), **lâchée** (tiretée, rouge, avec la cause). Le rapport du remesh
dit combien de courbes sont tenues, rompues, lâchées, comme il dit aujourd'hui combien d'arêtes
suivent les courbes.

Les courbes sont dessinées à la couleur de leurs marques (`CURVE_COLOURS`).

## 6. Jalons

Un à la fois, chacun sa revue, chacun avec `make version`, `FEATURES.md`, `USE_CASES.md` et la
fiole expérimentale.

1. **Les curves comme données.** `mesh.openclare_loops`, dessinées en lignes sur la source et ses
   résultats ; envoyées au moteur avec les courbes ; *Convert Old Curves*. Fini quand, sur
   le cube de #195 et sur l'ogre, une courbe convertie donne les mêmes arêtes que la courbe.
2. **La taille et les quads le long des curves.** `h(p)` de la section 1, par l'analyse, ou
   uniforme en attendant ; les bandes de quads, le compte autour d'une courbe fermée et le rouge
   de la section 5. Fini quand, sur une sphère de rayon `r` connu avec une taille demandée, le
   compte autour de l'équateur est `2πr / h`, et que deux courbes tracées à moins de `h` sont
   rouges là où elles le sont.
3. **Draw et Ring.** Les traits de *Draw Curve* et *Cut Volume* font des courbes ; D3 appliquée.
   Avancé par Marc le 27 novembre 2026, après avoir tracé une courbe là où il voulait une courbe.
4. **Pick.** Une courbe d'arêtes du résultat faite courbe de la source (Delete écrit avec les outils, 0.30.0). Avec
   les états de la section 5 (et les deux ajouts de la section 4) dès ici : une courbe prise ne
   vaut que si le remesh suivant dit s'il l'a tenue. Fini quand une courbe prise sur un résultat
   de l'ogre est tenue par *Remesh Again*, ou dite non tenue.
5. **Redraw.** Fini quand le module de règles le couvre en tests (Move et Smooth écrits avec les
   outils, 0.30.0).
6. **Cut, Join, Close.** (Les marques d'une courbe se règlent dans le panneau depuis 0.30.0.)

## 6 bis. Refonte en courbes de Bézier (Marc, 1er décembre 2026)

Les outils sont refaits sur des courbes de Bézier. Une courbe est quelques points de contrôle, que l'on édite, et la ligne qu'ils tracent est posée sur la surface (`bezier.py`). *Move*, *Push* et *Smooth* partent ; *Edit Curve*, *Slide Curve*, *Add Point*, *Delete Point* et *Simplify Curve* arrivent, un outil par action. La section 3 est maintenant celle de ces outils.

- **B1** (écrit, sans interface) : l'ajustement d'un trait sur la surface, la ligne posée dessus, et les déplacements d'un point de contrôle, de la courbe entière et d'un segment. Une ligne qui ne peut pas être posée est dite déchirée, jamais inventée ; les outils garderont la dernière ligne entière.
- **B2** (écrit) : *Draw Curve* et *Ring Curve* font ces courbes. Une courbe déjà tracée n'a pas de courbe : elle est ajustée la première fois qu'on l'édite. Un trait qu'aucune courbe ne tient est gardé tel quel.
- **B3** (écrit) : *Edit Curve* et *Slide Curve* ; *Move*, *Push* et *Smooth* retirés.
- **B4** (écrit) : *Add Point*, *Delete Point*, *Simplify Curve*.

## 7. Hors champ, pour plus tard

- Le nombre d'arêtes le long d'une courbe demandé (12 autour d'un œil), qui demande le moteur : le
  compte de la section 5 dit ce que donne la taille, il n'en demande pas un autre.
- Le nombre de quads entre deux courbes (un anneau d'arêtes), de même.
- Une v2 avec un réglage de plusieurs courbes : les rangées de part et d'autre tenues elles aussi, pas seulement la ligne du milieu (demandé par Marc le 27 novembre 2026). D'ici là, seule la courbe va au moteur ; les rangées sont ce que demande la taille.
- Une courbe reflétée par *Symmetry* elle-même ; d'ici là, *Mirror* de chaque courbe (section 3) fait
  les copies, et les courbes passent la coupe comme les courbes.

## 8. Décisions à valider

- **D1** : la taille de quad du projet est le champ de tailles du moteur `h(p)`, uniforme tant
  que l'analyse n'est pas prête (section 1), et non une taille unique réglée à la main pour tout
  le projet.
- **D2** : les courbes comme données du maillage, pas des objets courbes (section 2).
- **D3** : les outils des curves remplacent *Draw Curve* et *Cut Volume* au jalon 3 (section 3).
- **D4** : l'ordre des jalons ; Draw d'abord, puis Pick (changé par Marc le 27 novembre 2026 :
  Pick venait avant Draw).
- **D5** : un outil par action, sans touche de modification (Marc, 27 novembre 2026 : « ce n'est pas un pipeline exigeant qui demande plein de raccourcis, surtout que c'est un plugin »). Avant : un seul outil *Courbes*, avec Ctrl, Maj et des touches pour ses gestes ; avant encore, Alt, que *Emulate 3 Button Mouse* prend pour tourner la vue.

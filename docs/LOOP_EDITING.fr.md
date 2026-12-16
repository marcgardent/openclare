# Éditer les loops : cahier des charges

*[English version](LOOP_EDITING.md)*

**État (B1 à B4 de la section 6 bis : *Move*, *Push* et *Smooth* n'existent plus) :** validé le 27 novembre 2026 ; jalons 1 à 3 écrits (greffon 0.29.0) ; puis, à la demande de Marc, un outil par action, avec Move et Delete avancés et Smooth ajouté (0.30.0), et Push, un pinceau là où Move attrape (0.31.0) ; les autres pas encore. Le jalon 2 s'écarte des sections 1 et 5 sur trois points, pour l'instant : l'analyse est celle qu'a faite *Analyse*, pas lancée d'elle-même ; avec *Sizes*, la taille unique d'avant elle est le *Largest* ; les arêtes dures ne rendent pas une rangée rouge.

Aujourd'hui, une loop se demande en traçant une courbe : *Draw Curve* ou *Cut Volume* crée un
objet courbe, enfant du maillage et tenu dessus par un Shrinkwrap, que le moteur pose dans le
maillage de travail comme une ligne d'arêtes (`GuideCurve`). L'artiste la modifie comme une
courbe de Blender, par ses points de contrôle, et ne voit qu'après un remesh si le maillage de
quads l'a suivie. Ce cahier des charges décrit un outil qui édite les loops elles-mêmes : les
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
est gardée tant que la forme et les réglages ne changent pas (`ANALYSES`) : elle se mesure une
fois ; sur une sculpture de millions de faces cela prend des secondes, faites hors de la vue 3D.
Tant qu'elle n'est pas prête, la taille est une seule pour toute la surface, l'arête d'autant de
carrés égaux que de quads demandés, `sqrt(aire / quads)` (décision D1). Depuis le greffon 0.34.0, qui a retiré *Analyse*, les rangées
sont dessinées à cette seule taille, ou au *Largest* avec *Sizes*.

`h(p)` est ce que le projet demande, pas ce que le moteur fait : les quads du résultat sont
proches de cette taille, pas de cette taille.

## 2. Ce qu'est une loop

Une **loop** est une ligne sur la surface de la **source** (la sculpture), ouverte ou fermée, le
long de laquelle le maillage de quads doit avoir une ligne d'arêtes. Elle porte les marques
d'une courbe d'aujourd'hui : *Sharp*, *Crease*, *Seam*. C'est une contrainte dure, comme un bord
ou un changement de matériau : un remesh la tient, ou dit, pour cette loop, qu'il ne l'a pas
tenue (section 5).

La loop vit sur la source, parce que le résultat est refait à chaque remesh et que la source est
ce que lit le moteur. Elle est **vue et prise sur les deux** :

- sur la source, dessinée en bande de quads (section 5) ;
- sur le résultat, dessinée en simple ligne, et prise sur lui : une loop d'arêtes du maillage de
  quads devient une loop de la source en un clic (geste *Pick*, section 3). La bande de quads n'y
  est pas dessinée : elle a la taille des quads de la source, que ceux du résultat peuvent ne pas
  avoir.

L'outil pose tout point sur la source, même quand l'artiste regarde le résultat : les rayons
partent vers l'arbre de la source, affichée ou non. Les deux surfaces sont proches, le point
tombe sous la souris.

**Stockage (décision D2).** Les loops sont des données du maillage source, dans ses
calques (`mesh.mesh_overlays`, les outils dessinant dans le calque actif), comme les pôles (`poles.py`) : chaque loop une liste de points dans
l'espace de l'objet, posés sur la surface, `closed`, ses marques et l'état du dernier remesh.
Pas d'objets courbes : dix loops ne font pas dix objets dans l'outliner, aucun Shrinkwrap n'est
évalué contre une sculpture de millions de faces, et l'outil édite des points, pas des poignées
de Bézier. Des points écartés de la surface parce que l'artiste a sculpté ensuite y sont reposés
au remesh suivant (point le plus proche). L'annulation de Blender couvre ces données en Object
Mode : chaque geste est un pas.

Les courbes déjà tracées marchent toujours : le greffon les lit encore (`curves_of`) et les
envoie avec les loops. *Convert Curves to Loops* les change en loops, une par tronçon, marques
gardées.

## 3. Les gestes

Un seul outil dans la barre d'outils (T) en Object Mode, *Loops*, sur le maillage sélectionné et
actif. Quand il est l'outil actif, une colonne à côté de la barre porte ses modes, un par action, en
trois blocs : tracer (*Draw Loop*, *Ring Loop*, *Delete Loop*), déformer (*Edit Loop*, *Slide
Loop*), points (*Add Point*, *Delete Point*, *Simplify Loop*). Un clic y choisit ce que fait un
appui ; la souris sur un mode donne son nom et son aide. La colonne et ses icônes sont dessinées en
GPU (`column.py`, `glyphs.py`), comme Blender dessine les pinceaux de Sculpt Mode à côté de sa
barre ; le mode est gardé sur l'outil, un par espace de travail.

Le bouton de l'outil est son mode clavier, *Select* (`keyboard.py`), premier bouton de la colonne,
allumé quand on prend l'outil : un clic sur le bouton de l'outil, sur *Select*, ou sur le mode allumé
de la colonne, y ramène. *Shortcuts*, dans l'en-tête de
l'outil, liste ses touches par groupes, lues dans le keymap de l'outil : une touche changée dans
les Préférences s'y voit telle quelle (`shortcuts.py`). Les loops s'éditent alors avec les
touches des courbes de Blender en Edit Mode, le keymap de l'outil passant avant celui de l'Object
Mode : un clic choisit un point de contrôle (Shift+clic ajoute ou retire), la ligne toute la loop,
le vide aucun ; A tout, Alt+A rien ; un glisser déplace ce qu'il presse, comme *Edit Loop*. G
déplace les points choisis sur la surface, R les tourne autour de leur milieu, S les met à l'échelle
depuis lui (un point seul : ses poignées) ; chaque point est reposé sur la surface sous sa place à
l'écran, et reste où il était en dernier sur l'objet quand il en sort. Un clic ou Entrée garde,
Échap ou le clic droit remet. X ou Suppr supprime les points choisis, une loop réduite à moins de
deux s'en va. Ctrl+clic, comme dans Blender : rien de choisi, un point
nouveau seul là où on clique ; un point choisi, une extrusion de lui jusqu'au clic (depuis un bout, la
loop continue ; depuis l'intérieur d'une loop, une nouvelle loop épinglée à lui) ; tombé sur un point
ou sur la ligne d'une autre loop, la règle de connexion s'applique.
Alt+clic pose un point sur la loop cliquée, ou épingle les courbes sur un soft pin cliqué, quoi qu'il
y ait de choisi. E extrude
depuis le point choisi, le nouveau point suivant la souris (depuis l'intérieur d'une loop, une
nouvelle loop épinglée à lui). Les pins : [PINS.fr.md](PINS.fr.md).
V règle les poignées. Un glisser depuis le vide trace un lasso : les points dedans sont choisis,
Shift les ajoute, Ctrl les retire. P puis un lasso épingle ce que le lasso prend
([DOM.md](DOM.md), `pins.py`). Seuls des points sont épinglés, deux ou plus, jamais deux
d'une même loop : un seul endroit, cerclés de bleu, en glisser un glisse les autres. Le lasso
épingle les points dedans et un point de contrôle posé sur chaque autre loop qui le traverse ; sans
point dedans, là où deux loops s'y croisent. Deux bouts de ligne pris seuls fusionnent, sans pin :
les deux loops n'en font qu'une, ou une loop se ferme. Alt+P désépingle les points choisis.
F joint deux points choisis : les deux bouts d'une loop la ferment ; de deux loops, la loop de l'un
est complétée d'un nouveau point à l'endroit de l'autre, épinglé avec lui ([PINS.fr.md](PINS.fr.md) UC3). Ce sont des **hard
pins**, déclarés et gardés dans le fichier ; là où des loops se croisent sans hard pin, c'est un
**soft pin**, un point pâle retrouvé quand les loops bougent et qui disparaît quand elles ne se
croisent plus ; un lasso autour le durcit. Un
pin nomme ses points par des numéros à eux, jamais par une position : il survit aux points ajoutés
ou retirés, à une sculpture et au réancrage après un changement de faces, les pins étant imposés
de nouveau ensuite. Les modes de la colonne restent pour le stylet et les gestes plus rares. Dans
ceux-ci, aucune touche de modification, aucun raccourci à apprendre au-delà de ceux
des outils de Blender (F pour un rayon, Échap pour défaire un glisser). Ce qu'un appui ferait se
voit avant d'être fait : le cercle d'accroche de *Draw Loop*, le point, la poignée ou la ligne que prendraient *Edit Loop* et les autres,
entouré, la loop en rouge sous la souris pour *Delete Loop*.

| Outil | Entrée | Ce qu'il fait |
|---|---|---|
| **Draw Loop** | glisser | une nouvelle loop le long du trait, avec tout ce qu'a *Draw Curve* : la corde, le retour le long du trait pour défaire, l'accroche *Ridge*/*Valley*/*Edge* et son rayon, réglés dans l'en-tête (les touches restent celles des courbes, docs/DOM.md R2) ; *Edge* garde le trait sur les arêtes vives du maillage, comme celles d'un cube, et tourne à leurs coins. Depuis un bout d'une loop ouverte, la reprend. Lâché avec la souris sur son départ (pas le point au bout de la corde, qui traîne) : fermée ; un anneau autour du départ se remplit tant que lâcher la fermerait. Marques des loops à venir dans l'en-tête. Le tracé fini est épinglé à chaque croisement avec une autre loop, et un bout qui commence ou finit sur une loop s'y accroche et y est épinglé. |
| **Ring Loop** | glisser à travers un membre | une loop fermée tout autour, comme la fait *Cut Volume*. Marques dans l'en-tête. |
| **Edit Loop** | glisser un point, une poignée, ou la ligne | le point de contrôle suit la souris sur la surface ; une poignée finit sur le modèle (parcourue depuis son point le long de la surface, `docs/SURFACE_BEZIER.md`) et s'y glisse, tournant la courbe à son point, l'autre poignée reste alignée sauf à un coin ; la ligne entre deux points se plie par la souris. Avec *Edge Snap* coché dans l'en-tête (Ctrl tenu pendant le glisser l'inverse), un point de contrôle glissé se pose sur l'arête vive près de la souris, sur un coin d'abord, dans le rayon réglé dans l'en-tête. Le dernier point de contrôle pressé est en orange ; V (ou *Handle Type* dans l'en-tête) règle ses poignées : *Automatic*, *Vector*, *Aligned*, *Free*, comme dans Blender. |
| **Slide Loop** | glisser une loop | toute la loop glisse sur la surface avec la souris ; une loop autour d'un membre ne va que le long du membre. |
| **Add Point**, **Delete Point** | clic | un point de contrôle là où l'on clique ; celui qu'on clique s'en va, une loop en garde deux. |
| **Simplify Loop** | cliquer une loop | moins de points de contrôle, la forme un peu lissée. |
| **Pin** | tirer un point, ou un lasso | un point tiré et lâché sur un autre point : les deux épinglés là (deux bouts : fusionnés) ; lâché sur une autre loop : un point posé sur la loop là, et les deux épinglés. Appuyé ailleurs, un lasso épingle ce qu'il prend, comme P puis un lasso dans le mode clavier. |
| **Delete Loop** | clic sur une loop | la loop s'en va. |
| **Cut Loop** | clic sur une loop | une loop ouverte en devient deux ; une fermée s'ouvre là. Un tronçon s'en va en coupant deux fois et en supprimant le milieu. |
| **Redraw Loop** | glisser d'une loop jusqu'à elle | le tronçon entre les deux endroits est remplacé par le trait. |
| **Pick Loop** | clic sur une arête du résultat | la loop d'arêtes du maillage de quads par cette arête devient une loop : parcourue par les sommets à quatre arêtes, arrêtée à un pôle ou à un bord, fermée si elle revient. Chaque clic au-delà d'un pôle la prolonge jusqu'au suivant. |
| **Join, Close** | un trait ou un Move qui finit sur un bout | un bout lâché sur le bout d'une autre loop joint les deux ; sur le départ de la loop elle-même, la ferme. |

Là où la ligne ne peut pas être posée sur la surface, la loop reste où elle était et l'en-tête le dit.
Échap ou le clic droit la remet en place. Chaque action est une étape d'annulation. Le panneau *Loops*
liste les loops comme l'outliner liste les collections, une ligne chacune : une case qui sort la loop du remesh (gardée,
dessinée en gris, sans quads le long), son nom (double clic pour le changer), son compte d'arêtes, et un œil qui la
cache dans la vue (toujours remaillée, aucun outil ne la prend). La loop choisie dans la liste montre ses poignées, et
le panneau *Loop* sous la liste règle le reste : son nom, *Locked* (voir la section 4), ses marques (*Sharp*, *Seam*,
*Crease*), et *Mirror* X, Y, Z : des copies de la loop de l'autre côté de ces plans de l'objet, par son origine, comme
les fait le modificateur Mirror, dessinées et suivies par le remesh avec les marques de la loop ; pas à travers un plan
que la loop traverse, où elle est son propre miroir. La croix à côté de la liste supprime la loop choisie, *Clear* les
supprime toutes. Les marques *Sharp* et *Seam* se posent aussi d'un coup sur chaque loop qui porte un
point choisi : le menu *Curve* > *Mark* de l'en-tête de *Select*, ou Ctrl E, comme le menu Edge de
Blender marque les arêtes choisies (*Mark Sharp*, *Clear Sharp*, *Mark Seam*, *Clear Seam*). Les objets courbes d'un openclare plus ancien, qu'un remesh ne lit plus, sont
signalés sous la liste avec *Convert Curves to Loops*.

Les règles de ces gestes (où un trait se joint, ce que Redraw remplace, ce que Cut laisse, où
tombent les quads le long d'une loop) vont dans un module qui ignore Blender, comme `trace.py`
pour un trait, pour être testées sans fenêtre. La surface, l'arbre BVH gardé tant que la forme ne
change pas, la corde, l'accroche, le ruban et le découpeur de *Cut Volume* sont ceux de
`draw.py`, déplacés là où les deux outils les atteignent.

**Décision D3.** Les outils des loops reprennent *Draw Curve* et *Cut Volume* : *Draw Loop* et
*Ring Loop* sont les leurs. Les deux outils quittent la barre d'outils dès que les loops se
tracent (jalon 3), et les objets courbes restent lus.

## 4. Ce qui va au moteur

Rien de neuf d'abord. Une loop est une `GuideCurve` (`points`, `closed`, `sharp`) dans
`Guides::curves`, comme une courbe aujourd'hui ; le crease et le seam restent des marques que le
greffon pose sur le résultat d'après l'indice de la courbe de chaque arête (`curve_edges`). Le
greffon envoie loops et objets courbes dans une seule liste, dans cet ordre, et garde l'indice
de chacun. La taille de la section 1 est celle du moteur ; l'outil la lit et n'envoie rien de
plus.

Deux ajouts au rapport, petits et dans le moteur :

- par courbe, les endroits où la ligne est rompue (`Laid::gaps` compte aujourd'hui pour toutes
  les courbes ; `Laid::curve` connaît déjà la courbe de chaque tronçon) ;
- par courbe, si elle a été lâchée, et pourquoi (`guides_let_go` et `line_causes` comptent
  aujourd'hui des morceaux, pas des courbes).

Ce que le moteur fait d'une loop n'est pas dans ce cahier : tenir toute loop, toujours, est le
travail de #44, #47 et #196 et de la branche `claude/curve-on-edges` (une loop par un sommet du
maillage de travail). La part de l'outil est de ne jamais laisser une loop se perdre sans le
dire.

**Verrouillée ou lâchable (0.35.0, #389).** Chaque loop est verrouillée ou lâchable
(`GuideCurve::free`, le drapeau `OPENCLARE_CURVE_FREE` de l'interface C, le cadenas de sa
ligne). Une loop verrouillée, par défaut, n'est jamais lâchée : là où la carte se plie avec
elle, les arêtes vives trouvées par leur angle près du pli cèdent d'abord ; si elle est encore
lâchée, celles à moins de deux quads d'elle sont lâchées, puis toutes, chaque fois aussi sur les
autres maillages de travail. Une loop verrouillée que rien ne tient ne donne aucun maillage : le
remesh échoue et nomme la loop. Une loop lâchable est essayée sur le premier maillage de travail
et lâchée là où elle ne peut être suivie, comme toutes les loops avant. Une loop n'est donnée
qu'au morceau du maillage où elle est posée (une loop autour d'une tête qui passe sur les yeux y
est coupée), et un essai qui lâche une loop verrouillée s'arrête avant la quantification, où
partait le temps.

## 5. Ce qui est montré

**Les quads le long d'une loop.** Chaque loop est dessinée comme une rangée de quads de chaque
côté, posée sur la surface : des arêtes le long de la loop, sur elle et à `h` de part et d'autre,
des arêtes en travers tous les `h`, `h` lu là où elles tombent. L'artiste voit, pendant le
tracé, combien de quads la loop prend et à quelle distance passe la ligne d'arêtes voisine. Le
nombre d'arêtes autour d'une loop fermée n'est plus que dans la liste *Loops*, plus écrit dans la
vue (Marc, 6 décembre 2026).

Là où les quads ne peuvent pas se poser, ils sont dessinés en rouge :

- un virage plus serré que `h` (la rangée intérieure se replie) ;
- deux loops, ou une loop et un bord ou une arête dure, à moins de `h` (leurs rangées se
  chevauchent) : le moteur y demanderait un quad plus petit, ce que #196 doit demander ;
- un bout ouvert, qui demande un pôle là où la ligne s'arrête, marqué d'un point.

Ces quads sont ce que demande la taille, pas ceux du moteur : après un remesh, ce sont les arêtes
du résultat le long de la loop qui disent si elle a été tenue.

**L'état de chaque loop**, après un remesh, dans le panneau *Loops* (une ligne par loop : nom,
marques, état) et sur la bande : **tenue** (n arêtes le long), **rompue** (k endroits, en points
rouges là où la ligne casse), **lâchée** (tiretée, rouge, avec la cause). Le rapport du remesh
dit combien de loops sont tenues, rompues, lâchées, comme il dit aujourd'hui combien d'arêtes
suivent les courbes.

Les loops sont dessinées à la couleur de leurs marques (`CURVE_COLOURS`).

## 6. Jalons

Un à la fois, chacun sa revue, chacun avec `make version`, `FEATURES.md`, `USE_CASES.md` et la
fiole expérimentale.

1. **Les loops comme données.** `mesh.openclare_loops`, dessinées en lignes sur la source et ses
   résultats ; envoyées au moteur avec les courbes ; *Convert Curves to Loops*. Fini quand, sur
   le cube de #195 et sur l'ogre, une courbe convertie donne les mêmes arêtes que la courbe.
2. **La taille et les quads le long des loops.** `h(p)` de la section 1, par l'analyse, ou
   uniforme en attendant ; les bandes de quads, le compte autour d'une loop fermée et le rouge
   de la section 5. Fini quand, sur une sphère de rayon `r` connu avec une taille demandée, le
   compte autour de l'équateur est `2πr / h`, et que deux loops tracées à moins de `h` sont
   rouges là où elles le sont.
3. **Draw et Ring.** Les traits de *Draw Curve* et *Cut Volume* font des loops ; D3 appliquée.
   Avancé par Marc le 27 novembre 2026, après avoir tracé une courbe là où il voulait une loop.
4. **Pick.** Une loop d'arêtes du résultat faite loop de la source (Delete écrit avec les outils, 0.30.0). Avec
   les états de la section 5 (et les deux ajouts de la section 4) dès ici : une loop prise ne
   vaut que si le remesh suivant dit s'il l'a tenue. Fini quand une loop prise sur un résultat
   de l'ogre est tenue par *Remesh Again*, ou dite non tenue.
5. **Redraw.** Fini quand le module de règles le couvre en tests (Move et Smooth écrits avec les
   outils, 0.30.0).
6. **Cut, Join, Close.** (Les marques d'une loop se règlent dans le panneau depuis 0.30.0.)

## 6 bis. Refonte en courbes de Bézier (Marc, 1er décembre 2026)

Les outils sont refaits sur des courbes de Bézier. Une loop est quelques points de contrôle, que l'on édite, et la ligne qu'ils tracent est posée sur la surface (`bezier.py`). *Move*, *Push* et *Smooth* partent ; *Edit Loop*, *Slide Loop*, *Add Point*, *Delete Point* et *Simplify Loop* arrivent, un outil par action. La section 3 est maintenant celle de ces outils.

- **B1** (écrit, sans interface) : l'ajustement d'un trait sur la surface, la ligne posée dessus, et les déplacements d'un point de contrôle, de la loop entière et d'un segment. Une ligne qui ne peut pas être posée est dite déchirée, jamais inventée ; les outils garderont la dernière ligne entière.
- **B2** (écrit) : *Draw Loop* et *Ring Loop* font ces courbes. Une loop déjà tracée n'a pas de courbe : elle est ajustée la première fois qu'on l'édite. Un trait qu'aucune courbe ne tient est gardé tel quel.
- **B3** (écrit) : *Edit Loop* et *Slide Loop* ; *Move*, *Push* et *Smooth* retirés.
- **B4** (écrit) : *Add Point*, *Delete Point*, *Simplify Loop*.

## 7. Hors champ, pour plus tard

- Le nombre d'arêtes le long d'une loop demandé (12 autour d'un œil), qui demande le moteur : le
  compte de la section 5 dit ce que donne la taille, il n'en demande pas un autre.
- Le nombre de quads entre deux loops (un anneau d'arêtes), de même.
- Une v2 avec un réglage de plusieurs loops : les rangées de part et d'autre tenues elles aussi, pas seulement la ligne du milieu (demandé par Marc le 27 novembre 2026). D'ici là, seule la loop va au moteur ; les rangées sont ce que demande la taille.
- Une loop reflétée par *Symmetry* elle-même ; d'ici là, *Mirror* de chaque loop (section 3) fait
  les copies, et les loops passent la coupe comme les courbes.

## 8. Décisions à valider

- **D1** : la taille de quad du projet est le champ de tailles du moteur `h(p)`, uniforme tant
  que l'analyse n'est pas prête (section 1), et non une taille unique réglée à la main pour tout
  le projet.
- **D2** : les loops comme données du maillage, pas des objets courbes (section 2).
- **D3** : les outils des loops remplacent *Draw Curve* et *Cut Volume* au jalon 3 (section 3).
- **D4** : l'ordre des jalons ; Draw d'abord, puis Pick (changé par Marc le 27 novembre 2026 :
  Pick venait avant Draw).
- **D5** : un outil par action, sans touche de modification (Marc, 27 novembre 2026 : « ce n'est pas un pipeline exigeant qui demande plein de raccourcis, surtout que c'est un plugin »). Avant : un seul outil *Loops*, avec Ctrl, Maj et des touches pour ses gestes ; avant encore, Alt, que *Emulate 3 Button Mouse* prend pour tourner la vue.

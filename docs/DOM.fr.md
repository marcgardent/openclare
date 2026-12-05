# DOM, Draw On Mesh : des courbes ancrées sur un maillage et épinglées entre elles

*[English version](DOM.md)*

**État : brouillon, 4 décembre 2026, à discuter avec les développeurs de Blender (modules Modeling et
Grease Pencil).** Auteur : Marc Gardent. Preuve de concept : openclare, un greffon de retopologie sous
GPL-3 et son moteur en Rust ([DRAW_ON_MESH.md](DRAW_ON_MESH.md) en est l'étude de conception).

## Résumé

Ajouter aux données de courbes de Blender (`CurvesGeometry`, que partagent Grease Pencil v3 et les
Curves des cheveux) deux choses, toutes deux rangées comme des attributs de point ordinaires :

1. **Une ancre sur la surface par point** : la face d'un maillage de surface où le point se trouve et
   ses coordonnées barycentriques dans cette face. Les positions suivent la surface quand elle se
   déforme, sans UV, et se retrouvent quand ses faces changent.
2. **Des pins entre courbes** : un bout d'une courbe posé sur une autre (**T**), ou deux courbes qui
   partagent un point de croisement (**X**), tenus quand l'une ou l'autre bouge.

Nous appelons le résultat **DOM**, pour Draw On Mesh (d'abord nommé GP3.1) : les courbes de Grease Pencil v3, ancrées sur une surface,
épinglées entre elles. Un ensemble de traits dessinés sur un modèle devient un graphe dont les régions
sont des patchs, une base commune pour la retopologie, les masques, les Geometry Nodes et la peinture
sans UV.

## Motivation

Dessiner sur un modèle est courant (Grease Pencil sur la surface, les cheveux, les outils de
retopologie, des greffons comme openclare), mais ce qui est dessiné n'est pas *tenu* par le modèle :

- **Il ne suit pas le modèle.** Un trait projeté sur une surface est rangé en positions 3D ; sculptez
  le modèle et le trait reste en l'air ou dedans. Reprojeter par le point le plus proche perd le
  mouvement tangentiel : tordez une sphère et les points les plus proches ne bougent pas du tout.
- **Les courbes ne se tiennent pas.** Un bout dessiné sur une autre courbe, ou un croisement de deux
  courbes, ne l'est que par la géométrie ; bougez une courbe et la jonction casse. Les dessins en
  forme de graphe (mises en page, cages, bords de patchs) ne s'éditent pas comme des graphes.
- **L'existant est partiel.** Les Curves des cheveux attachent les racines par une coordonnée UV
  (`surface_uv_coordinate`, objet `surface`, nom de la carte UV) et suivent la déformation par
  *Deform Curves on Surface* : il faut une carte UV, tout est perdu quand les UV changent, et seules
  les racines sont tenues. Surface Deform lie des sommets à des faces par leur indice et se perd quand
  les faces changent. Les Face Sets découpent une sculpture, mais le long des arêtes du maillage, en
  escalier à la résolution du maillage.

## Proposition

### Modèle de données

Tout sur le domaine des points de `CurvesGeometry`, pour que les calques, les dessins, les Geometry
Nodes et l'API des attributs marchent sans changement :

| Attribut | Type | Sens |
|---|---|---|
| `position` | float3 | comme aujourd'hui ; pour un point ancré, la dernière position évaluée depuis l'ancre (gardée : elle réancre le point quand les faces changent) |
| `surface_face` | int | la face (ou le triangle, voir Q1) de la surface où se trouve le point ; −1 : pas ancré |
| `surface_bary` | float2 | coordonnées barycentriques dans ce triangle (la troisième vaut 1 − u − v) |
| `id` | int | un identifiant de point stable, unique dans le dessin, jamais réutilisé (la convention existante de l'attribut `id` des Geometry Nodes) |
| `pin_kind` | int8 | 0 aucun, 1 T, 2 X |
| `pin_target` | int | T : l'`id` du point de contrôle qui commence le segment de l'autre courbe ; X : l'`id` du point de l'autre courbe au croisement |
| `pin_along` | float | T seulement : où le long de ce segment, de 0 à 1 en longueur d'arc |

La surface est l'objet `surface` déjà rangé sur les Curves des cheveux (un objet par dessin ou par
calque pour Grease Pencil). Les poignées des points de Bézier, quand ils sont ancrés, sont lues dans le
repère de leur triangle pour tourner avec lui.

**Les pins en attributs de point** gardent le changement sur un seul domaine. Un point tient au plus
un pin ; trois courbes par un même point s'épinglent en cycle de pins X (A → B → C → A). Si c'est trop
étroit, un domaine de pins à part est l'autre voie (Q3).

### Évaluation

- **La surface se déforme, faces inchangées** (sculpture sans Dyntopo, shape keys, armature) : chaque
  point ancré est évalué depuis son triangle ; les segments de Bézier sont posés sur la surface entre
  les points de contrôle ancrés (dans openclare : la cubique plane roulée sur le maillage à travers
  ses triangles).
- **Les faces changent** (Edit Mode, Dyntopo, remaillage), ce que détecte une clé de la topologie
  (les comptes et une somme de contrôle des sommets des coins) : chaque point est réancré à l'endroit
  le plus proche de sa `position` rangée, puis sa face et ses coordonnées barycentriques sont
  recalculées. Il n'y a qu'une voie, pas de second mode « projeté ».
- **Un point dont la face a été supprimée** (l'endroit le plus proche plus loin qu'une tolérance) est
  retiré ; une courbe laissée sous deux points est retirée ; le reste de la courbe reste éditable par
  les points restants.
- **Les pins sont imposés après l'ancrage** : un bout en T est remis à `pin_along` sur son segment
  cible ; les points X sont déplacés ensemble. Un pin part avec tout point qu'il lie.

### Opérations

- Outils de dessin : poser sur la surface *et* ancrer (aujourd'hui Grease Pencil projette puis
  oublie) ; un bout arrêté près d'une courbe fait un pin T ; un clic sur un croisement fait un pin X.
- Édition : déplacer un bout en T fait glisser `pin_along` ; déplacer un point X déplace les deux
  courbes ; supprimer et dissoudre gardent les pins cohérents par `id`.
- Opérateurs : Anchor to Surface, Re-anchor, Clear Anchors, Pin, Unpin.
- Geometry Nodes : lire les champs de l'ancre ; un nœud qui donne le graphe d'un dessin (nœuds aux
  pins et aux croisements, arêtes entre eux, régions fermées en face sets ou en masques).

### Cas limites

- **Annuler** : ancres et pins sont des attributs des courbes, restaurés avec elles ; le maillage de
  surface est un autre data-block, donc annuler un trait de sculpture sans les courbes les laisse
  réévaluées, ce qui est idempotent.
- **Modificateurs sur la surface** : ancrer sur le maillage évalué (ce que voit l'artiste) ou
  l'original (ce que changent Sculpt et Edit Mode) ? Voir Q2.
- **Multires** : changer de niveau change les faces ; ancrer sur la cage de base l'éviterait (Q4).
- **Maillages de surface partagés ou liés** : une table d'ancres par dessin ; plusieurs dessins
  peuvent s'ancrer sur un même maillage.
- **Coût** : tant que les faces restent les mêmes, rien ne tourne au-delà de l'évaluation des points
  ancrés ; après un changement de topologie, un passage sur les faces (clé, BVH) plus une requête du
  plus proche par point, à la demande.

## Interaction : un seul jeu de cas d'utilisation

L'interaction garde le nom **Draw On Mesh**, **DOM**, dans tous les programmes. Les gestes ci-dessous sont une seule proposition pour tout programme qui dessine des courbes DOM sur
un maillage : openclare (un outil dans l'Object Mode de Blender) et Blade (un mode à lui) aujourd'hui,
Grease Pencil et les Curves des cheveux de Blender s'ils adoptent DOM. Chaque cas est un dialogue
entre l'USER et le SYSTEM, au format Unified Process de [UX_USE_CASES.md](UX_USE_CASES.md) et du
`docs/ux/draw-on-mesh-use-cases.md` de Blade. Ce que fait chaque programme aujourd'hui, et pourquoi
chaque choix ci-dessous a été fait, est dans [UX_COMPARISON_BLADE.md](UX_COMPARISON_BLADE.md) ; les pins
suivent [PINS.md](PINS.md).

### Mots

Une **courbe** est une courbe de Bézier posée sur la surface ; ses **points** sont ses points de
contrôle, chacun avec deux **poignées** ; sa **ligne** est la courbe sur la surface. Un **bout** est le
premier ou le dernier point d'une courbe ouverte, un **point intérieur** tout autre. Les courbes vivent
dans des **Curve Layers**, dont un est actif. Un **pin** tient deux points ou plus de courbes
différentes en un seul endroit (règles P1 à P4 ci-dessous).

### Règles pour tous les cas

- **R1.** La molette et le bouton du milieu tournent, déplacent et zooment la vue dans tous les états,
  même pendant un geste.
- **R2.** Les touches des courbes (G, R, S, E, F, V, X, A, P…) marchent quel que soit l'outil allumé ;
  aucune touche des courbes ne retombe sur l'objet.
- **R3.** Tout se passe sur la surface telle que le viewport la montre ; un endroit hors du modèle est
  refusé ou sauté.
- **R4.** Échap et le bouton droit annulent tout geste et remettent tout en place. Pendant un geste,
  la barre d'état montre ses touches.
- **R5.** Avant un clic, l'outil allume ce qu'il prendrait et écrit son mot à côté de la souris
  (« Delete », « Add Point », « Pin »…). Un clic agit au relâché, donc un appui glissé ailleurs
  renonce.
- **R6.** Un geste qui ne fait rien dit pourquoi, dans la barre d'état.
- **R7.** Un point, une poignée ou une ligne se prend à moins de 12 pixels de la souris.
- **R8.** Ce qu'un geste crée devient la sélection.
- **R9.** Aucun geste n'attend un second clic.
- **R10.** Un geste est un pas d'annulation, nommé d'après lui ; un changement de sélection est un pas.
- **P1.** Un pin tient deux points ou plus, jamais deux points d'une même courbe.
- **P2.** Seuls des points sont épinglés. Un point et une courbe : le SYSTEM pose un point sur la courbe
  là où le premier est le plus proche, puis épingle les deux points.
- **P3.** Deux bouts pris ensemble, et rien d'autre, sont fusionnés, pas épinglés : deux courbes n'en
  font qu'une, ou une courbe se ferme.
- **P4.** Un **pin dur** est fait par l'USER et gardé dans le fichier. Un **pin mou** est un croisement
  de deux courbes qu'aucun pin dur ne tient ; il est montré, pas gardé.

### Index

| Id | Cas | Touches | openclare aujourd'hui | Blade aujourd'hui |
|---|---|---|---|---|
| DOM-01 | Commencer à dessiner sur un maillage | outil ou mode | `LOOPS-TOOL` | `UC-DOM-01`, `UC-DOM-02` |
| DOM-02 | Choisir un outil | barre d'outils, Shift Space, Échap | `LOOPS-TOOL` | `UC-DOM-04` |
| DOM-03 | Dessiner une courbe | Draw, glisser | `LOOPS-DRAW` | `UC-DOM-24` |
| DOM-04 | Tenir un trait sur un pli ou une arête vive | S, V, R, E, F | `LOOPS-DRAW-SNAP`, `LOOPS-RADIUS` | — |
| DOM-05 | Ceinturer un membre | Ring, glisser | `LOOPS-RING` | — |
| DOM-06 | Sélectionner | clic, Shift, A, Alt A, Ctrl I | `KEYS-SELECT` | `UC-DOM-05` à `UC-DOM-09` |
| DOM-07 | Sélectionner le lié (**à faire**) | L, Ctrl L | — | — (`INC-18` : L lié, ne fait rien) |
| DOM-08 | Sélectionner au lasso | glisser depuis le vide | PINS.md (#414) | `UC-DOM-08` (rectangle) |
| DOM-09 | Glisser des points, des poignées, une ligne | glisser | `LOOPS-EDIT`, `KEYS-DRAG` | `UC-DOM-10`, `UC-DOM-13` |
| DOM-10 | Déplacer, tourner, mettre à l'échelle | G, R, S | `KEYS-TRANSFORM` | `UC-DOM-11`, `UC-DOM-12` |
| DOM-11 | Faire glisser une courbe | Slide, glisser | `LOOPS-SLIDE` | — |
| DOM-12 | Choisir le type des poignées | V | `LOOPS-HANDLE-TYPE` | `UC-DOM-21`, `UC-DOM-22` |
| DOM-13 | Insérer un point, épingler un croisement | Alt+clic, Add Point | `LOOPS-ADD-POINT`, `KEYS-ADD` | `UC-DOM-23` |
| DOM-14 | Ctrl+clic, comme dans Blender | Ctrl+clic | `KEYS-ADD`, PINS UC4 | `UC-DOM-14` à `UC-DOM-16` |
| DOM-15 | Extruder | E | `KEYS-EXTRUDE`, PINS UC4 | `UC-DOM-17` |
| DOM-16 | Joindre deux points | F, Ctrl P, Alt C | PINS UC3 | `UC-DOM-18`, `UC-DOM-19` |
| DOM-17 | Supprimer | X, Suppr, Delete Point, Delete Curve | `KEYS-DELETE`, `LOOPS-DELETE-POINT`, `LOOPS-DELETE` | `UC-DOM-20`, `UC-DOM-25`, `UC-DOM-26` |
| DOM-18 | Simplifier une courbe | Simplify, clic | `LOOPS-SIMPLIFY` | — |
| DOM-19 | Épingler en glissant un point | Pin, glisser | PINS UC1 | `UC-DOM-28` |
| DOM-20 | Épingler au lasso | P, Pin | PINS UC2, UC9 | `UC-DOM-29` |
| DOM-21 | Désépingler | Alt P, Unpin | PINS UC6 | `UC-DOM-30`, `UC-DOM-31` |
| DOM-22 | Glisser un point épinglé | glisser, G | PINS UC8 | `UC-DOM-10` |
| DOM-23 | Les courbes suivent le maillage | (système) | `LOOPS-FOLLOW` | `UC-DOM-33` |
| DOM-24 | Gérer les Curve Layers | Propriétés | `LIST-*` | `UC-DOM-03`, `UC-DOM-34` |

### DOM-01 · Commencer à dessiner sur un maillage

1. USER rend un maillage actif et prend l'outil des courbes (openclare : *Draw On Mesh* dans la barre
   d'outils de l'Object Mode) ou le mode (Blade : *Draw On Mesh*, Ctrl Tab).
2. SYSTEM dessine les courbes du maillage par-dessus, le calque actif en couleur, et allume l'outil
   *Edit Curve*.

- 1a. L'objet actif n'est pas un maillage : l'outil ou le mode est grisé, avec la raison.

### DOM-02 · Choisir un outil

1. USER clique un outil, ou le prend dans la liste qu'ouvre Shift Space.
2. SYSTEM l'allume et montre ses réglages dans l'en-tête.

Les outils, dans cet ordre : **Draw**, **Ring**, **Delete Curve** ; **Edit Curve** (par défaut),
**Slide** ; **Add Point**, **Delete Point**, **Simplify** ; **Pin**, **Unpin**.

- 1a. USER clique l'outil allumé, ou presse Échap hors d'un geste : SYSTEM revient à *Edit Curve*.

### DOM-03 · Dessiner une courbe

1. USER, dans *Draw*, appuie sur le modèle et glisse.
2. SYSTEM dessine le trait sur la surface ; le point qui trace suit la souris au bout d'une corde, qui
   ôte le tremblement de la main.
3. USER revient en arrière le long du trait : SYSTEM l'efface jusque-là.
4. USER relâche.
5. SYSTEM ajuste une courbe de Bézier au trait, la pose sur la surface, l'ajoute au calque actif (créé
   s'il n'y en a pas) et la sélectionne. Il épingle la nouvelle courbe à chaque croisement avec une
   autre courbe, et là où un bout s'arrête sur une courbe, l'y accroche et l'y épingle (P2).

- 1a. L'appui est hors du modèle : SYSTEM dit « Draw on the model ».
- 1b. L'appui est près d'un bout ouvert : SYSTEM reprend cette courbe à partir de là.
- 2a. Le trait revient près de son départ : SYSTEM entoure le départ d'un anneau, plein avec « Close »
  quand la souris est dessus ; un relâché là ferme la courbe.
- 4a. Le trait est trop court : SYSTEM le dit ; rien n'est créé.

### DOM-04 · Tenir un trait sur un pli ou une arête vive

1. USER presse S dans *Draw*, et choisit *Ridge*, *Valley* ou *Edge* (ou presse R, V ou E, qui en
   allument ou éteignent un, aussi pendant un trait).
2. SYSTEM tient le point qui trace sur ce relief dans le rayon d'accroche, dessiné autour de la souris.
3. USER presse F pour régler le rayon à la souris.

### DOM-05 · Ceinturer un membre

1. USER, dans *Ring*, tire une ligne en travers d'un membre.
2. SYSTEM montre la courbe fermée que le plan de la vue découpe autour du membre, ou pourquoi il n'y
   en a pas.
3. USER relâche : SYSTEM ajoute cette courbe, fermée.

### DOM-06 · Sélectionner

1. USER clique un point : SYSTEM le sélectionne seul et montre ses poignées.
2. USER fait Shift+clic sur un autre : SYSTEM l'ajoute, ou le retire s'il était sélectionné.

- 1a. Un clic sur une ligne sélectionne tous les points de sa courbe ; Shift les bascule.
- 1b. Un clic dans le vide ne sélectionne rien.
- A sélectionne tout, Alt A rien, Ctrl I inverse.

### DOM-07 · Sélectionner le lié (L)

**À faire** dans openclare et Blade.

1. USER pointe une courbe et presse L.
2. SYSTEM sélectionne tous les points de cette courbe et garde les autres points sélectionnés.

- 1a. Shift+L : SYSTEM retire de la sélection les points de cette courbe.
- 1b. Ctrl L : SYSTEM sélectionne tous les points des courbes qui portent un point sélectionné.
- 1c. Rien sous la souris : SYSTEM ne fait rien.

### DOM-08 · Sélectionner au lasso

1. USER, dans *Edit Curve*, appuie dans le vide et trace un lasso.
2. SYSTEM sélectionne les points dedans (Shift : ajoute ; Ctrl : retire).

### DOM-09 · Glisser des points, des poignées, une ligne

1. USER, dans *Edit Curve*, glisse un point.
2. SYSTEM déplace la sélection avec lui (le point est d'abord sélectionné s'il ne l'était pas),
   chaque courbe reposée sur la surface ; les pins sont imposés (DOM-22).

- 1a. Le bout d'une poignée d'un point sélectionné : SYSTEM tourne la courbe en son point ; une
  poignée Automatic devient Aligned, une Vector devient Free ; l'autre poignée reste dans l'axe sauf
  si Alt est tenu ou si le point est un coin.
- 1b. Une ligne entre deux points : la ligne se courbe en passant par la souris.
- 2a. Edge Snap allumé (E dans l'en-tête, Ctrl tenu l'inverse) : le point tombe sur l'arête vive près
  de la souris.
- 2b. La courbe ne peut pas être posée là : SYSTEM la garde là où elle a pu l'être en dernier et le
  dit.

### DOM-10 · Déplacer, tourner, mettre à l'échelle

1. USER presse G, R ou S.
2. SYSTEM déplace, tourne ou met à l'échelle les points sélectionnés à l'écran, chacun posé sur la
   surface sous sa nouvelle place ; avec un seul point, R et S tournent ou mettent à l'échelle ses
   poignées.
3. USER clique, ou presse Entrée ou Espace : SYSTEM garde le résultat.

- 1a. Rien de sélectionné : SYSTEM dit « Select points first ».

### DOM-11 · Faire glisser une courbe

1. USER, dans *Slide*, glisse une courbe : SYSTEM déplace toute la courbe le long de la surface ;
   autour d'un membre, le long du membre seulement.

### DOM-12 · Choisir le type des poignées

1. USER presse V.
2. SYSTEM propose *Automatic*, *Vector*, *Aligned*, *Free*.
3. USER en choisit un : SYSTEM règle les deux poignées de chaque point sélectionné.

### DOM-13 · Insérer un point, épingler un croisement (Alt+clic)

1. USER fait Alt+clic sur une ligne (dans tout outil), ou la clique dans *Add Point*.
2. SYSTEM pose un point sur la courbe à cet endroit, en gardant sa forme, et le sélectionne.

- 1a. Le clic est sur un croisement de deux courbes : SYSTEM pose un point sur chacune là, les épingle
  et les sélectionne.

Alt+clic est le clic qui crée des points sur une courbe et des pins ; Ctrl+clic ne s'accroche jamais
à une autre courbe (DOM-14).

### DOM-14 · Ctrl+clic, comme dans Blender

1. USER sélectionne un point et fait Ctrl+clic sur le modèle.
2. SYSTEM extrude jusqu'au clic, comme *Extrude to Cursor or Add* de Blender, et sélectionne le seul
   nouveau point : un bout prolonge sa courbe ; depuis un point intérieur, une nouvelle courbe part de
   sa place, son premier point épinglé à ce point (la courbe fait une branche là).

- 1a. Rien de sélectionné : SYSTEM crée un point seul, une nouvelle courbe à poursuivre.
- 1b. Le clic est sur une autre courbe ou un croisement : pareil ; le nouveau point ne s'y accroche
  pas. Les pins vers d'autres courbes se font par Alt+clic (DOM-13), F (DOM-16), P et l'outil *Pin*.

### DOM-15 · Extruder

1. USER sélectionne des points et presse E.
2. SYSTEM prolonge chaque bout sélectionné d'un point, et lance une nouvelle courbe depuis chaque point
   intérieur, son premier point épinglé à lui, puis déplace les nouveaux points avec la souris comme en DOM-10.
3. USER clique : SYSTEM les garde, en un pas « Extrude ».

- 3a. Échap ou le bouton droit : SYSTEM retire ce que E a créé.

### DOM-16 · Joindre deux points (F)

1. USER sélectionne un point A d'une courbe et un point B d'une autre, et presse F (ou Ctrl P).
2. SYSTEM complète la courbe de A d'un nouveau point à la place de B : depuis un bout, la courbe se
   prolonge jusqu'à lui ; depuis un point intérieur, une nouvelle courbe va de A jusqu'à lui, épinglée
   à A. Aucun point n'est fusionné ni déplacé.
3. SYSTEM épingle le nouveau point avec B (P1).

- 1a. Seul B est un bout : SYSTEM complète plutôt la courbe de B vers A, et épingle le nouveau point
  avec A.
- 1b. Les deux bouts d'une même courbe : SYSTEM la ferme.
- 1c. Deux points d'une même courbe, pas ses bouts : SYSTEM refuse et dit pourquoi (P1).
- 1d. Plus de deux points : SYSTEM les épingle comme le ferait un lasso (DOM-20, 2).
- Alt C ferme une courbe ouverte, ou ouvre une courbe fermée.

### DOM-17 · Supprimer

1. USER presse X ou Suppr.
2. SYSTEM retire aussitôt les points sélectionnés ; une courbe laissée sous deux points part, une
   courbe fermée laissée à deux points s'ouvre ; leurs pins partent avec eux.

- Dans *Delete Point*, un clic retire le point allumé ; dans *Delete Curve*, la courbe allumée (R5).
- Supprimer plus d'une courbe à la fois (un calque, *Clear*) demande d'abord.

### DOM-18 · Simplifier une courbe

1. USER, dans *Simplify*, clique une courbe : SYSTEM l'ajuste de nouveau avec moins de points ; chaque
   clic en retire d'autres, jusqu'à ce qu'aucun ne puisse partir.

### DOM-19 · Épingler en glissant un point

1. USER, dans *Pin*, glisse un point et le lâche sur un point d'une autre courbe.
2. SYSTEM déplace le point là et épingle les deux.

- 1a. Sur une courbe : SYSTEM y pose un point à cet endroit et épingle les deux (P2).
- 1b. Un bout sur un bout : SYSTEM les fusionne (P3).
- 1c. Sur rien : SYSTEM ne fait rien.
- 1d. Un appui loin de tout point : DOM-20.

### DOM-20 · Épingler au lasso

1. USER presse P, ou glisse depuis le vide dans *Pin*, et trace un lasso.
2. SYSTEM prend les points dedans et les courbes dont la ligne le traverse, pose un point sur chaque
   courbe prise, les déplace tous à leur milieu et les épingle (P1, P2).

- 2a. Aucun point dedans, des courbes qui se croisent dedans : SYSTEM les épingle à chaque croisement.
  Un pin mou (P4), dessiné en point pâle, devient dur ainsi.
- 2b. Deux bouts seuls : SYSTEM les fusionne (P3).
- 2c. Rien qui puisse s'épingler : SYSTEM dit pourquoi.

### DOM-21 · Désépingler

1. USER sélectionne des points épinglés et presse Alt P, ou clique un point épinglé dans *Unpin*.
2. SYSTEM les sort de leurs pins ; un pin laissé à un seul point part.

### DOM-22 · Glisser un point épinglé

1. USER déplace un point épinglé (tout glisser, G, R, S).
2. SYSTEM déplace avec lui les autres points de son pin, chaque courbe reposée.

Les pins sont dessinés en anneau, aussi sur un point sélectionné.

### DOM-23 · Les courbes suivent le maillage

1. USER sculpte ou édite le maillage.
2. SYSTEM, une fois le changement fini, emporte chaque point avec son triangle (faces inchangées) ou le
   réancre à l'endroit le plus proche (faces changées), puis impose les pins.

- 2a. Des points perdus avec leurs faces : SYSTEM dit combien, dans la barre d'état.

### DOM-24 · Gérer les Curve Layers

1. USER, dans les Propriétés, ajoute (+), retire (−, après avoir demandé s'il porte des courbes),
   renomme (double clic), cache (œil) ou rend actif (clic) un Curve Layer.
2. SYSTEM dessine le calque actif en couleur, les autres estompés ; les calques cachés ne sont pas
   dessinés et aucun outil ne les prend.

Les réglages dont un programme a besoin par courbe (les marques, le miroir, *Locked* d'openclare pour
le remaillage) lui appartiennent et sortent de cette proposition.

## Cas d'usage

- **Retopologie** : des traits comme bords de patchs, des régions remplies de quads (par motifs, ou par
  un remailleur quad global contraint par les traits).
- **Masques et régions** : des régions fermées aux bords lisses, indépendants de la résolution du
  maillage, changées en Face Sets ou en masques à la demande.
- **Peinture et décalques sans UV**, guides de rigging et d'animation qui suivent le modèle.
- Des racines de **cheveux** sans carte UV.

## Preuve de concept : openclare

openclare (GPL-3, [github.com/marcgardent/openclare](https://github.com/marcgardent/openclare))
implémente DOM comme un greffon sur ses propres données de loops, la géométrie en Rust
(`openclare::surface`) :

- l'ancrage par point, les poignées dans le repère du triangle, une clé de topologie, le suivi du
  Sculpt Mode et de l'Edit Mode, le réancrage après un changement de faces et le retrait des points
  dont les faces sont parties (greffon 0.39.0, PR #402 et #406), avec des tests : une sphère tordue
  emporte les courbes à 2,5e-4 près, sur la surface à 1e-7 près ;
- des segments de Bézier roulés sur le maillage, les poignées terminées sur le modèle par
  l'application exponentielle ([SURFACE_BEZIER.md](SURFACE_BEZIER.md)) ;
- la géométrie des pins T, `at` et `along` sur un segment (PR #409) ; les pins eux-mêmes sont le jalon
  G1 bis de [DRAW_ON_MESH.md](DRAW_ON_MESH.md).

## Questions ouvertes

- **Q1.** Ancrer sur une face (indice du polygone, barycentrique sur quel triangle ?) ou sur un triangle
  de la triangulation (qui peut changer avec les positions pour les quads non plans) ? openclare range
  les trois indices de sommets du triangle, indépendants de la triangulation.
- **Q2.** Maillage de surface original ou évalué ?
- **Q3.** Les pins en attributs de point (un pin par point) ou un domaine de pins ?
- **Q4.** Multires : cage de base ou niveau affiché ?
- **Q5.** Une implémentation partagée par les Curves des cheveux et Grease Pencil, ou Grease Pencil
  d'abord ?
- **Q6.** Où vivent le graphe et les patchs : une fonction du cœur, les Geometry Nodes, ou des greffons
  seulement ?
- **Q7.** Dans l'interaction ci-dessus, un pin ne tient que des points (P2), donc un bout épinglé sur
  une courbe déplace un point de contrôle de cette courbe. Le pin T de Blade laisse plutôt le bout
  glisser le long de la courbe. Ce glissement est-il voulu, comme un mode d'un pin ?

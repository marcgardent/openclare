# Mesh Overlay : des courbes arrimées sur un maillage et épinglées entre elles

*[English version](MESH_OVERLAY.md)*

## Résumé

Ajouter aux données d'une courbe (une liste de points, chacun avec deux poignées) deux choses, toutes
deux rangées comme des attributs de point ordinaires :

1. **Un arrimage sur la surface par point**. Un arrimage est un repère défini par des coordonnées
   barycentriques situé sur une face d'un maillage (§1.2.1). Les positions suivent la surface quand elle se
   déforme, sans UV, et se retrouvent quand ses faces changent.
2. **Des pins entre courbes** : deux points ou plus de courbes différentes tenus en un seul endroit,
   tenus quand l'un bouge ; là où deux bouts se rencontrent, les courbes fusionnent plutôt (une seule
   règle de connexion, P3).

Nous appelons le résultat un **Mesh Overlay**, en français un **calque** : des courbes
ordinaires, arrimées sur une surface, épinglées entre elles. Un maillage peut en porter plusieurs.
Les gestes qui les dessinent et les éditent s'appellent **Draw On Mesh** (DOM), le premier nom de
toute la proposition ; ses cas d'utilisation gardent leurs numéros `DOM-nn`. Un ensemble de traits dessinés sur un modèle devient un graphe
dont les régions sont des patchs, une base commune pour la retopologie, les masques, les graphes
procéduraux et la peinture sans UV.

La proposition a deux parties : la **structure** (partie 1 : les données, leurs invariants, leur
évaluation) et l'**interaction** (partie 2 : les gestes qui les dessinent et les éditent, au clavier
et au stylet, et ce que voit l'artiste).

## Motivation

Dessiner sur un modèle est courant (des traits sur une surface, les outils de
retopologie), mais ce qui est dessiné n'est pas *tenu* par le modèle :

- **Il ne suit pas le modèle.** Un trait projeté sur une surface est rangé en positions 3D ; sculptez
  le modèle et le trait reste en l'air ou dedans. Reprojeter par le point le plus proche perd le
  mouvement tangentiel : tordez une sphère et les points les plus proches ne bougent pas du tout.
- **Les courbes ne se tiennent pas.** Un bout dessiné sur une autre courbe, ou un croisement de deux
  courbes, ne l'est que par la géométrie ; bougez une courbe et la jonction casse. Les dessins en
  forme de graphe (mises en page, cages, bords de patchs) ne s'éditent pas comme des graphes.
- **L'existant est partiel.** Lier des sommets à des faces par leur indice se perd quand les faces
  changent. Les groupes de faces découpent une sculpture, mais le long des arêtes du maillage, en
  escalier à la résolution du maillage.

## Applications

- **Retopologie** : des traits comme bords de patchs, des régions remplies de quads (par motifs, ou par
  un remailleur quad global contraint par les traits).
- **Masques et régions** : des régions fermées aux bords lisses, indépendants de la résolution du
  maillage, changées en groupes de faces ou en masques à la demande.
- **Peinture et décalques sans UV**, guides de rigging et d'animation qui suivent le modèle.

# Partie 1 · Structure

## 1.1 Mots

Une **courbe** est une courbe de Bézier posée sur la surface ; ses **points** sont ses points de
contrôle, chacun avec deux **poignées** ; sa **ligne** est la courbe sur la surface. Un **bout** est le
premier ou le dernier point d'une courbe ouverte, un **point intérieur** tout autre. Les courbes vivent
dans des **calques** (Mesh Overlays), plusieurs par maillage, dont un est actif : celui où les outils
dessinent.

Un **pin** tient deux points ou plus de courbes différentes en un seul endroit. Un **pin dur** est
fait par l'utilisateur et gardé dans le fichier ; un **pin mou** est un croisement de deux courbes
qu'aucun pin dur ne tient (P4).

Un **miroir**, sa **coupe** et un **pin de miroir** sont définis par M1 et M3.

## 1.2 Modèle de données

Tout sur le domaine des points des données de courbe, pour que les calques, les dessins, les graphes
procéduraux et l'API des attributs marchent sans changement :

| Attribut | Type | Sens |
|---|---|---|
| `position` | float3 | comme aujourd'hui ; pour un point arrimé, la dernière position évaluée depuis l'arrimage (gardée : elle réarrime le point quand les faces changent) |
| `surface_face` | int | la face (ou le triangle, voir Q1) de la surface où se trouve le point ; −1 : pas arrimé |
| `surface_bary` | float2 | coordonnées barycentriques dans ce triangle (la troisième vaut 1 − u − v) |
| `id` | int | un identifiant de point stable, unique dans le dessin, jamais réutilisé (un attribut `id` conventionnel) |
| `pin_kind` | int8 | 0 aucun, 2 épinglé (1 reste libre) |
| `pin_target` | int | l'`id` du point suivant de son pin, sur un cycle (A → B → A pour deux, A → B → C → A pour trois) |
| `mirror_axis` | int8 | 0 aucun ; 1, 2, 3 : le point est tenu sur le plan du miroir en travers de X, Y, Z (un pin de miroir, M3) |

La surface est un objet rangé avec les courbes (un par dessin ou par calque). Les poignées des points de Bézier, quand ils sont arrimés, sont lues dans le
repère de leur triangle pour tourner avec lui.

**Les pins en attributs de point** gardent le changement sur un seul domaine. Un point tient au plus
un pin ; trois courbes par un même point s'épinglent en un seul cycle (A → B → C → A). Un point n'est
jamais épinglé à une courbe elle-même : un point de contrôle est posé sur la courbe là, et les deux
points sont épinglés. Si c'est trop étroit, un domaine de pins à part est l'autre voie (Q3). Les pins
mous ne sont pas rangés.

### 1.2.1 L'arrimage barycentrique

Un point arrimé est une place dans un **triangle**, écrite avec **trois poids**, un par coin : `P = wA·A + wB·B + wC·C`, avec `wA + wB + wC = 1`. Chaque poids est l'aire du petit triangle en face de son coin (P relié aux deux autres coins), divisée par l'aire totale : un point sur un coin a le poids 1 là et 0 ailleurs, un point au milieu a trois poids positifs. Seuls deux poids sont stockés, `u = wB` et `v = wC`, car `wA = 1 − u − v` (le même point est `A + u·AB + v·AC`). Exemple : dans le triangle A(0,0), B(4,0), C(0,3), le point P(1,1) a `wA = 0,42`, `wB = 0,25`, `wC = 0,33`, dont la somme fait 1. Un point hors du triangle a un poids négatif (Q(5,1) donne `wA = −0,58`, `wB = 1,25`, `wC = 0,33`) : c'est ainsi qu'on sait qu'il est dehors.

Les poids appartiennent aux coins, pas à la position : un point suit son triangle. Si les coins bougent ou se déforment, `P` est recalculé avec les mêmes poids, sans aucune recherche. C'est ce qui permet aux positions de suivre une sculpture sans UV.

**Arrimer une position.** Le dessin donne une position, pas des poids :

1. Une recherche du point le plus proche sur la surface donne la place la plus proche de la position, et la **face** où elle se trouve.
2. Une face de plus de trois côtés est déjà découpée en triangles par le maillage (un quad convexe selon la diagonale entre ses sommets 0 et 2, un quad concave en un sommet selon la diagonale passant par ce sommet, un n-gone en plusieurs triangles ; comme Blender les découpe). Chaque triangle de cette face est essayé : le point est projeté sur le plan du triangle et ses trois poids sont calculés.
3. Le triangle gardé est celui où le **plus petit des trois poids est le plus grand**, c'est-à-dire où le point est le plus à l'intérieur. Sur un quad, un point à l'intérieur d'un triangle a un poids négatif dans l'autre, donc le premier gagne (exemple : avec le sommet 0 en (0,0) et le sommet 2 en (4,4), le point (3,1) a les poids 0,25, 0,50 et 0,25 dans le triangle (0,1,2), et un poids de −0,50 dans le triangle (0,2,3)).
4. Le point est remis sur ce triangle, `P = wA·A + wB·B + wC·C`, si bien que ce qui est stocké est exactement dessus. Les poids ne sont pas bornés à [0, 1] ensuite. Un triangle dégénéré (plat) reçoit des poids 0.

Aucun coin n'est choisi : A, B, C sont les coins du triangle gagnant, dans l'ordre que donne le maillage. Le numéro de face gardé à côté (§1.4, faces supprimées) sert seulement à savoir si la face a été supprimée.

## 1.3 Invariants

- **P1.** Un pin tient deux points ou plus, jamais deux points d'une même courbe.
- **P2.** Seuls des points sont épinglés. Un point et une courbe : un point est posé sur la courbe là
  où le premier est le plus proche, puis les deux points sont épinglés.
- **P3.** Deux points mis en contact suivent une seule règle de connexion, quel que soit le geste :

  | A | B | Résultat |
  |---|---|---|
  | un bout | un bout d'une autre courbe | les deux courbes fusionnent en une (au même endroit, un seul point ; écartés, un segment) |
  | un bout | l'autre bout de sa propre courbe | la courbe se ferme (au même endroit, un seul point ; écartés, un segment) |
  | un bout | un point intérieur d'une autre courbe | un pin (écartés, la courbe du bout va d'abord jusqu'à B) |
  | un point intérieur | un point intérieur d'une autre courbe | un pin (écartés, une nouvelle courbe va d'abord de A à B, épinglée à A) |
  | deux points d'une même courbe, pas ses deux bouts | | refusé |

  Une courbe prise par un geste (un lasso qui la traverse, un lâcher ou une extrusion sur sa ligne,
  un croisement) reçoit d'abord un point là, un point intérieur ; la règle s'applique ensuite à lui.
- **P4.** Un pin dur est gardé dans le fichier et tient à travers les éditions, les sculptures et le
  le recalcul des arrimages. Un pin mou est montré, pas gardé.
- **P5.** Un ensemble de points mis en contact d'un coup (un lasso, P, F sur plus de deux points) se
  résout dans un seul ordre, quel que soit l'ordre de ses points et de ses courbes :
  1. un point par courbe est gardé, le plus proche du milieu des points pris (P1), sauf les deux
     bouts d'une même courbe ;
  2. un point est posé sur chaque courbe prise sans point (P2), et tous les points vont en un seul
     endroit ;
  3. les deux bouts d'une même courbe la ferment ;
  4. les bouts restants, de courbes différentes, fusionnent deux à deux, dans l'ordre de leurs
     courbes ;
  5. ce qui reste (les points fusionnés ou fermés, les points intérieurs, un bout seul) est épinglé
     en un seul pin.

  Deux bouts et une courbe : les bouts fusionnent, puis le point fusionné est épinglé sur la courbe.
- **M1.** Un **miroir** est le plan qui passe par l'origine de l'objet en travers de son axe X, Y ou
  Z. Sa **coupe** est la ligne où le plan coupe le maillage. Sans axe choisi, le miroir suit la
  Symmetry du remesh, sinon le premier modificateur Mirror de l'objet affiché dans la vue, jusqu'à ce
  que son bouton allumé l'éteigne. Les courbes se dessinent d'un seul côté du plan, le **côté dessiné** :
  choisi, *Draw +X* dans l'en-tête l'inverse, ou de lui-même le côté qui porte le plus de courbes,
  sinon le plus du maillage tel que modelé, la moitié qu'un modificateur Mirror reflète, sinon +.
  Miroir allumé, la coupe est dessinée dans la couleur de l'axe, le côté dessiné teinté de cette
  couleur tant que l'outil est actif, et l'image de chaque courbe de l'autre côté du plan (2.3).
- **M2.** Aucune courbe ne traverse la coupe : chaque geste y est coupé, et aucune courbe ne commence du
  côté des images. Une courbe reste de son côté, celui où elle est, ou pour une courbe en train d'être
  faite, le côté dessiné. Un point qu'un
  geste emmène au-delà de la coupe se pose dessus, à son endroit le plus proche, et y est épinglé (M3) ;
  un trait qui traverse la coupe y est coupé, et ses parties au-delà sont jetées.
- **M3.** Un **pin de miroir** tient un point sur la coupe : déplacé, le point glisse le long de la
  coupe ; un bout tenu là quitte le plan à angle droit, pour que la courbe et son image se rejoignent
  sans cassure. Un pin (P1) qui tient un point sur la coupe y est tenu tout entier. Unpin (DOM-20)
  retire un pin de miroir. Miroir éteint, les pins de miroir sont gardés, pas imposés, et tiennent de
  nouveau quand il est rallumé.

### 1.3.1 Épingles, T et patchs

Une épingle sert à faire des **T**. Dans un T, l'extrémité d'une courbe repose sur l'intérieur d'une autre, comme le pied d'un T sur sa barre. Les deux courbes ne sont alors pas jointes par leur seule position : l'extrémité est **épinglée** à un point de l'autre courbe (P2 en pose un si la barre n'en a pas), si bien que déplacer la barre déplace l'extrémité du pied, et que déplacer l'extrémité le long de la surface déplace ce point de la barre. Le croisement de deux courbes, un X, est tenu de la même façon par une épingle entre un point de chacune.

Pourquoi c'est important : un **patch** est une région de la surface fermée par des courbes, et les courbes qui le bordent ne sont pas toutes tracées d'un coin à l'autre. Une courbe qui part du flanc d'une autre est la façon de couper une région en deux, ou d'ajouter une bordure au milieu d'une grande. Sans T, chaque bordure devrait être une seule courbe courant d'un coin du patch au suivant, et couper un patch obligerait à retracer des courbes. Avec eux, un dessin est un **graphe** : ses nœuds sont les épingles (T et X) et les extrémités libres, ses arêtes sont les morceaux de courbe entre deux nœuds, et ses régions fermées sont les patchs. Comme les jonctions sont tenues par des épingles et non par des positions, le graphe reste fermé quand les courbes sont déplacées, sculptées ou replacées (P4), et un patch reste un patch ensuite.

D'où la règle de connexion de P3 : une extrémité sur un point intérieur est exactement un T, donc une épingle et non une fusion ; deux extrémités qui se rejoignent sont la suite d'une même courbe, donc elles fusionnent.

## 1.4 Évaluation

- **La surface se déforme, faces inchangées** (une déformation qui garde les faces : sculpture, blend shapes (morph targets), animation par squelette) : chaque
  point arrimé est évalué depuis son triangle ; les segments de Bézier sont posés sur la surface entre
  les points de contrôle arrimés (la cubique plane roulée sur le maillage à travers ses triangles).
- **Les faces changent** (outils de régénération du maillage, comme le remaillage et la subdivision), ce que détecte une clé de la topologie
  (les comptes et une somme de contrôle des sommets des coins) : chaque point est réarrimé à l'endroit
  le plus proche de sa `position` rangée, puis sa face et ses coordonnées barycentriques sont
  recalculées. Il n'y a qu'une voie, pas de second mode « projeté ».
- **Ce qui est dessiné sur des faces supprimées part avec elles**, comme un
  dessin part avec le morceau découpé d'une feuille, dès la fin de l'action d'édition. Chaque face
  porte un numéro caché (un entier par face), que les outils d'édition du maillage recopient aux faces
  issues de sa découpe, et qui part avec elle ; chaque point arrimé garde le numéro de sa face. Un point
  dont le numéro de face n'est plus dans le maillage est parti avec sa face, sauf si une face tournée
  du même côté que la sienne est sous lui à moins d'un dixième de la taille de l'objet, sans s'y
  arrêter (un Dissolve garde un seul numéro des faces qu'il fusionne, et aplatit une région courbe).
  Quelle que soit la façon de supprimer, et la taille du trou : une partie entière, ou le dessus
  d'une plaque mince. La courbe est coupée sur le bord de ce qui reste, là où sa ligne le quitte : un
  point de contrôle y est mis (le segment coupé par de Casteljau, sa forme gardée), du côté où la
  face était tournée. Comme Delete coupe une courbe à ses points (DOM-15), une courbe fermée s'ouvre
  là, une ouverte tombe en morceaux, chaque morceau une courbe à part ; une courbe toute sur les faces
  supprimées, ou un morceau sous deux points, est retiré. Les points restants gardent leurs pins. Un
  maillage qui a perdu les numéros se rabat sur le bord : un point part s'il
  pend au-dessus d'un trou.
- **Les pins sont imposés après la pose des arrimages** : les points d'un pin sont déplacés ensemble, et chaque
  point épinglé sur la coupe y est remis. Un pin part avec tout point qu'il lie.

### 1.4.1 Les segments de Bezier roulés

Un segment entre deux points de contrôle arrimés n'est ni projeté, ni interpolé entre des arrimages. C'est une courbe de Bezier dessinée sur une **feuille plane**, et la feuille est **roulée** sur le maillage sans glisser, comme une roue sur une route. Sur une partie du maillage qui se déplie à plat (deux faces d'un cube), le résultat est exactement la Bezier des faces dépliées. Sur un maillage courbe, c'est ce que la surface permet de plus proche. Projeter sur les faces les plus proches la Bezier des quatre mêmes points dans l'espace ne ferait pas la même chose : à travers l'arête d'une boîte, cette courbe passe dans l'air et ses échantillons voisins peuvent tomber sur des faces éloignées.

**De quoi est fait un segment.** Deux points de contrôle, chacun avec une place sur le maillage (§1.2), deux poignées et un drapeau, *angle*. Les poignées sont stockées comme des points de l'espace et lues comme des vecteurs partant du point de contrôle, puis **aplaties dans le plan du triangle de ce point de contrôle** : ce sont des vecteurs tangents. Drapeau éteint, les deux poignées d'un point restent opposées. Les quatre points d'une cubique sont alors le départ, le départ plus sa poignée droite, l'arrivée plus sa poignée gauche, et l'arrivée.

**Rouler.**

1. *Feuille.* On prend un repère dans le plan du triangle de départ et on y écrit les quatre points : le départ à l'origine, la poignée aplatie, et une première estimation de l'arrivée et de la poignée lointaine (la corde posée dans le plan).
2. *Pas.* On découpe la cubique plane en petits pas. Chacun est marché sur le maillage comme un pas géodésique (§1.4.2), depuis l'endroit où le précédent s'est arrêté, dans la direction qu'il a dans le repère porté avec la marche. À chaque arête franchie, le triangle suivant est tourné autour de l'arête commune et le repère tourne avec lui.
3. *Tir.* La marche manque en général le point de contrôle d'arrivée. L'écart, lu dans le repère porté jusqu'à l'arrivée, est ajouté à l'arrivée plane, et le segment est roulé de nouveau, jusqu'à finir sur son point de contrôle et à y arriver le long de sa poignée. On garde le meilleur tour.
4. *Ce qui reste.* Un sommet dont les angles ne font pas 360° (tous ceux d'une sphère) fait sauter un peu la marche : un petit reste demeure, réparti le long du segment.

Un maillage plat n'a pas besoin de tir. Sur une charnière entre deux faces, la courbe roulée est la courbe plane pliée.

**Là où la marche rencontre un bord.** Si une poignée emporte la courbe au-delà d'un bord du maillage, les poignées sont rentrées (divisées par deux, jusqu'à 8 fois) jusqu'à ce que la courbe reste sur le maillage. Un bord rencontré par la courbe elle-même, un trou du maillage, ou un second morceau séparé sur le chemin, déchire toujours le segment (si l'écart reste au-dessus de 1 % de la distance entre ses deux points de contrôle, ou si un bord a arrêté la marche). Il n'existe pas de seconde façon de poser une ligne : un segment déchiré n'est pas refait à partir de la courbe dans l'espace. La modification qui l'a produit est refusée, et la courbe reste comme elle était.

**La courbe n'est pas une géodésique.** Chaque pas l'est ; la courbe est la Bezier de la feuille roulée sur le maillage. Plus il y a de pas, plus les deux se rapprochent.

### 1.4.2 Les pas géodésiques

Un segment de Bezier entre deux points arrimés est posé sur la surface en beaucoup de petits pas (roulé, §1.4.1). Chaque pas est une **géodésique** : la ligne la plus droite que permet une surface, sans tourner ni à gauche ni à droite *sur la surface*. La courbe n'est pas une géodésique, seuls ses pas le sont.

**Sur un maillage de triangles.** Un triangle est un morceau de plan : à l'intérieur, la géométrie est ordinaire, avec ses droites, ses longueurs et ses angles. Un pas a une longueur `L` et une direction `d` dans le plan du triangle courant. Il va tout droit jusqu'à la première arête, à la distance `t`. On tourne alors le triangle suivant autour de cette arête commune jusqu'à ce qu'il soit dans le plan du premier, et le pas continue dans la même direction sur `L − t`. Une géodésique est exactement un trajet qui devient une droite quand on déplie ainsi les triangles qu'il traverse. Seule la bande traversée est dépliée, par des rotations : aucune longueur ni aucun angle ne change. Ce n'est pas un dépliage UV, et rien du maillage hors de la bande n'est jamais mis à plat.

**À un sommet.** Un pas qui tombe exactement sur un sommet ne traverse aucune arête, et plusieurs faces s'y rejoignent. On fait le tour du sommet sur ses faces. Chacune a un angle de coin `θᵢ = acos(uᵢ · uᵢ₊₁)`, où `uᵢ` et `uᵢ₊₁` sont les vecteurs unitaires de ses deux arêtes qui partent du sommet. Leur somme est l'angle total `Θ` : 360° sur une partie plate, 270° au coin d'un cube, plus de 360° sur une selle. Sur une partie plate, « tout droit » veut dire que l'angle à gauche du trajet égale l'angle à droite, 180° chacun. À un sommet on garde la même phrase : chaque côté reçoit `Θ / 2` (le *chemin le plus droit* de Polthier et Schmies). Puis :

1. Le pas arrive dans la face `a` ; le rayon qui revient d'où il vient fait l'angle `φ` avec l'arête `uₐ`. Sa position autour du sommet est `α_in = θ₀ + … + θₐ₋₁ + φ`.
2. Il repart à `α_out = α_in + Θ / 2`, modulo `Θ`. La face de sortie `m` est celle où `θ₀ + … + θₘ₋₁ ≤ α_out < θ₀ + … + θₘ`, et `ψ = α_out − (θ₀ + … + θₘ₋₁)` est l'angle à l'intérieur de cette face.
3. La nouvelle direction, dans le plan de la face `m`, est `cos ψ · uₘ + sin ψ · wₘ`, où `wₘ` est le vecteur unitaire de ce plan perpendiculaire à `uₘ`, dirigé vers l'intérieur de la face. Le pas continue dans cette direction sur la longueur qui lui reste.

Un cas calculé : cinq faces de 60° se rejoignent à un sommet, donc `Θ = 300°`. Un pas arrive dans la face 0 avec `φ = 20°`, donc `α_in = 20°`. Il repart à `α_out = 20° + 150° = 170°`. La face 2 couvre de 120° à 180° : il sort dans la face 2, à `ψ = 50°` de son arête. En faisant le tour dans l'autre sens on trouve `20° − 150° = −130°`, soit aussi 170° modulo 300° : rien ne dépend de la numérotation du maillage ni du côté appelé gauche.

La normale du sommet n'est pas utilisée. Aplatir la direction sur le plan perpendiculaire à la normale moyenne sort dans la même face ici, mais à 58,7° au lieu de 50° ; elle n'est exacte que pour des directions symétriques.

Sur une partie qui se déplie à plat (`Θ = 360°` à chaque sommet intérieur), le résultat est exactement la Bezier de la feuille dépliée. Près d'un sommet où `Θ ≠ 360°`, aucune feuille plate n'est exacte : le trajet est donc corrigé ensuite et laisse un petit reste.

## 1.5 Opérations

- Outils de dessin : poser sur la surface *et* arrimer (aujourd'hui un trait projeté sur une surface ne garde que
  des positions et oublie où il se trouve) ; un trait se connecte là où il croise une autre courbe et là où un bout s'arrête sur une
  courbe, par la règle de connexion (P3), montrée sous la souris avant de relâcher.
- Édition : déplacer un point épinglé déplace les autres points de son pin ; supprimer et dissoudre
  gardent les pins cohérents par `id`.
- Opérateurs : Anchor to Surface, Re-anchor, Clear Anchors, Pin, Unpin.
- Graphes procéduraux : lire les champs de l'arrimage ; un nœud qui donne le graphe d'un dessin (nœuds aux
  pins et aux croisements, arêtes entre eux, régions fermées en groupes de faces ou en masques).

## 1.6 Cas limites

- **Annuler** : arrimages et pins sont des attributs des courbes, restaurés avec elles ; le maillage de
  surface est un autre objet, donc annuler une déformation de la surface sans les courbes les laisse
  réévaluées, ce qui est idempotent.
- **Changements procéduraux de la surface** : arrimer sur le maillage évalué (ce que voit l'artiste)
  ou sur l'original dont il est fait (ce que change l'édition) ? Voir Q2.
- **Niveaux de subdivision** : changer de niveau change les faces ; arrimer sur le maillage de base l'éviterait (Q4).
- **Maillages de surface partagés ou liés** : une table d'arrimages par dessin ; plusieurs dessins
  peuvent s'arrimer sur un même maillage.
- **Coût** : tant que les faces restent les mêmes, rien ne tourne au-delà de l'évaluation des points
  arrimés ; après un changement de topologie, un passage sur les faces (clé, BVH) plus une requête du
  plus proche par point, à la demande.

# Partie 2 · Interaction

L'interaction garde le nom **Draw On Mesh**, **DOM**, dans tous les programmes. Les gestes ci-dessous
sont une seule proposition pour tout programme qui dessine les courbes d'un calque, comme un
outil ou comme un mode à lui. Chaque cas est un dialogue entre l'USER et le SYSTEM, au format Unified
Process. Les gestes qui font la même chose forment un seul cas : un pas les nomme reliés par **OU**.

## 2.1 Règles pour tous les cas

- **R1.** La molette et le bouton du milieu tournent, déplacent et zooment la vue dans tous les états,
  même pendant un geste.
- **R2.** Les touches des courbes (G, R, S, E, F, V, X, Ctrl X, Y, A, P…) marchent quel que soit
  l'outil allumé ; aucune touche des courbes ne retombe sur l'objet. Un outil n'a pas de touche à lui :
  seuls un appui ou un clic gauche nus sont à l'outil allumé ; avec une touche tenue (Shift, Ctrl,
  Alt), c'est une touche des courbes, dans tout outil. Les réglages d'un outil sont dans son en-tête.
  Une exception, comme en Sculpt Mode : dans *Draw Curve* et *Pull to Hard Edges*, F règle le rayon du
  cercle autour de la souris, celui de l'accroche ou de la brosse ; la souris éloignée de son centre le
  dimensionne, son rayon écrit dedans, un clic le garde, Échap le remet.
- **R3.** Tout se passe sur la surface telle que le viewport la montre ; un endroit hors du modèle est
  refusé ou sauté.
- **R4.** Échap OU le bouton droit annule tout geste et remet tout en place, en retirant ce qu'il a
  créé. Pendant un geste, la barre d'état montre ses touches.
- **R5.** Avant un clic, l'outil allume ce qu'il prendrait et écrit son mot à côté de la souris
  (« Delete », « Add Point », « Pin »…). Un clic agit au relâché, donc un appui glissé ailleurs
  renonce.
- **R6.** Un geste qui ne fait rien dit pourquoi, dans la barre d'état.
- **R7.** Un point, une poignée ou une ligne se prend à moins de 12 pixels de la souris.
- **R8.** Ce qu'un geste crée devient la sélection.
- **R9.** Aucun geste n'attend un second clic.
- **R10.** Un geste est un pas d'annulation, nommé d'après lui ; un changement de sélection est un pas.
- **R11.** Une courbe qui ne peut pas être posée là où un geste la met reste là où elle a pu l'être en
  dernier, et le SYSTEM le dit (R6).
- **R12.** Les outils agissent sur une sorte de chose à la fois, comme Vertex, Edge et Face du mode
  Édition : **Points**, **Curves** ou **Pins**, choisis dans l'en-tête OU avec 1, 2, 3, *Points* par
  défaut. Un clic, un lasso et Select All prennent des points de contrôle (*Points*), des courbes
  entières (*Curves* : un point ou la ligne cliqués, une courbe que le lasso touche) ou seulement des
  points épinglés (*Pins*). La colonne montre toujours *Select* et *Draw*, puis les outils de la
  sorte choisie (2.2) ; un outil que la nouvelle sorte ne montre pas laisse place à *Select*. Changer
  de sorte garde la sélection ; les touches des courbes marchent dans chaque sorte, sur ce qui est
  sélectionné (R2). Les clics des autres outils restent sur ce qu'ils pressent. Un glisser
  sélectionne ce qu'il déforme, sauf s'il l'est déjà, comme le tweak de Blender : la courbe entière
  pour sa ligne, pour *Slide* et en *Curves*, sinon le point pressé.
- **M4.** Un bout amené à moins des 12 pixels de R7 de la coupe s'y pose et y est épinglé (M3) ; un
  lasso autour d'un point et d'un bout de la coupe épingle le point sur la coupe.

## 2.2 Outils

Les outils, dans cet ordre, groupés par ce sur quoi ils agissent : **Select** (par défaut, allumé
chaque fois qu'on prend les outils) ; les courbes : **Draw**, **Edit Curve**, **Ring**, **Slide**,
**Simplify**, **Delete Curve** ; les points : **Add Point**, **Extrude**, **Delete Point** ; les
pins : **Pin**, **Split**. La colonne montre *Select* et *Draw*, puis les outils des courbes, des
points ou des pins, selon la sorte choisie dans l'en-tête (R12). *Select* porte les gestes des courbes qui n'ont pas
d'outil à eux : un clic sélectionne, un glisser déplace ce qu'il presse, un glisser depuis le vide
trace un lasso, et toutes les touches des courbes marchent (R2). Chaque outil montre ses réglages dans
l'en-tête ; l'en-tête de *Select* porte aussi les boutons dont un stylet a
besoin à la place des touches (Set, Extend, Subtract ; Move, Rotate, Scale ; les menus Select et
Curve ; Mirror X, Y, Z).

## 2.3 Retours visuels

| Ce que le SYSTEM montre | Quand | Cas, règle |
|---|---|---|
| Les courbes sur le maillage, le calque actif en couleur, les autres estompés ; les calques cachés pas dessinés | toujours | DOM-01, DOM-23 |
| Les poignées d'un point sélectionné | un point sélectionné | DOM-06 |
| Une courbe sélectionnée entière : une large bande de la couleur de sélection sous sa ligne, plus claire pour l'active | une courbe entière sélectionnée | DOM-25, R12 |
| Aucun nombre sur les courbes (les arêtes autour d'une courbe sont comptées dans la liste des courbes) | toujours | — |
| Un anneau sur chaque point épinglé, aussi sur un point sélectionné | toujours | DOM-21 |
| Un point pâle sur un pin mou | deux courbes se croisent là où aucun pin dur ne les tient | DOM-18, P4 |
| Ce qu'un clic prendrait, allumé, et son mot à côté de la souris | avant un clic | R5 |
| Un anneau à chaque endroit où un trait se connectera, avec « Pin », « Fuse » ou « Mirror » ; à son départ, « Close » | pendant un trait | DOM-03, DOM-24 |
| Le rayon d'accroche autour de la souris | un trait tenu sur une arête vive | DOM-04 |
| Le cercle de la brosse autour de la souris | dans *Pull* | DOM-26 |
| La courbe fermée que ferait une ceinture, ou pourquoi il n'y en a pas | pendant *Ring* | DOM-05 |
| La coupe dans la couleur de l'axe, le côté dessiné teinté de cette couleur, et l'image de chaque courbe de l'autre côté du plan | miroir allumé ; la teinte tant que l'outil est actif | DOM-24 |
| Les touches du geste en cours | pendant un geste | R4 |
| Pourquoi un geste n'a rien fait, ou une courbe n'a pas pu être posée | après le geste | R6, R11 |
| Combien de points sont perdus avec leurs faces | après un changement du maillage | DOM-22 |
| Un outil grisé, avec la raison | l'objet actif n'est pas un maillage | DOM-01 |

## 2.4 Index

| Id | Cas | Gestes |
|---|---|---|
| DOM-01 | Commencer à dessiner sur un maillage | outil OU mode |
| DOM-02 | Choisir un outil | barre d'outils OU Shift Space ; retour : outil allumé OU Échap |
| DOM-03 | Dessiner une courbe | Draw, glisser |
| DOM-04 | Tenir un trait sur une arête vive | en-tête de *Draw* |
| DOM-05 | Ceinturer un membre | Ring, glisser |
| DOM-06 | Sélectionner | clic ; Shift+clic ; clic sur la ligne OU L ; Ctrl L ; A, Alt A, Ctrl I |
| DOM-07 | Sélectionner au lasso | glisser depuis le vide |
| DOM-08 | Déplacer, tourner, mettre à l'échelle la sélection | glisser un point OU G ; R ; S |
| DOM-09 | Remodeler un segment | glisser une poignée OU la ligne |
| DOM-10 | Faire glisser une courbe | Slide, glisser |
| DOM-11 | Choisir le type des poignées | V |
| DOM-12 | Insérer un point | Alt+clic OU clic dans Add Point |
| DOM-13 | Extruder | Ctrl+clic OU E puis clic OU toucher dans Extrude |
| DOM-14 | Joindre, fermer | F OU Ctrl P ; fermer : F OU Alt C |
| DOM-15 | Supprimer, dissoudre | X OU Suppr ; Ctrl X ; clic dans Delete Point ; clic dans Delete Curve |
| DOM-16 | Simplifier une courbe | Simplify, clic |
| DOM-17 | Épingler en glissant un point | Pin, glisser |
| DOM-18 | Épingler un croisement | Alt+clic OU lasso autour |
| DOM-19 | Épingler au lasso | P OU glisser depuis le vide dans Pin |
| DOM-20 | Désépingler, séparer | Y OU clic dans Split ; désépingler seulement : Alt P |
| DOM-21 | Glisser un point épinglé | comme DOM-08 |
| DOM-22 | Les courbes suivent le maillage | (système) |
| DOM-23 | Gérer les Curve Layers | Propriétés |
| DOM-24 | Dessiner avec un miroir | en-tête *Mirror* X, Y, Z ; chaque geste coupé |
| DOM-25 | Choisir ce qu'on sélectionne | en-tête *Points*, *Curves*, *Pins* OU 1, 2, 3 |
| DOM-26 | Tirer des courbes sur les arêtes vives | Pull, glisser sur les courbes |

## 2.5 Clavier et stylet

Chaque action avec son geste au clavier (une touche, ou un clic avec une touche tenue) et au stylet
seul (un outil de la barre d'outils ou un bouton de l'en-tête, puis un toucher ou un glisser ; aucune
touche tenue). « En-tête » est celui de *Select* (2.2).

| Action | Clavier | Stylet | Cas |
|---|---|---|---|
| Choisir un outil | Shift Space | toucher la barre d'outils | DOM-02 |
| Agir sur des points, des courbes, des pins | 1, 2, 3 | en-tête *Points*, *Curves*, *Pins* | DOM-25 |
| Dessiner une courbe | — (Ctrl+clic depuis un point, E) | *Draw*, glisser | DOM-03 |
| Garder un trait sur une arête vive | — | en-tête de *Draw* | DOM-04 |
| Régler le rayon du snap | — | en-tête de *Draw* | DOM-04 |
| Entourer un membre | — | *Ring*, glisser | DOM-05 |
| Sélectionner un point ; une courbe entière | clic ; clic sur sa ligne | toucher ; toucher sa ligne | DOM-06 |
| Ajouter à, retirer de la sélection | Shift+clic | en-tête *Extend*, *Subtract*, puis toucher | DOM-06 |
| Tout sélectionner ; rien | A ; Alt A, clic dans le vide | menu *Select* de l'en-tête : All ; None, toucher le vide | DOM-06 |
| Sélection liée, inverser | L, Shift L, Ctrl L, Ctrl I | menu *Select* de l'en-tête : Linked, Invert | DOM-06 |
| Sélectionner au lasso ; ajouter ; retirer | glisser depuis le vide ; Shift ; Ctrl | glisser depuis le vide ; en-tête *Extend* ; *Subtract* | DOM-07 |
| Déplacer | glisser un point ; G | glisser un point | DOM-08 |
| Tourner, mettre à l'échelle | R, S | en-tête *Rotate*, *Scale* ; un toucher valide | DOM-08 |
| Courber un segment, une poignée | glisser la ligne, une poignée | *Edit Curve*, glisser | DOM-09 |
| Snap to Hard Edges | Ctrl tenu pendant le glisser l'inverse | en-tête d'*Edit Curve* | DOM-08 |
| Rayon de l'accroche, de la brosse | F, puis la souris ; un clic le garde | en-tête de *Draw Curve*, de *Pull* | R2 |
| Faire glisser une courbe | — | *Slide*, glisser | DOM-10 |
| Tirer des courbes sur les arêtes vives | — | *Pull*, glisser | DOM-26 |
| Type de poignée | V | en-tête : *Handle Type* | DOM-11 |
| Insérer un point | Alt+clic | *Add Point*, toucher | DOM-12 |
| Extruder depuis un point | Ctrl+clic ; E | *Extrude*, toucher un point, puis toucher plus loin | DOM-13 |
| Joindre deux courbes ; en fermer une | F, Ctrl P ; Alt C | *Pin*, glisser un bout sur l'autre ; menu *Curve* de l'en-tête : Toggle Cyclic | DOM-14 |
| Supprimer des points (couper la courbe) | X, Suppr | *Delete Point* réglé sur *Delete*, toucher | DOM-15 |
| Dissoudre des points (garder la ligne) | Ctrl X | *Delete Point* réglé sur *Dissolve*, toucher | DOM-15 |
| Supprimer une courbe | — (tous ses points, X) | *Delete Curve*, toucher | DOM-15 |
| Simplifier une courbe | — | *Simplify*, toucher | DOM-16 |
| Épingler deux points, un point sur une courbe | P (lasso) ; Alt+clic sur un croisement | *Pin*, glisser sur un point ou une courbe ; lasso | DOM-17 à DOM-19 |
| Désépingler | Alt P ; Y sur un point épinglé | *Split*, toucher un point épinglé ; menu *Curve* : Unpin | DOM-20 |
| Séparer une courbe en deux à un point | Y | *Split*, toucher un point ; menu *Curve* : Split | DOM-20 |
| Miroir | en-tête *Mirror* X, Y, Z | en-tête *Mirror* | DOM-24 |
| Annuler un geste | Échap, bouton droit | bouton latéral du stylet (bouton droit) | R4 |

## 2.6 Cas d'utilisation

### DOM-01 · Commencer à dessiner sur un maillage

1. USER rend un maillage actif et prend l'outil OU le mode *Draw On Mesh*.
2. SYSTEM dessine les courbes du maillage par-dessus, le calque actif en couleur, et allume l'outil
   *Select*.

- 1a. L'objet actif n'est pas un maillage : l'outil ou le mode est grisé, avec la raison.

### DOM-02 · Choisir un outil

1. USER clique un outil, OU le prend dans la liste qu'ouvre Shift Space.
2. SYSTEM l'allume et montre ses réglages dans l'en-tête.

- 1a. USER clique l'outil allumé, OU presse Échap hors d'un geste : SYSTEM revient à *Select*.

### DOM-03 · Dessiner une courbe

1. USER, dans *Draw*, appuie sur le modèle et glisse.
2. SYSTEM dessine le trait sur la surface ; le point qui trace suit la souris au bout d'une corde, qui
   ôte le tremblement de la main. Avant le relâcher, SYSTEM entoure chaque endroit où le trait se
   connectera (un croisement avec une autre courbe, un bout sur une courbe), avec le mot de la règle
   de connexion, « Pin » ou « Fuse » (R5, P3). Il en juge sous la souris, pas au point qui traîne au
   bout de la corde : le trait comme s'il allait jusqu'à la souris ; relâcher là mène le trait jusqu'à
   elle.
3. USER revient en arrière le long du trait : SYSTEM l'efface jusque-là.
4. USER relâche.
5. SYSTEM ajuste une courbe de Bézier au trait, la pose sur la surface, l'ajoute au calque actif (créé
   s'il n'y en a pas) et la sélectionne. Il épingle la nouvelle courbe à chaque croisement avec une
   autre courbe, et là où un bout s'arrête sur une courbe, l'y accroche et l'y épingle (P2).

- 1a. L'appui est hors du modèle : SYSTEM dit « Draw on the model ».
- 1b. L'appui est près d'un bout ouvert : SYSTEM reprend cette courbe à partir de là.
- 2a. Le trait revient près de son départ : SYSTEM entoure le départ d'un anneau, plein avec « Close »
  quand la souris est dessus ; un relâché là ferme la courbe.

### DOM-04 · Tenir un trait sur une arête vive

Alpha : l'accroche entasse des points et ralentit encore Blender, elle n'est donc montrée, avec
l'icône des fonctions expérimentales en rouge, que quand les Alpha le sont ; cachée, elle est
éteinte, dans Draw comme dans Edit.

1. USER, dans *Draw*, coche *Snap to Hard Edges* dans l'en-tête, et règle le rayon d'accroche.
2. SYSTEM tient le point qui trace sur l'arête vive la plus proche dans le rayon d'accroche, dessiné
   autour de la souris, et tourne au coin où deux arêtes vives se rejoignent.

- 2a. L'hôte trouve ses propres arêtes vives (openclare : sur les *Forms*) : SYSTEM tient à celles-là,
  et aux arêtes marquées vives et aux bords, à la place des plis du maillage.

### DOM-05 · Ceinturer un membre

1. USER, dans *Ring*, tire une ligne en travers d'un membre.
2. SYSTEM montre la courbe fermée que le plan de la vue découpe autour du membre, ou pourquoi il n'y
   en a pas.
3. USER relâche : SYSTEM ajoute cette courbe, fermée.

### DOM-06 · Sélectionner

1. USER clique un point : SYSTEM le sélectionne seul et montre ses poignées.
2. USER fait Shift+clic sur un autre : SYSTEM l'ajoute, ou le retire s'il était sélectionné.

- 1a. USER clique la ligne d'une courbe, OU la pointe et presse L : SYSTEM sélectionne tous les points
  de cette courbe (un clic : seuls ; L : ajoutés à la sélection).
- 1b. USER fait Shift+clic sur la ligne, OU la pointe et presse Shift+L : SYSTEM fait entrer ou sortir
  les points de cette courbe de la sélection.
- 1c. USER presse Ctrl L : SYSTEM sélectionne tous les points des courbes qui portent un point
  sélectionné.
- 1d. USER clique dans le vide, OU presse Alt A : SYSTEM ne sélectionne rien.
- 1e. A sélectionne tout, Ctrl I inverse.
- 1f. Au stylet, sans touche tenue : les boutons **Set**, **Extend**, **Subtract** de l'en-tête (ceux
  des outils de sélection de Blender) disent ce que font un toucher et un lasso : une nouvelle
  sélection, ajoutée, retirée ; Shift et Ctrl tenus ajoutent et retirent toujours. Le menu **Select**
  de l'en-tête a All, None, Invert et Linked (Ctrl L).

### DOM-07 · Sélectionner au lasso

1. USER, dans *Select*, appuie dans le vide et trace un lasso.
2. SYSTEM sélectionne les points dedans (Shift : ajoute ; Ctrl : retire ; au stylet, Extend et
   Subtract de l'en-tête, DOM-06 1f).

### DOM-08 · Déplacer, tourner, mettre à l'échelle la sélection

1. USER, dans *Select* OU *Edit Curve*, glisse un point, OU presse G.
2. SYSTEM déplace les points sélectionnés avec la souris (un point glissé est d'abord sélectionné s'il
   ne l'était pas), chacun posé sur la surface sous sa nouvelle place à l'écran, chaque courbe
   reposée ; les pins sont imposés (DOM-21).
3. USER relâche le glisser, OU clique, OU presse Entrée OU Espace : SYSTEM garde le résultat.

- 1a. USER presse R OU S : SYSTEM tourne OU met à l'échelle la sélection autour de son milieu à
  l'écran ; avec un seul point, ses poignées.
- 1b. Au stylet : USER touche **Move**, **Rotate** OU **Scale** dans l'en-tête : SYSTEM lance G, R OU
  S sur la sélection ; le stylet la bouge, un toucher la garde, le bouton latéral (le droit) la remet.
- 2a. Snap to Hard Edges allumé (dans l'en-tête, Ctrl tenu l'inverse) : un point glissé tombe sur
  l'arête vive près de la souris, les arêtes vives de DOM-04.

### DOM-09 · Remodeler un segment

1. USER, dans *Edit Curve*, glisse le bout d'une poignée d'un point sélectionné, OU glisse la ligne
   entre deux points.
2. SYSTEM courbe le segment : une poignée finit sous la souris sur le modèle et tourne la courbe en son
   point ; une ligne se courbe en passant par la souris.

- 2a. Une poignée glissée : une poignée Automatic devient Aligned, une Vector devient Free ; l'autre
  poignée reste dans l'axe sauf si Alt est tenu ou si le point est un coin.

### DOM-10 · Faire glisser une courbe

1. USER, dans *Slide*, glisse une courbe : SYSTEM déplace toute la courbe le long de la surface ;
   autour d'un membre, le long du membre seulement.

### DOM-11 · Choisir le type des poignées

1. USER presse V.
2. SYSTEM propose *Automatic*, *Vector*, *Aligned*, *Free*.
3. USER en choisit un : SYSTEM règle les deux poignées de chaque point sélectionné.

### DOM-12 · Insérer un point

1. USER fait Alt+clic sur une ligne (dans tout outil), OU la clique dans *Add Point*.
2. SYSTEM pose un point sur la courbe à cet endroit, en gardant sa forme, et le sélectionne. Ce qui
   était sélectionné avant ne compte pas.

- 1a. Le clic est sur un croisement de deux courbes : DOM-18.

### DOM-13 · Extruder

1. USER sélectionne des points, puis fait Ctrl+clic sur le modèle, OU presse E puis clique.
2. SYSTEM extrude comme *Extrude to Cursor or Add* et *Extrude* de Blender : chaque bout sélectionné
   prolonge sa courbe d'un point ; depuis chaque point intérieur sélectionné part une nouvelle courbe,
   son premier point épinglé à ce point. Avec E, les nouveaux points suivent la souris jusqu'au clic.
3. SYSTEM sélectionne les nouveaux points, en un pas « Extrude ».

- 1a. Rien de sélectionné, Ctrl+clic : SYSTEM crée un point seul, une nouvelle courbe à poursuivre.
- 1b. Le nouveau point tombe sur la ligne d'une autre courbe (à moins de 12 pixels, R7) : un point est
  posé sur cette courbe là et les deux sont épinglés (P2) ; sur un croisement, sur la ligne la plus
  proche.
- 1c. Le nouveau point tombe sur un point (à moins de 12 pixels, R7) : les deux se connectent selon P3
  (deux bouts fusionnent, un bout et un point intérieur s'épinglent).
- 1d. Au stylet, dans *Extrude* (l'outil *Extrude to Cursor* de Blender) : toucher un point non
  sélectionné le sélectionne seul ; tout autre toucher est un Ctrl+clic (1, 1a), le nouveau point
  sélectionné, si bien que toucher après toucher la courbe continue. À côté de la souris, SYSTEM écrit
  « Choose », « Extrude » ou « New Point » (R5).

### DOM-14 · Joindre, fermer

1. USER sélectionne un point A d'une courbe et un point B d'une autre, et presse F OU Ctrl P.
2. SYSTEM complète la courbe de A d'un nouveau point à la place de B : depuis un bout, la courbe se
   prolonge jusqu'à lui ; depuis un point intérieur, une nouvelle courbe va de A jusqu'à lui, épinglée
   à A. Aucun point n'est fusionné ni déplacé.
3. SYSTEM épingle le nouveau point avec B (P1).

- 1a. Seul B est un bout : SYSTEM complète plutôt la courbe de B vers A, et épingle le nouveau point
  avec A.
- 1b. USER sélectionne les deux bouts d'une courbe et presse F, OU sélectionne un point d'une courbe
  ouverte et presse Alt C OU prend *Toggle Cyclic* dans le menu **Curve** de l'en-tête (au stylet) :
  SYSTEM la ferme (Toggle Cyclic de Blender). Alt C sur une courbe fermée l'ouvre entre son dernier
  point et son premier. Le menu **Curve** a aussi Split, Unpin, Dissolve et Delete, pour le stylet.
- 1c. Deux points d'une même courbe, pas ses bouts : SYSTEM refuse (P1).
- 1d. Plus de deux points : SYSTEM les épingle comme le ferait un lasso (DOM-19, 2).
- 1e. A et B sont deux bouts : SYSTEM fusionne les deux courbes en une seule, un segment de A à B ;
  aucun pin.
- 1f. F marche dans tous les outils (R2), sur les points sélectionnés, sauf dans *Draw Curve* et *Pull to Hard
  Edges*, où il règle le rayon du cercle autour de la souris (R2) ; Ctrl P y joint.

### DOM-15 · Supprimer, dissoudre

Comme les courbes et les maillages de Blender : supprimer retire un point avec ses segments, dissoudre
retire le point et garde la ligne.

1. USER presse X OU Suppr.
2. SYSTEM retire les points sélectionnés et les segments de part et d'autre de chacun : une courbe
   ouverte est coupée là en morceaux, une courbe fermée s'ouvre là ; un morceau laissé sous deux
   points part. Chaque morceau est une courbe à part, le premier gardant la place de la courbe dans
   son calque ; les pins des points restants restent sur eux, ceux des points retirés partent avec
   eux.

- 1a. USER clique une courbe dans *Delete Curve* : SYSTEM retire cette courbe.
- 1b. Plus d'une courbe à la fois (un calque, *Clear*) : SYSTEM demande d'abord.
- 1c. USER presse Ctrl X : SYSTEM dissout les points sélectionnés : chacun part, et la courbe se
  referme entre les points restants de part et d'autre, dont les poignées gardent leur direction et
  prennent les longueurs qui laissent la ligne où elle était (Dissolve Vertices de Blender). Un bout
  dissous est coupé. Une courbe laissée sous deux points part ; les pins des points dissous partent
  avec eux.
- 1d. Au stylet, sans clavier : USER, dans *Delete Point*, clique un point. SYSTEM le dissout (1c), OU
  le supprime (2) quand l'en-tête de l'outil dit *Delete* au lieu de *Dissolve*, le réglage par
  défaut. Avant le clic, l'outil écrit « Dissolve » ou « Delete » à côté de la souris (R5).
- 1e. X, Suppr et Ctrl X marchent dans tous les outils (R2).

### DOM-16 · Simplifier une courbe

1. USER, dans *Simplify*, clique une courbe : SYSTEM l'ajuste de nouveau avec moins de points ; chaque
   clic en retire d'autres, jusqu'à ce qu'aucun ne puisse partir.

### DOM-17 · Épingler en glissant un point

1. USER, dans *Pin*, glisse un point et le lâche sur un point d'une autre courbe.
2. SYSTEM déplace le point là et épingle les deux.

- 1a. Sur une courbe : SYSTEM y pose un point à cet endroit et épingle les deux (P2).
- 1b. Un bout sur un bout : SYSTEM les fusionne (P3).
- 1c. Un appui loin de tout point : DOM-19.

### DOM-18 · Épingler un croisement

1. USER fait Alt+clic là où deux courbes se croisent, OU trace un lasso autour du croisement (DOM-19).
2. SYSTEM pose un point sur chaque courbe là, les épingle et les sélectionne.

- 1a. Le croisement est un pin mou (P4), dessiné en point pâle : il devient dur.

### DOM-19 · Épingler au lasso

1. USER presse P, OU appuie dans le vide dans *Pin*, et trace un lasso.
2. SYSTEM prend les points dedans et les courbes dont la ligne le traverse, pose un point sur chaque
   courbe prise, les déplace tous à leur milieu et les connecte (P5).

- 2a. Aucun point dedans, des courbes qui se croisent dedans : DOM-18.
- 2b. Deux bouts seuls : SYSTEM les fusionne (P3).
- 2c. Deux points ou plus d'une même courbe dedans : SYSTEM garde celui qui est le plus près du milieu
  des points pris et laisse les autres (P1) ; s'il reste moins de deux points, il ne fait rien et dit
  pourquoi (R6).

### DOM-20 · Désépingler, séparer

Y détache, comme Split (Y) de Blender : un point des courbes où il est épinglé, ou une courbe
d'elle-même.

1. USER sélectionne des points et presse Y, OU, au stylet, clique un point dans *Split*.
2. SYSTEM sort chaque point épinglé de son pin (un pin laissé à un seul point part ; un pin de miroir
   part aussi) ; le point reste où il est.
3. SYSTEM sépare chaque courbe à chacun de ses points sélectionnés qui n'était pas épinglé et n'est
   pas un bout : deux courbes, chacune finissant à cet endroit, la seconde avec un point à elle. Une
   courbe fermée s'ouvre là. Rien n'est retiré, la ligne reste où elle était ; les pins des autres
   points restent.

- 1a. USER presse Alt P : SYSTEM désépingle seulement (2), sans jamais séparer.
- 1b. Avant un clic dans *Split*, l'outil écrit « Unpin » ou « Split » à côté du point sous la souris
  (R5) ; sur un bout non épinglé, rien : SYSTEM dit pourquoi (R6).
- 1c. Y marche dans tous les outils (R2).

### DOM-21 · Glisser un point épinglé

1. USER déplace un point épinglé (DOM-08).
2. SYSTEM déplace avec lui les autres points de son pin, chaque courbe reposée.

Les pins sont dessinés en anneau, aussi sur un point sélectionné.

### DOM-22 · Les courbes suivent le maillage

1. USER sculpte OU édite le maillage.
2. SYSTEM, une fois le changement fini, emporte chaque point avec son triangle (faces inchangées) ou le
   réarrime à l'endroit le plus proche (faces changées), puis impose les pins (1.4).

- 2a. Des faces supprimées sous des courbes : SYSTEM coupe les courbes là (1.4) et dit combien de
  points sont partis, dans la barre d'état.

### DOM-23 · Gérer les Curve Layers

1. USER, dans les Propriétés, ajoute (+), retire (−, après avoir demandé s'il porte des courbes),
   renomme (double clic), cache (œil) OU rend actif (clic) un Curve Layer.
2. SYSTEM dessine le calque actif en couleur, les autres estompés ; les calques cachés ne sont pas
   dessinés et aucun outil ne les prend.

Les réglages dont un programme a besoin par courbe lui appartiennent et sortent de cette proposition.

### DOM-24 · Dessiner avec un miroir

1. USER allume le miroir : X, Y ou Z dans l'en-tête de l'outil ; le même bouton une seconde fois
   l'éteint.
2. SYSTEM dessine la coupe sur le maillage dans la couleur de l'axe, teinte le côté dessiné de cette
   couleur, le nomme dans l'en-tête, *Draw +X* ou *Draw -X*, et dessine l'image de chaque courbe de
   l'autre côté du plan (M1).
3. USER dessine, édite et épingle comme dans DOM-03 à DOM-21.
4. SYSTEM coupe chaque geste à la coupe (M2) et épingle sur la coupe ce qui l'atteint (M3, M4) :

| Geste | À la coupe |
|---|---|
| Draw (DOM-03) | un trait commencé du côté des images part là où la souris arrive du côté dessiné, sur la coupe, son départ y est épinglé ; lâché avant, il ne fait rien ; le trait s'arrête à la coupe : ses parties au-delà sont jetées, chaque partie restée du côté dessiné est une courbe ; un bout sur la coupe, ou lâché à moins de 12 pixels d'elle, y est épinglé. Avant le relâchement, le SYSTEM entoure l'endroit avec le mot « Mirror ». |
| Ceinture (DOM-05) | une ceinture que le plan coupe garde le côté dessiné : une courbe ouverte, ses deux bouts épinglés sur la coupe ; une ceinture toute du côté des images donne son image, du côté dessiné |
| Déplacer, tourner, mettre à l'échelle (DOM-08), remodeler (DOM-09), faire glisser (DOM-10) | un point emmené au-delà de la coupe s'arrête dessus et y est épinglé ; un point épinglé là glisse le long de la coupe |
| Extruder (DOM-13) | un nouveau point du côté des images est refusé ; un point à moins de 12 pixels de la coupe se pose dessus et y est épinglé |
| Joindre (DOM-14), pins (DOM-17 à DOM-19) | un pin qui tient un point sur la coupe y est tenu ; deux bouts sur la coupe fusionnés y restent |
| Glisser-déposer en *Pin* (DOM-17) | un point déposé sur la coupe s'y pose et y est épinglé |
| Lasso (DOM-19) | un point dedans avec un bout de la coupe va sur la coupe et y est épinglé |
| Désépingler (DOM-20) | le pin de miroir part aussi ; le point reste où il est |
| Les courbes suivent le maillage (DOM-22) | chaque point épinglé sur la coupe y est remis |

- 1a. Le miroir est éteint : les pins de miroir sont gardés, pas imposés, et tiennent de nouveau quand
  il est rallumé (M3).
- 1b. USER clique *Draw +X* : le côté dessiné est maintenant -X, teinté. Les courbes déjà dessinées
  sur +X y restent, avec leurs images.
- 4a. Une courbe faite avant le miroir traverse la coupe : le SYSTEM la laisse jusqu'à ce qu'un geste
  la prenne ; elle est alors coupée du côté qui en porte le plus.

### DOM-25 · Choisir ce qu'on sélectionne

1. USER clique *Curves* dans l'en-tête, OU presse 2.
2. SYSTEM l'allume, montre *Select*, *Draw* et les outils des courbes dans la colonne, et garde de la
   sélection les courbes qui portent un point sélectionné, entières, chacune dessinée sur une bande
   de la couleur de sélection.
3. USER clique un point ou la ligne d'une courbe, OU trace un lasso : SYSTEM sélectionne les courbes
   touchées, entières.

- 1a. *Points*, OU 1 : un clic et un lasso sélectionnent des points de contrôle (DOM-06, DOM-07).
- 1b. *Pins*, OU 3 : un clic et un lasso ne sélectionnent que des points épinglés ; les autres sont
  laissés ; la colonne montre *Select*, *Draw*, *Pin* et *Split*.
- 2a. L'outil allumé n'est pas dans la colonne de la nouvelle sorte : SYSTEM allume *Select*.

### DOM-26 · Tirer des courbes sur les arêtes vives

1. USER, dans *Pull*, règle *Radius* et *Strength* dans l'en-tête, et glisse sur des courbes.
2. SYSTEM dessine le cercle de la brosse autour de la souris ; à chaque touche, la partie de chaque
   courbe sous elle va vers l'arête vive la plus proche, celles de DOM-04, de *Strength* au centre et
   moins vers le bord ; une partie assez proche est posée sur l'arête ; là où deux arêtes se
   rejoignent, la courbe prend un coin.
3. USER relâche : SYSTEM garde les courbes, un pas d'annulation.

- 2a. Un point de contrôle hors du cercle, ou épinglé, ne bouge pas.
- 2b. Aucune arête vive dans le rayon : rien ne bouge.
- 3a. USER appuie sur Échap OU le bouton droit : SYSTEM remet les courbes comme elles étaient.

# Questions ouvertes

- **Q1.** Arrimer sur une face (indice du polygone, barycentrique sur quel triangle ?) ou sur un triangle
  de la triangulation (qui peut changer avec les positions pour les quads non plans) ? Ranger les trois
  indices de sommets du triangle garde l'arrimage indépendant de la triangulation.
- **Q2.** Maillage de surface original ou évalué ?
- **Q3.** Les pins en attributs de point (un pin par point) ou un domaine de pins ?
- **Q4.** Niveaux de subdivision : maillage de base ou niveau affiché ?
- **Q5.** Une implémentation partagée par toutes les données de courbe, ou un seul type de courbe
  d'abord ?
- **Q6.** Où vivent le graphe et les patchs : une fonction du cœur, les graphes procéduraux, ou des greffons
  seulement ?
- **Q7.** Un pin ne tient que des points (P2), donc un bout épinglé sur une courbe déplace un point de
  contrôle de cette courbe. Faut-il laisser plutôt un bout glisser le long de la courbe (un pin en T),
  comme un mode d'un pin ?

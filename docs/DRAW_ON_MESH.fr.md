# Draw on Mesh : une retopologie dessinée sur le modèle

*[English version](DRAW_ON_MESH.md)*

<p class="subtitle">L'étude de conception de décembre 2026 : des courbes qui se croisent sur le modèle font un graphe dont les régions sont des patchs remplis de quads, d'un remaillage entièrement automatique à une retopologie dessinée à la main.</p>

**État : étude, 3 décembre 2026. Le principe ci-dessous et toutes les décisions de la section 9 sont arrêtés (Marc) ;
la section 10 donne les jalons.** Les UV sont hors périmètre (openclare PRO).

*Les mots de cette date : les « loops » sont devenues les courbes d'un Mesh Overlay, ou calque
([MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md)) ; Draw on Mesh nomme l'outil qui les dessine. Cette traduction dit
« courbes » partout.*

**Principe (Marc, 3 décembre 2026) : le moteur reste, de 0 à 100.** La retopologie se fait sur un seul continuum.
Sans rien de dessiné, elle est entièrement automatique, comme openclare aujourd'hui. Plus l'artiste dessine (courbes,
croisements, patchs fermés), plus le moteur suit son intention. Avec tout dessiné, c'est une retopologie entièrement
manuelle, mais accélérée : les patchs fermés sont remplis par les remplisseurs Grid et Pattern. En tout point du
continuum, le moteur choisit les nombres de quads de tout le maillage, dessiné et non dessiné ensemble, et maille ce
qui n'est pas dessiné.

L'idée de Marc : les courbes sur la surface d'openclare (`openclare::surface`, [SURFACE_BEZIER.fr.md](SURFACE_BEZIER.fr.md)),
poussées jusqu'au bout, sont une retopologie dessinée sur le modèle. Des courbes qui se croisent font un graphe posé
sur le maillage source : ses croisements sont des sommets arrimés sur la surface (une face et des coordonnées
barycentriques, comme `SurfacePoint`), ses courbes sont des arêtes (des Bézier roulées), et les régions qu'elles
ferment sont des patchs remplis de quads. Le maillage en quads vit alors *sur* le maillage source, pas à côté : un
**maillage sur un maillage**.

Le domaine appelle ce graphe un *curve network on a surface* (réseau de courbes sur une surface) ou un
*surface-embedded graph*, et la partition grossière qu'il fait un *patch layout* (un *quad layout* quand chaque patch
a quatre côtés). Le nom du produit est **Draw on Mesh** (décision M1, Marc) : ce qui est gardé est un dessin, des
courbes sur le modèle (section 3), pas un maillage ; le maillage en quads est ce que produit le dessin. Il se construit
en deux couches (section 2 bis) : le découpage, commun à tous les usages, et un remplisseur choisi par patch.

## 1. Ce que donne la littérature

**Takayama, Panozzo, A. Sorkine-Hornung, O. Sorkine-Hornung, *Sketch-based generation and editing of quad meshes*,
SIGGRAPH 2013** ([article](https://la.disneyresearch.com/wp-content/uploads/Sketch-Based-Generation-and-Editing-of-Quad-Meshes-Paper.pdf)).
La référence de cette proposition. L'artiste esquisse des traits sur la source ; les traits et leurs croisements font
un réseau dont les faces sont des patchs ; chaque patch, de deux à six côtés, est rempli par un motif de quads choisi
parmi des motifs énumérés à la main, paramétré par le nombre d'arêtes sur chacun de ses côtés. Ces nombres sont la
prise de l'artiste sur la densité ; les singularités sont mises à l'intérieur des patchs par le motif, là où les
nombres l'exigent, et l'artiste peut les déplacer. Le maillage en quads est le résultat du réseau, donc éditer un
trait édite le maillage. Deux limites que nous reprenons comme questions : les motifs n'existent que jusqu'à six côtés,
et le réseau est le seul guide de l'artiste (pas de champ).

**Ses suites.** Takayama, Panozzo, Sorkine-Hornung, *Pattern-based quadrangulation for N-sided patches*, SGP 2014
([article](https://cims.nyu.edu/gcl/papers/pattern-based-quadrangulation.pdf)) : n'importe quel nombre de côtés,
n'importe quels nombres imposés, avec peu de singularités, à la place de la table faite à la main. Marcias, Takayama,
Pietroni, Panozzo, Sorkine-Hornung, Puppo, Cignoni, *Data-driven interactive quadrangulation*, SIGGRAPH 2015
([page](https://vcg.isti.cnr.it/Publications/2015/MTPPSPC15)) : les motifs sont appris sur des maillages d'artistes,
et un patch esquissé est rempli par le plus proche.

**Poser le découpage.** Campen et Kobbelt, *Dual strip weaving*, SIGGRAPH Asia 2014
([page](https://graphics.rwth-aachen.de/publication/03247)) : l'artiste dessine des boucles duales entières (des
bandes de quads) au lieu de bords de patchs, si bien que tout découpage dessiné est un quad layout valide par
construction. La leçon pour nous : dessiner librement des courbes primales fait des patchs qu'on ne peut pas remplir
(nombres impairs, cinq côtés aux mauvais nombres, anneaux), donc l'outil doit le dire pendant que l'artiste dessine.
Bessmeltsev, Wang, Sheffer, Singh, *Design-driven quadrangulation of closed 3D curves*, SIGGRAPH Asia 2012
([page](https://www.cs.ubc.ca/labs/imager/tr/2012/Quadrangulation)) : un cycle fermé de courbes est maillé en quads en
appariant ses segments en lignes de flux ; il n'a besoin d'aucune surface, ce qui en fait un remplisseur de secours
pour les patchs dont le motif est médiocre.

**Des découpages avec un champ.** Pietroni, Nuvoli, Alderighi, Cignoni, Tarini, *Reliable feature-line driven
quad-remeshing*, SIGGRAPH 2021 ([QuadWild](https://github.com/nicopietroni/quadwild)) : les lignes de caractère sont
des bords de patchs par construction, les patchs n'ont pas besoin d'avoir quatre côtés, et un programme en nombres
entiers choisit les nombres pour que chaque patch admette un remplissage en quads sans jonction en T. Lyon, Campen,
Kobbelt, *Quad layouts via constrained T-mesh quantization*, Eurographics 2021 : les longueurs entières d'un T-mesh
sous contraintes, le problème que résout le M6 d'openclare. Ensemble, ils disent comment se rencontrent un réseau
dessiné et le moteur global (section 5).

**Des courbes sur un maillage, de façon robuste.** Sharp, Soliman, Crane, *Navigating intrinsic triangulations* (2019)
et Gillespie, Sharp, Crane, *Integer coordinates for intrinsic geometry processing* (2021,
[arXiv](https://arxiv.org/abs/2106.00220)) : une courbe sur un maillage de triangles se garde exactement par le nombre
de fois où elle croise chaque arête, et dans quel ordre. C'est la moitié combinatoire de ce dont a besoin la section 4.
Mancinelli et al., b/Surf (2022), est déjà la référence du modèle de courbe.

**Dans Blender.** Le bloc de données Curves (les cheveux) est attaché à un maillage : un objet `surface`, un nom de
carte UV, et une `surface_uv_coordinate` par courbe
([manuel](https://www.blender.org/manual/en/modeling/geometry_nodes/hair/utility/attach_hair_curves_to_surface.html)) ;
quand les UV changent, il faut attacher les courbes de nouveau. Le modificateur Surface Deform lie les sommets d'un
maillage aux faces d'un autre. Aucun des deux ne porte des arêtes *sur* la surface.

## 2. Où en est openclare

Trois pièces existent, et Draw on Mesh les réunit.

- **Les courbes sur la surface** (`openclare::surface`, greffon 0.38.0) : des contrôles arrimés par une face et des
  coordonnées barycentriques, des segments roulés à travers les triangles, `exp`, `log`, `lay`, `reanchor`. Une
  courbe est une liste de contrôles ; les courbes ne gardent pas encore leur face (S2).
- **Les courbes comme contraintes** (`Guides::curves`, imprimées par `preprocess::imprint` comme arêtes vives du
  maillage de travail) : le moteur global fait déjà une ligne d'arêtes le long de chaque courbe.
- **Un T-mesh et sa quantification** (`tmesh`, M5 ; `quantization`, M6) : des nœuds, des arcs, des patchs, et une
  longueur entière par arc, égale sur les côtés opposés de chaque rectangle. Les murs (`tmesh/walls.rs`) sont des
  coupes présentes avant la course : les bords, les arêtes vives, les courbes guides.

Ce qui manque, c'est le graphe : les courbes sont aujourd'hui des lignes indépendantes, leurs croisements ne sont pas
des nœuds, et rien ne connaît les régions qu'elles ferment.

## 2 bis. Deux couches

Marc, 3 décembre 2026 : le dessin sur le maillage est la base commune qui ouvre la porte à tous les usages, et chaque
patch peut avoir son propre algorithme. La proposition a donc deux couches, et seule la première est figée :

1. **Le découpage**, une donnée commune : des courbes, et rien d'autre (section 3) ; nœuds, arêtes et patchs en sont
   dérivés. Il ne sait rien des quads. Tous les outils le lisent et l'écrivent : les outils de dessin, le moteur,
   Blade, un futur type de données de Blender (section 7), des usages qui ne sont pas du tout de la retopologie
   (décalques, découpes, régions pour des masques de sculpture ou des matériaux).
2. **Les remplisseurs**, interchangeables par patch : chaque patch nomme le remplisseur qui le maille (section 5). Un
   remplisseur reçoit le patch et les nombres sur ses côtés, et rend des quads dont les sommets du bord sont ceux que
   fixent les nombres. Comme chaque remplisseur respecte les mêmes nombres sur une arête commune, des patchs remplis
   par des remplisseurs différents se rejoignent quand même arête contre arête : un seul maillage conforme.

Une retopologie entière est alors un découpage plus un remplisseur par patch, avec un défaut pour les patchs que
l'artiste n'a pas réglés.

## 3. Le modèle : des courbes seulement

Marc, 3 décembre 2026 : le dessin est gardé comme des courbes, sur le modèle de Grease Pencil v3. Dans Blender 4.3 et
après, un dessin Grease Pencil est un `CurvesGeometry` : des points et des courbes, chaque domaine avec des attributs
génériques, réunis en calques. Le découpage est exactement cela, et rien de plus :

| Domaine | Attribut | Quoi |
|---|---|---|
| point | `position`, `handle_left`, `handle_right`, `handle_type_*` | les contrôles de Bézier, comme toute Curves (les poignées lues comme vecteurs tangents, SURFACE_BEZIER.md) |
| point | `surface_face` (int), `surface_bary` (float2) | l'arrimage du contrôle (C13 de Blade) |
| point | `count` (int, 0 = libre) | le nombre de quads de ce contrôle au contrôle suivant qui est un croisement, imposé quand il n'est pas 0 |
| courbe | `cyclic`, `locked`, `sharp`, `seam`, `crease` | comme les courbes aujourd'hui |
| courbe | `filler` (enum) | sur une *étiquette* : une courbe d'un seul point posée dans un patch, qui nomme le remplisseur du patch qui la contient |
| calque | nom, visibilité, `filler` par défaut | une retopologie ; plusieurs calques sont plusieurs retopologies de la même source |

**Tout le reste est dérivé, à la volée** : les croisements et les jonctions (les nœuds), les tronçons entre eux (les
arêtes), les régions qu'ils ferment (les patchs, avec leur genre et leurs côtés), recalculés après chaque changement
par la section 4. Rien de dérivé n'est gardé, donc rien de dérivé ne peut devenir périmé, et aucun schéma
d'identifiants n'est nécessaire : un réglage vit sur la courbe ou le point qu'il concerne. Un nombre imposé se trouve
sur un contrôle au croisement (l'outil en ajoute un quand l'artiste impose un nombre) ; le remplisseur d'un patch se
trouve sur son étiquette, qui est arrimée comme n'importe quel point et suit donc la sculpture.

- **Les côtés.** Les côtés d'un patch sont les morceaux de son bord entre des *coins* : des nœuds où le bord tourne de
  plus d'un seuil, ou que l'artiste a marqués. Une jonction en T sur un morceau droit n'est pas un coin. C'est ainsi
  que Takayama compte les côtés, et ainsi qu'un croisement de trois traits reste un patch à quatre côtés.
- **Les nombres** sont par arête. Le nombre d'un trait est la somme le long de lui, ce que règle l'artiste quand il
  demande « huit quads autour de l'œil ».
- **Blade et le moteur** lisent les mêmes courbes : les Curve Sets de Blade sont ce modèle sans les attributs de
  nombre et de remplisseur ; le moteur lit les courbes et dérive le graphe lui-même.
- **Dans le greffon**, les courbes (`mesh.openclare_loops`) gagnent `surface_face`, `surface_bary`, `count` et les
  étiquettes ; les passer plus tard dans un vrai objet Curves ou Grease Pencil change le contenant, pas le modèle.

Le graphe dérivé, en Rust, pour le code qui en a besoin :

```rust
// openclare::surface::network (proposed), computed from the curves, never stored
pub struct Node  { pub at: SurfacePoint, pub kind: NodeKind }     // crossing, junction, end, border
pub struct Edge  { pub curve: u32, pub span: [f64; 2], pub nodes: [u32; 2], pub count: Option<u32> }
pub struct Patch { pub boundary: Vec<HalfEdge>, pub kind: PatchKind, pub filler: Filler }
pub enum PatchKind { Disk { sides: u8 }, Annulus, Other { genus: u32, holes: u32 }, Open }
```

## 3 bis. Les pins : des courbes tenues sur des courbes

Marc, 4 décembre 2026 : le modèle de Grease Pencil v3 n'a aucun moyen de tenir une courbe sur une autre. Un bout posé
sur une courbe, ou deux courbes qui se croisent, ne le sont que par la géométrie : bougez la deuxième courbe et le bout
reste en arrière, ou le croisement s'en va. Le dessin ajoute une seule chose aux courbes : **les pins**. Marc nomme
tout le modèle **GP3.1** (renommé **DOM**, Draw On Mesh, le 5 décembre 2026) : les courbes de Grease Pencil v3,
arrimées sur la surface par une face et des coordonnées barycentriques, et tenues les unes sur les autres par des pins.

| Champ | Quoi |
|---|---|
| `id` (attribut de point, int) | un numéro par point, unique dans le calque et jamais réutilisé, pour qu'un pin survive aux points ajoutés ou retirés avant lui |
| `kind` du pin | **T** : un bout de la courbe A repose sur la courbe B ; **X** : les courbes A et B se croisent en un point qu'elles partagent |
| `a` du pin | l'id du point de A : son bout (T) ou son point au croisement (X) |
| `b` du pin | T : l'id du point de contrôle qui commence le segment de B, et le paramètre `s` le long de ce segment : la part de la longueur du segment posée sur la surface (de 0 à 1, `Surface::at` et `Surface::along`), pas le paramètre de Bézier ; X : l'id du point de B au croisement |

- **T.** Le bout de A est posé en B(segment, `s`), sur le segment roulé de B. Quand B bouge ou est remodelée, le bout
  de A suit et A est posée de nouveau ; glisser le bout de A fait glisser `s` le long de B.
- **X.** Épingler un croisement donne à chaque courbe un point de contrôle à cet endroit ; le pin relie les deux.
  Glisser l'un glisse l'autre, si bien que les courbes continuent de se croiser là.
- **Pas de position dans un pin.** Les points qu'il relie sont arrimés sur la surface comme tous les autres (une face
  et des coordonnées barycentriques) ; le pin dit seulement lesquels sont tenus ensemble. Après un changement de
  topologie, les points sont retrouvés (section 6), puis les pins imposés de nouveau (un bout T remis sur B).
- **Les bouts perdus.** Un pin part avec n'importe quel point qu'il relie (sa face supprimée, le point retiré) ; quand
  B est supprimée, les pins T sur elle partent et A garde son bout là où il était.

Les pins rendent le graphe explicite : chaque pin est un nœud, sans tolérance d'aimantation. Les croisements trouvés
par la section 4 qui ne sont pas épinglés sont quand même des nœuds ; les outils épinglent ce que veut dire l'artiste
(un bout arrêté sur une courbe est épinglé au moment où il est dessiné, section 4, étape 3). Du graphe viennent les
patchs, et des patchs les remplisseurs et les masques.

## 4. Croisements et patchs pendant que l'artiste dessine

Les segments roulés donnent déjà, pour chaque trait, une polyligne dont chaque point connaît son triangle, et les
points où elle croise une arête du maillage (le tracé avance triangle par triangle). Le problème devient local et
exact :

1. **Ranger par triangle.** Chaque morceau de polyligne posé est coupé aux arêtes du maillage, si bien que chaque
   morceau se trouve dans un seul triangle, dans les coordonnées barycentriques de ce triangle. Les croisements entre
   traits ne se cherchent qu'entre morceaux du même triangle : une poignée au plus.
2. **Décider en coordonnées barycentriques, avec des prédicats exacts.** Deux morceaux dans un même triangle sont des
   segments 2D dans un repère commun ; savoir s'ils se croisent est un test d'orientation, fait exactement (les
   prédicats adaptatifs de Shewchuk, ou des rationnels), pas avec une tolérance de distance en 3D. Un croisement sur
   une arête du maillage elle-même se décide une seule fois, sur le paramètre d'arête partagé par les deux triangles.
   Le graphe est alors un arrangement plan par triangle, recollé le long des arêtes : cohérent par construction, quels
   que soient les flottants.
3. **Épingler ce qui est voulu, en espace écran.** Un bout qui s'arrête à quelques pixels d'un autre trait est épinglé
   dessus (un pin T, section 3 bis) ; à quelques pixels d'un nœud, il rejoint le nœud. Deux traits qui courent l'un le
   long de l'autre à moins de cette distance sont signalés, pas croisés cent fois. La tolérance est celle de l'artiste
   (des pixels au moment du dessin) ; ce qui est gardé est exact.
4. **Les faces par le système de rotation.** À chaque nœud, les arêtes sont ordonnées autour de lui dans le plan
   tangent de sa face ; marcher « arête suivante dans le sens horaire » donne chaque face du graphe. Chaque face est
   ensuite inondée sur les triangles qu'elle couvre, coupés le long des traits, et sa caractéristique d'Euler dit ce
   qu'elle est : un disque (un patch), un anneau (deux anneaux parallèles sur un membre : il lui faut un trait de plus
   en travers), quelque chose avec une anse, ou la partie de la surface qu'aucun trait ne ferme (`Open`).
5. **Seulement ce qui a bougé.** Un geste repose deux segments (S1) ; seuls les triangles que ces segments quittent ou
   dans lesquels ils entrent sont rangés de nouveau, et seules les faces qui les touchent sont parcourues de nouveau. Le
   coût d'un mouvement ne grandit pas avec le réseau.

La sonde de ce jalon a des réponses connues d'avance : trois grands cercles sur une sphère font huit patchs à trois
côtés ; les trois anneaux du milieu d'un cube font 24 patchs à quatre côtés ; un anneau autour du tube d'un tore fait
un anneau ; un trait qui s'arrête à un pixel d'un autre fait quand même une jonction.

## 5. Remplir les patchs

**Le contrat des remplisseurs.** Les nombres sont une propriété du découpage, pas d'un remplisseur : ils sont résolus
une seule fois pour tout le découpage (les nombres imposés gardés), chaque remplisseur ajoutant les conditions dont il a
besoin sur les nombres de son patch (une grille veut des côtés opposés égaux, un motif veut un total pair, le moteur
global accepte tout). Puis chaque remplisseur maille son patch seul :

```rust
pub trait Filler {
    fn name(&self) -> &'static str;
    /// The conditions this filler puts on the counts of a patch's sides (for the global solve).
    fn conditions(&self, patch: &PatchView) -> Vec<CountCondition>;
    /// The quads of the patch, its border vertices exactly those the counts give.
    fn fill(&self, patch: &PatchView, counts: &[u32], surface: &Surface) -> Result<PatchMesh>;
}
```

Les remplisseurs prévus, chacun un petit module : **Grid** (quatre côtés, une grille transfinie relâchée sur la
source), **Pattern** (Takayama 2013/2014, deux côtés ou plus), **Engine** (le champ d'openclare, le T-mesh et
l'extraction limités au patch, ou à plusieurs patchs à la fois), **Manual** (des quads que l'artiste place, gardés tels
quels), et plus tard **Curves** (Bessmeltsev 2012) ou **Learnt** (Marcias 2015). Un patch sans remplisseur réglé prend
le défaut (décision M3).

Les trois stratégies ci-dessous sont alors des façons d'utiliser les remplisseurs, pas trois produits. Le principe
tranche : C, puisque seule C garde le moteur en tout point du continuum (A le laisse tomber, B ignore les
remplisseurs).

**A. Chaque patch par un motif, comme Takayama.** Les nombres viennent d'abord : un petit programme en nombres entiers
sur les arêtes, qui minimise l'écart au carré entre chaque nombre et la longueur de l'arête divisée par la taille
demandée `h`, sous les contraintes qui rendent chaque patch remplissable (le nombre d'arêtes autour d'un disque maillé
en quads est pair ; un patch à quatre côtés sans singularité veut des nombres opposés égaux ; les motifs de Takayama
2014 donnent les conditions pour les autres nombres de côtés). Les nombres imposés sont des constantes. Puis chaque
patch est rempli par son motif, ses sommets intérieurs placés par une application harmonique du patch sur le motif et
relâchés sur la source, le bord tenu sur les traits. Interactif, local, exactement ce qui a été dessiné ; mais la
qualité est celle du découpage, et les parties non dessinées n'ont pas de maillage.

**B. Le réseau comme contraintes du moteur global.** Chaque trait est une courbe guide, comme les courbes aujourd'hui ;
le champ s'y aligne, le T-mesh les prend comme murs, la quantification choisit chaque nombre. Les meilleurs quads
qu'openclare sache faire, les singularités là où la forme les veut ; mais des secondes à des minutes sur une sculpture,
pas pendant le dessin, et le moteur peut ajouter des singularités dans un patch que l'artiste a fermé.

**C. Le réseau comme T-mesh partiel (tranché par le principe).** Un réseau dessiné *est* un T-mesh au sens de M5 : des
nœuds, des arcs, des patchs. Donc :

- les patchs que l'artiste a fermés et qui sont des disques de deux à six côtés sont remplis par des motifs, tout de
  suite, avec des nombres tirés d'une résolution locale rapide (A) : c'est l'aperçu pendant le dessin ;
- au remaillage, les arcs dessinés entrent dans M5 comme des murs aux nœuds fixes, le champ et la course remplissent
  le reste non dessiné, et M6 résout *tous* les nombres ensemble, dessinés et non dessinés, les nombres imposés fixés
  et un patch fermé n'ayant droit à aucune singularité de plus sauf si l'artiste l'a dit ;
- chaque patch fermé est ensuite rempli par son motif avec les nombres que M6 a choisis, et le reste par l'extraction
  propre au moteur ; les deux se rejoignent sur les traits avec les mêmes nombres, donc le résultat est un seul
  maillage en quads conforme.

L'artiste peut alors dessiner le visage et laisser l'arrière de la tête au moteur, ou tout dessiner, ou rien
(l'openclare d'aujourd'hui). Ce dont M6 a besoin et qu'il n'a pas : des arcs à longueur imposée, et un patch marqué
« pas de singularité dedans ». Les deux sont des contraintes du genre qu'il prend déjà (#360).

## 6. Survivre à la sculpture et au mode Édition

Ce sont les traits, pas les quads, qui doivent survivre : le maillage en quads se recalcule à partir d'eux. Un
arrimage est un indice de face et des coordonnées barycentriques, plus la position 3D qu'il avait. Le mode Sculpt est
le cas facile (les sommets bougent, les faces restent, sauf avec Dyntopo) ; le mode Édition est le cas difficile.

**Ce qui se passe mal en mode Édition.**

- Sortir du mode Édition reconstruit le maillage depuis BMesh : dès que la topologie a changé, les indices de faces
  sont renumérotés, et `surface_face` désigne la mauvaise face, sans rien dire.
- Des faces sont coupées (Knife, Bisect, Loop Cut, Subdivide), fusionnées (Dissolve), supprimées, ou de nouvelles sont
  faites (Extrude, Fill). Blender ne garde aucun identifiant stable par face.
- Les arrimages se rapportent au maillage tel qu'il est vu (S2), donc un modificateur qui change la topologie
  (Multires, Subdivision) change aussi les faces : changer son niveau est un changement de topologie (décision M5).
- Annuler restaure le maillage et ses courbes ensemble (les courbes sont des données du maillage), donc l'annulation
  est sûre. Les clés de forme et les armatures ne font que déplacer les sommets.

**Trois niveaux de défense.**

1. **Sommets déplacés, faces gardées** (sculpture sans Dyntopo, Grab en mode Édition, clés de forme, une armature) :
   rien à faire. L'arrimage suit la face, les traits sont posés de nouveau, les nombres et les remplisseurs restent sur
   leurs points. Les poignées sont lues dans le repère des arêtes de la face (M4), donc elles tournent avec elle. Le
   dessin suit une animation, comme le fait Surface Deform.
2. **Topologie changée : détectée, puis réarrimée depuis la position 3D** (Marc, 4 décembre 2026 : la seule façon ; il
   n'y a pas de deuxième mode d'arrimage, « projeté »). Une empreinte des coins des faces (`corner_verts`) et du nombre
   de faces, gardée à côté des courbes, dit si les faces sont encore les mêmes. Sinon, chaque point est retrouvé par
   `reanchor` : l'endroit le plus proche de sa position gardée, tourné vers son ancienne normale, pour qu'il ne saute
   pas par-dessus une lèvre fine ; sa face et ses coordonnées barycentriques sont alors recalculées là, et les pins
   imposés de nouveau (section 3 bis).
3. **Un identifiant d'arrimage par face**, un attribut entier posé une fois sur chaque face de la source, resserre la
   recherche : un point cherche d'abord parmi les faces qui portent l'ancien identifiant de sa face. Vérifié dans
   Blender 5.3 (sans interface, une grille 4×4 dont les faces portent les identifiants 100 à 115) : Subdivide,
   Triangulate, Bisect, Poke et Extrude donnent à chaque nouvelle face l'identifiant de la face dont elle vient ;
   Dissolve garde un des identifiants fusionnés ; mais Fill donne à la nouvelle face l'identifiant d'une voisine, donc
   un identifiant seul n'est pas une preuve. Un point dont l'identifiant survit mais dont la face la plus proche
   portant cet identifiant est à plus de quelques quads de son ancienne position est traité comme l'ayant perdu.

**Les orphelins sont supprimés (Marc, 3 décembre 2026).** Un point de contrôle dont la face a été supprimée, sans
descendant portant son identifiant près de là où il était, est supprimé avec elle. Depuis le 6 décembre 2026 (Marc), la
courbe est coupée là, comme Delete la coupe, au lieu de passer par les points restants ; un segment dont la ligne
passait sur des faces supprimées est coupé aussi ; depuis le 10 décembre 2026 (Marc), chaque morceau finit sur le bord
du trou, là où sa ligne quitte la surface, un point de contrôle posé à cet endroit ; depuis le 11 décembre 2026 (Marc),
un point connaît sa face par un attribut de face caché, `.openclare_face`, copié aux faces découpées dans elle, et part
quand ce numéro a disparu, comme un dessin part avec le morceau découpé d'une feuille (docs/MESH_OVERLAY.md 1.4). Ses
nombres et, pour une étiquette, son remplisseur partent avec lui. Les cas limites :

- une courbe qui garde **un seul point** est supprimée, puisqu'une courbe de moins de deux points ne dit rien ; une
  courbe qui ne garde **aucun point** est supprimée ;
- un point qui portait un `count` imposé ne le transmet à personne : le tronçon devient libre, et le moteur le choisit
  de nouveau ;
- **annuler** restaure tout : le dessin est une donnée du maillage, donc annuler l'édition ramène les faces et les
  points ensemble, et la refaire supprime de nouveau les points quand le changement est vu (G5 vérifie les deux) ;
- un outil ou le remaillage dit combien de points et de courbes sont partis, une fois, pour que la perte ne soit pas
  silencieuse.

**Le graphe après le réarrimage** est comparé à celui d'avant : mêmes nœuds, même ordre autour de chaque nœud, mêmes
côtés par patch. S'il diffère, les patchs concernés sont signalés, jamais reconstruits en silence en un autre
découpage.

**Le coût sur une grosse sculpture.** Rien ne tourne tant que la topologie reste la même, ce qui est le cas de chaque
coup de pinceau sans Dyntopo : les arrimages sont lus, pas cherchés. Après un changement de topologie, le travail est,
pour un maillage de `F` faces et un dessin de `P` points :

| Étape | Coût | Quand |
|---|---|---|
| empreinte des coins | O(F), un passage sur le tableau des coins | une fois, quand le depsgraph dit que la géométrie a changé |
| BVH de la surface | O(F log F) | déjà reconstruit à ce moment par les outils (la PR #398 le réutilise tant que la forme ne change pas), donc pas un coût de plus |
| table identifiant d'arrimage → faces | O(F) | une fois par changement de topologie |
| réarrimage | O(P · k), `k` le nombre de faces portant l'ancien identifiant d'un point ; O(P log F) par le BVH là où l'identifiant a disparu | paresseusement : seulement les points dont la face a changé, seulement quand un outil ou le remaillage lit le dessin |

`P` vaut des centaines à quelques milliers de points, face à des millions de faces, donc le coût est celui des passages
sur `F`, du même ordre que le BVH que construisent déjà les outils. Ce sont des estimations : G5 les mesure avec
`bench/tools_profile.py` sur une sculpture d'un million de faces (i7-7700K, à vide, par lab).

## 6 bis. Les Face Sets : pas maintenant

Le mode Sculpt de Blender partage déjà le maillage en Face Sets (un entier par face, `.sculpt_face_set`), bordés par
les arêtes du maillage, donc un escalier à la résolution de la sculpture, là où les traits sont des courbes lisses à
travers les triangles. Un patch pourrait devenir un Face Set pour le sculpter, et les bords des Face Sets pourraient
amorcer des traits. Marc, 3 décembre 2026 : aucun lien avec les Face Sets pour l'instant (décision M8).

## 6 ter. Ce que cela change pour le Curve Mode

Peu de chose, puisque les données restent des courbes. Les outils du greffon continuent de dessiner et d'éditer des
courbes ; ce qui s'ajoute, c'est une vue et trois attributs :

- **Une vue** : les croisements dessinés en points, les régions fermées teintées selon leur genre (remplissable, un
  anneau qui demande un trait de plus, des nombres impossibles à remplir), les nombres écrits le long des arêtes.
  Dérivée, comme les quads dessinés le long d'une courbe aujourd'hui.
- **Trois attributs à régler** : le `count` d'un tronçon (dans le panneau de la courbe, ou à la molette au-dessus du
  tronçon comme Loop Cut règle ses coupes), le `filler` d'un patch (une étiquette déposée dedans), et le remplisseur
  par défaut du calque.
- **Le remaillage ne change pas.**

Sans patch fermé, c'est le Curve Mode d'aujourd'hui. Aucun nouveau mode ni nouveau groupe d'outils n'est nécessaire
pour G1 à G3 ; un outil à part pour les nombres ou les étiquettes seulement si les régler depuis le panneau se révèle
lent.

## 7. Pourquoi c'est un bon dossier pour Blender

La retopologie dans Blender fait aujourd'hui un second maillage à côté de la source et l'y tient par aimantation :
chaque sommet sur son point le plus proche, des arêtes droites à travers le volume, et le lien perdu dès que la source
change. Les greffons reconstruisent le lien manquant, chacun à sa façon. Blender a déjà trois demi-réponses : les Face
Sets (des patchs, mais bordés par les arêtes du maillage, un escalier à chaque résolution, section 6 bis), les Curves
de cheveux attachées à une surface par une coordonnée UV (il faut des UV, perdues quand elles changent), et Surface
Deform (lié aux indices de faces, perdu quand ils changent).

La proposition à Howard Trickey (responsable du module Modeling, auteur du Boolean exact) serait un **arrimage sur la
surface** pour les Curves (et donc Grease Pencil) : les Curves ont déjà un objet `surface` ; il s'agirait d'ajouter,
par point, un indice de face et deux coordonnées barycentriques à la place de la coordonnée UV, la position évaluée à
partir d'eux, et des segments posés sur la surface entre leurs points arrimés. Rien d'autre : le dessin sur un
maillage est alors des courbes avec des attributs, et son graphe et ses patchs sont à dériver par les greffons et les
Geometry Nodes. Un seul type de données sert la retopologie, les décalques et les patchs, les racines de cheveux sans
UV, et les cages qui suivent la sculpture. Les arguments à apporter :

- **C'est le problème d'arrangement qu'il a résolu.** Les croisements de courbes dans les triangles, décidés avec des
  prédicats exacts et recollés le long des arêtes, sont le même arrangement par triangle que l'intersection de
  maillages du Boolean exact, sur un domaine 2D au lieu de 3D.
- **Une implémentation de référence existe** : `openclare::surface` en Rust, avec une interface C, des tests aux
  réponses exactes (le cube déplié), et les outils Draw on Mesh comme usage qui marche.
- **Il comble un manque de Grease Pencil v3** : des courbes arrimées sur une surface et épinglées les unes sur les
  autres (GP3.1, section 3 bis), ce qu'aucune donnée de courbe de Blender ne peut porter aujourd'hui.
- **C'est général et petit** : deux attributs de point sur un type de données qui existe, lisibles par les Geometry
  Nodes, le précédent des cheveux montrant le besoin.

La proposition elle-même est rédigée comme une proposition de conception : [MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md) ;
ce qui est propre à openclare et à Blade est dans [MESH_OVERLAY_IMPLEMENTATION.fr.md](MESH_OVERLAY_IMPLEMENTATION.fr.md).
Le contacter est une démarche hors du projet, que Marc décide (décision M6), après que le jalon G3 donne quelque chose
à montrer.

## 8. Ce qui reste dehors

Les UV (openclare PRO) ; les segments De Casteljau géodésiques (derrière la même fonction, si jamais) ; les motifs
appris (Marcias 2015) tant que les motifs faits à la main ne montrent pas leurs limites ; le dessin par bandes duales
(Campen 2014) comme second outil, plus tard, si les patchs invalides se révèlent gênants.

## 9. Décisions à prendre

| # | Question | Recommandé |
|---|---|---|
| M1 | Le nom | **tranché par Marc : Draw on Mesh** (ce qui est gardé est un dessin, pas un maillage) ; *patch layout* dans le code et les articles |
| M2 | Ce qui est gardé | **tranché par Marc : des courbes seulement, sur le modèle de Grease Pencil v3**, avec arrimages et pins : **GP3.1** (des points et des courbes avec des attributs, des calques) ; croisements et patchs dérivés à la volée ; les nombres sur les points, les remplisseurs sur des points étiquettes, un calque par retopologie |
| M3 | Le remplissage | **tranché par le principe** : un remplisseur par patch derrière un seul trait Rust ; la quantification du moteur (M6) choisit chaque nombre, dessiné et non dessiné ; Grid ou Pattern pour les patchs fermés, Engine pour le reste |
| M4 | Les poignées sous la sculpture | **tranché par Marc :** lues dans le repère des arêtes de la face, gardées comme vecteurs 3D dans l'interface (S2 inchangé) |
| M5 | Des arrimages sur la cage de base du Multires | **tranché par Marc :** pas maintenant ; seulement si le Multires de PRO le demande |
| M6 | La proposition à Blender | **tranché par Marc :** après G3, comme tâche de conception sur projects.blender.org ; Marc l'envoie |
| M7 | Des patchs de plus de six côtés | **tranché par Marc :** la méthode à N côtés de Takayama 2014, pas une table à la main au-delà de quatre |
| M8 | Les Face Sets | **tranché par Marc : pas maintenant** |
| M9 | Des courbes tenues sur des courbes | **tranché par Marc : les pins** (T et X), sur les identifiants de points, sans position (section 3 bis) |
| M10 | L'arrimage après un changement de topologie | **tranché par Marc : une seule façon**, l'endroit le plus proche de la position 3D gardée, puis de nouveau face et coordonnées barycentriques ; pas de mode projeté |

## 10. Jalons

| | Quoi | Fait quand |
|---|---|---|
| G0 | Les courbes gardent leurs arrimages comme attributs de point (`surface_face`, `surface_bary` ; fin de S2/S3). **Fait** dans le greffon (`anchor.py`) : un point garde son triangle par ses trois sommets, pour que l'arrimage ne dépende pas de la façon dont Blender découpe une face en triangles, et ses poids sur eux ; les poignées dans le repère de ce triangle ; une clé de topologie par courbe ; arrimées et suivies par un minuteur, jamais pendant qu'un outil écrit ; en mode Sculpt, où un coup de pinceau ne signale à Blender aucun changement de géométrie et où le maillage évalué garde la forme d'avant, les courbes suivent les sommets du maillage lui-même après chaque coup ; en mode Édition, une fois un déplacement confirmé, elles suivent le maillage d'édition ; sur d'autres faces (une coupe, des faces supprimées), elles sont arrimées de nouveau depuis là où elles sont, de retour en mode Objet : chaque point sur l'endroit le plus proche, un point suspendu au-dessus d'un trou (son endroit le plus proche sur une arête ouverte, à plus de deux pas de l'objet) parti avec ses faces, jamais un point déplacé par une nouvelle topologie, une courbe de moins de deux points partie (la première partie de G5, sans les identifiants d'arrimage ni l'ancienne normale) | une courbe rechargée après une sculpture sans Dyntopo est là où la sculpture l'a emmenée, sans points les plus proches |
| G1 | Le graphe : croisements, jonctions, faces, genres (section 4), en Rust, prédicats exacts. **Commencé** (`openclare::patches`, décembre 2026), pour les patchs montrés pendant le dessin : les polylignes posées coupées là où elles se croisent, là où un bout s'arrête sur une courbe et là où elles tournent sur la surface de plus de 40 degrés ; les faces par l'ordre des arêtes autour de chaque nœud ; une face est un patch quand son bord tourne de plus d'un demi-tour dans le sens où il va, si bien qu'elle contient moins d'un quart de la courbure d'une sphère. Les croisements décidés en 3D entre segments, pas encore avec des prédicats exacts en coordonnées barycentriques ; un trou de la surface ou une courbe fermée à l'intérieur d'un patch pas encore vus. | les quatre cas de la sonde de la section 4 donnent leur réponse connue ; un réseau aléatoire de 50 traits sur une icosphère donne V − E + F = 1 + C (C ses morceaux connexes) à chaque fois |
| G1 bis | Les pins (section 3 bis) : identifiants de points, T et X, gardés par les outils. **Fait** dans le greffon (`pins.py`), simplifié par Marc le 5 décembre 2026 : seuls des points sont épinglés, deux ou plus, jamais deux d'une même courbe, jamais un point sur une courbe ; un point pris avec une courbe pose un point de contrôle sur la courbe à cet endroit, deux bouts pris seuls sont fusionnés, pas épinglés ; Draw Loop épingle un trait à ses croisements et à ses bouts sur les courbes où il commence ou s'arrête (section 4, étape 3) ; F joint deux points (ferme une courbe, ou en complète une vers l'autre et épingle). Ce sont des pins durs, gardés dans le fichier ; un croisement qu'aucun pin dur ne tient est un pin mou, retrouvé quand les courbes bougent et parti quand elles ne se croisent plus, rendu dur par un lasso (section 4 : les croisements non épinglés sont quand même des nœuds) (`Surface::along` et `at`, par l'interface C), et les deux sont épinglés. Dans le mode Pin de l'outil Loops, un point glissé et déposé sur un point ou une courbe, et un lasso (là, ou P dans le mode clavier) ; identifiants et pins gardés à travers les points ajoutés ou retirés, les courbes supprimées, le fichier, une sculpture et le réarrimage | un bout dessiné sur un anneau suit l'anneau quand on le déplace ; deux anneaux épinglés glissés par leur croisement restent croisés là ; un pin survit aux points ajoutés avant lui |
| G2 | Le Curve Mode montre le graphe (section 6 ter) | nœuds dessinés, patchs teintés selon leur genre, ceux qu'on ne peut pas remplir nommés, en moins d'une image par mouvement sur une sculpture d'un million de faces (i7-7700K, à vide) |
| G3 | Le trait Rust `Filler`, les remplisseurs Grid et Pattern, les nombres locaux (A) ; `count` et `filler` réglés depuis le panneau. **Commencé** avec les patchs montrés pendant le dessin (`openclare::patches`) : des nombres proches de la longueur divisée par la taille, pairs autour de chaque patch et égaux sur les côtés opposés de ceux à quatre côtés, par bandes à travers le découpage ; quatre côtés par une grille de Coons, trois, cinq et six autour d'un pôle central, deux ou moins par une grille sur des coins posés le long du bord, puis lissés sur la surface ; pas encore de trait Rust, et plus de six côtés laissés vides. Sondes : trois anneaux sur un cube donnent huit patchs à trois côtés et un maillage fermé de 96 quads ; trois grands cercles sur une sphère, huit patchs à trois côtés. | les côtés 2 à 6 remplis avec la parité respectée ; les 24 patchs d'un cube donnent exactement la grille de 24·n² ; deux voisins remplis par Grid et Pattern partagent les sommets de leur bord |
| G4 | Le remplisseur Engine : le réseau dans M5/M6 (C) | arcs imposés et patchs fermés tenus par la quantification ; la partie dessinée identique à G3, le reste celui du moteur, un seul maillage conforme |
| G5 | La survie (section 6) | l'identifiant d'arrimage et l'empreinte de topologie ; après Subdivide, Bisect, Dissolve, Delete et Dyntopo, chaque point soit revenu à sa place, soit supprimé avec sa face (courbes de moins de deux points parties, l'annulation restaurant tout), jamais déplacé ailleurs ; un patch changé signalé, jamais reconstruit en silence ; les coûts de la section 6 mesurés sur un million de faces |
| G6 | Le dossier pour Blender | une courte note de conception et une démo, pour M6 |

G1 à G3 seuls donnent l'outil de Takayama dans Blender, le bout manuel du continuum avec des nombres résolus
localement ; G4 le relie au bout automatique, et c'est ce qu'aucun outil publié n'a : un découpage dessiné et un moteur
global de quads qui résolvent un seul jeu de nombres. Selon le principe, G4 est le but, pas une option : les nombres
locaux de G3 ne sont que l'aperçu pendant le dessin.

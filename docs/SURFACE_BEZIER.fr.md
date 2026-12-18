# Bézier sur la surface : un seul modèle de courbe pour openclare et Blade

*[English version](SURFACE_BEZIER.md)*

<p class="subtitle">Un seul modèle de courbe pour openclare et Blade : des courbes de Bézier éditées comme si la surface était une feuille de papier, leurs segments roulés sur le maillage, dans une seule implémentation en Rust.</p>

**État : arrêté avec le `curve-sets.md` de Blade et Marc le 3 décembre 2026 ; S1 et S2 faits** (`openclare::surface`, son interface C, le greffon 0.38.0), S3 et S4 pas encore.

Marc, 3 décembre 2026 : les courbes de Bézier d'une courbe s'éditent comme si la surface était une feuille de papier.
Les points de contrôle *et les poignées* restent sur le modèle, et la courbe entre deux points de contrôle est une
Bézier 2D posée sur le maillage : elle épouse la surface par construction. Blade définit le même modèle pour ses Curve
Sets (`docs/proposals/curve-sets.md` de `marcgardent/blade`, section 4 bis, décisions C12 et C13) : un point de
contrôle arrimé par une face et des coordonnées barycentriques à côté de sa position 3D, des poignées comme vecteurs
tangents, des segments évalués sur la surface (b/Surf, Mancinelli et al. 2022). **Une seule implémentation, en Rust,
dans openclare** : Blade appelle la crate, le greffon Blender appelle l'interface C. Ce document dit ce qu'openclare
ajuste pour cela.

## 1. Ce que fait le greffon aujourd'hui, et pourquoi ça change

Une courbe est une Bézier 3D (`bezier.py`) : des points de contrôle sur la surface, des poignées comme points libres
dans l'espace (aplaties dans le plan tangent en leur point), le segment évalué dans l'espace et posé sur la surface par
les points les plus proches (`lay`). Un segment qui passe dans le volume, comme en travers de l'arête d'une boîte,
tombe sur deux faces éloignées : `lay` comble ces trous par dichotomie et, là où elle échoue, par une coupe plane du
maillage (`section`, au plus quatre par ligne). Deux conséquences :

- la forme dépend du volume, pas de la surface : en travers de l'arête d'un cube, la ligne coupe le coin (à 0,31 de la
  courbe que donnent les faces dépliées, section 3) ;
- chaque mouvement de la souris pose de nouveau toute la courbe, coupes du maillage comprises.

## 2. Le modèle

**Point de contrôle.** Un endroit de la surface : `face` (un triangle du maillage, `u32`), des coordonnées
barycentriques dedans, et sa position 3D. La position est ce que lisent les lecteurs, et ce qui réarrime le point sur
l'endroit le plus proche si la face a disparu (le maillage a été édité).

**Poignées.** Deux vecteurs tangents au point de contrôle, dans le plan de sa face, rangés comme vecteurs 3D (pas de
base tangente sur laquelle s'accorder, ce qu'exigerait un vecteur 2D), et un drapeau *corner* : éteint, les deux
restent opposées. Le bout d'une poignée, dessiné et glissé sur le modèle, est l'application exponentielle du vecteur :
l'endroit où l'on arrive en marchant aussi loin, dans cette direction, le long de la surface.

**Segment.** La cubique plane des quatre contrôles, dessinée dans le plan tangent de son départ, puis **roulée sur la
surface** sans glisser : on parcourt la courbe à petits pas, chacun étant le pas de la courbe plane porté par transport
parallèle (sur un maillage de triangles : tracé à travers les triangles, les géodésiques les plus droites de Polthier
et Schmies). La fin et la poignée lointaine se trouvent dans le plan du départ par tir : là où la marche manque le
point de contrôle suivant, la fin plane est corrigée de l'écart ramené au départ, jusqu'à ce que le segment finisse sur
lui et en reparte le long de sa poignée. Chaque point est sur le maillage, rien n'est projeté depuis le volume, rien ne
se déchire ; sur une partie qui se déplie à plat (deux faces d'un cube), c'est exactement la Bézier dessinée sur la
feuille dépliée.

L'autre définition que nomme Blade, De Casteljau avec des géodésiques à la place des droites (b/Surf), donne une courbe
symétrique en ses deux bouts, mais demande des plus courts chemins entre points à chaque niveau de chaque point évalué ;
le roulage demande un seul tracé par segment. Recommandé : le roulage (décision S1).

**Les déplacements gardent leur dérive.** Un point de contrôle glissé suit la souris par son décalage parcouru sur la
surface, sans se coller au curseur : il dérive un peu, comme aujourd'hui, ce que Marc veut (arêtes concaves et
convexes). Edge Snap (0.37.0) le pose toujours exactement sur l'arête.

**Ce que reçoit le moteur ne change pas.** La polyligne posée est un `GuideCurve` comme maintenant ; un lecteur d'une
courbe ou d'un ensemble de courbes n'a jamais besoin de la surface.

## 3. La sonde

`docs/surface-bezier-probe/` (Python, surfaces analytiques, points les plus proches ; `python3 probe.py`) roule des
segments dont les quatre points sont sur la surface :

| Cas | Roulé | Aujourd'hui (`lay`) |
|---|---|---|
| Plan, 50 segments au hasard | à 8e-5 de la Bézier plane | non mesuré |
| Cube, du dessus par une arête vers un côté, 50 segments : écart à la Bézier sur les faces dépliées | 0,017 | 0,31 (coupe le coin) |
| Cube, d'un côté par le dessus vers le côté opposé | sur la surface, étirement ≤ 0,027 | entier aussi |
| Sphère, 100 segments au hasard | à 5e-16 de la surface, étirement ≤ 0,033 pour un pas de 0,02 | non mesuré |

Deux limites, que la version Rust doit lever : la fin est fermée par un simple point fixe, qui ne ramène pas certains
segments du cube et de la sphère sous 1e-2 (un angle en un point de contrôle jusqu'à 22° sur la sphère, là où il n'a
pas convergé) ; et les points les plus proches perdent un peu à chaque arête franchie, là où un tracé à travers les
triangles ne perd rien. 4 ms par segment en Python, sur l'i7-7700K, machine pas à vide.

## 4. Ce qu'openclare ajuste

1. **Un module `openclare::surface`, dans la crate du cœur**, sans nouvelle dépendance : une `Surface` construite une
   fois depuis un `TriMesh` (le `spatial::Bvh` qui s'y trouve, l'adjacence des triangles), interrogée à chaque
   mouvement.
   - les endroits : `nearest(point, facing)`, `ray(origin, direction)` → `SurfacePoint { face, barycentric,
     position }` ; `reanchor` pour un point dont la face a disparu ;
   - le tracé : `exp(point, tangent)` (la géodésique la plus droite à travers les triangles, le repère porté),
     `log(point, target)` par tir ;
   - les courbes : `lay(curve)` → la polyligne et les `SurfacePoint` le long d'elle, par segment, pour qu'un
     déplacement ne repose que les deux segments du point déplacé ; les gestes de `bezier.py` (`moved`, `slid`,
     `bent`, `handle_moved`, `added`, `removed`, `simplified`) et `fit.py` (Schneider) en Rust, sur ces types.
2. **L'interface C** : une poignée `OpenclareSurface` comme celle du chercheur d'arêtes vives (`_new` depuis le
   maillage, `_ok`, `_error`, `_free`, un fil à la fois), un `OpenclareControl { face, barycentric[2], position[3],
   left[3], right[3], corner }` à plat, et une fonction par geste qui écrit les nouveaux contrôles et la ligne posée
   dans des tableaux de l'appelant, avec le motif `count` / `copy` du reste de `openclare.h`. `openclare-wasm` plus
   tard, comme le lot 7 de Blade.
3. **Le greffon** garde ses outils et appelle la bibliothèque : `bezier.py` et `fit.py` partent, `draw.py` construit
   l'`OpenclareSurface` là où il construit aujourd'hui l'arbre BVH (le maillage tel qu'il est vu, gardé tant que sa
   forme ne change pas). Les contrôles de `openclare_loops` gagnent `face` et `barycentric` ; `left` et `right`
   deviennent des vecteurs tangents (lus depuis les anciens points : `left - co`, aplati), et les poignées sont
   dessinées à leur application exponentielle, sur le modèle. Les tests Python (`test_bezier.py`) deviennent des tests
   Rust du module, plus le cube déplié de la section 3 comme réponse exacte.
4. **Rien dans `Guides` ni dans le remaillage.** Plus tard, si cela aide, un `GuideCurve` pourra porter ses
   `SurfacePoint` et épargner au moteur ses points les plus proches.

Ce que Blade ajuste dans sa proposition est à la section 6.

## 5. Jalons

Sur un maillage, un sommet dont les angles ne font pas un tour complet (chaque sommet d'une sphère) fait sauter un peu
la marche selon qu'elle passe d'un côté ou de l'autre : le tir cesse alors d'atteindre l'exact (1e-4 d'un segment sur
une icosphère de 20480 triangles), et ce qui reste de l'écart est réparti le long du segment, chaque endroit parcouru
sur la surface selon sa part. Là où l'écart reste au-dessus d'un centième du segment, ou qu'un bord arrête la marche,
le segment est dit déchiré.

| | Quoi | Fait quand |
|---|---|---|
| S1 | `openclare::surface` : endroits, tracé, `lay` par roulage, tests Rust | **fait** : sur un cube, par-dessus une arête et par-dessus le dessus, les points posés sur la Bézier des faces dépliées (à la corde d'un pas près) ; sur une icosphère, chaque point sur le maillage, chaque segment finissant sur son point, partant et arrivant le long de ses poignées à l'angle près entre deux triangles (moins de 3°) ; un anneau fermé entier |
| S2 | Interface C ; Edit Curve et les courbes dessinées passent par elle, poignées sur le modèle | **fait** (0.38.0) : `openclare_surface`, `_exp`, `_log`, `_lay` ; chaque courbe dessinée ou éditée est posée par la bibliothèque, et ajustée sur cette ligne ; les poignées sont dessinées, prises et glissées par leur bout sur le modèle. Simplify et les gestes restent en Python (S3) ; les courbes gardent leurs arrimages depuis G0 de [DRAW_ON_MESH.fr.md](DRAW_ON_MESH.fr.md), mais la bibliothèque reçoit encore leurs positions et les arrime de nouveau sur l'endroit le plus proche à chaque appel |
| S3 | les autres gestes et l'ajustement en Rust ; `bezier.py` et `fit.py` retirés | `make test-trace` vert sur les tests Rust |
| S4 | Blade appelle la crate (son lot 4) | la même courbe, le même modèle, dans les deux |

## 6. Arrêté avec Blade

Lu en regard du `curve-sets.md` de Blade (section 4 bis, C12, C13), le 3 décembre 2026. Il ne reste aucun conflit que
Marc aurait à trancher.

| # | Question | Arrêté | Pourquoi c'est d'accord avec Blade |
|---|---|---|---|
| S1 | Comment un segment repose sur la surface | **roulé depuis son départ** : la cubique plane dans le plan tangent de son départ, tracée à travers les triangles, sa fin fermée par tir | le 4 bis de Blade permet soit « De Casteljau géodésique », soit « la Bézier dessinée dans une carte 2D locale (une application log depuis son départ) puis ramenée » ; c'est la seconde. Un seul tracé par segment au lieu de plus courts chemins à chaque niveau de chaque point ; exact là où la surface se déplie à plat. Le De Casteljau géodésique reste possible plus tard derrière la même fonction |
| S2 | Les poignées | **des vecteurs tangents dans le plan de la face d'arrimage, échangés comme vecteurs 3D** | le même vecteur tangent que le « vecteur 2D dans un repère local » de Blade, sans base tangente que les deux côtés devraient construire à l'identique |
| S3 | Où vit le code | **`openclare::surface`, un module de la crate du cœur** ; Blade l'appelle en Rust, le greffon par l'interface C | C12 tel que Marc l'a tranché (une seule implémentation, dans openclare) ; C8 et C9 tombent |
| S4 | D'abord un prototype Python dans Edit Curve | **non** : directement en Rust, la sonde de la section 3 en tient lieu | une seule implémentation, comme C12 |
| S5 | Là où la marche rencontre un bord | **une poignée qui porte la courbe au-delà du bord du maillage est raccourcie** (divisée par deux, jusqu'à 8 fois) jusqu'à ce que le segment soit posé ; un bord rencontré par la courbe elle-même, ou un trou ou un deuxième morceau sur le chemin, la déchire, et la courbe reste comme elle était | il n'y a pas de deuxième façon de poser une ligne : la courbe dans l'espace posée sur les endroits les plus proches (`bezier.lay`, avec ses coupes du maillage) n'existe plus, et elle ne joignait jamais deux morceaux ni ne franchissait un trou non plus |

C13 est pris tel que Blade l'a écrit : face + barycentriques + position 3D, une coordonnée UV en option plus tard.

## 7. Le contrat

Rust (ce qu'appelle Blade), dans `openclare::surface` :

```rust
pub struct SurfacePoint { pub face: u32, pub barycentric: [f64; 2], pub position: Vec3 }
pub struct Control { pub point: SurfacePoint, pub left: Vec3, pub right: Vec3, pub corner: bool }
// left and right: tangent vectors in the plane of point.face; corner false = kept opposite.

pub struct Surface;                       // built once from the mesh as seen, one thread at a time
impl Surface {
    pub fn new(mesh: &TriMesh) -> Self;
    pub fn nearest(&self, point: Vec3, facing: Option<Vec3>) -> Option<SurfacePoint>;
    pub fn ray(&self, origin: Vec3, direction: Vec3) -> Option<SurfacePoint>;
    pub fn reanchor(&self, point: &SurfacePoint) -> Option<SurfacePoint>;   // face gone: nearest
    pub fn exp(&self, point: &SurfacePoint, tangent: Vec3) -> SurfacePoint; // a handle's end
    pub fn lay(&self, curve: &[Control], closed: bool, step: f64) -> Laid;  // per segment
    // GP3.1's T pins (DRAW_ON_MESH.md §3 bis): a place along a segment, by length, and back
    pub fn at(&self, curve: &[Control], closed: bool, segment: usize, s: f64, step: f64) -> Option<SurfacePoint>;
    pub fn along(&self, curve: &[Control], closed: bool, position: Vec3, step: f64) -> Option<(usize, f64)>;
    // gestures, each returning the new controls (None: refused, the curve stays):
    pub fn moved(..), slid(..), bent(..), handle_moved(..), added(..), removed(..),
    pub fn simplified(..), fit(&self, stroke: &[Vec3], closed: bool, tolerance: f64) -> Vec<Control>;
}
pub struct Laid { pub points: Vec<SurfacePoint>, pub segment_starts: Vec<usize> }
```

C (ce qu'appelle le greffon), les mêmes fonctions sur des données à plat :

```c
typedef struct { uint32_t face; float barycentric[2]; float position[3];
                 float left[3]; float right[3]; uint8_t corner; } OpenclareControl;
OpenclareSurface *openclare_surface_new(positions, vertex_count, triangles, triangle_count,
                                        corner_vertices, corner_count);   /* never NULL */
int32_t openclare_surface_ok(const OpenclareSurface *);
const char *openclare_surface_error(const OpenclareSurface *);
void openclare_surface_free(OpenclareSurface *);
/* one function per gesture: controls in, new controls and the laid line out, into arrays of the
   caller sized by a count function, as the rest of openclare.h. */
```

Ce que prend un lecteur d'un ensemble de courbes reste la polyligne (les positions de `Laid.points`) : il n'a jamais
besoin de la surface.

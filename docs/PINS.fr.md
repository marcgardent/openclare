# Pins : cas d'utilisation

Les règles de Marc, 4 et 5 décembre 2026, écrites en cas d'utilisation Unified Process : un dialogue numéroté entre
l'USER et le SYSTEM, puis les variantes. Le code (`blender/openclare/mesh_overlay/pins.py`, `keyboard.py`, `draw.py`) suit ce
fichier ; un changement de comportement change d'abord ce fichier. Contexte : [MESH_OVERLAY.md](MESH_OVERLAY.md) (la proposition), [MESH_OVERLAY_IMPLEMENTATION.md](MESH_OVERLAY_IMPLEMENTATION.md),
[DRAW_ON_MESH.md](DRAW_ON_MESH.md) section 3 bis.

## Termes et règles

- **Courbe** : une curve de l'outil Curves, ses **points** ses points de contrôle. Un **bout** : le premier ou le
  dernier point d'une courbe ouverte.
- **Pin** : deux points ou plus tenus en un seul endroit ; en glisser un glisse les autres.
- **R1.** Un pin tient deux points ou plus, jamais deux points d'une même courbe.
- **R2.** Seuls des points sont épinglés. Un point et une courbe : le SYSTEM pose un point sur la courbe là où le
  premier est le plus proche, puis épingle les deux points.
- **R3.** Deux points mis en contact suivent la règle de connexion ci-dessous : deux bouts fusionnent, un bout et un
  point intérieur s'épinglent.
- **R4.** Un **hard pin** est déclaré par l'USER (UC1 à UC5, UC7), gardé dans le fichier, et tient à travers les
  éditions, la sculpture et le réancrage. Un **soft pin** est un croisement de deux courbes qu'aucun hard pin ne tient
  (UC9).
- **R5.** Aucun geste n'attend un second clic.

**La règle de connexion** décide de ce que deviennent deux points mis en contact, quel que soit le geste (F, la
fin d'un tracé Draw, le glisser-déposer, un lasso, Ctrl+clic ou E qui atterrit sur un point ou une courbe) :

| A | B | Résultat |
|---|---|---|
| un bout | un bout d'une autre courbe | les deux courbes fusionnent en une (au même endroit, un seul point ; à distance, un segment) |
| un bout | l'autre bout de sa propre courbe | la courbe se ferme (au même endroit, un seul point ; à distance, un segment) |
| un bout | un point intérieur d'une autre courbe | un pin (à distance, la courbe du bout va d'abord jusqu'à B) |
| un point intérieur | un point intérieur d'une autre courbe | un pin (à distance, une nouvelle courbe va d'abord de A à B, épinglée à A) |
| deux points d'une même courbe, pas ses deux bouts | | refusé |

Une courbe prise par un geste (un lasso qui la traverse, un dépôt ou un Alt+clic sur sa ligne, un croisement) reçoit
d'abord un point là, un point intérieur ; la règle s'applique ensuite à lui.

Acteurs : USER, l'artiste ; SYSTEM, le greffon. Précondition de chaque cas : un maillage avec des courbes est l'objet
actif et sélectionné, l'outil Draw on Mesh est l'outil actif.

## UC1. Épingler en glissant un point (mode Pin)

1. USER clique le bouton Pin dans la colonne de l'outil Draw on Mesh.
2. SYSTEM allume le mode Pin.
3. USER appuie sur un point et le tire.
4. SYSTEM trace une ligne du point à la souris ; au-dessus d'un point ou d'une courbe, il l'entoure avec le mot « Pin ».
5. USER lâche sur un point d'une autre courbe.
6. SYSTEM pose le point tiré dessus et épingle les deux (R1).

Variantes :
- 5a. USER lâche sur une courbe : SYSTEM pose un point sur la courbe là où il a lâché, et épingle les deux (R2).
- 5b. USER lâche un bout sur un bout : SYSTEM les fusionne (R3).
- 5c. USER lâche dans le vide, ou presse Échap ou le clic droit : SYSTEM ne fait rien.
- 3a. USER appuie hors de tout point : UC2.

## UC2. Épingler au lasso

1. USER presse P (mode clavier), ou appuie hors de tout point (mode Pin).
2. SYSTEM dit dans l'en-tête : trace un lasso ; Échap abandonne.
3. USER trace un lasso.
4. SYSTEM prend les points dedans, et les autres courbes dont la ligne le traverse.
5. SYSTEM pose un point sur chaque courbe prise, les amène tous au milieu des points pris, posé sur la surface, et les
   connecte dans l'ordre de docs/MESH_OVERLAY.md CON-08 : les deux bouts d'une même
   courbe la ferment, les bouts restants fusionnent deux à deux, ce qui reste est épinglé en un seul pin (deux bouts
   et une courbe : les bouts fusionnent, puis le point fusionné est épinglé sur la courbe).

Variantes :
- 4a. Aucun point dedans, deux courbes qui s'y croisent : SYSTEM pose un point sur chacune au croisement et les
  épingle.
- 4b. Exactement deux bouts dedans, rien d'autre : SYSTEM les fusionne (R3).
- 4c. Deux points ou plus d'une même courbe dedans : SYSTEM garde celui qui est le plus près du milieu des points pris
  et laisse les autres (R1) ; s'il reste moins de deux points, il refuse et dit pourquoi.
- 5a. Les points pris sont déjà épinglés, et leurs pins réunis tiennent deux points d'une même courbe : SYSTEM refuse et
  dit pourquoi, sans rien déplacer (R1).
- 5b. Deux bouts fusionnent, et un pin tenait un point de chacune des deux courbes : SYSTEM retire ce pin, qui
  tiendrait deux points de la courbe obtenue, et le dit.
- 4d. Rien à épingler : SYSTEM le dit, ne fait rien.
- 3a. USER presse Échap : SYSTEM ne fait rien.

## UC3. Joindre les points choisis (F)

1. USER choisit deux points de deux courbes, A et B (clic, Shift+clic, lasso).
2. USER presse F, ou Ctrl+P.
3. SYSTEM complète la courbe de A d'un nouveau point à l'endroit de B : depuis un bout, la courbe continue jusqu'à lui ;
   depuis l'intérieur de la courbe, une nouvelle courbe de A jusqu'à lui, épinglée à A. Les points existants ne sont
   jamais fusionnés ni déplacés.
4. SYSTEM épingle le nouveau point avec B (R1).

Variantes :
- 1a. Seul B est un bout : SYSTEM complète plutôt la courbe de B vers A, et épingle le nouveau point avec A.
- 1e. A et B sont deux bouts : SYSTEM fusionne les deux courbes en une seule, un segment de A à B ; aucun pin (R3).
- 1f. F (ou Ctrl+P) marche dans tous les modes de l'outil Draw on Mesh, sur les points choisis ; dans Draw et Edit, F avec
  moins de deux points choisis règle toujours le rayon.
- 1b. Les deux bouts d'une même courbe : SYSTEM la ferme par un segment de son dernier point à son premier.
- 1c. Deux points d'une même courbe, pas ses bouts : SYSTEM refuse (R1).
- 1d. Plus de deux points : SYSTEM les épingle comme le ferait un lasso (UC2 5).

## UC4. Extruder un point (Ctrl+clic), comme dans Blender

Ctrl+clic suit les courbes de Blender : il extrude. Là où le nouveau point tombe sur un point ou sur la ligne d'une
autre courbe, la règle de connexion s'applique (R2, R3) : sur une ligne, un point y est posé et les deux sont épinglés.

1. USER choisit un point.
2. USER Ctrl+clique sur la surface.
3. SYSTEM y ajoute un point, relié au point choisi, et choisit le nouveau point.

Variantes :
- 1a. Rien n'est choisi : SYSTEM crée un point seul là où on clique, une nouvelle courbe à extruder.
- 3a. Le point choisi est un bout : la courbe continue jusqu'au nouveau point.
- 3b. Le point choisi est à l'intérieur d'une courbe : SYSTEM part une nouvelle courbe de lui jusqu'au nouveau point,
  et épingle son premier point au point choisi (hard pin).

## UC4 bis. Extruder un point (E)

1. USER choisit un point, presse E.
2. SYSTEM ajoute un point relié à lui, qui suit la souris jusqu'à un clic ; Échap ou le clic droit le remet.

Variantes :
- 2a. Le point choisi est un bout : la courbe continue jusqu'au nouveau point.
- 2b. Le point choisi est à l'intérieur d'une courbe : SYSTEM part une nouvelle courbe de lui, et épingle son premier
  point au point choisi (hard pin).

## UC5. Points et pins sur les courbes (Alt+clic)

Alt+clic est le clic qui pose des points sur les courbes et les épingle.

1. USER Alt+clique sur une courbe.
2. SYSTEM y pose un point et le choisit.

Variantes :
- 1a. USER Alt+clique sur un soft pin (un croisement) : SYSTEM pose un point sur chaque courbe là et les épingle (hard
  pin).
- 1c. Ni sur une courbe ni sur un soft pin : SYSTEM ne fait rien.

## UC6. Désépingler (Alt+P)

1. USER choisit des points épinglés, presse Alt+P.
2. SYSTEM les retire de leurs pins ; un pin réduit à un point disparaît.

## UC7. Tracer une courbe (mode Draw)

1. USER trace un trait.
2. Pendant le tracé, avant de relâcher, SYSTEM entoure chaque endroit où le trait va se connecter (un croisement avec
   une autre courbe, un bout sur une courbe) dans la couleur d'un pin, avec le mot que donne la règle de connexion :
   « Pin » ou « Fuse ». Il en juge sous la souris, pas au point qui traîne au bout de la corde : le trait comme s'il
   allait jusqu'à la souris ; relâcher là mène le trait jusqu'à elle.
3. USER relâche.
4. SYSTEM en fait une courbe.
5. SYSTEM l'épingle à chaque croisement avec une autre courbe : un point sur chacune, un hard pin.
6. Là où le trait commence ou finit sur une courbe, SYSTEM accroche le bout dessus et l'y épingle.

## UC8. Tirer un point épinglé

1. USER tire un point épinglé (tout mode qui tire des points, G).
2. SYSTEM déplace avec lui les autres points de son pin, chaque courbe reposée sur la surface.

Variante : 1a. Une sculpture ou une édition du maillage déplace les courbes : SYSTEM remet les pins en place ensuite,
les points retrouvés sur la surface.

## UC9. Voir et durcir un soft pin

1. USER déplace des courbes de sorte que deux se croisent là où aucun pin ne les tient.
2. SYSTEM montre un point pâle au croisement : un soft pin.
3. USER trace un lasso autour (UC2).
4. SYSTEM en fait un hard pin (UC2 4a).

Variante : 1a. Les courbes ne se croisent plus : SYSTEM ne montre plus le soft pin.

## Comment c'est gardé

- Chaque point a un `id` à lui, jamais redonné, gardé à travers les points ajoutés ou retirés, les courbes
  fusionnées, le réancrage.
- Un pin, ce sont deux attributs de chaque point qu'il tient : `pin_kind` (0 aucun, 2 épinglé) et `pin_target`, l'id
  du point suivant sur un cycle (A → B → A, ou A → B → C → A). Aucune position. Les soft pins ne sont pas gardés.

## Tests

- `blender/test_loop_pins.py` : les règles, sans fenêtre.
- `blender/test_loop_pins_keys.py` : les cas d'utilisation, avec de vrais événements dans un Blender sous `xvfb-run`,
  hors du bureau.

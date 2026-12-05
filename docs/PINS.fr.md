# Pins : la spécification

Les règles de Marc, 4 et 5 décembre 2026. Le code (`blender/openclare/pins.py`, `keyboard.py`, `draw.py`) suit ce
fichier ; un changement de comportement change d'abord ce fichier. Contexte : [GP3_1.md](GP3_1.md),
[DRAW_ON_MESH.md](DRAW_ON_MESH.md) section 3 bis.

## Ce qu'est un pin

- Un pin tient des **points de contrôle** ensemble, un seul endroit : en glisser un glisse les autres.
- Un pin tient **deux points ou plus**, jamais deux points d'**une même courbe**.
- **Seuls des points sont épinglés.** Un point et une courbe : un point est posé sur la courbe là où le premier est
  le plus proche, puis les deux points sont épinglés.
- **Deux bouts de ligne** pris ensemble **fusionnent**, sans pin : deux courbes n'en font qu'une, ou une courbe se
  ferme.

## Hard pins et soft pins

- **Hard pin** : déclaré par l'artiste (lasso, glisser-déposer, F, E, Draw), gardé dans le fichier, tient quoi qu'il
  arrive (éditions, sculpture, réancrage).
- **Soft pin** : un croisement de deux courbes qu'aucun hard pin ne tient, retrouvé quand les courbes bougent, qui
  disparaît quand elles ne se croisent plus. Montré par un point pâle. Un lasso autour le durcit en hard pin.

## Gestes

| Où | Geste | Fait |
|---|---|---|
| Mode Pin (colonne) | tirer un point, le lâcher sur un point | les deux épinglés là ; deux bouts : fusionnés |
| Mode Pin | tirer un point, le lâcher sur une courbe | un point posé sur la courbe là, les deux épinglés |
| Mode Pin | appuyer hors d'un point, tracer un lasso | épingle ce que le lasso prend (plus bas) |
| Mode clavier | P, puis un lasso | épingle ce que le lasso prend (plus bas) |
| Mode clavier | F sur les points choisis | les deux bouts d'une courbe : elle se ferme (un segment entre eux) ; deux bouts de deux courbes : reliés par un segment, une seule courbe ; des points de courbes différentes : épinglés |
| Mode clavier | Ctrl+clic | rien de choisi : un point nouveau, seul, là où on clique ; un point choisi : extrusion de lui jusqu'au clic (depuis un bout : la courbe continue ; depuis l'intérieur d'une courbe : une nouvelle courbe, épinglée au point) |
| Mode clavier | Alt+clic sur une courbe | un point posé sur la courbe là |
| Mode clavier | E sur le point choisi | extrusion, le nouveau point suivant la souris : depuis un bout, la courbe continue ; depuis l'intérieur d'une courbe, une nouvelle courbe épinglée au point |
| Mode clavier | Alt+P | désépingle les points choisis |
| Mode Draw | un tracé | des hard pins à chaque croisement avec une autre courbe ; un bout qui commence ou finit sur une courbe s'y accroche et y est épinglé |

**Ce que prend un lasso, épinglé** : les points dedans, et un point posé sur chaque autre courbe qui le traverse,
tous au milieu des points (sur la courbe, si une courbe est prise). Sans point dedans, là où deux courbes s'y
croisent. Deux bouts seuls : fusionnés. Jamais deux points d'une même courbe.

**Pas de système à deux clics** : aucun geste n'attend un second clic.

## Comment c'est gardé

- Chaque point de contrôle a un `id` à lui, jamais redonné ; gardé à travers les points ajoutés ou retirés, les
  courbes fusionnées, le réancrage.
- Un pin, ce sont deux attributs de chaque point qu'il tient : `pin_kind` (0 aucun, 2 épinglé) et `pin_target`,
  l'id du point suivant sur un cycle (A → B → A pour deux, A → B → C → A pour trois). Aucune position.
- Après chaque écriture d'une courbe par un outil, après une sculpture et après le réancrage, les pins sont imposés
  de nouveau : ce qu'on a tiré mène, les autres le rejoignent.

## Tests

- `blender/test_loop_pins.py` : les règles, sans fenêtre.
- `blender/test_loop_pins_keys.py` : les gestes, avec de vrais événements dans un Blender sous `xvfb-run` (aucune
  fenêtre sur le bureau).

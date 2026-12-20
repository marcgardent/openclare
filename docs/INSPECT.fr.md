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
sont gardées dans le fichier ; toutes sont décochées au départ.

| Case | Dessine, hors des outils |
|---|---|
| Poles | les pôles du dernier résultat, sur lui ; pas tant qu'un outil des courbes est actif, où on les prendrait pour ses points |
| Curves | les courbes, sur l'objet et ses résultats |
| Seam, Hard, Soft | parmi elles, les courbes marquées Seam, marquées Sharp, ou ni l'un ni l'autre ; une courbe des deux marques est dessinée si l'une des deux cases est cochée |
| Helices | les arêtes du maillage que montre l'objet actif qui sont sur des hélices, en rouge, et leur nombre |
| Patches | le T-mesh du dernier remaillage, sur l'objet : ses rectangles, les patchs où sont posés les quads, chacun d'une couleur douce, avec leurs bords et les coupes de la disposition, tels que le calcul les a montrés ; gardé dans le fichier, sur l'objet, pour qu'un fichier rouvert les montre : quelque 35 Ko pour une Suzanne de 800 quads, ses lignes allégées au millième de sa taille |
| Symmetry | la coupe du miroir des courbes sur l'objet |

## Hélices

Une hélice est une boucle d'arêtes qui revient à côté d'elle-même, dans le même sens, sur un tour
entier, à quelque nombre de quads que ce soit : les boucles que compte la mesure *Helix loop edges*
([GLOSSARY.fr.md](GLOSSARY.fr.md)). Le moteur les trouve sur tout maillage de quads
(`openclare::metrics::helix_edges`, `openclare_helix_edges` dans l'interface C), une fois par forme :
sur le modèle du remaillage que montre l'objet, ou sur son propre maillage, résultat appliqué compris.
Un maillage de triangles n'en a pas et n'est pas transmis.

## Code

- `blender/openclare/base/inspect.py` : les cases, et l'outil actif.
- `blender/openclare/bridge/inspect.py` : le panneau ; les courbes triées par leurs marques
  (`curve_inspected`) et la fin du projet (`ended`), données aux courbes par leurs crochets.
- `blender/openclare/mesh_overlay/overlay.py` : `parts_drawn`, les courbes et la coupe.
- `blender/openclare/remesh/poles.py` : `drawn`.
- `blender/openclare/remesh/helices.py`, `blender/openclare/remesh/tmesh.py` (le T-mesh gardé par `watching.stop`).
- Test : `blender/test_inspect.py`.

# Density : exigences

*[English version](DENSITY.md)*

Décidé par Marc le 25 décembre 2026, pas encore écrit : d'ici là, les réglages du panneau *openclare* décrits dans le
[README](../README.md) s'appliquent.

## Le panneau

- **DEN-01** *Density* est un panneau à part, sous *Forms* et au-dessus de *Computed Mesh Overlay* : il dit quelles faces sont faites, combien ou de quelle taille, et où elles sont plus petites.
- **DEN-02** Chaque panneau ne lit que ceux au-dessus de lui : *Density* lit les Forms tant qu'elles sont activées, sinon l'objet ; *Computed Mesh Overlay* lit la taille des faces dans *Density* ; *openclare* lit les trois.
- **DEN-03** Le panneau vient avec *openclare* et part avec lui. Il n'a pas de croix, et *Add Modifier* ne le propose pas.
- **DEN-04** Un réglage sans effet avec le type et le mode choisis n'est pas affiché.
- **DEN-05** *Ask For*, le choix de l'*Output* et *For*, les nombres, les tailles, *Density*, *Factor*, *Adaptive Size*, *Quads per Turn* et *Quads Around Thin Parts* quittent le panneau *openclare* pour celui-ci. Les courbes suivies, *Symmetry*, *Carry*, *Shading* avec son *Angle* et les autres réglages du bloc *Remesh* y restent.

## Le type

- **DEN-06** Un menu dans l'en-tête, là où les autres panneaux ont leur croix, choisit le type de ce tableau.

| Section | Type | Ce qui est demandé | Niveau |
|---|---|---|---|
| Quads | *Quad Polycount* | un nombre de quads | stable |
| Quads | *Quad Size* | l'arête des quads | stable |
| Triangles | *Triangle Polycount* | un nombre de triangles, faits par openclare | Beta |
| Triangles | *Triangle Size* | l'arête des triangles, faits par openclare | Beta |
| Triangles | *Decimate* | un nombre de triangles, faits par le *Decimate* de Blender (Collapse) | stable |
| N-gons | *N-gon Polycount* | un nombre de quads, avant de fondre les parties plates | Beta |
| N-gons | *N-gon Size* | l'arête de ces quads | Beta |
| SubD Cage | *Cage Polycount* | un nombre de quads | Alpha |
| SubD Cage | *Cage Size* | l'arête des quads | Alpha |

- **DEN-07** Un type est proposé tant que les préférences montrent son niveau. Un objet dont le type est caché est remaillé comme aujourd'hui : les triangles par *Decimate*, les n-gons et les cages en quads.
- **DEN-08** Par nombre, le panneau montre le nombre et la même chose en part des faces de l'objet, les deux liés.
- **DEN-09** Par taille, il montre une seule *Size* tant qu'*Adaptive* est décoché, *Largest* et *Smallest* quand il est coché. *Size* et *Largest* sont la même valeur, avec la même pipette.

## Adaptive

- **DEN-10** *Adaptive* est une case à cocher. Décochée, une seule taille est visée partout : ni les courbures de la forme, ni ses parties fines, ni aucune peinture ne comptent. Leurs réglages sont gardés pour quand elle est cochée à nouveau.
- **DEN-11** Cochée, le panneau est en *Auto*, où la forme dit où les faces sont plus petites, ou en *Manual*, où un vertex group le dit. Il commence en *Auto*, et montre les réglages de ce tableau.

| Réglage | *Auto* | *Manual* |
|---|---|---|
| *Adaptive Size* | par nombre | non |
| *Quads per Turn* | par taille | non |
| *Quads Around Thin Parts* | oui | oui |
| *Vertex Group* | non | oui |
| *Factor* | non | par nombre |

- **DEN-12** En *Auto*, chaque remaillage lit la forme : il n'y a rien à calculer avant, et rien de périmé sauf les Forms, ce que le panneau dit alors.
- **DEN-13** *Show Density* montre sur l'objet la taille visée, dans les couleurs de Weight Paint, bleu où les faces sont les plus grandes et rouge où elles sont les plus petites. Elle est mesurée sans bloquer Blender, et à nouveau quand l'objet ou un réglage change.
- **DEN-14** Avec *Decimate*, *Adaptive* coché est le *Decimate* de Blender, qui suit toujours la forme : *Auto* n'a aucun réglage, et *Manual* ajoute le *Vertex Group*. *Show Density* n'est pas proposé. *Adaptive* décoché donne des triangles d'une seule taille faits par openclare, comme *Triangle Polycount* ; tant que les fonctions Beta sont cachées, la case reste cochée, grisée.
- **DEN-15** Avec *SubD Cage*, *Adaptive* n'est pas affiché : une cage a une seule taille.

## Auto et Manual

- **DEN-16** *Make Editable* écrit la densité d'*Auto* dans un nouveau vertex group de l'objet, *Density*, le rend actif et passe en *Manual*. Il ne remplace aucun groupe et ne change rien d'autre au maillage.
- **DEN-17** La flèche à côté propose *New from the Shape*, qui fait la même chose, et les vertex groups de l'objet : en choisir un passe en *Manual* avec lui, et n'écrit rien.
- **DEN-18** *Weight Paint*, en *Manual*, ouvre ce mode avec le groupe actif. *Make Editable* ne quitte pas le mode où est l'objet.
- **DEN-19** Par taille, un poids de 0 donne *Largest* et un poids de 1 *Smallest*. Par nombre, *Factor* dit combien de fois plus de faces un poids de 1 reçoit qu'un poids de 0, à surface égale ; il vaut 4 au départ.
- **DEN-20** Par nombre, là où la forme demande des faces plus petites que ce que *Factor* permet, *Make Editable* dit sur quelle part de l'objet, et le *Factor* qui suffirait.
- **DEN-21** *Back to Auto* revient aussitôt à la forme. Le vertex group reste sur l'objet, et rien ne le lit.
- **DEN-22** La peinture est gardée et lue quoi que devienne l'objet, et le panneau dit que l'objet a changé depuis.
- **DEN-23** En *Manual* sans vertex group, le panneau en avertit, et seules les parties fines ont des faces plus petites.
- **DEN-24** Enlever le panneau n'enlève aucun vertex group.

## Mise en place

- **DEN-25** *Start Default* et les questions de *Enable Remesh Project* règlent *Quad Size* avec *Adaptive* coché, décoché pour *Hard Surface* ; la réponse *3D print or collision* règle *Decimate*.
- **DEN-26** Les *Shape Presets* règlent *Adaptive*, *Adaptive Size*, *Quads per Turn* et *Quads Around Thin Parts*. Ils laissent le type, le nombre, les tailles et la peinture tels quels.
- **DEN-27** Un objet réglé avant ce panneau s'ouvre en *Manual* sur le vertex group de sa *Density* s'il en a une, sinon en *Auto* avec ses réglages, ou avec *Adaptive* décoché quand ils sont tous à 0. C'est la seule exception à OCP-08 de [MESH_OVERLAY_IMPLEMENTATION.md](MESH_OVERLAY_IMPLEMENTATION.md).
- **DEN-28** *Density from Shape* disparaît, *Make Editable* prend sa place. *Make Editable* et *Quads Around Thin Parts* sont montrés à tous, et non comme des fonctions Beta.

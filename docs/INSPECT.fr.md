# Openclare Inspect et Forms : exigences

*[English version](INSPECT.md)*

## Ce que la vue montre

- **INS-01** Un outil montre toujours ce qu'il modifie : *Draw on Mesh* les courbes et la coupe de leur miroir, *Poles* les pôles sur le résultat.
- **INS-02** Hors de son outil, chacun n'est dessiné que si sa case de INS-05 est cochée.
- **INS-03** Les pôles ne sont pas dessinés tant qu'un outil des courbes est actif, quoi que dise leur case.
- **INS-04** Une fois le modèle affiché appliqué comme maillage de l'objet, les courbes et la coupe ne sont plus dessinées que par leurs outils, et les pôles ne le sont plus.

## Le panneau

- **INS-05** Le panneau *Openclare Inspect*, dans la barre latérale de la vue 3D, onglet *openclare*, contient les cases de ce tableau.

| Section | Case | Dessine |
|---|---|---|
| Inputs | Curves | les courbes, sur l'objet et ses résultats |
| Inputs | Strict, Loose | parmi les courbes, celles de ce *Follow* |
| Inputs | Let Go | les courbes de INS-37 et INS-39 sur une bande rouge, quoi que disent Strict et Loose, et leur nombre |
| Inputs | Symmetry | la coupe du miroir des courbes |
| Inputs | Hard Edges | les arêtes plus vives que l'*Angle* réglé dessous, en trait plein quand des quads de la taille demandée peuvent les suivre, pâles quand elles sont trop petites pour eux, et leur nombre |
| Inputs | Marked Sharp, Marked Seams | les arêtes du maillage propre de l'objet qui portent cette marque, dans la couleur d'une courbe de cette marque |
| Outputs | Poles | les pôles du dernier résultat, sur lui |
| Outputs | Helices | les arêtes de INS-40, en rouge, et leur nombre |
| Outputs | Patches | les rectangles du T-mesh du dernier remaillage, chacun d'une couleur douce, avec leurs bords et les coupures du découpage |

- **INS-06** Les cases appartiennent à la scène et sont enregistrées, sauf *Hard Edges*, qui appartient à la session.
- **INS-07** Toutes sont décochées au départ, sauf *Strict*, *Loose* et *Let Go*, qui ne montrent rien tant que *Curves* n'est pas cochée.
- **INS-08** Le T-mesh est enregistré sur l'objet, ses lignes allégées au millième de la taille du modèle.

## Les arêtes faites courbes

- **INS-09** Le remaillage ne suit les arêtes de l'objet qu'à travers des courbes.
- **INS-10** Le panneau *Computed Mesh Overlay* en fait des courbes, selon CPT-01 à CPT-17 de [MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md) et OCP-01 à OCP-17 de [MESH_OVERLAY_IMPLEMENTATION.md](MESH_OVERLAY_IMPLEMENTATION.md) ; INS-11 à INS-16 sont celles des courbes de INS-17.
- **INS-11** Les arêtes vives sont celles que les quads demandés à ce moment peuvent suivre, cherchées sur l'objet avec ses modificateurs ; changer la taille ensuite ne les convertit pas de nouveau.
- **INS-12** Les arêtes sont jointes en suites, une courbe chacune, coupées à chaque embranchement, avec un point de contrôle à chaque bout et à chaque coin, et autant d'autres qu'il en faut pour tenir la ligne.
- **INS-13** Les courbes vont dans un nouveau calque pour chaque source, qui porte son nom : *Hard Edges*, *Marked Sharp*.
- **INS-14** Les courbes sont *Strict* ; celles de *Marked Sharp* portent la marque Sharp, celles de *Hard Edges* aucune.
- **INS-15** Avec un miroir, seules les courbes qui atteignent le côté dessiné sont gardées.
- **INS-16** Le remaillage suit aussitôt le calque écrit.
- **INS-17** Les questions de *Enable Remesh Project* écrivent en courbes les arêtes que désignent les réponses ; *Start Default* n'en écrit aucune.
- **INS-18** Si les anciens réglages d'un fichier faisaient lire directement les arêtes, le panneau dit qu'ils ne sont plus lus.

## Forms

- **INS-19** Les **Forms** sont la forme de l'objet sans les détails plus petits que *Detail Size* ; à 0, la valeur de départ, il n'y en a pas.
- **INS-20** Une face dont l'arête la plus courte atteint le Detail Size garde sa place, mesurée sur les faces de l'objet et non sur leurs triangles.
- **INS-21** Les arêtes vives restent vives dans les Forms, chacune en une ligne d'arêtes.
- **INS-22** Les Forms restent dans l'épaisseur du grain autour de l'objet, et à moins de la moitié du Detail Size.
- **INS-23** Un objet sans détail plus petit que le Detail Size est ses propres Forms.
- **INS-24** Régler le Detail Size ne fabrique rien ; *Make Forms* les fabrique sans bloquer Blender, puis les montre.
- **INS-25** *Stop Forms*, ou un autre Detail Size, arrête le moteur, et les Forms d'avant restent.
- **INS-26** Des Forms faites pour une autre forme, une autre échelle ou un autre Detail Size sont dites périmées ; on peut les montrer, et rien ne les lit.
- **INS-27** Avec un Detail Size, et les Forms activées (OCP-11 de [MESH_OVERLAY_IMPLEMENTATION.md](MESH_OVERLAY_IMPLEMENTATION.md)), le remaillage, les *Degrees* du calque calculé (OCP-03), les questions de *Enable Remesh Project* et la case *Hard Edges* du panneau lisent les Forms.
- **INS-28** Ils fabriquent les Forms s'il n'y en a pas, sauf la case *Hard Edges*, qui demande de les faire.
- **INS-29** Le remaillage ne lit sur les Forms aucune arête vive d'après son angle ; la densité peinte, les matériaux, les courbes et les pôles sont repris de l'objet.
- **INS-30** Les quads faits sur les Forms sont posés sur l'objet, chaque sommet au point le plus proche dont la face regarde du même côté.
- **INS-31** La ligne de commande prend le Detail Size par `--detail-size`, une longueur ou une part de la diagonale comme `0.5%`.

### Sculpting the Forms

- **INS-32** *Edit Forms* cache l'objet et ouvre une copie de ses Forms en Sculpt Mode, où tous les outils de Blender marchent.
- **INS-33** *Done*, ou un autre objet rendu actif, enregistre la copie comme Forms ; *Cancel*, ou la copie supprimée, n'enregistre rien.
- **INS-34** Le maillage de l'objet n'est jamais modifié.
- **INS-35** Les Forms sculptées sont gardées et lues quoi que deviennent l'objet et le Detail Size, contre INS-26, et le panneau dit que l'objet a changé depuis.
- **INS-36** *Make Forms Again* les remplace, après confirmation.

## Courbes lâchées

- **INS-37** Un remaillage qui ne peut pas tenir ses courbes Strict ne fait rien, et les nomme dans le panneau avec quoi faire : plus de quads ou des quads plus petits, ou des courbes plus simples.
- **INS-38** Les noms restent jusqu'au remaillage suivant.
- **INS-39** Un remaillage qui fait un maillage dit combien de courbes Loose aucune arête ne suit.

## Hélices

- **INS-40** Une hélice est une boucle d'arêtes qui revient à côté d'elle-même, dans le même sens, tout au long d'un tour, comme dans [GLOSSARY.fr.md](GLOSSARY.fr.md).
- **INS-41** Les hélices sont cherchées sur le modèle affiché ou sur le maillage propre de l'objet, une fois par forme, et seulement sur un maillage manifold.

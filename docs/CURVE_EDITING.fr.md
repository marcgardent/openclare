# Les courbes et le remaillage : exigences

*[English version](CURVE_EDITING.md)*

Ce qu'openclare ajoute aux courbes de [MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md), dont les mots sont repris ici.

## Ce que demande une courbe

- **CUR-01** Une courbe demande au résultat une ligne d'arêtes le long d'elle.
- **CUR-02** Le remaillage suit les courbes de tous les calques cochés dans le panneau *Openclare*, avec leurs images par le miroir.
- **CUR-03** Chaque courbe a les réglages de ce tableau, dans le panneau *Curve*.

| Réglage | Au départ | Effet |
|---|---|---|
| *Remesh With* | coché | décoché, la courbe est gardée et dessinée en gris, et le remaillage se fait sans elle |
| *Follow* | *Strict* | *Strict* selon CUR-05, *Loose* selon CUR-08 |
| *Sharp*, *Seam* | décochés | les arêtes du résultat le long de la courbe portent cette marque |
| *Mirror* X, Y, Z | décochés | des copies de la courbe par rapport à ces plans du modèle, sauf ceux qu'elle traverse |

- **CUR-04** *Sharp* et *Seam* se règlent aussi pour les courbes à venir, dans l'en-tête, et sur les courbes dont un point est sélectionné, par Ctrl E ou le menu *Curve*, *Mark*.

## Strict et Loose

- **CUR-05** Un remaillage tient toutes les courbes *Strict*, ou ne fait aucun maillage et nomme celles qu'il n'a pas pu tenir, sauf CUR-07.
- **CUR-06** Avant de renoncer à une courbe *Strict*, le moteur lâche les arêtes vives qu'il a trouvées d'après leur angle, d'abord celles à moins de deux quads de la courbe, puis toutes.
- **CUR-07** Un *Draft* fait un maillage même s'il lâche une courbe *Strict*, et le dit.
- **CUR-08** Une courbe *Loose* est suivie là où elle peut l'être, et lâchée ailleurs, sans nouvel essai pour elle.
- **CUR-09** Une courbe qui passe sur plusieurs morceaux du modèle est coupée, et chaque morceau suit la partie posée sur lui.
- **CUR-10** Les courbes lâchées sont signalées selon INS-37 à INS-39 de [INSPECT.fr.md](INSPECT.fr.md).

## Rangées de quads

- **CUR-11** Chaque courbe que suit le remaillage montre une rangée de quads de chaque côté, tant que le modèle lui-même est l'objet actif, et non un résultat d'une ancienne version, et qu'il a un projet de remaillage (Enable Remesh Project, ou des modèles faits et non appliqués). Sans projet, les courbes ne sont que des lignes, sans taille au-dessus de la liste ni compte à côté d'elles, même si un autre objet du même maillage a un projet.
- **CUR-12** La taille d'un quad est celle que le moteur prévoit à cet endroit, d'après la forme, la densité peinte et le nombre ou les tailles demandés.
- **CUR-13** Tant que le moteur n'a pas lu la forme, hors du thread principal, la taille est la même partout : *Largest* avec *Sizes*, sinon le côté d'autant de carrés égaux que de quads demandés.
- **CUR-14** Au-dessus de la liste, le panneau donne la plus petite et la plus grande taille, ou dit que la taille est la même partout et pourquoi.
- **CUR-15** Sur une arête vive, la rangée se plie, un côté sur chaque face.
- **CUR-16** Un quad est rouge si la courbe tourne plus serré que sa taille de ce côté.
- **CUR-17** Un quad est rouge si un bord, une autre courbe ou la courbe elle-même passe à côté, à moins de 45 degrés, plus près que sa taille.
- **CUR-18** Chaque bout d'une courbe ouverte porte un point rouge, car il y faut un pôle.
- **CUR-19** Les rangées montrent ce que les réglages demandent, pas ce qu'un remaillage a fait.

## La liste

- **CUR-20** Le panneau *Curves*, sous la liste des calques, liste les courbes du calque actif, avec *Remesh With*, le nom et un œil qui cache la courbe dans la vue sans la retirer du remaillage.
- **CUR-21** Chaque rangée de la liste dit combien d'arêtes prend la courbe, combien de ses quads sont rouges et si elle a deux bouts, et prévient dès qu'un quad est rouge.
- **CUR-22** La croix à côté de la liste supprime la courbe choisie, et *Clear* les supprime toutes.
- **CUR-23** Les objets courbes d'un ancien openclare ne sont pas lus par le remaillage ; *Convert Old Curves* en fait des courbes du calque actif, avec leurs marques.

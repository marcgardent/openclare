# Shading : exigences

*[English version](SHADING.md)*

Décidé par Marc le 25 décembre 2026, pas encore écrit : d'ici là, les réglages du bloc *Output* décrits dans le
[README](../README.md) s'appliquent.

## Le panneau

- **SHD-01** *Shading* est un panneau à part, sous *openclare* : il dit comment les faces du résultat sont ombrées, et ne lit que le résultat.
- **SHD-02** Le panneau vient avec *openclare* et part avec lui, comme *Density* (DEN-03 de [DENSITY.fr.md](DENSITY.fr.md)). Il n'a pas de croix, *Add Modifier* ne le propose pas, et *Show openclare In* le place avec les autres panneaux.
- **SHD-03** Le bloc *Output* quitte le panneau *openclare*, et ses réglages deviennent ceux de ce tableau.

| Réglage d'*Output* | Ce qu'il devient |
|---|---|
| *Shading* | le menu de SHD-04 |
| *Angle*, pour l'ombrage | *Angle*, par SHD-05 |
| *Angle*, pour les N-gons | *Flat Parts Angle*, dans *Density* (DEN-28) |
| *Carry* : *Sharp* | aucun réglage : toujours fait, par SHD-14 |
| *Carry* : *Materials* | aucun réglage : toujours fait, par SHD-17 |

- **SHD-04** Un menu dans l'en-tête, là où les autres panneaux ont leur croix, choisit l'ombrage de ce tableau.

| Ombrage | Ce qu'on voit |
|---|---|
| *By Angle* | les faces lisses, mais nettes aux arêtes plus vives que l'*Angle* et à celles marquées sharp |
| *Smooth* | les faces lisses, mais nettes aux arêtes marquées sharp |
| *Flat* | chaque face plate |

- **SHD-05** *Angle* n'est affiché qu'avec *By Angle*. *Smooth* et *Flat* n'ont aucun réglage, et le panneau dit ce qu'ils font.

## Sur le résultat

- **SHD-06** Changer un réglage du panneau se voit aussitôt sur le résultat, sans autre remaillage. Les sommets et les faces ne changent pas.
- **SHD-07** Un seul ombrage sert à *Draft* et à *Refined*. Il ne change jamais *Source* ni les Forms.
- **SHD-08** Tant que la source est affichée, les réglages peuvent être changés, et le panneau dit que seul un résultat est ombré.
- **SHD-09** Le résultat affiché dans l'objet a l'ombrage du panneau, *By Angle* compris, après chaque remaillage et quand le fichier est rouvert.
- **SHD-10** L'ombrage agit sur le résultat de *Decimate* comme sur les autres.
- **SHD-11** L'ombrage agit aussi sur le résultat de *SubD Cage*, sur sa forme subdivisée, celle qui est affichée (DEN-29).
- **SHD-12** *Apply* écrit l'ombrage affiché dans le maillage. Avec *By Angle*, les arêtes plus vives que l'*Angle* sont alors marquées sharp. Pour une cage, ce sont les arêtes dont la ligne subdivisée est plus vive que l'*Angle*.
- **SHD-13** Le moteur ne reçoit pas l'ombrage.

## Marques sharp

- **SHD-14** Les arêtes du résultat le long d'une courbe marquée *Sharp* sont toujours marquées sharp, comme celles le long d'une courbe marquée *Seam* sont toujours des seams.
- **SHD-15** Une arête marquée sharp sur l'objet est reportée par la courbe qui en est faite, avec *Marked Edges* dans *Computed Mesh Overlay*. Sans cette courbe, elle n'est pas reportée.
- **SHD-16** SHD-14 et SHD-15 ne valent pas pour *Decimate*, qui ne suit aucune courbe : les marques de son résultat sont celles que Blender laisse.

## Matériaux

- **SHD-17** Chaque face du résultat prend toujours le matériau de la surface où elle est posée, quel que soit le type, et même avec un seul matériau.
- **SHD-18** Les bords entre matériaux ne sont suivis en lignes d'arêtes qu'avec *Materials* dans *Computed Mesh Overlay*. Sans lui, une face à cheval sur un bord prend l'un des deux matériaux.
- **SHD-19** Prendre les matériaux est stable, et non plus en Beta : cacher les fonctions expérimentales n'enlève aucun matériau.

## Mise en place

- **SHD-20** Les *Shape Presets* règlent l'ombrage, *Angle* et *Flat Parts Angle*, par ce tableau pour ceux qui sont livrés. Un preset enregistré par l'utilisateur contient les trois.

| Preset | Ombrage | *Angle* et *Flat Parts Angle* |
|---|---|---|
| *Default*, *Hard Surface* | *By Angle* | 30 degrés |
| *Low Poly* | *By Angle* | 40 degrés |
| *Organic*, *Animation*, *Scan* | *Smooth* | 30 degrés |

- **SHD-21** Une fois réglés, *Angle* et *Flat Parts Angle* sont deux valeurs : changer l'une laisse l'autre.
- **SHD-22** *Enable Remesh Project* ne demande rien sur l'ombrage : il prend celui du preset que les réponses choisissent, et *Start Default* celui de *Default*.

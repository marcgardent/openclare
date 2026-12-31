# Normal map : exigences

*[English version](NORMAL_MAP.md)*

Le moteur cuit lui-même la normal map, pas Blender : décidé par Marc. Le calcul est ici ; le panneau qui le demande appartient à openclare PRO.

## Ce qui est cuit

- **NRM-01** D'une surface détaillée (la *source*) et d'une plus simple qui a une carte UV (la *cible*), le moteur fait une normal map en espace tangent, de la largeur et de la hauteur demandées.
- **NRM-02** Chaque texel dont le centre est sous une face de la cible est couvert : il est lu une fois, à ce centre, sauf si la carte est lissée (NRM-24).
- **NRM-03** La source est lue comme elle est ombrée : ses normales lissées là où elle est lisse, celles de ses faces là où elle est plate, et de chaque côté d'une arête vive la normale de ce côté.
- **NRM-04** Une cuisson impossible (taille nulle, portée qui n'est pas positive, tableaux qui ne vont pas ensemble, face qui nomme un sommet absent) donne une erreur qui dit pourquoi.

## Où la source est lue

- **NRM-05** Depuis le point de la cible que le texel représente, la source est cherchée le long de la normale de la cible, dans les deux sens, pas plus loin que la *portée*.
- **NRM-06** Seul compte ce qui regarde du même côté que la cible, et le plus proche. L'autre côté d'un doigt n'est jamais lu.
- **NRM-07** La direction suivie est mélangée entre les normales des sommets de la cible, qui ne sautent pas à une arête vive : la source est lue sans trou des deux côtés.
- **NRM-08** Là où rien n'est rencontré, c'est le point de la source le plus proche, dans la portée et regardant du même côté que la cible, qui est lu. S'il n'y en a pas, le texel a la couleur plate. Les deux sont comptés (*astray*).
- **NRM-09** Une source qui passe par la cible, comme les côtés plats d'une pièce mécanique, y est rencontrée.

## Le repère

- **NRM-10** La carte est écrite dans le repère de MikkTSpace, où Blender, Unreal et Unity la relisent : la normale et la tangente mélangées entre les coins du triangle, sans être ramenées à la longueur 1, et la bitangente faite des deux.
- **NRM-11** Les normales des coins de la cible sont données, arêtes vives comprises.
- **NRM-12** Les tangentes des coins sont données aussi, telles que `Mesh.calc_tangents` de Blender les donne, ou calculées par le moteur sur les triangles donnés.
- **NRM-13** Les tangentes du moteur sont celles de Blender sur un maillage de triangles. Sur des quads, non : Blender les prend entiers, le moteur par leurs deux triangles. Les tangentes à donner sont celles du maillage qui sera montré.
- **NRM-14** Un îlot posé en miroir a sa bitangente dans l'autre sens, et ne partage jamais une tangente avec un îlot qui ne l'est pas.

## Les couleurs

- **NRM-15** Le rouge va selon u, le vert selon v, le bleu vers l'extérieur de la surface, de 0 à 1 avec 0,5 pour zéro : (0,5, 0,5, 1) est la normale de la cible.
- **NRM-16** Le vert regarde vers le haut de l'image (OpenGL : Blender, Unity) ou vers le bas (DirectX : Unreal), selon la demande. Rien d'autre ne change.
- **NRM-17** Là où la source se renverse au-delà du plan de la cible, le bleu passe sous 0,5, et y est laissé.

## Autour des îlots

- **NRM-18** Les texels à moins de *padding* d'une face la prolongent, pour qu'un moteur de rendu qui lit entre deux texels sur une couture trouve la même normale des deux côtés.
- **NRM-19** Là où prolonger d'un texel tournerait la normale vers l'intérieur de la cible, la normale du bord est gardée.
- **NRM-20** Un texel sans face et hors du padding ne contient aucun nombre : c'est à ce qui fait l'image de le remplir.

## Lissage

Une lecture unique choisit un point de ce que couvre un texel : un détail plus fin qu'un texel ressort alors en grain. Le lissage se demande, et il est coupé par défaut.

- **NRM-24** Un texel peut être lu *n* fois par côté, à intervalles réguliers, *n* de 1 à 8 : il tient la moyenne des normales lues, ramenée à la longueur 1. Avec *n* = 1, la valeur par défaut, il est lu à son centre, et la carte est celle d'une cuisson sans lissage.
- **NRM-25** Parmi les points lus, comptent ceux qui sont sur une face de la cible, quelle qu'elle soit : la moyenne est celle de la surface que couvre le texel. Un texel couvert tient alors la moyenne des texels couverts d'une carte *n* fois plus large. Si aucun point n'est sur une face (une face plus fine que l'écart entre les points), le texel est lu à son centre.
- **NRM-26** Un texel au-delà d'un îlot (NRM-18) est lu en autant de points, chacun prolongeant la face comme le fait son centre.
- **NRM-27** Les texels couverts restent les mêmes. Un texel compte comme *égaré* quand plus de la moitié de ses lectures le sont.

`bench/smoothing.py` mesure ce que le lissage gagne, contre une carte à 64 lectures par texel, et ce qu'il coûte.

## À côté de Cycles

`bench/normal_map.py` cuit les mêmes objets avec Cycles (*Selected to Active*, un échantillon) et avec le moteur, sur les mêmes cartes UV, les mêmes tangentes et la même taille, et mesure l'angle entre les deux normales dans chaque texel. Blender 5.3.1.

Triangles, texels de côté, et angle entre les deux cartes :

| Cas | Source | Cible | Taille | Moyenne | Médiane | 99 % sous | Pire | Plus de 1° | Plus de 5° |
|---|---|---|---|---|---|---|---|---|---|
| `panel` : boîte, blocs à arêtes vives, plate | 2 860 | 12 | 1024 | 0,029° | 0,0016° | 0,002° | 81° | 0,04 % | 0,04 % |
| `part` : pièce mécanique, arêtes arrondies | 2 238 | 406 | 1024 | 0,002° | 0,0015° | 0,022° | 0,5° | 0,00 % | 0,00 % |
| `ogre` : sculpture, quads | 199 764 | 6 096 | 1024 | 0,605° | 0,0037° | 0,067° | 167° | 0,94 % | 0,93 % |
| `ogre-flat` : même, source ombrée plate | 199 764 | 6 096 | 1024 | 0,612° | 0,0024° | 4,597° | 172° | 1,11 % | 0,99 % |
| `ogre-triangles` : même, cible en triangles | 199 764 | 6 096 | 1024 | 0,581° | 0,0037° | 0,062° | 169° | 0,92 % | 0,90 % |
| `ogre-mirrored` : même, un îlot sur deux en miroir | 199 764 | 6 096 | 1024 | 0,596° | 0,0046° | 0,081° | 159° | 0,93 % | 0,92 % |
| `rose` : pétales fins | 140 336 | 6 650 | 1024 | 23,183° | 0,0237° | 163,550° | 180° | 28,64 % | 28,46 % |
| `ogre_hp` : la sculpture entière | 4 686 394 | 6 052 | 2048 | 0,719° | 0,0031° | 12,005° | 169° | 1,11 % | 1,09 % |

- **NRM-21** Là où les deux lisent le même endroit, les deux cartes sont les mêmes : la moitié des texels sont à moins de 0,005 degré les uns des autres sur toutes les formes sauf *rose* (0,03).
- **NRM-22** Elles diffèrent là où plusieurs couches sont dans la portée : Cycles prend la première rencontrée depuis l'extérieur, le moteur la plus proche qui regarde du même côté que la cible (NRM-06). Relus par le lancer de rayons de Blender, chacun selon sa règle, ce sont 83 à 98 %, selon le cas, des texels écartés de plus de 1 degré.
- **NRM-23** Le reste est une arête de la source que le rayon touche ou frôle, ou un endroit où Cycles ne rencontre rien et où le moteur prend le point le plus proche. Le script compte ce qu'aucune vérification n'explique.

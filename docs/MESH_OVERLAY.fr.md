# Mesh Overlay : exigences

*[English version](MESH_OVERLAY.md)*

## Mots

- **Courbe** : courbe de Bézier, ouverte ou fermée, posée sur la surface d'un maillage.
- **Point** : point de contrôle d'une courbe, avec deux poignées.
- **Segment** : partie d'une courbe entre deux points qui se suivent.
- **Ligne** : tracé de la courbe sur la surface.
- **Bout** : premier ou dernier point d'une courbe ouverte, ou son seul point.
- **Point intérieur** : tout point qui n'est pas un bout, donc tout point d'une courbe fermée.
- **Coin** : point dont les deux poignées sont libres l'une de l'autre, parce que l'une au moins est *Vector* ou *Free*.
- **Types de poignée** : *Automatic* suit les points voisins et reste dans l'axe de l'autre ; *Vector* vise le point voisin ; *Aligned* reste dans l'axe de l'autre avec sa propre longueur ; *Free* ne dépend de rien.
- **Modèle** : objet que désigne DON-02.
- **Surface** : maillage du modèle tel que la vue le montre.
- **Taille du modèle** : diagonale de sa boîte englobante.
- **Bord** : ligne où la surface s'arrête.
- **Membre** : partie du modèle dont on peut faire le tour, un bras par exemple.
- **Arête vive** : arête du maillage que désignent DES-12 et DES-13.
- **Calque** : ensemble de courbes d'un maillage, en anglais *Mesh Overlay*.
- **Calque calculé** : ensemble de courbes faites depuis les arêtes du modèle, selon CPT-02, qu'aucun outil n'édite. Il n'est pas un des calques du maillage.
- **Croisement** : endroit où les lignes de deux courbes différentes du même calque se coupent.
- **Pin** : deux points ou plus de courbes différentes du même calque, tenus au même endroit.
- **Pin mou** : croisement qu'aucun pin ne tient.
- **Coupe** : ligne où le plan du miroir coupe la surface.
- **Côté dessiné** : côté du miroir où l'on dessine ; l'autre est le côté des images.
- **Pin de miroir** : point tenu sur la coupe.
- **Point épinglé** : point tenu par un pin ou par un pin de miroir.
- **Outil** : une entrée du tableau de OUT-05 ; *Draw On Mesh* est l'ensemble qui les contient.
- **Geste** : une action de l'appui au relâché, ou d'une touche jusqu'à RAC-16 ou RAC-35.
- **Trait** : ce que la souris trace pendant un geste de *Draw* ou de *Ring*.
- **Vide** : endroit de la vue sans point, poignée ni ligne à prendre, sur le modèle ou à côté.
- **Souris** : le pointeur, que la souris ou le stylet le déplace.

## Calques

- **CAL-01** Un maillage peut porter plusieurs calques.
- **CAL-02** Un seul calque est actif, et les outils ne dessinent que dans celui-là et ne prennent que ses courbes.
- **CAL-03** Dessiner sur un maillage sans calque en crée un, selon CAL-09.
- **CAL-04** Le panneau des propriétés permet d'ajouter, de supprimer, de vider, de renommer, de cacher et d'activer un calque.
- **CAL-05** Vider un calque, ou supprimer un calque qui porte des courbes, demande confirmation.
- **CAL-06** Un calque caché n'est pas dessiné, et aucun outil ne prend ses courbes.
- **CAL-07** Chaque calque garde ses propres arrimages, même quand plusieurs calques portent sur le même maillage.
- **CAL-08** Les réglages de courbe propres à un programme ne relèvent pas de cette spécification.
- **CAL-09** Un calque qui vient d'être ajouté devient actif.
- **CAL-10** Quand le calque actif est supprimé, le suivant de la liste devient actif, sinon le dernier.
- **CAL-11** Tout geste qui dessine dans un calque actif caché est refusé selon GES-16.
- **CAL-12** L'utilisateur peut faire des courbes des arêtes sélectionnées du maillage, dans un nouveau calque, qui devient actif selon CAL-09, ou ajoutées au calque actif.
- **CAL-13** Les arêtes sélectionnées sont jointes en chaînes, une courbe chacune, coupées là où elles bifurquent et là où leurs marques changent ; une chaîne qui se referme donne une courbe fermée, et chaque courbe porte les marques de ses arêtes.
- **CAL-14** Ajouter des courbes au calque actif laisse celles qu'il a telles qu'elles sont, et est refusé tant qu'il est caché, ou quand il n'y en a pas.
- **CAL-15** Avec un miroir, celui du calque où l'on écrit, seules les courbes qui atteignent le côté dessiné de MIR-05 sont faites.
- **CAL-16** Faire des courbes d'arêtes sélectionnées est un seul pas d'annulation, et ne change ni le maillage, ni ses marques, ni la sélection.

## Calque calculé

- **CPT-01** Un objet peut porter un calque calculé, qui s'ajoute, se règle et s'enlève comme un modificateur, et qui est gardé à part du maillage et de ses calques.
- **CPT-02** Ses courbes sont faites des arêtes du modèle que trouvent les sources cochées dans ce tableau.

| Source | Les arêtes qu'elle trouve | Ses réglages |
|---|---|---|
| *Marked Edges* | celles marquées sharp, celles marquées comme coutures | laquelle des deux marques, les deux au départ |
| *Degrees* | celles dont les deux faces tournent de plus d'un angle | l'angle, 30 degrés au départ, et la forme où il est mesuré, selon CPT-03 |
| *Materials* | celles entre deux faces de matériaux différents | aucun |

- **CPT-03** *Degrees* mesure l'angle sur le modèle ou, si le programme en a une et qu'elle est activée, sur une forme lissée de celui-ci, faite avant le calque calculé, au choix de l'utilisateur ; dans les deux cas, les courbes sont posées sur le modèle.
- **CPT-04** Une arête que plusieurs sources trouvent donne une seule courbe, celle de la première d'entre elles dans l'ordre de CPT-02.
- **CPT-05** Les arêtes que trouve une source sont jointes en suites, une courbe chacune, coupées à chaque embranchement et là où leurs marques changent, avec un point à chaque bout et à chaque coin, et autant d'autres qu'il en faut pour tenir la ligne.
- **CPT-06** Une courbe de *Marked Edges* porte les marques de ses arêtes ; celles des autres sources n'en portent aucune.
- **CPT-07** Avec un miroir, celui de MIR-03, seules les courbes qui atteignent le côté dessiné de MIR-05 sont gardées.
- **CPT-08** Les courbes sont calculées quand l'utilisateur le demande, avec *Compute*, ou quand une action du programme en a besoin ; changer le maillage ou un réglage ne calcule rien.
- **CPT-09** *Compute* laisse le programme libre pendant ce temps et peut être arrêté ; arrêté, il laisse les courbes d'avant.
- **CPT-10** Dès que le maillage, un réglage ou la forme lissée de CPT-03 a changé, le calque calculé est dit périmé, et ses courbes restent affichées jusqu'au prochain *Compute*.
- **CPT-11** Le panneau dit combien il y a de courbes, en tout et pour chaque source, ou qu'aucune arête n'a été trouvée.
- **CPT-12** Le calcul ne change ni le maillage ni ses calques.
- **CPT-13** Les courbes calculées sont dessinées en pointillé, sans points, dans la couleur de leurs marques.
- **CPT-14** Aucun outil ne prend une courbe calculée, et un clic sur l'une d'elles dit, selon GES-16, qu'il faut l'appliquer pour l'éditer.
- **CPT-15** *Apply* met les courbes, telles qu'elles sont affichées, dans un nouveau calque du maillage, selon CAL-09, et enlève le calque calculé, en une seule étape d'annulation.
- **CPT-16** Les courbes appliquées sont des courbes comme les autres : tous les outils les éditent, et elles ne sont plus calculées.
- **CPT-17** *Apply* est grisé tant qu'il n'y a pas de courbe, et pendant leur calcul.
- **CPT-18** Les arêtes vives que *Degrees* trouve sont gardées à part des courbes, et appliquées avec elles. Un maillage fait pour être subdivisé a un pli complet là où une courbe suivie longe l'une d'elles, quel que soit son angle : une courbe de *Degrees*, d'une couture ou dessinée. Les courbes sont les mêmes avec et sans elles.

## Données

- **DON-01** Les arrimages et les pins sont des attributs de point ordinaires, ceux de ce tableau.

| Attribut | Type | Contenu |
|---|---|---|
| `position` | float3 | dernière position calculée du point, dans le repère de DON-04 |
| `surface_vertices` | int3 | les trois sommets du triangle retenu selon ARR-05, −1 trois fois si le point n'est pas arrimé |
| `surface_bary` | float2 | poids `u` et `v` des deuxième et troisième sommets du triangle ; celui du premier vaut 1 − u − v |
| `surface_face` | int | numéro caché de la face, gardé selon FAC-02 |
| `id` | int | identifiant du point, à partir de 1, unique dans son calque et jamais réutilisé |
| `pin_kind` | int8 | 0 : aucun pin ; 2 : tenu par un pin ; 1 : réservé |
| `pin_target` | int | `id` du point suivant du même pin, en boucle ; 0 sans pin |
| `mirror_axis` | int8 | 0 : aucun ; 1, 2, 3 : point tenu sur la coupe du miroir X, Y, Z |

- **DON-02** Chaque calque désigne l'objet qui lui sert de modèle.
- **DON-03** Les poignées sont stockées comme des points de l'espace, recalculés selon ARR-10 quand la surface bouge.
- **DON-04** Les positions et les poignées sont écrites dans le repère du modèle de DON-02.
- **DON-05** Un point non arrimé garde sa position jusqu'à ce que ARR-12 ou SUI-04 l'arrime.

## Fichiers venus d'ailleurs

- **FIC-01** Les calques d'un fichier ouvert, et ceux de ce qui est ajouté ou lié depuis un autre, sont vérifiés avant tout usage.
- **FIC-02** Une courbe est écartée quand une coordonnée d'un de ses points ou d'une de ses poignées n'est pas un nombre, ou dépasse 10¹² en taille.
- **FIC-03** Un pin dont les points ne se suivent pas en boucle est défait, de même qu'un pin de miroir sur aucun des trois plans. Les points restent où ils sont.
- **FIC-04** Un arrimage sur un sommet que le maillage n'a pas, ou avec des poids qu'aucun triangle ne donne, n'est pas suivi : le point est arrimé de nouveau depuis sa position.
- **FIC-05** Un `id` porté par deux points, ou trop grand pour que d'autres le suivent, est redonné ; les pins sont gardés.
- **FIC-06** Ce que FIC-02 et FIC-03 retirent est compté dans la barre d'état, une fois. Le fichier sur le disque ne change pas tant qu'il n'est pas enregistré.
- **FIC-07** Les courbes saines sont gardées telles quelles, quoi que contienne d'autre le fichier.
- **FIC-08** Le moteur refuse, en le disant, une courbe dont une coordonnée n'est pas un nombre, une courbe loin du maillage, et des courbes trop longues ou trop emmêlées pour lui.
- **FIC-09** Au-delà de 20 000 endroits où des courbes peuvent se croiser, les pins mous qui restent ne sont pas cherchés.

## Arrimage

- **ARR-01** Un point arrimé est stocké comme les trois sommets de son triangle et deux coordonnées barycentriques, dans les attributs de DON-01.
- **ARR-02** Une position s'arrime à l'endroit le plus proche de la surface.
- **ARR-03** Une face de plus de quatre côtés est lue avec le découpage en triangles du maillage.
- **ARR-04** Un quad convexe est découpé entre son premier et son troisième sommet, un quad concave entre son sommet concave et le sommet opposé.
- **ARR-05** Parmi les triangles de la face que donne ARR-02, le triangle retenu est celui où le plus petit des trois poids de ARR-13 est le plus grand, et le premier en cas d'égalité.
- **ARR-06** Les trois sommets du triangle gardent l'ordre que leur donne le maillage.
- **ARR-07** Le point est remis dans le plan du triangle retenu, à l'endroit que donnent ses poids.
- **ARR-08** Les poids ne sont pas ramenés entre 0 et 1, même quand le point tombe alors hors du triangle.
- **ARR-09** Un triangle d'aire nulle donne des poids `u` et `v` nuls.
- **ARR-10** Chaque poignée est lue dans le repère du triangle de son point, tourne avec lui et s'étire avec lui, sauf ARR-11.
- **ARR-11** Sur une arête ou un sommet du maillage, chaque poignée est lue dans le triangle dont le plan la contient le mieux, et à égalité dans celui où elle entre.
- **ARR-12** Tout geste arrime les points qu'il pose ou déplace, selon ARR-02.
- **ARR-13** Les poids d'un point dans un triangle sont ceux de sa projection perpendiculaire sur le plan de ce triangle.

## Tracé des segments

- **SEG-01** Un segment est une cubique de Bézier dessinée à plat dans le triangle où est lue sa première poignée selon ARR-10 et ARR-11, puis roulée sur la surface sans glisser.
- **SEG-02** Un segment n'est jamais projeté sur la surface, ni interpolé entre deux arrimages.
- **SEG-03** Sur une partie de la surface qui se déplie à plat, le segment est la courbe de Bézier des faces dépliées, à la précision des pas de SEG-06.
- **SEG-04** Avant le tracé, chaque poignée est aplatie dans le plan du triangle où elle est lue selon ARR-10 et ARR-11.
- **SEG-05** Les deux poignées d'un point restent opposées sur la surface dépliée, sauf si le point est un coin.
- **SEG-06** La cubique est parcourue par pas d'environ 1 % de la taille du modèle, au moins 8 par segment, chacun partant de la fin du précédent.
- **SEG-07** Un pas va tout droit dans un triangle, puis continue tout droit dans le suivant, déplié autour de l'arête commune.
- **SEG-08** Un pas qui arrive sur un sommet du maillage en repart en laissant de chaque côté la moitié de l'angle total des faces autour de ce sommet, sauf SEG-16.
- **SEG-09** Une fois les faces découpées selon ARR-03 et ARR-04, le tracé ne dépend ni de la numérotation du maillage, ni du sens de rotation autour d'un sommet, ni des normales des sommets.
- **SEG-10** Le segment est roulé de nouveau, corrigé de son écart à l'arrivée, jusqu'à finir sur son point dans l'axe de sa poignée, 40 fois au plus.
- **SEG-11** Si SEG-10 n'y arrive pas, le meilleur essai est gardé, et l'écart qui reste est réparti le long du segment en marchant sur la surface.
- **SEG-12** Un segment déchiré selon SEG-13 est tracé de nouveau avec ses deux poignées divisées par deux, jusqu'à 8 fois, sans que les poignées stockées changent.
- **SEG-13** Un segment est déchiré si un bord arrête la marche, ou si l'écart de SEG-10 dépasse à la fois 1 % de la distance en ligne droite entre ses points et 0,5 % de la taille du modèle.
- **SEG-14** Des sommets du maillage placés exactement au même endroit comptent pour un seul.
- **SEG-15** Un geste qui laisserait une courbe déchirée malgré SEG-12 la laisse à sa dernière place sans déchirure, et le programme le dit selon GES-16.
- **SEG-16** Sur un sommet du bord du maillage, un pas repart en laissant un demi-tour d'un de ses côtés, et s'arrête là si aucune face ne s'y trouve.
- **SEG-17** Une nouvelle courbe qui resterait déchirée malgré SEG-12 n'est pas créée, et le programme le dit selon GES-16.

## Suivi du maillage

- **SUI-01** Tant que les faces ne changent pas, chaque point garde ses poids et suit son triangle, sans recherche.
- **SUI-02** Un segment est retracé quand un de ses points, ou une face qu'il traverse, a bougé.
- **SUI-03** Un changement de faces se détecte par les comptes du maillage et une somme de contrôle des sommets de ses faces.
- **SUI-04** Quand les faces changent, chaque point est réarrimé selon ARR-02 à partir de sa dernière position, sauf s'il disparaît selon FAC-03 ou FAC-08.
- **SUI-05** Il n'existe pas d'autre mode de suivi que SUI-01 et SUI-04.
- **SUI-06** Le suivi se fait dès que l'action qui modifie la surface est terminée, dans tous les calques, même inactifs ou cachés.
- **SUI-07** Les pins et les pins de miroir sont remis en place après les points de SUI-01 et de SUI-04.
- **SUI-08** Tant que les faces ne changent pas, les seuls points recalculés sont les points arrimés, avant les segments de SUI-02.
- **SUI-09** Le réarrimage de SUI-04 n'a lieu qu'après un changement de faces, et coûte un passage sur les faces et une recherche par point.
- **SUI-10** Annuler restaure les arrimages et les pins avec les courbes.
- **SUI-11** Annuler la seule déformation du maillage recalcule les courbes.
- **SUI-12** Recalculer deux fois sans rien changer entre les deux donne le même résultat.
- **SUI-13** Changer le niveau de subdivision affiché est un changement de faces, qui suit SUI-04.
- **SUI-14** Une courbe que le suivi laisse déchirée garde ses points et son meilleur tracé de SEG-11.

## Faces supprimées

- **FAC-01** Chaque face porte un numéro caché, recopié aux faces issues de sa découpe jusqu'à FAC-09.
- **FAC-02** Chaque point arrimé garde le numéro de sa face, celui de FAC-01.
- **FAC-03** Un point dont le numéro de face n'existe plus disparaît, quelles que soient la façon de supprimer et la taille du trou, sauf FAC-04.
- **FAC-04** Il reste si, à moins d'un dixième de la taille du modèle, la surface tournée du même côté à 100 degrés près passe sous lui, et que l'endroit le plus proche n'est pas sur un bord.
- **FAC-05** Une courbe qui a perdu un point, ou dont la ligne traverse une face supprimée, est coupée au bord de ce qui reste, sur un point ajouté là sans changer sa forme.
- **FAC-06** Sur une paroi mince, le point de FAC-05 est posé sur le côté de la paroi où était la face supprimée.
- **FAC-07** Les morceaux de la courbe coupée par FAC-05 suivent SUP-02, SUP-03 et SUP-04.
- **FAC-08** Si le maillage a perdu ses numéros, un point disparaît quand il est à plus de 2 % de la taille du modèle de la surface et que l'endroit le plus proche est sur un bord.
- **FAC-09** Après le réarrimage de SUI-04, chaque face du maillage avant modificateurs reçoit un numéro à elle, et chaque point prend celui de sa face.

## Pins

- **PIN-01** Un pin tient au moins deux points, jamais deux points d'une même courbe, selon CON-05 et PIN-12.
- **PIN-02** Un point appartient à un pin au plus, et peut avoir en plus un pin de miroir.
- **PIN-03** Pour épingler un point à une courbe, un point y est inséré à l'endroit le plus proche selon EDI-10, sauf PIN-11.
- **PIN-04** Déplacer un point épinglé déplace tous les points de son pin au même endroit et retrace leurs courbes.
- **PIN-05** Un pin est enregistré dans le fichier et tient quand on édite, simplifie, sculpte ou réarrime.
- **PIN-06** Un pin mou est affiché selon AFF-05, jamais enregistré.
- **PIN-07** Quand un point disparaît, son pin garde les autres points, sauf PIN-08.
- **PIN-08** Un pin réduit à un seul point disparaît.
- **PIN-09** Épingler un croisement pose un point sur chacune des deux courbes, sauf PIN-11, et épingle ces deux points.
- **PIN-10** Épingler un point déjà épinglé réunit les deux pins en un seul, sauf CON-05.
- **PIN-11** Aucun point n'est ajouté là où la courbe en a déjà un à moins de 0,5 % de la taille du modèle : celui-ci sert.
- **PIN-12** Une fusion de CON-01 qui laisserait deux points d'une même courbe dans un même pin retire ce pin, et le programme le dit dans la barre d'état.

## Connexion

Quand deux points A et B sont réunis :

| Exigence | A | B | Au même endroit | Écartés |
|---|---|---|---|---|
| **CON-01** | un bout | un bout d'une autre courbe | les courbes fusionnent en une, avec un seul point, sauf MIR-25 | les courbes fusionnent en une, par un segment, sauf MIR-08 |
| **CON-02** | un bout | l'autre bout de la même courbe | la courbe se ferme, avec un seul point, sauf CON-21 | la courbe se ferme, par un segment, sauf CON-21 |
| **CON-03** | un bout | un point intérieur d'une autre courbe | un pin, selon PIN-10 | la courbe de A se prolonge jusqu'à B, puis un pin, selon PIN-10 |
| **CON-04** | un point intérieur | un point intérieur d'une autre courbe | un pin, selon PIN-10 | une nouvelle courbe va de A à B, épinglée aux deux, selon PIN-10 |
| **CON-05** | un point | un point de la même courbe, hors CON-02 | refusé | refusé |

- **CON-06** Tous les gestes qui réunissent des points suivent CON-01 à CON-05.
- **CON-07** Une courbe prise par sa ligne reçoit d'abord un point à cet endroit selon PIN-03, traité comme un point intérieur sauf si c'est un bout déjà là.
- **CON-08** Réunir un groupe de points donne le même résultat quel que soit l'ordre dans lequel les points et les courbes sont pris.
- **CON-09** D'abord, chaque courbe ne garde que son point le plus proche du milieu des points pris, ou ses deux bouts si ce sont eux qui sont pris.
- **CON-10** Ensuite, chaque courbe prise sans point en reçoit un selon CON-07, et tous les points vont au milieu de CON-09, posé sur la surface.
- **CON-11** Ensuite, les deux bouts d'une même courbe la ferment selon CON-02.
- **CON-12** Ensuite, les bouts restants fusionnent deux à deux selon CON-01, dans l'ordre de leurs courbes dans le calque.
- **CON-13** Enfin, s'il reste deux points ou plus, ils sont tenus par un seul pin.
- **CON-14** S'il reste moins de deux points à réunir après CON-09 et CON-10, rien n'est fait, sauf MIR-17.
- **CON-15** Joindre deux points sélectionnés les réunit sans les déplacer, selon CON-01 à CON-05.
- **CON-16** Joindre plus de deux points sélectionnés les réunit comme un groupe, selon CON-09 à CON-14.
- **CON-17** Avec *Pin*, un point glissé sur un autre point, ou sur une autre courbe selon CON-07, y est amené puis réuni par la colonne « Au même endroit ».
- **CON-18** Le lasso de *Pin* réunit en un groupe, selon CON-09 à CON-14, les points qu'il entoure et les courbes dont la ligne le traverse, sauf CON-19.
- **CON-19** Un lasso de *Pin* qui entoure un croisement sans aucun point suit PIN-09.
- **CON-20** Deux points sont au même endroit quand leur écart est de moins d'un millionième de la taille du modèle.
- **CON-21** Une courbe qui aurait moins de trois points une fois fermée ne se ferme pas.

## Miroir

- **MIR-01** Le miroir est le plan qui passe par l'origine du modèle, perpendiculaire à son axe X, Y ou Z.
- **MIR-02** Le bouton d'un axe allume le miroir sur cet axe, à la place de tout autre axe, et le même bouton l'éteint.
- **MIR-03** Sans axe choisi ni miroir éteint selon MIR-02, le miroir suit la symétrie du programme, sinon le premier modificateur miroir du modèle affiché dans la vue, sur son premier axe.
- **MIR-04** On ne dessine que d'un côté du miroir, le côté dessiné.
- **MIR-05** Sans choix, le côté dessiné est celui où la somme des distances des points au plan est la plus grande, sinon celui qui a le plus de sommets avant modificateurs à 10 % près, sinon le côté positif.
- **MIR-06** Un bouton de l'en-tête nomme le côté dessiné, *Draw +X* par exemple, et l'inverse.
- **MIR-07** Inverser le côté dessiné selon MIR-06 laisse les courbes déjà dessinées où elles sont.
- **MIR-08** Aucune courbe ne traverse la coupe, et chaque courbe reste de son côté, sauf MIR-24.
- **MIR-09** Un point emmené au-delà de la coupe s'arrête à l'endroit le plus proche sur elle et y est épinglé.
- **MIR-10** Un point épinglé sur la coupe glisse le long d'elle, jusqu'à MIR-14.
- **MIR-11** Un bout épinglé sur la coupe quitte le plan à angle droit.
- **MIR-12** Un pin dont un point est épinglé sur la coupe y est tenu tout entier.
- **MIR-13** Deux bouts épinglés sur la coupe y restent quand ils fusionnent selon CON-01.
- **MIR-14** Désépingler selon SUP-13, ou séparer selon SUP-08, un point de la coupe retire son pin de miroir.
- **MIR-15** Un pin de miroir n'agit que si le miroir est allumé sur son axe, et il est gardé sinon.
- **MIR-16** Un bout ou un nouveau point amené à moins de 12 pixels de la coupe s'y pose et y est épinglé.
- **MIR-17** Avec *Pin*, un point lâché à moins de 12 pixels de la coupe, ou entouré avec un morceau d'elle, y est épinglé.
- **MIR-18** Un trait commencé du côté des images part de l'endroit où la souris franchit la coupe, et son départ y est épinglé.
- **MIR-19** Relâché avant de franchir la coupe, le trait de MIR-18 ne crée rien.
- **MIR-20** Un trait perd ses parties au-delà de la coupe, et chaque partie restante devient une courbe, épinglée à la coupe là où elle a été coupée.
- **MIR-21** Une courbe de *Ring* que le plan traverse garde sa plus longue partie du côté dessiné, ouverte et épinglée à la coupe par ses deux bouts.
- **MIR-22** Une courbe de *Ring* faite tout entière du côté des images est créée du côté dessiné, en miroir.
- **MIR-23** Extruder vers le côté des images est refusé, sauf à la distance de MIR-16.
- **MIR-24** Une courbe qui traverse la coupe, parce que le miroir ou un changement du maillage est venu après elle, reste entière jusqu'au premier geste qui la prend, qui n'en garde que le côté où elle est le plus selon la mesure de MIR-05.
- **MIR-25** Deux bouts réunis sur la coupe depuis les deux côtés du miroir sont épinglés, pas fusionnés.
- **MIR-26** Extruder un bout de la coupe vers le côté opposé à sa courbe crée une nouvelle courbe, épinglée à ce bout.
- **MIR-27** Chaque calque a son propre miroir et son propre côté dessiné.

## Gestes

- **GES-01** La molette et le bouton du milieu tournent, déplacent et zooment la vue, même pendant un geste.
- **GES-02** Un clic gauche sans touche appartient à l'outil allumé ; hors d'un geste, avec Maj, Ctrl ou Alt, il fait la même chose dans tous les outils.
- **GES-03** Les raccourcis de RAC-02 à RAC-33 marchent avec tous les outils et n'atteignent jamais l'objet.
- **GES-04** Aucun outil n'a de raccourci à lui, sauf F dans *Draw* et *Pull*, qui règle le rayon du cercle autour de la souris selon GES-05.
- **GES-05** Pendant ce réglage, éloigner la souris du centre agrandit le cercle, son rayon est écrit dedans et un clic le garde.
- **GES-06** Les réglages d'un outil sont dans son en-tête.
- **GES-07** Un geste agit sur la surface, à l'endroit le plus proche de l'œil sous la souris.
- **GES-08** Aucun point ne se pose hors du modèle : un clic y est refusé selon GES-16, et un point glissé y garde sa dernière place sur la surface.
- **GES-09** Échap ou le bouton droit abandonne le geste en cours, retire ce qu'il a créé et remet ce qu'il a changé.
- **GES-10** Un clic agit au relâché, et glisser à plus de 3 pixels avant de relâcher y renonce.
- **GES-11** Un point, une poignée affichée selon AFF-02 ou une ligne se prend à moins de 12 pixels de la souris, dans cet ordre, le plus proche d'abord.
- **GES-12** Ce qu'un geste crée devient la sélection.
- **GES-13** Aucun geste commencé par un appui sur la surface n'attend un second clic.
- **GES-14** Un geste est un seul pas d'annulation, qui porte son nom.
- **GES-15** Un changement de sélection est un pas d'annulation.
- **GES-16** Un geste qui ne fait rien dit pourquoi dans la barre d'état.
- **GES-17** Ni un clic ni un lasso ne prend ce que la surface cache à l'œil.

## Outils

- **OUT-01** Quand un maillage est actif, on dessine par un outil ou un mode nommé *Draw On Mesh*.
- **OUT-02** Quand l'objet actif n'est pas un maillage, cet outil ou ce mode est grisé, avec la raison.
- **OUT-03** *Select* est allumé chaque fois qu'on prend *Draw On Mesh*.
- **OUT-04** Cliquer l'outil allumé, ou presser Échap hors d'un geste, revient à *Select*.
- **OUT-05** La sorte choisie, *Points* par défaut, fixe ce que *Select* prend et les outils affichés, selon ce tableau.

| Sorte | Un clic, un lasso et *All* prennent | Outils affichés, dans cet ordre |
|---|---|---|
| *Points* | des points | *Select*, *Draw*, *Add Point*, *Extrude*, *Delete Point*, *Dissolve Point* |
| *Curves* | les courbes touchées, entières | *Select*, *Draw*, *Edit Curve*, *Ring*, *Slide*, *Pull*, *Simplify*, *Delete Curve* |
| *Pins* | seulement des points épinglés | *Select*, *Draw*, *Pin*, *Split* |

- **OUT-06** Un outil que la nouvelle sorte n'affiche pas selon OUT-05 laisse place à *Select*.
- **OUT-07** Changer de sorte garde la sélection.

## Sélection

- **SEL-01** Dans *Points*, cliquer un point le sélectionne seul, et cliquer une ligne sélectionne tous les points de sa courbe ; les autres sortes suivent OUT-05.
- **SEL-02** Un lasso commence dans le vide et prend les points qu'il entoure, ou dans *Curves* les courbes dont il touche un point ou la ligne, selon OUT-05.
- **SEL-03** Glisser un élément non sélectionné le sélectionne d'abord : sa courbe entière si c'est une ligne, si l'outil est *Slide* ou si *Select* est dans *Curves*, et sinon le point seul.
- **SEL-04** Glisser un élément déjà sélectionné ne change pas la sélection.
- **SEL-05** Les clics des outils autres que *Select* agissent sur ce qu'ils pressent, quelle que soit la sorte de OUT-05.
- **SEL-06** Dans l'en-tête, *Set*, *Extend* et *Subtract* fixent si un clic ou un lasso remplace, complète ou réduit la sélection ; Maj et Ctrl gardent leur effet de RAC-06 et RAC-13.

## Dessin

- **DES-01** Avec *Draw*, presser sur le modèle et glisser trace un trait sur la surface.
- **DES-02** Le point qui trace suit la souris au bout d'une corde, réglable, de 30 pixels par défaut.
- **DES-03** Revenir en arrière le long du trait l'efface jusque-là.
- **DES-04** Au relâché, une courbe de Bézier est ajustée au trait à 5 pixels près, réglables, posée sur la surface et ajoutée au calque actif, sauf MIR-20.
- **DES-05** Cette courbe est épinglée à chaque croisement selon PIN-09.
- **DES-06** Un bout du trait, à son départ comme au relâché, posé à moins de 12 pixels d'une autre courbe s'y connecte selon CON-01, CON-03 et CON-07, sauf DES-08.
- **DES-07** Les connexions de DES-06 et DES-09 se jugent sous la souris, et relâcher sur l'une d'elles prolonge le trait jusqu'à la souris.
- **DES-08** Presser à moins de 12 pixels d'un bout reprend sa courbe.
- **DES-09** Relâcher à moins de 12 pixels du départ de la courbe dessinée ou reprise la ferme selon CON-02.
- **DES-10** Presser hors du modèle affiche « Draw on the model », selon GES-16.
- **DES-11** Avec *Snap to Hard Edges*, le trait suit l'arête vive la plus proche dans le rayon d'accroche, de 15 pixels par défaut, et tourne là où deux arêtes vives se rejoignent.
- **DES-12** Les arêtes vives sont celles que le programme trouve lui-même, sinon les plis du maillage de plus de 30 degrés, et toujours celles de DES-13.
- **DES-13** Les arêtes marquées vives et les bords du maillage sont des arêtes vives.
- **DES-14** *Ring* crée la courbe fermée où le membre barré par le trait est coupé par le plan qui passe par l'œil et les deux bouts du trait, sauf MIR-21 et MIR-22.

## Édition

- **EDI-01** Déplacer, tourner ou mettre à l'échelle agit sur tous les points sélectionnés, chacun posé sur la surface sous sa nouvelle place à l'écran selon GES-07 et GES-08, sauf EDI-03.
- **EDI-02** Tourner et mettre à l'échelle se font autour du milieu de la sélection à l'écran.
- **EDI-03** Quand un seul point est sélectionné, tourner et mettre à l'échelle agissent sur ses poignées.
- **EDI-04** Avec *Snap to Hard Edges*, un point glissé se pose sur l'arête vive la plus proche de la souris dans le rayon d'accroche de DES-11 ; tenir Ctrl inverse ce réglage.
- **EDI-05** Le bout d'une poignée glissée suit la souris sur le modèle.
- **EDI-06** Glisser une poignée *Automatic* la rend *Aligned*, et une poignée *Vector* la rend *Free*.
- **EDI-07** L'autre poignée reste dans l'axe selon SEG-05, sauf si Alt est tenu, ce qui fait du point un coin.
- **EDI-08** Glisser une ligne courbe le segment pour qu'il passe sous la souris.
- **EDI-09** Le type choisi, *Automatic*, *Vector*, *Aligned* ou *Free*, s'applique aux deux poignées de chaque point sélectionné.
- **EDI-10** Insérer un point sur une ligne garde la forme de la courbe et ne tient pas compte de la sélection.
- **EDI-11** Insérer un point sur un croisement suit PIN-09.
- **EDI-12** *Slide* déplace toute la courbe le long de la surface, et seulement le long du membre si elle en fait le tour.
- **EDI-13** Chaque clic de *Simplify* ajuste la courbe avec moins de points, jusqu'à ce qu'aucun ne puisse partir, et garde les points épinglés selon PIN-05.
- **EDI-14** À chaque passage de la brosse, *Pull* tire les parties de courbe sous son cercle, de 40 pixels de rayon par défaut, vers leur arête vive la plus proche, de *Strength* au centre et moins vers le bord du cercle.
- **EDI-15** *Pull* pose sur l'arête vive une partie qui en est à moins de 5 % du rayon, et fait un coin là où deux arêtes vives se rejoignent.
- **EDI-16** *Pull* ne bouge ni un point hors du cercle de la brosse, ni un point épinglé.
- **EDI-17** *Pull* ne bouge rien s'il n'y a pas d'arête vive dans le rayon de son cercle.

## Extrusion et fermeture

- **EXT-01** Extruder agit sur chaque point sélectionné, selon EXT-02 ou EXT-03, et une seule fois pour les points d'un même pin.
- **EXT-02** Extruder un bout prolonge sa courbe d'un point, sauf MIR-26.
- **EXT-03** Extruder un point intérieur crée une nouvelle courbe, dont le premier point lui est épinglé.
- **EXT-04** Après E, les nouveaux points suivent la souris jusqu'au clic, et chaque courbe est à tout moment celle que Ctrl+clic ferait à cet endroit.
- **EXT-05** Sans sélection, Ctrl+clic crée un point seul, départ d'une nouvelle courbe.
- **EXT-06** Un nouveau point posé à moins de 12 pixels d'un point d'une autre courbe, ou de l'autre bout de la sienne, s'y connecte selon CON-01 à CON-03.
- **EXT-07** Un nouveau point que EXT-06 ne connecte pas, posé à moins de 12 pixels de la ligne d'une autre courbe, y est épinglé selon PIN-03, à la plus proche s'il y en a plusieurs.
- **EXT-08** Avec l'outil *Extrude*, cliquer un point non sélectionné le sélectionne seul, et tout autre clic sans touche agit comme Ctrl+clic.
- **EXT-09** *Toggle Cyclic* agit sur chaque courbe qui a un point sélectionné, ferme par un segment une courbe ouverte, et ouvre une courbe fermée entre son dernier point et son premier.
- **EXT-10** Avec Ctrl+clic, les nouveaux points gardent leur disposition à l'écran, leur milieu sous la souris, chacun posé selon GES-07 et GES-08.

## Suppression et séparation

- **SUP-01** Supprimer un point retire aussi les segments de part et d'autre.
- **SUP-02** Une courbe ouverte est alors coupée en morceaux, et une courbe fermée s'ouvre.
- **SUP-03** Chaque morceau devient une courbe, et le premier garde la place de l'ancienne dans le calque.
- **SUP-04** Après une suppression, une dissolution ou une coupe, une courbe de moins de deux points disparaît.
- **SUP-05** Dissoudre un point intérieur referme la courbe entre ses voisins, dont les poignées gardent leur direction et prennent la longueur qui laisse la ligne le plus en place, sauf SUP-04.
- **SUP-06** Dissoudre un bout raccourcit la courbe jusqu'au point voisin, sauf SUP-04.
- **SUP-07** *Delete Curve* supprime la courbe cliquée.
- **SUP-08** Séparer un point épinglé le retire de son pin selon PIN-07 et le laisse en place.
- **SUP-09** Séparer un point intérieur non épinglé d'une courbe ouverte donne deux courbes qui finissent là, chacune avec son propre point.
- **SUP-10** Séparer un point non épinglé d'une courbe fermée ouvre la courbe à cet endroit, avec un bout de chaque côté.
- **SUP-11** Séparer ne retire aucun point et ne déplace aucune ligne.
- **SUP-12** Un bout non épinglé ne peut pas être séparé, et le programme le dit selon GES-16.
- **SUP-13** Désépingler retire les points de leur pin selon PIN-07, sans jamais séparer.

## Affichage

| Exigence | Ce qui est affiché | Quand |
|---|---|---|
| **AFF-01** | le calque actif en couleur, les autres estompés | toujours, sauf CAL-06 |
| **AFF-02** | les poignées de chaque point sélectionné | un point est sélectionné |
| **AFF-03** | une large bande de la couleur de sélection sous la ligne, plus claire pour la courbe active | une courbe entière est sélectionnée |
| **AFF-04** | un anneau sur chaque point épinglé, même sélectionné | toujours |
| **AFF-05** | un point pâle sur chaque pin mou | toujours |
| **AFF-06** | aucun nombre sur les courbes | toujours |
| **AFF-07** | ce que le clic prendrait selon GES-11, allumé, et près de la souris le verbe et le nom de l'action, *Select point*, *Extrude point* ou *Split curve* par exemple | avant un clic |
| **AFF-08** | un anneau à chaque future connexion de DES-05, DES-06 et MIR-16, avec *Pin*, *Fuse* ou *Mirror* | pendant un trait de *Draw* |
| **AFF-09** | un anneau au départ du trait, plein et avec *Close* quand relâcher fermerait la courbe selon DES-09 | le trait revient près de son départ |
| **AFF-10** | le rayon d'accroche autour de la souris | *Snap to Hard Edges* est allumé dans *Draw* |
| **AFF-11** | le cercle de la brosse autour de la souris | dans *Pull* |
| **AFF-12** | la courbe fermée à venir, ou pourquoi il n'y en a pas | pendant *Ring* |
| **AFF-13** | la coupe dans la couleur de l'axe, et l'image de chaque courbe | le miroir est allumé |
| **AFF-14** | le côté dessiné, teinté de la couleur de l'axe | le miroir est allumé et *Draw On Mesh* est pris |
| **AFF-15** | une flèche vers le côté dessiné, avec *Mirror: +X* | dans *Draw*, du côté dessiné, à moins de 60 pixels de la coupe |
| **AFF-16** | la flèche de AFF-15, avec *Mirror: starts on +X* | dans *Draw*, du côté des images |
| **AFF-17** | la partie perdue selon MIR-20 estompée dans la couleur de l'axe, un anneau où le trait s'arrête, relié à la souris, et *Mirror: stops here* | un trait dépasse la coupe |
| **AFF-18** | les touches du geste, dans la barre d'état | pendant un geste |
| **AFF-19** | le nombre de points partis avec leurs faces selon FAC-03 et FAC-08, dans la barre d'état | après une suppression de faces |

## Raccourcis

| Exigence | Action | Clavier et souris | Stylet |
|---|---|---|---|
| **RAC-01** | Choisir un outil | Maj Espace | toucher l'outil |
| **RAC-02** | Choisir la sorte | 1, 2, 3 | en-tête *Points*, *Curves*, *Pins* |
| **RAC-03** | Dessiner une courbe | – | *Draw*, glisser |
| **RAC-04** | Entourer un membre | – | *Ring*, glisser |
| **RAC-05** | Sélectionner un point ou une courbe | clic sur le point ou la ligne | toucher |
| **RAC-06** | Ajouter à la sélection, ou en retirer ce qui y est déjà | Maj+clic | en-tête *Extend* ou *Subtract*, toucher |
| **RAC-07** | Tout sélectionner | A | menu *Select*, *All* |
| **RAC-08** | Ne rien sélectionner | Alt A, clic dans le vide | menu *Select*, *None* ; toucher le vide |
| **RAC-09** | Inverser la sélection | Ctrl I | menu *Select*, *Invert* |
| **RAC-10** | Sélectionner tous les points des courbes déjà touchées par la sélection | Ctrl L | menu *Select*, *Linked* |
| **RAC-11** | Ajouter la courbe sous la souris | L | – |
| **RAC-12** | Ajouter ou retirer la courbe sous la souris | Maj L | – |
| **RAC-13** | Sélectionner au lasso ; ajouter ; retirer | glisser depuis le vide ; avec Maj ; avec Ctrl | glisser depuis le vide ; *Extend* ; *Subtract* |
| **RAC-14** | Déplacer la sélection, selon EDI-01 | glisser un point, G | glisser un point, en-tête *Move* |
| **RAC-15** | Tourner, mettre à l'échelle | R, S | en-tête *Rotate*, *Scale* |
| **RAC-16** | Garder le geste | relâcher, clic, Entrée, Espace | relâcher, toucher |
| **RAC-17** | Courber un segment, ou déplacer une poignée | glisser la ligne ou la poignée | *Edit Curve*, glisser |
| **RAC-18** | Changer le type des poignées | V | en-tête *Handle Type* |
| **RAC-19** | Régler le rayon du cercle de *Draw* ou de *Pull*, selon GES-04 | F | en-tête de *Draw* ou de *Pull* |
| **RAC-20** | Faire glisser une courbe | – | *Slide*, glisser |
| **RAC-21** | Tirer sur les arêtes vives | – | *Pull*, glisser |
| **RAC-22** | Insérer un point | Alt+clic sur une ligne | *Add Point*, toucher |
| **RAC-23** | Extruder | Ctrl+clic, E | *Extrude*, toucher |
| **RAC-24** | Joindre les points sélectionnés, selon CON-15 et CON-16 | Ctrl P ; F sauf dans *Draw* et *Pull* | menu *Curve*, *Join* |
| **RAC-25** | Fermer ou ouvrir une courbe | Alt C ; F avec ses deux bouts sélectionnés, sauf dans *Draw* et *Pull* | menu *Curve*, *Toggle Cyclic* |
| **RAC-26** | Supprimer des points | X, Suppr | *Delete Point*, toucher ; menu *Curve*, *Delete* |
| **RAC-27** | Dissoudre des points | Ctrl X | *Dissolve Point*, toucher ; menu *Curve*, *Dissolve* |
| **RAC-28** | Supprimer une courbe | tous ses points, X | *Delete Curve*, toucher |
| **RAC-29** | Simplifier une courbe | – | *Simplify*, toucher |
| **RAC-30** | Épingler au lasso | P, lasso | *Pin*, glisser depuis le vide |
| **RAC-31** | Épingler un croisement, selon PIN-09 | Alt+clic dessus | *Pin*, lasso autour |
| **RAC-32** | Désépingler | Alt P | *Split*, toucher un point épinglé ; menu *Curve*, *Unpin* |
| **RAC-33** | Séparer | Y | *Split*, toucher ; menu *Curve*, *Split* |
| **RAC-34** | Allumer ou éteindre le miroir | en-tête *Mirror* X, Y, Z | en-tête *Mirror* X, Y, Z |
| **RAC-35** | Abandonner un geste, selon GES-09 | Échap, bouton droit | bouton latéral |

- **RAC-36** La colonne « Stylet » vaut pour le stylet et pour la souris, sans touche tenue.
- **RAC-37** Un tiret dit que l'action n'a pas de chemin dans cette colonne.
- **RAC-38** Les clics et les glissers sans touche de la colonne « Clavier et souris » sont ceux de *Select*.

## Graphes procéduraux

- **GRA-01** Les graphes procéduraux peuvent lire les attributs de DON-01.
- **GRA-02** Un nœud donne le graphe d'un calque : ses nœuds sont les pins, les pins mous et les bouts libres, ses arêtes les morceaux de courbe entre eux, et une courbe fermée sans nœud y est une arête en boucle.
- **GRA-03** Le graphe de GRA-02 donne les régions fermées, en groupes de faces ou en masques.

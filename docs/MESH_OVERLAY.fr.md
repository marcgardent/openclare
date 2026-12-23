# Mesh Overlay : exigences

*[English version](MESH_OVERLAY.md)*

## Mots

- **Courbe** : courbe de Bézier posée sur la surface d'un maillage.
- **Point** : point de contrôle d'une courbe, avec deux poignées.
- **Ligne** : tracé de la courbe sur la surface.
- **Bout** : premier ou dernier point d'une courbe ouverte.
- **Point intérieur** : tout point qui n'est pas un bout.
- **Calque** : ensemble de courbes d'un maillage, en anglais *Mesh Overlay*.
- **Pin** : deux points ou plus de courbes différentes, tenus au même endroit.
- **Pin mou** : croisement de deux courbes qu'aucun pin ne tient.
- **Coupe** : ligne où le plan du miroir coupe le maillage.
- **Côté dessiné** : côté du miroir où l'on dessine ; l'autre est le côté des images.
- **Pin de miroir** : point tenu sur la coupe.

## Calques

- **CAL-01** Un maillage peut porter plusieurs calques.
- **CAL-02** Un seul calque est actif, et les outils dessinent dans celui-là.
- **CAL-03** Dessiner sur un maillage sans calque en crée un.
- **CAL-04** Le panneau des propriétés permet d'ajouter, de supprimer, de renommer, de cacher et d'activer un calque.
- **CAL-05** Vider un calque, ou supprimer un calque qui porte des courbes, demande confirmation.
- **CAL-06** Un calque caché n'est pas dessiné, et aucun outil ne prend ses courbes.
- **CAL-07** Chaque calque garde ses propres arrimages, même quand plusieurs calques portent sur le même maillage.
- **CAL-08** Les réglages de courbe propres à un programme ne relèvent pas de cette spécification.

## Données

- **DON-01** Les arrimages et les pins sont des attributs de point ordinaires, ceux de ce tableau.

| Attribut | Type | Contenu |
|---|---|---|
| `position` | float3 | dernière position calculée du point |
| `surface_vertices` | int3 | les trois sommets du triangle où se trouve le point, −1 s'il n'est pas arrimé |
| `surface_bary` | float2 | poids `u` et `v` des deuxième et troisième coins du triangle ; celui du premier vaut 1 − u − v |
| `surface_face` | int | numéro caché de la face, celui de FAC-02 |
| `id` | int | identifiant du point, unique dans son calque et jamais réutilisé |
| `pin_kind` | int8 | 0 : libre ; 2 : épinglé ; 1 : réservé |
| `pin_target` | int | `id` du point suivant du même pin, en boucle |
| `mirror_axis` | int8 | 0 : aucun ; 1, 2, 3 : point tenu sur la coupe du miroir X, Y, Z |

- **DON-02** Chaque calque désigne l'objet qui lui sert de surface.
- **DON-03** Les poignées sont stockées comme des points de l'espace.

## Arrimage

- **ARR-01** Un point arrimé est stocké comme les trois sommets de son triangle et deux coordonnées barycentriques.
- **ARR-02** Une position s'arrime à l'endroit le plus proche de la surface telle que la vue la montre.
- **ARR-03** Une face de plus de trois côtés est lue avec le découpage en triangles du maillage.
- **ARR-04** Un quad convexe est découpé entre ses sommets 0 et 2, un quad concave depuis son sommet concave.
- **ARR-05** Le triangle retenu est celui où le plus petit des trois poids est le plus grand.
- **ARR-06** Les trois coins du triangle gardent l'ordre que leur donne le maillage.
- **ARR-07** Le point est remis exactement sur le triangle retenu.
- **ARR-08** Les poids ne sont pas ramenés entre 0 et 1.
- **ARR-09** Un triangle plat donne des poids nuls.
- **ARR-10** Chaque poignée est lue dans le repère du triangle de son point et tourne avec lui.
- **ARR-11** Sur une arête ou un sommet du maillage, chaque poignée est lue dans le triangle dont le plan la contient le mieux.
- **ARR-12** Tout outil de dessin arrime les points qu'il pose.

## Tracé des segments

- **SEG-01** Un segment est une cubique de Bézier dessinée à plat dans le plan du triangle de départ, puis roulée sur le maillage sans glisser.
- **SEG-02** Un segment n'est jamais projeté sur la surface, ni interpolé entre deux arrimages.
- **SEG-03** Sur une partie du maillage qui se déplie à plat, le segment est exactement la courbe de Bézier des faces dépliées.
- **SEG-04** Avant le tracé, chaque poignée est aplatie dans le plan de son triangle.
- **SEG-05** Les deux poignées d'un point restent opposées, sauf si le point est un coin.
- **SEG-06** La cubique est parcourue par petits pas, chacun partant de la fin du précédent.
- **SEG-07** Un pas va tout droit dans un triangle, puis continue tout droit dans le suivant, déplié autour de l'arête commune.
- **SEG-08** Un pas qui arrive sur un sommet en repart en laissant de chaque côté la moitié de l'angle total des faces autour de ce sommet.
- **SEG-09** Le tracé ne dépend ni de la numérotation du maillage, ni du sens de rotation autour d'un sommet, ni des normales des sommets.
- **SEG-10** Le segment est roulé de nouveau, corrigé de son écart à l'arrivée, jusqu'à finir sur son point dans l'axe de sa poignée.
- **SEG-11** Le meilleur essai est gardé, et l'écart qui reste est réparti le long du segment.
- **SEG-12** Si une poignée emporte le segment au-delà d'un bord, les poignées sont divisées par deux, jusqu'à 8 fois.
- **SEG-13** Un segment est déchiré si un bord arrête la marche, ou si l'écart dépasse à la fois 1 % de la distance entre ses points et un demi-pas.
- **SEG-14** Des sommets placés exactement au même endroit comptent pour un seul.
- **SEG-15** Une courbe qui ne peut pas être tracée sans déchirure reste à sa dernière place possible, et le programme le dit.

## Suivi du maillage

- **SUI-01** Tant que les faces ne changent pas, chaque point garde ses poids et suit son triangle, sans recherche.
- **SUI-02** Les segments sont retracés entre les points qui ont bougé.
- **SUI-03** Un changement de faces se détecte par les comptes du maillage et une somme de contrôle des sommets de ses faces.
- **SUI-04** Quand les faces changent, chaque point est réarrimé à l'endroit le plus proche de sa dernière position.
- **SUI-05** Il n'existe pas d'autre mode de suivi.
- **SUI-06** Le suivi se fait dès que l'action qui modifie le maillage est terminée.
- **SUI-07** Les pins et les pins de miroir sont remis en place après les arrimages.
- **SUI-08** Tant que les faces ne changent pas, seuls les points arrimés sont recalculés.
- **SUI-09** Après un changement de faces, le réarrimage coûte un passage sur les faces et une recherche par point, seulement quand on en a besoin.
- **SUI-10** Annuler restaure les arrimages et les pins avec les courbes.
- **SUI-11** Annuler la seule déformation du maillage recalcule les courbes.
- **SUI-12** Recalculer deux fois donne le même résultat.
- **SUI-13** Changer le niveau de subdivision affiché est un changement de faces.

## Faces supprimées

- **FAC-01** Chaque face porte un numéro caché, recopié aux faces issues de sa découpe.
- **FAC-02** Chaque point arrimé garde le numéro de sa face.
- **FAC-03** Un point dont le numéro de face n'existe plus disparaît, quelles que soient la façon de supprimer et la taille du trou.
- **FAC-04** Il reste si une face tournée du même côté passe sous lui, sans s'y arrêter, à moins d'un dixième de la taille de l'objet.
- **FAC-05** La courbe est coupée au bord de ce qui reste du maillage, sur un point ajouté là sans changer sa forme.
- **FAC-06** Ce point est posé du côté où la face supprimée était tournée.
- **FAC-07** Les morceaux de la courbe suivent SUP-02, SUP-03 et SUP-04.
- **FAC-08** Si le maillage a perdu ses numéros, un point disparaît quand il se trouve au-dessus d'un trou.

## Pins

- **PIN-01** Un pin tient au moins deux points, jamais deux points d'une même courbe.
- **PIN-02** Un point appartient à un pin au plus.
- **PIN-03** Pour épingler un point à une courbe, un point est posé sur la courbe à l'endroit le plus proche.
- **PIN-04** Déplacer un point épinglé déplace tous les points de son pin et retrace leurs courbes.
- **PIN-05** Un pin est enregistré dans le fichier et tient quand on édite, sculpte ou réarrime.
- **PIN-06** Un pin mou est affiché, jamais enregistré.
- **PIN-07** Quand un point disparaît, son pin garde les autres points.
- **PIN-08** Un pin réduit à un seul point disparaît.
- **PIN-09** Épingler un croisement pose un point sur chacune des deux courbes et épingle ces deux points.

## Connexion

Quand deux points A et B sont réunis :

| Exigence | A | B | Au même endroit | Écartés |
|---|---|---|---|---|
| **CON-01** | un bout | un bout d'une autre courbe | les courbes fusionnent en une, avec un seul point, sauf MIR-25 | les courbes fusionnent en une, par un segment |
| **CON-02** | un bout | l'autre bout de la même courbe | la courbe se ferme, avec un seul point | la courbe se ferme, par un segment |
| **CON-03** | un bout | un point intérieur d'une autre courbe | un pin | la courbe de A se prolonge jusqu'à B, puis un pin |
| **CON-04** | un point intérieur | un point intérieur d'une autre courbe | un pin | une nouvelle courbe va de A à B, épinglée aux deux |
| **CON-05** | un point | un point de la même courbe, hors CON-02 | refusé | refusé |

- **CON-06** Tous les gestes qui réunissent des points suivent cette règle.
- **CON-07** Une courbe prise par sa ligne reçoit d'abord un point à cet endroit, traité comme un point intérieur.
- **CON-08** Réunir un groupe de points donne le même résultat quel que soit l'ordre des points et des courbes.
- **CON-09** D'abord, chaque courbe ne garde que son point le plus proche du milieu des points pris, ou ses deux bouts si ce sont eux qui sont pris.
- **CON-10** Ensuite, chaque courbe prise sans point en reçoit un, et tous les points vont au milieu.
- **CON-11** Ensuite, les deux bouts d'une même courbe la ferment.
- **CON-12** Ensuite, les bouts restants fusionnent deux à deux, dans l'ordre de leurs courbes.
- **CON-13** Enfin, tout ce qui reste est tenu par un seul pin.
- **CON-14** S'il y a moins de deux points à réunir, rien n'est fait.
- **CON-15** Joindre deux points sélectionnés les réunit sans les déplacer.
- **CON-16** Joindre plus de deux points sélectionnés les réunit comme un groupe.
- **CON-17** Avec *Pin*, un point glissé sur un autre point ou sur une courbe y est amené et réuni.
- **CON-18** Le lasso de *Pin* réunit en un groupe les points qu'il entoure et les courbes dont la ligne le traverse.
- **CON-19** Un lasso de *Pin* qui entoure un croisement sans aucun point suit PIN-09.

## Miroir

- **MIR-01** Le miroir est le plan qui passe par l'origine de l'objet, perpendiculaire à son axe X, Y ou Z.
- **MIR-02** Le bouton d'un axe allume le miroir, et le même bouton l'éteint.
- **MIR-03** Sans axe choisi ni miroir éteint, le miroir suit la symétrie du programme, sinon le premier modificateur miroir de l'objet affiché dans la vue.
- **MIR-04** On ne dessine que d'un côté du miroir, le côté dessiné.
- **MIR-05** Sans choix, le côté dessiné est celui qui porte le plus de courbes, sinon le plus de maillage avant modificateurs, sinon le côté positif.
- **MIR-06** Un bouton de l'en-tête nomme le côté dessiné, *Draw +X* par exemple, et l'inverse.
- **MIR-07** Inverser le côté dessiné laisse les courbes déjà dessinées où elles sont.
- **MIR-08** Aucune courbe ne traverse la coupe, et chaque courbe reste de son côté.
- **MIR-09** Un point emmené au-delà de la coupe s'arrête à l'endroit le plus proche sur elle et y est épinglé.
- **MIR-10** Un point épinglé sur la coupe glisse le long d'elle.
- **MIR-11** Un bout épinglé sur la coupe quitte le plan à angle droit.
- **MIR-12** Un pin dont un point est épinglé sur la coupe y est tenu tout entier.
- **MIR-13** Deux bouts épinglés sur la coupe y restent quand ils fusionnent.
- **MIR-14** Désépingler ou séparer un point de la coupe retire son pin de miroir.
- **MIR-15** Miroir éteint, les pins de miroir sont gardés sans agir, et agissent de nouveau quand on le rallume.
- **MIR-16** Un bout ou un nouveau point amené à moins de 12 pixels de la coupe s'y pose et y est épinglé.
- **MIR-17** Avec *Pin*, un point lâché sur la coupe, ou entouré avec un morceau d'elle, y est épinglé.
- **MIR-18** Un trait commencé du côté des images part de l'endroit où la souris franchit la coupe, et son départ y est épinglé.
- **MIR-19** Relâché avant de franchir la coupe, ce trait ne crée rien.
- **MIR-20** Un trait perd ses parties au-delà de la coupe, et chaque partie restante devient une courbe.
- **MIR-21** Une courbe de *Ring* que le plan traverse garde le côté dessiné, ouverte et épinglée à la coupe par ses deux bouts.
- **MIR-22** Une courbe de *Ring* faite du côté des images est créée du côté dessiné, en miroir.
- **MIR-23** Extruder vers le côté des images est refusé.
- **MIR-24** Une courbe antérieure au miroir qui traverse la coupe reste entière jusqu'au premier geste qui la prend, qui la coupe du côté où elle est le plus.
- **MIR-25** Deux bouts réunis sur la coupe depuis les deux côtés du miroir sont épinglés, pas fusionnés.

## Gestes

- **GES-01** La molette et le bouton du milieu tournent, déplacent et zooment la vue, même pendant un geste.
- **GES-02** Un clic gauche sans touche appartient à l'outil allumé ; avec Maj, Ctrl ou Alt, il fait la même chose dans tous les outils.
- **GES-03** Les raccourcis des courbes marchent avec tous les outils et n'atteignent jamais l'objet.
- **GES-04** Aucun outil n'a de raccourci à lui, sauf F dans *Draw* et *Pull*, qui règle le rayon du cercle autour de la souris.
- **GES-05** Pendant ce réglage, éloigner la souris du centre agrandit le cercle, son rayon est écrit dedans et un clic le garde.
- **GES-06** Les réglages d'un outil sont dans son en-tête.
- **GES-07** Un geste agit sur la surface telle que la vue la montre.
- **GES-08** Un endroit hors du modèle est refusé ou ignoré.
- **GES-09** Échap ou le bouton droit annule le geste en cours et retire ce qu'il a créé.
- **GES-10** Un clic agit au relâché, et glisser ailleurs avant de relâcher y renonce.
- **GES-11** Un point, une poignée ou une ligne se prend à moins de 12 pixels de la souris.
- **GES-12** Ce qu'un geste crée devient la sélection.
- **GES-13** Aucun geste n'attend un second clic.
- **GES-14** Un geste est un seul pas d'annulation, qui porte son nom.
- **GES-15** Un changement de sélection est un pas d'annulation.
- **GES-16** Un geste qui ne fait rien dit pourquoi dans la barre d'état.

## Outils

- **OUT-01** Quand un maillage est actif, on dessine par un outil ou un mode nommé *Draw On Mesh*.
- **OUT-02** Quand l'objet actif n'est pas un maillage, cet outil ou ce mode est grisé, avec la raison.
- **OUT-03** *Select* est allumé chaque fois qu'on prend *Draw On Mesh*.
- **OUT-04** Cliquer l'outil allumé, ou presser Échap hors d'un geste, revient à *Select*.
- **OUT-05** Les outils agissent sur une sorte à la fois, *Points* par défaut, selon ce tableau.

| Sorte | Un clic, un lasso et *All* prennent | Outils affichés, dans cet ordre |
|---|---|---|
| *Points* | des points | *Select*, *Draw*, *Add Point*, *Extrude*, *Delete Point*, *Dissolve Point* |
| *Curves* | les courbes touchées, entières | *Select*, *Draw*, *Edit Curve*, *Ring*, *Slide*, *Pull*, *Simplify*, *Delete Curve* |
| *Pins* | seulement des points épinglés | *Select*, *Draw*, *Pin*, *Split* |

- **OUT-06** Un outil que la nouvelle sorte n'affiche pas laisse place à *Select*.
- **OUT-07** Changer de sorte garde la sélection.

## Sélection

- **SEL-01** Cliquer un point le sélectionne seul ; cliquer une ligne sélectionne tous les points de sa courbe.
- **SEL-02** Un lasso commence dans le vide et prend ce qu'il entoure.
- **SEL-03** Glisser un élément non sélectionné le sélectionne : la courbe entière pour une ligne, avec *Slide* et en *Curves*, sinon le point pressé.
- **SEL-04** Glisser un élément déjà sélectionné ne change pas la sélection.
- **SEL-05** Les clics des outils autres que *Select* agissent sur ce qu'ils pressent, quelle que soit la sorte.
- **SEL-06** Dans l'en-tête, *Set*, *Extend* et *Subtract* fixent si un clic ou un lasso remplace, complète ou réduit la sélection ; Maj et Ctrl gardent leur effet.

## Dessin

- **DES-01** Avec *Draw*, presser sur le modèle et glisser trace un trait sur la surface.
- **DES-02** Le point qui trace suit la souris au bout d'une corde.
- **DES-03** Revenir en arrière le long du trait l'efface jusque-là.
- **DES-04** Au relâché, une courbe de Bézier est ajustée au trait, posée sur la surface et ajoutée au calque actif.
- **DES-05** Cette courbe est épinglée à chaque croisement avec une autre courbe.
- **DES-06** Un bout relâché sur une autre courbe s'y accroche et s'y connecte.
- **DES-07** Les connexions se jugent sous la souris, et relâcher sur l'une d'elles prolonge le trait jusqu'à la souris.
- **DES-08** Presser près d'un bout ouvert reprend sa courbe.
- **DES-09** Relâcher près du départ du trait ferme la courbe.
- **DES-10** Presser hors du modèle affiche « Draw on the model ».
- **DES-11** Avec *Snap to Hard Edges*, le trait suit l'arête vive la plus proche dans le rayon d'accroche et tourne au coin de deux arêtes vives.
- **DES-12** Les arêtes vives sont celles que le programme trouve lui-même, sinon les plis du maillage.
- **DES-13** Les arêtes marquées vives et les bords du maillage sont toujours des arêtes vives.
- **DES-14** *Ring* crée la courbe fermée que le plan de la vue découpe autour du membre barré par le trait.

## Édition

- **EDI-01** Déplacer, tourner ou mettre à l'échelle agit sur tous les points sélectionnés, chacun posé sur la surface sous sa nouvelle place à l'écran.
- **EDI-02** Tourner et mettre à l'échelle se font autour du milieu de la sélection à l'écran.
- **EDI-03** Quand un seul point est sélectionné, tourner et mettre à l'échelle agissent sur ses poignées.
- **EDI-04** Avec *Snap to Hard Edges*, un point glissé se pose sur l'arête vive proche de la souris ; tenir Ctrl inverse ce réglage.
- **EDI-05** Le bout d'une poignée glissée suit la souris sur le modèle.
- **EDI-06** Glisser une poignée *Automatic* la rend *Aligned*, et une poignée *Vector* la rend *Free*.
- **EDI-07** L'autre poignée reste dans l'axe, sauf si Alt est tenu ou si le point est un coin.
- **EDI-08** Glisser une ligne courbe le segment pour qu'il passe sous la souris.
- **EDI-09** Le type choisi, *Automatic*, *Vector*, *Aligned* ou *Free*, s'applique aux deux poignées de chaque point sélectionné.
- **EDI-10** Insérer un point garde la forme de la courbe et ne tient pas compte de la sélection.
- **EDI-11** Insérer un point sur un croisement suit PIN-09.
- **EDI-12** *Slide* déplace toute la courbe le long de la surface, et seulement le long du membre si elle en fait le tour.
- **EDI-13** Chaque clic de *Simplify* ajuste la courbe avec moins de points, jusqu'à ce qu'aucun ne puisse partir.
- **EDI-14** À chaque touche, *Pull* tire les parties de courbe sous la brosse vers leur arête vive la plus proche, de *Strength* au centre et moins vers le bord.
- **EDI-15** *Pull* pose sur l'arête vive une partie assez proche, et donne un coin à la courbe là où deux arêtes vives se rejoignent.
- **EDI-16** *Pull* ne bouge ni un point hors de la brosse, ni un point épinglé.
- **EDI-17** *Pull* ne bouge rien s'il n'y a pas d'arête vive dans son rayon.

## Extrusion et fermeture

- **EXT-01** Extruder agit sur chaque point sélectionné.
- **EXT-02** Extruder un bout prolonge sa courbe d'un point.
- **EXT-03** Extruder un point intérieur crée une nouvelle courbe, dont le premier point lui est épinglé.
- **EXT-04** Après E, les nouveaux points suivent la souris jusqu'au clic, et chaque courbe est à tout moment celle que Ctrl+clic ferait à cet endroit.
- **EXT-05** Sans sélection, Ctrl+clic crée un point seul, départ d'une nouvelle courbe.
- **EXT-06** Un nouveau point posé à moins de 12 pixels d'un autre point s'y connecte.
- **EXT-07** Un nouveau point posé à moins de 12 pixels d'une autre ligne y est épinglé, à la plus proche s'il y en a plusieurs.
- **EXT-08** Avec l'outil *Extrude*, cliquer un point non sélectionné le sélectionne seul, et tout autre clic agit comme Ctrl+clic.
- **EXT-09** *Toggle Cyclic* ferme une courbe ouverte, et ouvre une courbe fermée entre son dernier point et son premier.

## Suppression et séparation

- **SUP-01** Supprimer un point retire aussi les segments de part et d'autre.
- **SUP-02** Une courbe ouverte est alors coupée en morceaux, et une courbe fermée s'ouvre.
- **SUP-03** Chaque morceau devient une courbe, et le premier garde la place de l'ancienne dans le calque.
- **SUP-04** Après une suppression, une dissolution ou une coupe, une courbe de moins de deux points disparaît.
- **SUP-05** Dissoudre un point referme la courbe entre ses voisins, dont les poignées gardent leur direction et prennent la longueur qui laisse la ligne en place.
- **SUP-06** Dissoudre un bout raccourcit la courbe jusqu'au point voisin.
- **SUP-07** *Delete Curve* supprime la courbe cliquée.
- **SUP-08** Séparer un point épinglé le retire de son pin et le laisse en place.
- **SUP-09** Séparer un point intérieur non épinglé donne deux courbes qui finissent là, chacune avec son propre point.
- **SUP-10** Séparer un point non épinglé d'une courbe fermée ouvre la courbe à cet endroit.
- **SUP-11** Séparer ne retire aucun point et ne déplace aucune ligne.
- **SUP-12** Un bout non épinglé ne peut pas être séparé.
- **SUP-13** Désépingler retire les points de leur pin, sans jamais séparer.

## Affichage

| Exigence | Ce qui est affiché | Quand |
|---|---|---|
| **AFF-01** | le calque actif en couleur, les autres estompés | toujours |
| **AFF-02** | les poignées du point | un point est sélectionné |
| **AFF-03** | une large bande de la couleur de sélection sous la ligne, plus claire pour la courbe active | une courbe entière est sélectionnée |
| **AFF-04** | un anneau sur chaque point épinglé, même sélectionné | toujours |
| **AFF-05** | un point pâle sur chaque pin mou | toujours |
| **AFF-06** | aucun nombre sur les courbes ; le compte des arêtes est dans la liste des courbes | toujours |
| **AFF-07** | ce que le clic prendrait, allumé, et près de la souris le verbe et le nom de l'action, *Select point*, *Extrude point* ou *Split curve* par exemple | avant un clic |
| **AFF-08** | un anneau à chaque future connexion, avec *Pin*, *Fuse* ou *Mirror* | pendant un trait |
| **AFF-09** | un anneau au départ du trait, plein et avec *Close* quand la souris est dessus | le trait revient près de son départ |
| **AFF-10** | le rayon d'accroche autour de la souris | *Snap to Hard Edges* est allumé dans *Draw* |
| **AFF-11** | le cercle de la brosse autour de la souris | dans *Pull* |
| **AFF-12** | la courbe fermée à venir, ou pourquoi il n'y en a pas | pendant *Ring* |
| **AFF-13** | la coupe dans la couleur de l'axe, et l'image de chaque courbe | le miroir est allumé |
| **AFF-14** | le côté dessiné, teinté de la couleur de l'axe | le miroir est allumé et l'outil actif |
| **AFF-15** | une flèche vers le côté dessiné, avec *Mirror: +X* | dans *Draw*, à moins de 60 pixels de la coupe |
| **AFF-16** | la même flèche, avec *Mirror: starts on +X* | dans *Draw*, du côté des images |
| **AFF-17** | la partie perdue estompée dans la couleur de l'axe, un anneau où le trait s'arrête, relié à la souris, et *Mirror: stops here* | un trait dépasse la coupe |
| **AFF-18** | les touches du geste, dans la barre d'état | pendant un geste |
| **AFF-19** | le nombre de points partis avec leurs faces, dans la barre d'état | après une suppression de faces |

## Raccourcis

Chaque action se fait au clavier et à la souris, ou au stylet seul sans touche tenue, sauf là où le tableau porte un tiret.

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
| **RAC-14** | Déplacer la sélection | glisser un point, G | glisser un point, en-tête *Move* |
| **RAC-15** | Tourner, mettre à l'échelle | R, S | en-tête *Rotate*, *Scale* |
| **RAC-16** | Garder le déplacement | relâcher, clic, Entrée, Espace | relâcher, toucher |
| **RAC-17** | Courber un segment ou une poignée | glisser la ligne ou la poignée | *Edit Curve*, glisser |
| **RAC-18** | Changer le type des poignées | V | en-tête *Handle Type* |
| **RAC-19** | Régler le rayon du cercle | F | en-tête de *Draw* ou de *Pull* |
| **RAC-20** | Faire glisser une courbe | – | *Slide*, glisser |
| **RAC-21** | Tirer sur les arêtes vives | – | *Pull*, glisser |
| **RAC-22** | Insérer un point | Alt+clic sur une ligne | *Add Point*, toucher |
| **RAC-23** | Extruder | Ctrl+clic, E | *Extrude*, toucher |
| **RAC-24** | Joindre les points sélectionnés | Ctrl P ; F sauf dans *Draw* et *Pull* | *Pin*, glisser un point sur l'autre |
| **RAC-25** | Fermer ou ouvrir une courbe | Alt C ; F avec ses deux bouts sélectionnés | menu *Curve*, *Toggle Cyclic* |
| **RAC-26** | Supprimer des points | X, Suppr | *Delete Point*, toucher ; menu *Curve*, *Delete* |
| **RAC-27** | Dissoudre des points | Ctrl X | *Dissolve Point*, toucher ; menu *Curve*, *Dissolve* |
| **RAC-28** | Supprimer une courbe | tous ses points, X | *Delete Curve*, toucher |
| **RAC-29** | Simplifier une courbe | – | *Simplify*, toucher |
| **RAC-30** | Épingler au lasso | P, lasso | *Pin*, glisser depuis le vide |
| **RAC-31** | Épingler un croisement | Alt+clic dessus | *Pin*, lasso autour |
| **RAC-32** | Désépingler | Alt P | *Split*, toucher un point épinglé ; menu *Curve*, *Unpin* |
| **RAC-33** | Séparer | Y | *Split*, toucher ; menu *Curve*, *Split* |
| **RAC-34** | Allumer ou éteindre le miroir | en-tête *Mirror* X, Y, Z | en-tête *Mirror* X, Y, Z |
| **RAC-35** | Annuler un geste | Échap, bouton droit | bouton latéral |

## Graphes procéduraux

- **GRA-01** Les graphes procéduraux peuvent lire les attributs d'arrimage.
- **GRA-02** Un nœud donne le graphe d'un calque : ses nœuds sont les pins, les croisements et les bouts libres, ses arêtes les morceaux de courbe entre eux.
- **GRA-03** Ce graphe donne les régions fermées, en groupes de faces ou en masques.

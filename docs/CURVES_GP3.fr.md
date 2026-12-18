# Mesh Overlay et Grease Pencil

*[English version](CURVES_GP3.md)*

<p class="subtitle">Ce que les courbes de Mesh Overlay ont en commun avec celles de Grease Pencil v3, ce qui passerait tel quel de l'une à l'autre, et où elles se séparent. Le code est lu au commit <code>f684acc</code> ; Grease Pencil est vérifié dans Blender 5.3.1.</p>

## La réponse courte

| La question | La réponse |
|---|---|
| Est-ce le même genre de courbe ? | **Oui, dans leurs données.** Les deux sont des listes de courbes, chacune une suite ordonnée de points de contrôle d'un début à une fin, ou fermée. Un point de contrôle de Bezier a une position et deux poignées, rangées comme des points de l'espace des deux côtés. |
| La ligne entre deux points est-elle la même ? | **Non.** Grease Pencil trace la cubique dans l'espace. Mesh Overlay la roule sur le maillage : les mêmes quatre nombres, une autre ligne ([Rouler une courbe sur le maillage](CURVES_ROLLED.fr.md)). |
| Suivent-elles le maillage ? | Grease Pencil garde des positions. Mesh Overlay garde aussi où chaque point se trouve sur le maillage, un triangle et deux poids ([Arrimer un point à une face](CURVES_IN_MESH.fr.md)), et suit une sculpture. |
| Une courbe peut-elle partir d'une autre ? | Pas dans Grease Pencil : un trait qui finit sur un autre ne fait que le toucher. Dans Mesh Overlay, une extrémité peut être **épinglée** sur une autre courbe : les deux forment un T et bougent ensemble, et ferment ainsi les patchs. |
| Que se passe-t-il quand des faces sont supprimées ? | La question n'a pas de sens pour Grease Pencil : un trait n'est lié à aucun maillage. Une courbe de Mesh Overlay est coupée au bord du trou. |

En une ligne : les courbes de Mesh Overlay sont des courbes de Grease Pencil v3 par leur forme, plus trois choses que Grease Pencil n'a pas (l'arrimage, l'épingle, la ligne posée sur la surface). Aucun convertisseur n'existe aujourd'hui, dans un sens ni dans l'autre ; les tableaux ci-dessous disent ce qu'un convertisseur emporterait.

## Ce qu'elles ont en commun

Un dessin Grease Pencil v3 est une `CurvesGeometry`, la même structure que les courbes de cheveux de Blender : des points et des courbes, chacun avec des attributs. Une courbe est une plage de points, donnée par des décalages ; elle a un type (Catmull-Rom, Poly, Bezier ou NURBS, les quatre types qu'accepte `set_types`) et un drapeau `cyclic`. Un point de Bezier a une `position` et deux poignées, `handle_left` et `handle_right`, chacune un point de l'espace avec un type.

Une courbe de Mesh Overlay a le même squelette. Ses points de contrôle, du premier au dernier, gardent chacun `co`, `left` et `right`, trois points dans l'espace de l'objet ; la courbe garde `closed`. Les poignées sont des positions des deux côtés, pas des vecteurs partant du point. Source : [mesh_overlay/loops.py, lignes 56–156](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/loops.py#L56-L156).

| | Grease Pencil v3 | Courbe de Mesh Overlay |
|---|---|---|
| Une courbe | une plage de points d'un dessin | une courbe d'un calque de `mesh.mesh_overlays` |
| Son début et sa fin | premier et dernier point | premier et dernier point de contrôle |
| Fermée | `cyclic` | `closed` |
| Genre de courbe | Bezier, Poly, NURBS, Catmull-Rom | Bezier ; Poly pour une courbe sans point de contrôle (plus bas) |
| Point de contrôle | `position` | `co` |
| Poignées | `handle_left`, `handle_right` (positions) | `left`, `right` (positions) |
| Regroupement | des calques, chacun avec des images dans le temps | une liste par maillage |

## Ce qui passerait tel quel

D'Mesh Overlay vers Grease Pencil, une courbe devient un trait de Bezier sans rien perdre de sa forme *en tant que données* : les positions vers `position`, les poignées vers `handle_left` et `handle_right`, `closed` vers `cyclic`. Une courbe tracée avant les points de contrôle de Bezier, ou remodelée au pinceau, n'a que sa ligne posée (`points`) ; elle devient un trait Poly. Le reste appartient à Mesh Overlay et n'a pas de champ dans Grease Pencil : l'arrimage, l'identifiant et l'épingle, le drapeau de miroir, et les marques de la courbe `sharp`, `seam`, `locked`, `use`. Grease Pencil accepte des attributs personnalisés (entiers, paires de flottants, booléens et chaînes sur les points, entiers et booléens sur les courbes ; vérifié dans Blender 5.3.1), donc chacun pourrait être écrit à côté du trait, où Grease Pencil le garderait sans s'en servir.

De Grease Pencil vers Mesh Overlay, un trait de Bezier donne ses points de contrôle et ses poignées tels quels ; un trait Poly est ajusté en points de contrôle de Bezier, comme l'est déjà un trait dessiné à la main ([fitted()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/loops.py#L319)). Chaque point doit ensuite être posé sur le maillage et arrimé, car Grease Pencil ne dit pas où il se trouve sur le maillage. Ce pour quoi Mesh Overlay n'a pas de place est perdu : rayon, opacité et couleur par point, matériaux, calques et images, types NURBS et Catmull-Rom.

Deux champs passent avec une perte. **Les types de poignées** : Grease Pencil garde un type par poignée (Free, Auto, Vector, Align) et déplace les poignées automatiques quand le point bouge. Mesh Overlay applique un type quand l'artiste appuie sur V, puis ne garde que les positions des poignées et un drapeau `corner` : éteint, les deux poignées restent alignées, comme Align ; allumé, elles sont libres ([typed()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/base/bezier.py#L260-L263)). **L'espace** : un point de Grease Pencil est dans l'espace de son objet, sous une transformation de calque ; un point de Mesh Overlay est dans l'espace du maillage sur lequel il est dessiné.

## Le segment : dans l'espace, ou sur la surface

Donnez aux deux les mêmes deux points de contrôle et les mêmes poignées. Grease Pencil trace la cubique de Bezier dans l'espace entre eux. Mesh Overlay trace cette cubique sur une feuille plane et roule la feuille sur le maillage, pas à pas à travers les triangles, jusqu'à finir sur le second point ([segment()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/crates/openclare/src/surface.rs#L343-L415)). Les deux lignes coïncident là où le maillage est plat. Sur une bosse, la cubique dans l'espace traverse le volume ; la ligne roulée passe par-dessus.

<figure class="plate">
<svg viewBox="0 0 520 250" role="img" aria-label="Vue de côté d'une bosse. Les mêmes points de contrôle et poignées donnent une ligne droite à travers la bosse dans Grease Pencil et une ligne par-dessus la bosse dans Mesh Overlay">
<polygon points="30,190.0 40,190.0 50,190.0 60,189.9 70,189.9 80,189.8 90,189.6 100,189.3 110,188.7 120,187.9 130,186.5 140,184.6 150,181.9 160,178.2 170,173.4 180,167.6 190,160.7 200,153.1 210,145.1 220,137.3 230,130.3 240,124.8 250,121.2 260,120.0 270,121.2 280,124.8 290,130.3 300,137.3 310,145.1 320,153.1 330,160.7 340,167.6 350,173.4 360,178.2 370,181.9 380,184.6 390,186.5 400,187.9 410,188.7 420,189.3 430,189.6 440,189.8 450,189.9 460,189.9 470,190.0 480,190.0 490,190.0 490,225 30,225" style="fill:var(--b)" opacity=".18" stroke="currentColor"/>
<path d="M80,190H440" style="stroke:var(--c)" stroke-width="3" stroke-dasharray="7 5"/>
<polyline points="80,186.8 90,186.6 100,186.3 110,185.7 120,184.9 130,183.5 140,181.6 150,178.9 160,175.2 170,170.4 180,164.6 190,157.7 200,150.1 210,142.1 220,134.3 230,127.3 240,121.8 250,118.2 260,117.0 270,118.2 280,121.8 290,127.3 300,134.3 310,142.1 320,150.1 330,157.7 340,164.6 350,170.4 360,175.2 370,178.9 380,181.6 390,183.5 400,184.9 410,185.7 420,186.3 430,186.6 440,186.8" fill="none" style="stroke:var(--a)" stroke-width="3.5"/>
<path d="M80,190L160,190M440,190L360,190" stroke="currentColor" stroke-width="1.5"/>
<circle cx="160" cy="190" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="360" cy="190" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="80" cy="190" r="6" fill="currentColor"/><circle cx="440" cy="190" r="6" fill="currentColor"/>
<text x="48" y="214">début</text><text x="430" y="214">fin</text>
<text x="166" y="208">poignée</text><text x="296" y="208">poignée</text>
<text x="196" y="100" style="fill:var(--a)">Mesh Overlay : roulée sur le maillage</text>
<text x="100" y="244" style="fill:var(--c)">Grease Pencil : la cubique dans l'espace</text>
</svg>
<figcaption>Une vue de côté, dessinée à la main à partir des définitions, non calculée. Même début, même fin, mêmes poignées. En violet, la cubique de Bezier dans l'espace, telle que Grease Pencil l'évalue : avec des poignées alignées, un segment droit sous le sommet de la bosse. En orange, la ligne que pose Mesh Overlay : la cubique plane roulée sur le maillage.</figcaption>
</figure>

Mesh Overlay garde cette ligne dans le fichier, à côté des points de contrôle : chaque courbe range les points posés (`points`) en plus des points de contrôle de Bezier (`controls`). Grease Pencil ne range que les points de contrôle et évalue la ligne au moment de la dessiner. Ses poignées sont des points de l'espace ; Mesh Overlay lit les siennes comme des vecteurs aplatis dans le plan du triangle du point de contrôle, si bien qu'une poignée qui quitte la surface y est ramenée.

## Suivre le maillage

Un point de Grease Pencil est une position. Quand le maillage dessous est sculpté, le point reste où il était, dans le vide ou à l'intérieur. Grease Pencil peut être gardé sur une surface par son modificateur Shrinkwrap (présent parmi ses modificateurs dans Blender 5.3.1), qui amène chaque point sur la surface à l'évaluation, au plus proche ou par projection : le point glisse quand la surface glisse sous lui, il n'est pas porté par elle.

Un point de Mesh Overlay garde aussi son arrimage : les trois sommets d'un triangle, deux poids, et le numéro de la face (`anchor_vertices`, `anchor_weights`, `anchor_face`). Tant que les faces restent les mêmes, sa position se lit à partir d'eux : il suit son triangle partout où la sculpture l'emmène, et ses poignées tournent avec le triangle. Quand les faces changent, il est arrimé de nouveau à partir de sa position ([Arrimer un point à une face](CURVES_IN_MESH.fr.md)).

<figure class="plate">
<svg viewBox="0 0 560 200" role="img" aria-label="La surface est sculptée vers le haut. Le point de Grease Pencil reste à son ancienne hauteur, sous la nouvelle surface ; le point de Mesh Overlay suit son triangle jusqu'au sommet">
<path d="M20,150H250" stroke="currentColor" stroke-width="1.6"/>
<circle cx="135" cy="150" r="6" style="fill:var(--a)"/>
<text x="20" y="186">avant</text>
<path d="M262,110H292" stroke="currentColor"/><polygon points="300,110 290,105 290,115" fill="currentColor"/>
<path d="M310,150H360C390,150 400,70 425,70C450,70 460,150 490,150H540" stroke="currentColor" stroke-width="1.6" fill="none"/>
<circle cx="425" cy="150" r="6" style="fill:var(--c)"/><circle cx="425" cy="70" r="6" style="fill:var(--a)"/>
<path d="M425,140V80" stroke="currentColor" stroke-dasharray="4 4" opacity=".5"/>
<text x="436" y="64" style="fill:var(--a)">Mesh Overlay</text>
<text x="436" y="168" style="fill:var(--c)">Grease Pencil</text>
<text x="310" y="186">après un coup de sculpture</text>
</svg>
<figcaption>Un point sur une face qu'un coup de sculpture soulève. Grease Pencil garde la position (violet, désormais à l'intérieur). Mesh Overlay garde le triangle et les poids (orange) et en relit la nouvelle position.</figcaption>
</figure>

Là où des faces sont supprimées, un trait de Grease Pencil n'est pas touché. Une courbe de Mesh Overlay perd ce qui était dessiné dessus : elle est coupée où sa ligne quitte la surface, chaque morceau finissant au bord du trou, et un morceau de moins de deux points est retiré ([reanchor()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/anchor.py#L368), [Arrimer un point à une face](CURVES_IN_MESH.fr.md)).

## Les épingles : des courbes tenues par des courbes

Dans Grease Pencil, deux traits qui se croisent, ou un trait dont le bout repose sur un autre, ne le sont que par leurs positions. Déplacez-en un : le croisement glisse, le bout reste en arrière.

Mesh Overlay ajoute des **épingles**. Une épingle tient au même endroit deux points de contrôle ou plus de courbes différentes ; en tirer un tire les autres. Chaque point de contrôle a un `id`, un numéro jamais redonné dans le maillage, et une épingle se garde sur les points par leurs identifiants : `pin_kind` (0 aucune, 2 épinglé) et `pin_target`, l'identifiant du point suivant de l'épingle, en cycle (A → B → A pour deux points). Là où deux courbes se croisent sans épingle qui les tienne, le croisement est une *épingle souple*, retrouvée après chaque changement et non enregistrée. Un point peut aussi être tenu sur le plan du miroir (`mirror_axis`). Sources : [pin_cycles.py](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/pin_cycles.py#L1-L10), [soft_pins()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/pins.py#L59), les règles dans [MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md).

<figure class="plate">
<svg viewBox="0 0 560 200" role="img" aria-label="La courbe B finit sur la courbe A. A est déplacée vers le haut. Dans Grease Pencil le bout de B reste en arrière ; dans Mesh Overlay le bout épinglé suit A">
<path d="M30,120H250" style="stroke:var(--b)" stroke-width="3" opacity=".3" stroke-dasharray="6 5"/>
<path d="M30,70H250" style="stroke:var(--b)" stroke-width="3"/>
<path d="M140,180V120" style="stroke:var(--a)" stroke-width="3"/>
<circle cx="140" cy="120" r="5" style="fill:var(--a)"/>
<text x="256" y="74">A déplacée</text><text x="148" y="174">B</text>
<text x="30" y="40" style="fill:var(--c)">Grease Pencil : B reste en arrière</text>
<path d="M310,120H530" style="stroke:var(--b)" stroke-width="3" opacity=".3" stroke-dasharray="6 5"/>
<path d="M310,70H530" style="stroke:var(--b)" stroke-width="3"/>
<path d="M420,180V70" style="stroke:var(--a)" stroke-width="3"/>
<circle cx="420" cy="70" r="7" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="428" y="174">B</text>
<text x="310" y="40" style="fill:var(--a)">Mesh Overlay : B épinglé sur A</text>
</svg>
<figcaption>Le bout de B a été posé sur A, puis A a été montée (son ancienne place en tirets). Sans épingle, le bout reste où il était ; avec une épingle (l'anneau), il suit A, et B est reposée.</figcaption>
</figure>

Identifiants et épingles sont des entiers sur des points de contrôle : ils tiendraient dans Grease Pencil comme attributs de points personnalisés. Grease Pencil les rangerait sans rien imposer.

## Où elles sont rangées

Un dessin Grease Pencil garde chaque attribut en un tableau, dans un bloc de données à lui, sous un objet. Mesh Overlay garde les courbes comme groupes de propriétés du maillage, une liste de courbes qui tiennent chacune leurs listes de points. Un outil les écrit comme de simples propriétés d'ID ([put()](https://github.com/marcgardent/openclare/blob/f684acc1092fc081830efe6e69108e93cddf8f94/blender/openclare/mesh_overlay/loops.py#L210)) : écrite de la façon habituelle, chaque écriture marquerait le maillage et Blender le réévaluerait. Enregistrées avec le maillage, les courbes reviennent avec lui à l'annulation en mode Objet.

## Ce que Grease Pencil a et que Mesh Overlay n'a pas

Des calques et des groupes de calques, des images dans le temps, la pelure d'oignon ; par point un rayon, une opacité, une couleur et une rotation ; par trait un matériau, des extrémités et un remplissage ; les courbes NURBS et Catmull-Rom ; des modificateurs, et des nœuds qui lisent et écrivent le dessin. Les courbes de Mesh Overlay ont un seul but, dire au remailleur où passent les arêtes et quels patchs elles ferment, et ne gardent que ce qu'il lit.

## Vérifié ici, et non

Vérifié dans Blender 5.3.1, sans fenêtre : les types de courbe qu'accepte `set_types` ; qu'un dessin de Bezier a `position` et reçoit `handle_left` et `handle_right` dès qu'une poignée est écrite, chaque poignée avec une position et un type ; les attributs personnalisés cités plus haut, et un attribut entier gardé après enregistrement et réouverture ; les modificateurs Shrinkwrap et Mirror parmi ceux de Grease Pencil. Lu dans le code : tout ce qui est dit de Mesh Overlay. Non vérifié : l'écart entre les deux lignes d'un segment sur une vraie sculpture (la première figure est dessinée à la main), et ce que les outils de Grease Pencil feraient d'attributs personnalisés comme les épingles.

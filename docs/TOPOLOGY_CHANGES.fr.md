# Quand la topologie change

*[English version](TOPOLOGY_CHANGES.md)*

<p class="subtitle">Une courbe est arrimée aux faces de son maillage (<a href="CURVES_IN_MESH.fr.md">Arrimer un point à une face</a>). Ce qui arrive à ses points quand les faces du maillage changent. Lu dans le code au commit <code>c552d2f</code>.</p>

## En bref

| La question | La réponse |
|---|---|
| Comment openclare voit-il le changement ? | Par une **clé** de la topologie. Si elle change, les sommets stockés ne sont plus fiables et la courbe est arrimée de nouveau. |
| Comment distinguer une face coupée d'une face supprimée ? | Chaque face porte un numéro caché, `.openclare_face`, que Blender recopie sur les faces qui en sont découpées. |
| Quels points restent ? | Ceux dont la face existe encore, ou qu'une face orientée pareil recouvre. Les autres disparaissent. |
| Et la courbe ? | Elle est coupée là où des points disparaissent. Les points gardés sont arrimés de nouveau. |

## Le détail

La clé est `sommets:faces:coins:crc(sommets des coins):crc(tailles des faces)`. Une clé différente veut dire que les indices de sommets stockés ne sont plus fiables, et la courbe est arrimée de nouveau à partir de ses positions. Cela arrive à la fin d'une action en mode Édition, ou de retour en mode Objet après le mode Sculpt.

Chaque face porte un entier caché, `.openclare_face`, que Blender copie sur les faces qui en sont découpées. Il distingue une face coupée d'une face supprimée. Ci-dessous, un *pas* vaut 1 % de la diagonale de la boîte englobante de l'objet.

| Cas | Sort du point |
|---|---|
| Le numéro de sa face existe encore (Subdivide, Knife), ou la surface est à moins de 0,25 pas | Gardé |
| Numéro disparu, et aucune surface orientée pareil à moins de 10 pas | Disparaît |
| Numéro disparu, et le plus proche endroit de ce genre est au bord d'un trou | Disparaît |
| Numéro disparu, une face orientée pareil passe dessous (Dissolve) | Gardé |
| Pas de numéros de faces (ancien fichier, source remaillée) : à plus de 2 pas, et plus proche endroit au bord d'un trou | Disparaît |

Là où des points disparaissent, la courbe est coupée et chaque morceau finit sur le bord. Un morceau de moins de deux points est supprimé. Les points gardés sont posés sur le plus proche endroit, puis arrimés de nouveau ([Arrimer un point à une face](CURVES_IN_MESH.fr.md)).

<figure class="plate">
<svg viewBox="0 0 560 200" role="img" aria-label="Des faces sont supprimées sous une courbe ; la courbe est coupée et chaque morceau finit sur le bord du trou">
<path d="M20,40H250V160H20ZM20,80H250M20,120H250M77,40V160M135,40V160M192,40V160" fill="none" stroke="currentColor" opacity=".45"/>
<path d="M30,140C90,40 170,40 240,130" fill="none" style="stroke:var(--a)" stroke-width="3"/>
<path d="M310,40H540V160H310ZM310,80H540M310,120H540M367,40V160M482,40V160" fill="none" stroke="currentColor" opacity=".45"/>
<rect x="367" y="40" width="115" height="80" style="fill:var(--card)" stroke="currentColor" stroke-dasharray="5 4"/>
<path d="M320,140C334,117 350,97 367,84M482,89C498,99 514,113 530,130" fill="none" style="stroke:var(--a)" stroke-width="3"/>
<circle cx="367" cy="84" r="4.5" style="fill:var(--a)"/><circle cx="482" cy="89" r="4.5" style="fill:var(--a)"/>
<path d="M262,100H292" stroke="currentColor"/><polygon points="300,100 290,95 290,105" fill="currentColor"/>
<text x="20" y="188">une courbe</text><text x="310" y="188">faces supprimées : deux courbes</text>
</svg>
<figcaption>Supprimer les faces enlève la partie de la courbe dessinée dessus.</figcaption>
</figure>

Source : [topology_key()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L87-L99), [number_faces()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L250-L272), [reanchor()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L388-L573), [PR 469](https://github.com/marcgardent/openclare/pull/469).

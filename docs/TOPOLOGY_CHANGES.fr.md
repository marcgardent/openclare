# Quand la topologie se déforme ou change

*[English version](TOPOLOGY_CHANGES.md)*

<p class="subtitle">Une courbe est arrimée aux faces de son maillage (<a href="CURVES_IN_MESH.fr.md">Arrimer un point à une face</a>). Ce qui arrive à ses points quand le maillage se déforme, puis quand ses faces changent. Lu dans le code au commit <code>c552d2f</code>.</p>

## Suivre une déformation

Tant que les faces restent les mêmes (sculpt sans Dyntopo, Grab, shape key, armature), rien n'est cherché : la nouvelle position se lit à partir des sommets et des poids stockés, P = wA·A + wB·B + wC·C.

<figure class="plate">
<svg viewBox="0 0 600 250" role="img" aria-label="Le triangle se déforme ; le point garde les mêmes poids et sa poignée tourne avec le triangle">
<polygon points="40,200 240,200 170,60" style="fill:var(--b)" opacity=".18" stroke="currentColor"/>
<polygon points="330,170 560,215 420,40" style="fill:var(--b)" opacity=".18" stroke="currentColor"/>
<path d="M86.5,193L258.5,137" style="stroke:var(--c)" stroke-width="2"/>
<path d="M380.5,172.5L554.5,147.5" style="stroke:var(--c)" stroke-width="2"/>
<circle cx="172.5" cy="165" r="5" style="fill:var(--a)"/><circle cx="467.5" cy="160" r="5" style="fill:var(--a)"/>
<circle cx="258.5" cy="137" r="3.5" style="fill:var(--c)"/><circle cx="86.5" cy="193" r="3.5" style="fill:var(--c)"/>
<circle cx="554.5" cy="147.5" r="3.5" style="fill:var(--c)"/><circle cx="380.5" cy="172.5" r="3.5" style="fill:var(--c)"/>
<path d="M265,95H315" stroke="currentColor"/><polygon points="322,95 312,90 312,100" fill="currentColor"/>
<text x="26" y="216">a</text><text x="242" y="216">b</text><text x="166" y="50">c</text>
<text x="314" y="168">a</text><text x="564" y="230">b</text><text x="416" y="30">c</text>
<text x="60" y="240">mêmes u, v</text><text x="360" y="240">mêmes u, v ; poignée tournée</text>
</svg>
<figcaption>Le point (orange) et ses poignées (violet). Une poignée est stockée en trois coefficients sur les axes b−a, c−a et n/√|n|, avec n = (b−a)×(c−a).</figcaption>
</figure>

Source : [frame()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L161-L171), [follow()](https://github.com/marcgardent/openclare/blob/c552d2f704f917891df8423b14dd51afbc1b5374/blender/openclare/mesh_overlay/anchor.py#L646-L678).

Stocker des sommets plutôt qu'un indice de triangle fait qu'un changement de diagonale ne déplace pas l'arrimage vers un autre triangle.

<figure class="plate">
<svg viewBox="0 0 520 260" role="img" aria-label="Après une déformation Blender coupe le quad selon 1-3, mais l'arrimage utilise toujours le triangle 0 1 2">
<polygon points="100,200 330,230 420,70" style="fill:var(--b)" opacity=".22"/>
<polygon points="100,200 330,230 420,70 250,150" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M330,230L250,150" stroke="currentColor"/>
<path d="M100,200L420,70" stroke="currentColor" stroke-dasharray="4 4"/>
<circle cx="295" cy="182.5" r="5" style="fill:var(--a)"/>
<text x="82" y="214">0</text><text x="334" y="248">1</text><text x="426" y="66">2</text><text x="240" y="140">3</text><text x="304" y="186">P</text>
</svg>
<figcaption>Blender coupe maintenant le quad selon 1–3 (trait plein). P reste défini sur les sommets 0, 1, 2 (en teinte). Sur un quad non plan, il peut alors se trouver un peu hors de la surface affichée. C'est lu dans le code, pas mesuré.</figcaption>
</figure>

## Quand la topologie change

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

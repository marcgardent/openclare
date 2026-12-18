# Quand le maillage se déforme

*[English version](MESH_DEFORMS.md)*

<p class="subtitle">Une courbe est arrimée aux faces de son maillage (<a href="CURVES_IN_MESH.fr.md">Arrimer un point à une face</a>). Ce qui arrive à ses points quand le maillage se déforme sans que ses faces changent. Lu dans le code au commit <code>c552d2f</code>.</p>

## En bref

| La question | La réponse |
|---|---|
| Qu'est-ce qui change ? | Les positions des sommets. Les faces restent les mêmes : sculpt sans Dyntopo, Grab, shape key, armature. |
| Que fait openclare ? | Rien n'est cherché : chaque point se relit à partir de ses trois sommets et de ses poids, et suit le maillage. |
| Et les poignées des points de contrôle ? | Elles sont stockées sur les axes du triangle (deux arêtes et la normale) et tournent avec lui. |

## Le détail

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

# Quand les arrimages disparaissent

*[English version](LOST_ANCHORS.md)*

<p class="subtitle">Une courbe dessinée sur le maillage est arrimée à ses faces. Quand une édition change ces faces, les arrimages disparaissent. openclare observe le changement, décide pour chaque point si la surface a été supprimée ou refaite, puis coupe la courbe ou la reprojette. La règle, sans logiciel, est dans le <a href="MESH_OVERLAY.fr.md">Mesh Overlay</a> (FAC-01 à FAC-08). Lu dans le code au commit <code>21057d7</code>.</p>

## En bref

| La question | La réponse |
|---|---|
| Quand les arrimages disparaissent-ils ? | Quand une édition change les faces sous une courbe. |
| La surface est supprimée (Delete) ? | La courbe est **coupée** : chaque morceau finit sur le bord du trou. |
| La surface est refaite (Dissolve, Subdivide, Knife…) ? | La courbe est **reprojetée** sur la surface proche. |
| Les deux à la fois ? | C'est possible sur une même courbe : chaque point est jugé à part. |

> **Arrimage**, un terme propre à openclare : un point donné en coordonnées barycentriques sur un triangle désigné d'un polygone du maillage. Il tient en **3 index de sommets** (les coins du triangle), **2 poids** (le troisième s'en déduit) et le **numéro du polygone** : rien que de la topologie. À côté, chaque point garde sa **position 3D**, recalculée depuis l'arrimage tant que les faces ne changent pas. Quand elles changent, les index ne désignent plus les mêmes sommets et l'arrimage est perdu ; seule la position 3D reste, et tout repart d'elle. Détails : [Arrimer un point à une face](CURVES_IN_MESH.fr.md).

Une édition qui change les faces laisse deux cas : la surface sous la courbe est **supprimée** (Delete), et la courbe est coupée ; ou elle est **refaite** avec de nouvelles faces (Dissolve, Subdivide, Knife…), et la courbe est reprojetée. Les deux peuvent se produire sur une même courbe.

<figure class="plate">
<!-- figure:open -->
<svg viewBox="0 0 440 542" font-size="13" role="img" aria-label="Une courbe ouverte au-dessus de deux trous, avant et après : il reste trois morceaux">
<text x="20" y="18" style="font-weight:700">cas 1, surface supprimée : les faces à supprimer</text>
<clipPath id="clip137986610902704"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip137986610902704)">
<rect x="20.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="70.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="110.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="70.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="110.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="110.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="150.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<path d="M44.0,182.0C66.7,170.0 144.0,111.3 180.0,110.0C216.0,108.7 224.0,170.0 260.0,174.0C296.0,178.0 373.3,140.7 396.0,134.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="44.0" cy="182.0" r="5" fill="currentColor"/>
<text x="36.0" y="170.0" font-size="13" text-anchor="end">P0</text>
<circle cx="180.0" cy="110.0" r="5" fill="currentColor"/>
<text x="172.0" y="98.0" font-size="13" text-anchor="end">P1</text>
<circle cx="260.0" cy="174.0" r="5" fill="currentColor"/>
<text x="252.0" y="162.0" font-size="13" text-anchor="end">P2</text>
<circle cx="396.0" cy="134.0" r="5" fill="currentColor"/>
<text x="388.0" y="122.0" font-size="13" text-anchor="end">P3</text>
<g transform="translate(0 246)">
<text x="20" y="18" style="font-weight:700">après : les faces supprimées, en pointillé</text>
<clipPath id="clip137986610902704"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip137986610902704)">
<rect x="20.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="70.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="110.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="70.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="110.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="110.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="150.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<path d="M44.0,182.0C60.1,173.5 103.8,141.4 140.7,123.0C155.7,115.6 169.6,110.4 180.0,110.0C197.6,109.3 208.5,123.6 219.2,138.9C230.5,154.9 241.6,172.0 260.0,174.0C270.8,175.2 285.2,172.7 300.8,168.4C313.4,165.0 326.6,160.4 339.2,155.7C363.5,146.7 385.6,137.1 396.0,134.0" fill="none" style="stroke:var(--a)" stroke-width="2" stroke-dasharray="5 4" opacity=".7"/>
<path d="M44.0,182.0C60.1,173.5 103.8,141.4 140.7,123.0" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M219.2,138.9C230.5,154.9 241.6,172.0 260.0,174.0C270.8,175.2 285.2,172.7 300.8,168.4" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M339.2,155.7C363.5,146.7 385.6,137.1 396.0,134.0" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<circle cx="44.0" cy="182.0" r="5" fill="currentColor"/>
<text x="36.0" y="170.0" font-size="13" text-anchor="end">P0</text>
<rect x="135.2" y="117.5" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 140.7 123.0)"/>
<path d="M175.0,105.0L185.0,115.0M175.0,115.0L185.0,105.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="172.0" y="98.0" font-size="13" text-anchor="end">P1</text>
<rect x="213.7" y="133.4" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 219.2 138.9)"/>
<circle cx="260.0" cy="174.0" r="5" fill="currentColor"/>
<text x="252.0" y="162.0" font-size="13" text-anchor="end">P2</text>
<rect x="295.3" y="162.9" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 300.8 168.4)"/>
<rect x="333.7" y="150.2" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 339.2 155.7)"/>
<circle cx="396.0" cy="134.0" r="5" fill="currentColor"/>
<text x="388.0" y="122.0" font-size="13" text-anchor="end">P3</text>
</g>
<circle cx="26.0" cy="494.0" r="5" fill="currentColor"/>
<text x="38.0" y="498.5" font-size="13">point gardé</text>
<rect x="146.7" y="488.5" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 152.2 494.0)"/>
<text x="164.2" y="498.5" font-size="13">point posé sur le bord</text>
<path d="M21.0,513.0L31.0,523.0M21.0,523.0L31.0,513.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="38.0" y="522.5" font-size="13">point parti</text>
<path d="M146.2,518h20" style="stroke:var(--b)" stroke-width="3.5"/>
<text x="178.2" y="522.5" font-size="13">un morceau, une courbe à part</text>
</svg>
<!-- /figure:open -->
<figcaption>Cas 1 : la surface est supprimée, la courbe est coupée. P1 était sur une face supprimée : il part. La courbe franchit un bord quatre fois, et un point de contrôle est posé à chaque passage. Le segment entre les deux derniers passe au-dessus du second trou : il part. Il reste trois courbes, reprojetées sur la surface.</figcaption>
</figure>

<figure class="plate">
<!-- figure:dissolve -->
<svg viewBox="0 0 587 244" font-size="13" role="img" aria-label="Une bande de faces en coupe : les faces 4 à 7 fondues en une face plate ; les points qui étaient dessus sont reprojetés sur elle">
<text x="20" y="18" style="font-weight:700">cas 2, surface refaite (ici un Dissolve), en coupe</text>
<clipPath id="dissolve"><rect x="20" y="30" width="547.2" height="176.4"/></clipPath>
<g clip-path="url(#dissolve)">
<polyline points="-66.4,300.0 5.6,233.3 77.6,173.0 149.6,125.3 221.6,94.6 293.6,84.0 365.6,94.6 437.6,125.3 509.6,173.0 581.6,233.3 653.6,300.0" fill="none" stroke="currentColor" stroke-opacity=".4" stroke-dasharray="4 3"/>
<polyline points="-66.4,300.0 5.6,233.3 77.6,173.0 149.6,125.3 437.6,125.3 509.6,173.0 581.6,233.3 653.6,300.0" fill="none" style="stroke:var(--b)" stroke-width="3"/>
<circle cx="-66.4" cy="300.0" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="5.6" cy="233.3" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="77.6" cy="173.0" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="149.6" cy="125.3" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="221.6" cy="94.6" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="293.6" cy="84.0" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="365.6" cy="94.6" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="437.6" cy="125.3" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="509.6" cy="173.0" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="581.6" cy="233.3" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="653.6" cy="300.0" r="2.5" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="185.6" y="99.9" font-size="11" text-anchor="middle">4</text>
<text x="257.6" y="79.3" font-size="11" text-anchor="middle">5</text>
<text x="329.6" y="79.3" font-size="11" text-anchor="middle">6</text>
<text x="401.6" y="99.9" font-size="11" text-anchor="middle">7</text>
<text x="293.6" y="147.3" font-size="12" text-anchor="middle">une face, numéro 4</text>
<circle cx="-48.4" cy="283.3" r="3.5" style="fill:var(--b)"/>
<circle cx="-12.4" cy="249.9" r="3.5" style="fill:var(--b)"/>
<circle cx="23.6" cy="218.2" r="3.5" style="fill:var(--b)"/>
<circle cx="59.6" cy="188.1" r="3.5" style="fill:var(--b)"/>
<circle cx="95.6" cy="161.1" r="3.5" style="fill:var(--b)"/>
<circle cx="131.6" cy="137.2" r="3.5" style="fill:var(--b)"/>
<path d="M167.6,117.6L167.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="163.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 167.6 125.3)"/>
<circle cx="167.6" cy="117.6" r="3.5" style="fill:var(--b)"/>
<path d="M203.6,102.2L203.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="199.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 203.6 125.3)"/>
<circle cx="203.6" cy="102.2" r="3.5" style="fill:var(--b)"/>
<path d="M239.6,91.9L239.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="235.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 239.6 125.3)"/>
<circle cx="239.6" cy="91.9" r="3.5" style="fill:var(--a)"/>
<path d="M275.6,86.6L275.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="271.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 275.6 125.3)"/>
<circle cx="275.6" cy="86.6" r="3.5" style="fill:var(--a)"/>
<path d="M311.6,86.6L311.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="307.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 311.6 125.3)"/>
<circle cx="311.6" cy="86.6" r="3.5" style="fill:var(--a)"/>
<path d="M347.6,91.9L347.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="343.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 347.6 125.3)"/>
<circle cx="347.6" cy="91.9" r="3.5" style="fill:var(--a)"/>
<path d="M383.6,102.2L383.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="379.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 383.6 125.3)"/>
<circle cx="383.6" cy="102.2" r="3.5" style="fill:var(--a)"/>
<path d="M419.6,117.6L419.6,125.3" style="stroke:var(--c)" stroke-width="1.5"/>
<rect x="415.6" y="121.3" width="8.0" height="8.0" style="fill:var(--c)" transform="rotate(45 419.6 125.3)"/>
<circle cx="419.6" cy="117.6" r="3.5" style="fill:var(--a)"/>
<circle cx="455.6" cy="137.2" r="3.5" style="fill:var(--b)"/>
<circle cx="491.6" cy="161.1" r="3.5" style="fill:var(--b)"/>
<circle cx="527.6" cy="188.1" r="3.5" style="fill:var(--b)"/>
<circle cx="563.6" cy="218.2" r="3.5" style="fill:var(--b)"/>
<circle cx="599.6" cy="249.9" r="3.5" style="fill:var(--b)"/>
<circle cx="635.6" cy="283.3" r="3.5" style="fill:var(--b)"/>
</g>
<circle cx="26.0" cy="220.4" r="5" style="fill:var(--b)"/>
<text x="38.0" y="224.9" font-size="13">numéro de face présent</text>
<circle cx="242.4" cy="220.4" r="5" style="fill:var(--a)"/>
<text x="254.4" y="224.9" font-size="13">numéro de face disparu</text>
<rect x="453.3" y="214.9" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 458.8 220.4)"/>
<text x="470.8" y="224.9" font-size="13">reprojeté</text>
</svg>
<!-- /figure:dissolve -->
<figcaption>Cas 2 : la surface est refaite, la courbe est reprojetée. L'exemple est un Dissolve, le plus délicat : Subdivide, Knife et les autres découpent les faces, qui gardent leur numéro, alors qu'un Dissolve en fait disparaître. Les faces 4 à 7 sont fondues en une face plate, qui garde le numéro 4 ; les numéros 5, 6 et 7 disparaissent. Les 6 points arrimés sur ces faces ont perdu leur numéro, mais une face tournée pareil passe sous eux (à 0,536 face au plus, normales à 23° au plus), loin d'un bord : ils sont reprojetés, comme les 2 points de la face 4. Rien n'est coupé.</figcaption>
</figure>

## 1. Observer le changement

Une courbe est une suite de segments de Bézier cubiques, posée sur le maillage en petits pas : sa **ligne** ([Rouler une courbe sur le maillage](CURVES_ROLLED.fr.md)). Chaque point de contrôle et chaque point de la ligne a son arrimage.

- Le numéro suit la face ([number_faces()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L240)) : les faces découpées dans une face le reçoivent, une face supprimée l'emporte, une fusion n'en garde qu'un.
- Avant chaque édition, on garde la **normale** de chaque face, rangée par numéro ([faces_facing()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L229-L237)).
- Après l'édition, une **clé de topologie** ([topology_key()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L90) : nombre de sommets, de faces, somme de contrôle des sommets des coins) est comparée à celle de l'arrimage. Si elle est la même, les faces n'ont pas changé : chaque point suit son triangle. Sinon, les arrimages ont disparu, et chaque point est jugé.

Les distances se comptent en **pas** *h* : un centième de la diagonale de l'objet.

## 2. Décider : surface supprimée ou refaite ?

Chaque point de la ligne et chaque point de contrôle, de position *p* et de numéro de face *f*, reçoit un verdict ([gone()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L403-L431)). La recherche simple des numéros disparus fait l'essentiel ; il ne reste qu'à reconnaître une fusion.

1. **Son numéro existe encore** : la surface a été refaite.
2. Sinon, **la surface passe à moins de 0,25 *h*** de lui : refaite.
3. Sinon, on cherche à moins de 10 *h* la place la plus proche **tournée comme sa face** (normales à moins de 101,5°). S'il n'y en a pas, la surface a été **supprimée**. Si elle est sur le bord d'un trou, aussi : le point pend au-dessus du vide. Sinon, c'est une fusion (Dissolve, Merge…) qui a aplati la région et n'a gardé qu'un numéro : refaite.

Le filtre de sens empêche le dessus d'une plaque mince de tomber sur son dessous. Un maillage sans numéros (un remesh) se rabat sur le bord : un point est sur une surface supprimée s'il est à plus de 2 *h* de la surface et que sa place la plus proche est sur un bord.

**Aucun point sur une surface supprimée** : action 2 seule. **Sinon** : action 1, puis action 2 sur ce qui reste.

<figure class="plate">
<!-- figure:detect -->
<svg viewBox="0 0 440 254" font-size="13" role="img" aria-label="Les points de la ligne de la courbe, gardés ou partis, et les quatre paires où le statut change">
<text x="20" y="18" style="font-weight:700">la ligne de la courbe, point par point</text>
<clipPath id="clip137986610903024"><rect x="20" y="30" width="400.0" height="160.0"/></clipPath>
<g clip-path="url(#clip137986610903024)">
<rect x="20.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="50.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="90.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="50.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="90.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="90.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="130.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="10.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="50.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="90.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="130.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="170.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<path d="M44.0,162.0C66.7,150.0 144.0,91.3 180.0,90.0C216.0,88.7 224.0,150.0 260.0,154.0C296.0,158.0 373.3,120.7 396.0,114.0" fill="none" stroke="currentColor" stroke-width="1.2" opacity=".6"/>
<path d="M127.1,110.2L146.8,100.1" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<path d="M220.0,120.0L211.6,108.6" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<path d="M293.2,150.4L312.9,144.9" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<path d="M352.5,130.6L333.0,138.0" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<circle cx="44.0" cy="162.0" r="3.5" style="fill:var(--b)"/>
<circle cx="54.9" cy="155.5" r="3.5" style="fill:var(--b)"/>
<circle cx="69.8" cy="145.9" r="3.5" style="fill:var(--b)"/>
<circle cx="87.5" cy="134.3" r="3.5" style="fill:var(--b)"/>
<circle cx="107.0" cy="122.0" r="3.5" style="fill:var(--b)"/>
<circle cx="127.1" cy="110.2" r="3.5" style="fill:var(--b)"/>
<circle cx="146.8" cy="100.1" r="3.5" style="fill:var(--a)"/>
<circle cx="164.8" cy="93.0" r="3.5" style="fill:var(--a)"/>
<circle cx="180.0" cy="90.0" r="3.5" style="fill:var(--a)"/>
<circle cx="192.3" cy="92.2" r="3.5" style="fill:var(--a)"/>
<circle cx="202.6" cy="98.9" r="3.5" style="fill:var(--a)"/>
<circle cx="211.6" cy="108.6" r="3.5" style="fill:var(--a)"/>
<circle cx="220.0" cy="120.0" r="3.5" style="fill:var(--b)"/>
<circle cx="228.4" cy="131.6" r="3.5" style="fill:var(--b)"/>
<circle cx="237.4" cy="142.1" r="3.5" style="fill:var(--b)"/>
<circle cx="247.7" cy="150.0" r="3.5" style="fill:var(--b)"/>
<circle cx="260.0" cy="154.0" r="3.5" style="fill:var(--b)"/>
<circle cx="275.2" cy="153.7" r="3.5" style="fill:var(--b)"/>
<circle cx="293.2" cy="150.4" r="3.5" style="fill:var(--b)"/>
<circle cx="312.9" cy="144.9" r="3.5" style="fill:var(--a)"/>
<circle cx="333.0" cy="138.0" r="3.5" style="fill:var(--a)"/>
<circle cx="352.5" cy="130.6" r="3.5" style="fill:var(--b)"/>
<circle cx="370.3" cy="123.6" r="3.5" style="fill:var(--b)"/>
<circle cx="385.1" cy="117.8" r="3.5" style="fill:var(--b)"/>
<circle cx="396.0" cy="114.0" r="3.5" style="fill:var(--b)"/>
<circle cx="26.0" cy="206.0" r="5" style="fill:var(--b)"/>
<text x="38.0" y="210.5" font-size="13">sur une face restante</text>
<circle cx="234.2" cy="206.0" r="5" style="fill:var(--a)"/>
<text x="246.2" y="210.5" font-size="13">sur une face retirée</text>
<path d="M20.0,230.0h20" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<text x="52.0" y="234.5" font-size="13">un bord entre ces deux points</text>
</svg>
<!-- /figure:detect -->
<figcaption>Les 25 points de la ligne : 8 sont sur une face supprimée. Le verdict change quatre fois, donc il y a quatre bords à trouver. Le segment P2–P3 traverse un trou sans qu'aucun point de contrôle parte : seule la ligne le voit.</figcaption>
</figure>

## 3. Action 1 : couper la courbe

### Trouver le point du bord

Entre un point gardé *k* et son voisin parti *g*, le bord est cherché **par dichotomie sur la corde** *k*→*g* ([clipped_at()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L355-L365)). Si le milieu est à plus de 0,25 *h* de la surface, il devient *g* ; sinon, il devient *k*. Après 24 tours, l'écart restant vaut 2⁻²⁴ de la corde, soit environ 6·10⁻⁸, et le point trouvé, *R*, est sur le bord.

<figure class="plate">
<!-- figure:rim -->
<svg viewBox="0 0 443 294" font-size="13" role="img" aria-label="Vue rapprochée d'un passage : la corde du point gardé au point parti, cinq dichotomies, le bord R et la place la plus proche sur la courbe">
<text x="20" y="18" style="font-weight:700">entre les deux points : la corde, coupée en deux</text>
<clipPath id="clip137986610903024"><rect x="20" y="30" width="403.2" height="224.0"/></clipPath>
<g clip-path="url(#clip137986610903024)">
<rect x="-295.5" y="-70.3" width="560" height="560" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="264.5" y="-70.3" width="560" height="560" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
</g>
<g clip-path="url(#clip137986610903024)"><path d="M-1079.5,937.7C-762.2,769.7 320.5,-51.6 824.5,-70.3C1328.5,-89.0 1440.5,769.7 1944.5,825.7C2448.5,881.7 3531.1,359.0 3848.5,265.7" fill="none" stroke="currentColor" stroke-width="7" opacity=".18"/></g>
<path d="M84.2,212.5L359.0,71.5" style="stroke:var(--c)" stroke-width="2"/>
<circle cx="84.2" cy="212.5" r="6" style="fill:var(--b)"/>
<text x="84.2" y="236.5" font-size="13" text-anchor="middle">k</text>
<circle cx="359.0" cy="71.5" r="6" style="fill:var(--a)"/>
<text x="359.0" y="95.5" font-size="13" text-anchor="middle">g</text>
<circle cx="221.6" cy="142.0" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="221.6" y="164.0" font-size="12" text-anchor="middle">1</text>
<circle cx="290.3" cy="106.7" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="290.3" y="128.7" font-size="12" text-anchor="middle">2</text>
<circle cx="255.9" cy="124.4" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="255.9" y="146.4" font-size="12" text-anchor="middle">3</text>
<rect x="269.2" y="107.7" width="13.0" height="13.0" style="fill:var(--c)" transform="rotate(45 275.7 114.2)"/>
<text x="271.7" y="100.2" font-size="13" text-anchor="end">R</text>
<path d="M20.0,270.0000000000002h20" style="stroke:var(--c)" stroke-width="9" stroke-linecap="round" opacity=".35"/>
<text x="52.0" y="274.5" font-size="13">la corde k→g</text>
<path d="M168.4,270.0000000000002h20" style="stroke:currentColor" stroke-width="7" opacity=".18"/>
<text x="200.4" y="274.5" font-size="13">la courbe</text>
</svg>
<!-- /figure:rim -->
<figcaption>Le premier passage de la figure du haut, vu de près. La corde mesure 0,552 face ; les trois premiers milieux sont numérotés. Le bord R est à 0,004 face de la courbe, parce que la corde coupe à travers la courbe.</figcaption>
</figure>

*R* est sur la corde, pas sur la courbe : on le ramène au paramètre *t* de la place de la courbe la plus proche ([parameter_on()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L552-L580)). La recherche prend d'abord le meilleur de 32 échantillons par segment, puis réduit l'intervalle par tiers 24 fois autour de lui. Elle se limite au segment de *k* et à ses deux voisins : sur une surface courbe, la courbe peut repasser ailleurs au même endroit de l'espace. Une coupe à moins de 0,001 d'un bout de segment est ignorée, et le verdict du point de contrôle décide seul.

### Couper le segment

Le segment est coupé en *t* par **de Casteljau** ([bezier.added()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/base/bezier.py#L389-L406)) : trois interpolations en *t* sur les côtés du polygone de contrôle, deux sur les segments qu'elles donnent, une dernière qui tombe sur la courbe.

```text
a = lerp(P0, P1, t)   b = lerp(P1, P2, t)   c = lerp(P2, P3, t)
d = lerp(a, b, t)     e = lerp(b, c, t)     M = lerp(d, e, t)
gauche = (P0, a, d, M)        droite = (M, e, c, P3)
```

<figure class="plate">
<!-- figure:casteljau -->
<svg viewBox="0 0 562 360" font-size="13" role="img" aria-label="Construction de de Casteljau : a, b, c sur le polygone de contrôle, d, e entre eux, M sur la courbe">
<text x="20" y="18" style="font-weight:700">segment P0–P1 coupé en t = 0,711</text>
<clipPath id="clip137986610903024"><rect x="20" y="30" width="522.0" height="312.0"/></clipPath>
<g clip-path="url(#clip137986610903024)">
<rect x="-10.0" y="-36.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="-10.0" y="84.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="-10.0" y="204.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="-10.0" y="324.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="110.0" y="-36.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="110.0" y="84.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="110.0" y="204.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="110.0" y="324.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="230.0" y="-36.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="230.0" y="84.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="230.0" y="204.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="230.0" y="324.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="350.0" y="-36.0" width="120" height="120" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="350.0" y="84.0" width="120" height="120" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="350.0" y="204.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="350.0" y="324.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="470.0" y="-36.0" width="120" height="120" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="470.0" y="84.0" width="120" height="120" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="470.0" y="204.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="470.0" y="324.0" width="120" height="120" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<polyline points="62.0,300.0 130.0,264.0 362.0,88.0 470.0,84.0" fill="none" stroke="currentColor" stroke-opacity=".45" stroke-dasharray="4 3"/>
<polyline points="110.3,274.4 294.9,138.9 438.8,85.2" fill="none" stroke="currentColor" stroke-opacity=".6"/>
<polyline points="241.5,178.1 397.2,100.7" fill="none" style="stroke:var(--c)" stroke-width="1.5"/>
<path d="M62.0,300.0C110.3,274.4 241.5,178.1 352.2,123.1" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M352.2,123.1C397.2,100.7 438.8,85.2 470.0,84.0" fill="none" style="stroke:var(--a)" stroke-width="3.5" stroke-dasharray="6 4"/>
<circle cx="62.0" cy="300.0" r="5" fill="currentColor"/>
<text x="54.0" y="292.0" font-size="13" text-anchor="end">P0</text>
<circle cx="130.0" cy="264.0" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="362.0" cy="88.0" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<circle cx="470.0" cy="84.0" r="5" fill="currentColor"/>
<text x="462.0" y="76.0" font-size="13" text-anchor="end">P1</text>
<circle cx="110.3" cy="274.4" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="102.3" y="266.4" font-size="13" text-anchor="end">a</text>
<circle cx="294.9" cy="138.9" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="286.9" y="130.9" font-size="13" text-anchor="end">b</text>
<circle cx="438.8" cy="85.2" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="430.8" y="77.2" font-size="13" text-anchor="end">c</text>
<circle cx="241.5" cy="178.1" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="233.5" y="170.1" font-size="13" text-anchor="end">d</text>
<circle cx="397.2" cy="100.7" r="4" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="389.2" y="92.7" font-size="13" text-anchor="end">e</text>
<rect x="345.7" y="116.6" width="13.0" height="13.0" style="fill:var(--c)" transform="rotate(45 352.2 123.1)"/>
<text x="364.2" y="141.1" font-size="13" text-anchor="start">M</text>
</svg>
<!-- /figure:casteljau -->
<figcaption>Le segment P0–P1 coupé au premier passage. Les deux moitiés redessinent l'ancien segment : la gauche s'en écarte au plus de 2·10⁻¹⁵, la précision du calcul. M devient un point de contrôle, avec d et e pour poignées. La moitié droite, au-dessus du trou, partira.</figcaption>
</figure>

Si un segment est coupé plusieurs fois, on coupe du plus grand *t* au plus petit, en divisant chaque *t* par le précédent ; les segments, eux, se traitent du dernier au premier. Ce qui reste à couper ne bouge donc pas.

### Retirer, former les morceaux

On retire ce qui est au-dessus des trous ([reanchor(), lignes 515–534](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L515-L534)) : les points de contrôle partis, avec leurs deux segments, et tout segment dont la courbe, en *t* = ¼, ½ ou ¾, est plus proche d'un point parti de la ligne que d'un point gardé. C'est le cas du segment tendu entre deux bords d'un même trou.

Ce qui reste forme des morceaux ([bezier.cut_runs()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/base/bezier.py#L430-L456)). Un point retiré termine un morceau sans lui ; un point suivi d'un segment retiré le termine avec lui. Un morceau de moins de deux points est retiré. Le premier morceau garde la courbe, et chaque autre devient une courbe ouverte à part. Une courbe fermée s'ouvre à son premier point retiré. Une épingle contourne un point parti, et disparaît s'il ne lui reste qu'un point ([pin_cycles.mend()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/pin_cycles.py#L52)).

<figure class="plate">
<!-- figure:closed -->
<svg viewBox="0 0 440 542" font-size="13" role="img" aria-label="Une courbe ouverte au-dessus de deux trous, avant et après : il reste trois morceaux">
<text x="20" y="18" style="font-weight:700">cas 1, surface supprimée : les faces à supprimer</text>
<clipPath id="clip137986610903664"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip137986610903664)">
<rect x="20.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="110.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="110.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<path d="M300.0,130.0C300.0,85.8 264.2,50.0 220.0,50.0C175.8,50.0 140.0,85.8 140.0,130.0C140.0,174.2 175.8,210.0 220.0,210.0C264.2,210.0 300.0,174.2 300.0,130.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="300.0" cy="130.0" r="5" fill="currentColor"/>
<text x="292.0" y="118.0" font-size="13" text-anchor="end">P0</text>
<circle cx="220.0" cy="50.0" r="5" fill="currentColor"/>
<text x="212.0" y="38.0" font-size="13" text-anchor="end">P1</text>
<circle cx="140.0" cy="130.0" r="5" fill="currentColor"/>
<text x="132.0" y="118.0" font-size="13" text-anchor="end">P2</text>
<circle cx="220.0" cy="210.0" r="5" fill="currentColor"/>
<text x="212.0" y="198.0" font-size="13" text-anchor="end">P3</text>
<g transform="translate(0 246)">
<text x="20" y="18" style="font-weight:700">après : les faces supprimées, en pointillé</text>
<clipPath id="clip137986610903664"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip137986610903664)">
<rect x="20.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="110.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="260.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="110.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="30.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="70.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="110.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="150.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="190.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
</g>
<path d="M300.0,130.0C300.0,123.4 299.2,116.9 297.7,110.7C289.0,75.9 257.5,50.0 220.0,50.0C175.8,50.0 140.0,85.8 140.0,130.0C140.0,174.2 175.8,210.0 220.0,210.0C257.5,210.0 289.0,184.1 297.7,149.3C299.2,143.1 300.0,136.6 300.0,130.0" fill="none" style="stroke:var(--a)" stroke-width="2" stroke-dasharray="5 4" opacity=".7"/>
<path d="M297.7,110.7C289.0,75.9 257.5,50.0 220.0,50.0C175.8,50.0 140.0,85.8 140.0,130.0C140.0,174.2 175.8,210.0 220.0,210.0C257.5,210.0 289.0,184.1 297.7,149.3" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M295.0,125.0L305.0,135.0M295.0,135.0L305.0,125.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="292.0" y="118.0" font-size="13" text-anchor="end">P0</text>
<rect x="292.2" y="105.2" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 297.7 110.7)"/>
<circle cx="220.0" cy="50.0" r="5" fill="currentColor"/>
<text x="212.0" y="38.0" font-size="13" text-anchor="end">P1</text>
<circle cx="140.0" cy="130.0" r="5" fill="currentColor"/>
<text x="132.0" y="118.0" font-size="13" text-anchor="end">P2</text>
<circle cx="220.0" cy="210.0" r="5" fill="currentColor"/>
<text x="212.0" y="198.0" font-size="13" text-anchor="end">P3</text>
<rect x="292.2" y="143.8" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 297.7 149.3)"/>
</g>
<circle cx="26.0" cy="494.0" r="5" fill="currentColor"/>
<text x="38.0" y="498.5" font-size="13">point gardé</text>
<rect x="146.7" y="488.5" width="11.0" height="11.0" style="fill:var(--c)" transform="rotate(45 152.2 494.0)"/>
<text x="164.2" y="498.5" font-size="13">point posé sur le bord</text>
<path d="M21.0,513.0L31.0,523.0M21.0,523.0L31.0,513.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="38.0" y="522.5" font-size="13">point parti</text>
<path d="M146.2,518h20" style="stroke:var(--b)" stroke-width="3.5"/>
<text x="178.2" y="522.5" font-size="13">un morceau, une courbe à part</text>
</svg>
<!-- /figure:closed -->
<figcaption>Une courbe fermée au-dessus d'un trou. P0 part ; la courbe est coupée en t = 0,15 sur P0–P1 et en t = 0,85 sur P3–P0. Elle s'ouvre là : il en reste une seule, ouverte, de cinq points.</figcaption>
</figure>

## 4. Action 2 : reprojeter sur la surface proche

Chaque point gardé part de sa **position 3D**, la dernière place qu'il avait sur la surface. On le porte à la place la plus proche de la surface nouvelle, et un point de contrôle emmène ses poignées du même vecteur. Les points posés sur un bord par l'action 1 cherchent, eux, la place la plus proche tournée comme la face de *k*. La ligne est ensuite reposée entre les points de contrôle, puis chaque point est **arrimé de nouveau** : face, triangle et poids sont recalculés ([anchor()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_overlay/anchor.py#L293-L319)). Les points gardent leur identité et leurs épingles, et les épingles sont imposées de nouveau. Une courbe dont la ligne reposée a moins de deux points est retirée.

## Difficultés

| Piège | Solution |
|---|---|
| Une fusion efface un numéro sans rien supprimer | Le point est reprojeté si une face tournée pareil passe sous lui, ailleurs que sur le bord. |
| Le dessus d'une plaque mince tombe sur le dessous | On ne cherche que les places tournées comme la face d'avant. |
| Un segment traverse un trou sans perdre de point de contrôle | La ligne le voit ; le test en ¼, ½, ¾ le retire. |
| La corde n'est pas la courbe | *R* est ramené au *t* de la place la plus proche sur la courbe. |
| Sur une surface courbe, la courbe repasse près de *R* ailleurs | La recherche de *t* se limite à trois segments. |
| Une coupe tombe sur un point de contrôle | Elle est ignorée, et le verdict du point décide. |
| Plusieurs coupes dans un segment | On coupe du plus grand *t* au plus petit, *t* renormalisé. |
| Un maillage sans numéros (un remesh) | Repli sur le bord : plus de 2 *h* de la surface et une place la plus proche sur un bord. |
| Une reprojection sur une partie mince peut sauter sur l'autre face | Limite connue : seuls les points posés sur un bord filtrent par le sens, les autres prennent la place la plus proche. |

Les figures et leurs nombres sont calculés par `scripts/lost_anchors_figures.py`.

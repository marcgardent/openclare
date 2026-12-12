# Couper une courbe où les faces ont disparu

*[English version](CURVES_CUT.md)*

<p class="subtitle">Comment openclare refait une courbe dessinée sur le maillage quand des faces disparaissent sous elle : voir qu'elle passe sur des faces retirées, trouver le point du bord, recalculer la courbe. La règle, sans logiciel, est dans le <a href="DOM.fr.md">DOM</a> (1.4). Lu dans le code au commit <code>21057d7</code>.</p>

<figure class="plate">
<!-- figure:open -->
<svg viewBox="0 0 440 542" font-size="13" role="img" aria-label="Une courbe ouverte au-dessus de deux trous, avant et après : il reste trois morceaux">
<text x="20" y="18" style="font-weight:700">avant : les faces à retirer, en grisé</text>
<clipPath id="clip130672338748816"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip130672338748816)">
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
<text x="20" y="18" style="font-weight:700">après : les faces retirées, en pointillé</text>
<clipPath id="clip130672338748816"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip130672338748816)">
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
<figcaption>Le résultat. P1 était sur une face retirée : il part. La courbe franchit un bord quatre fois, et un point de contrôle est posé à chaque passage. Le segment entre les deux derniers passe au-dessus du second trou : il part. Il reste trois courbes.</figcaption>
</figure>

## Ce que la courbe sait de sa surface

- Une courbe est une suite de segments de Bézier cubiques. Elle est posée sur le maillage en petits pas ([Les courbes sur le maillage](CURVES_ROLLED.fr.md)) : c'est sa **ligne**, une suite de points sur la surface.
- Chaque point de contrôle et chaque point de la ligne garde le **numéro de sa face**. Le numéro suit la face : les faces découpées dans une face le reçoivent, une face supprimée l'emporte, une fusion n'en garde qu'un.
- Avant chaque édition, on garde la **normale** de chaque face, rangée par numéro.

Les distances se comptent en **pas** *h* : un centième de la diagonale de l'objet.

## 1. Voir que la courbe passe sur des faces retirées

On ne regarde pas les arêtes. On demande à chaque point de la ligne s'il est **parti** ([gone()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L403-L431)) :

1. Son numéro de face existe encore : il reste.
2. Sinon, la surface passe à moins de 0,25 *h* de lui : il reste (sa face a été refaite à sa place).
3. Sinon, on cherche à moins de 10 *h* la place la plus proche de la surface **tournée comme sa face** (normales à moins de 101,5°). S'il n'y en a pas, il part. Si elle est sur le bord d'un trou, il part aussi, puisqu'il pend au-dessus du vide. Sinon il reste : c'est une fusion, qui aplatit une région courbe et laisse sa face un peu à côté.

Le filtre de sens empêche le dessus d'une plaque mince de tomber sur son dessous. La ligne devient une suite de statuts, et **là où le statut change entre deux points voisins, la courbe franchit un bord**.

<figure class="plate">
<!-- figure:detect -->
<svg viewBox="0 0 440 254" font-size="13" role="img" aria-label="Les points de la ligne de la courbe, gardés ou partis, et les quatre paires où le statut change">
<text x="20" y="18" style="font-weight:700">la ligne de la courbe, point par point</text>
<clipPath id="clip130672341464272"><rect x="20" y="30" width="400.0" height="160.0"/></clipPath>
<g clip-path="url(#clip130672341464272)">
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
<figcaption>Les 25 points de la ligne : 8 sont sur une face retirée. Le statut change quatre fois, donc il y a quatre bords à trouver. Le segment P2–P3 traverse un trou sans qu'aucun point de contrôle parte : seule la ligne le voit.</figcaption>
</figure>

## 2. Trouver le point du bord

Entre le point gardé *k* et le point parti *g*, le bord est cherché **par dichotomie sur la corde** *k*→*g* ([clipped_at()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L355-L365)). On prend le milieu : s'il est à plus de 0,25 *h* de la surface, il devient *g*, sinon il devient *k*. Après 24 tours, l'écart restant vaut 1/16 777 216 de la corde. Le point trouvé, *R*, est sur le bord.

<figure class="plate">
<!-- figure:rim -->
<svg viewBox="0 0 443 294" font-size="13" role="img" aria-label="Vue rapprochée d'un passage : la corde du point gardé au point parti, cinq dichotomies, le bord R et la place la plus proche sur la courbe">
<text x="20" y="18" style="font-weight:700">entre les deux points : la corde, coupée en deux</text>
<clipPath id="clip130672341464272"><rect x="20" y="30" width="403.2" height="224.0"/></clipPath>
<g clip-path="url(#clip130672341464272)">
<rect x="-295.5" y="-70.3" width="560" height="560" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="264.5" y="-70.3" width="560" height="560" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
</g>
<g clip-path="url(#clip130672341464272)"><path d="M-1079.5,937.7C-762.2,769.7 320.5,-51.6 824.5,-70.3C1328.5,-89.0 1440.5,769.7 1944.5,825.7C2448.5,881.7 3531.1,359.0 3848.5,265.7" fill="none" stroke="currentColor" stroke-width="7" opacity=".18"/></g>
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

*R* est sur la corde, pas sur la courbe. On le ramène donc à la courbe : on cherche le paramètre *t* de la place de la courbe la plus proche de *R* ([parameter_on()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L552-L580)). La recherche se fait sur 32 échantillons par segment, puis par 24 réductions de l'intervalle en tiers autour du meilleur. Elle se limite au segment du point *k* et à ses deux voisins : sur une surface courbe, chercher dans toute la courbe pourrait trouver un autre passage de la courbe au même endroit de l'espace. Une coupe à moins de 0,001 d'un bout de segment est ignorée, et le statut du point de contrôle décide seul.

## 3. Recalculer la courbe

Le segment est coupé en *t* par **de Casteljau** ([bezier.added()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/bezier.py#L389-L406)) : trois interpolations en *t* sur les côtés du polygone de contrôle, deux sur les segments qu'elles donnent, une dernière qui tombe sur la courbe.

```text
a = lerp(P0, P1, t)   b = lerp(P1, P2, t)   c = lerp(P2, P3, t)
d = lerp(a, b, t)     e = lerp(b, c, t)     M = lerp(d, e, t)
gauche = (P0, a, d, M)        droite = (M, e, c, P3)
```

<figure class="plate">
<!-- figure:casteljau -->
<svg viewBox="0 0 562 360" font-size="13" role="img" aria-label="Construction de de Casteljau : a, b, c sur le polygone de contrôle, d, e entre eux, M sur la courbe">
<text x="20" y="18" style="font-weight:700">segment P0–P1 coupé en t = 0,711</text>
<clipPath id="clip130672341464272"><rect x="20" y="30" width="522.0" height="312.0"/></clipPath>
<g clip-path="url(#clip130672341464272)">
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

*M* est ensuite posé sur la place la plus proche de la surface tournée comme la face de *k*, et ses poignées sont décalées du même vecteur. Si un segment est coupé plusieurs fois, on coupe du plus grand *t* au plus petit, en divisant chaque *t* par le précédent ; et les segments se traitent du dernier au premier. Ainsi, ce qui reste à couper ne bouge pas.

Il reste à retirer ce qui est au-dessus des trous ([reanchor(), lignes 515–534](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L515-L534)) :

- les points de contrôle partis, avec leurs deux segments ;
- tout segment dont la courbe, en *t* = ¼, ½ ou ¾, est plus proche d'un point parti de la ligne que d'un point gardé. C'est le segment tendu entre deux bords d'un même trou.

Ce qui reste forme des morceaux ([bezier.cut_runs()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/bezier.py#L430-L456)). Un point retiré termine un morceau sans lui ; un point suivi d'un segment retiré le termine avec lui. Un morceau de moins de deux points est retiré. Le premier morceau garde la courbe, et chaque autre devient une courbe ouverte à part. Une courbe fermée s'ouvre à son premier point retiré. Les points gardés gardent leurs épingles ; une épingle contourne un point parti, et elle disparaît s'il ne lui reste qu'un point ([pin_cycles.mend()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/pin_cycles.py#L52)).

<figure class="plate">
<!-- figure:closed -->
<svg viewBox="0 0 440 542" font-size="13" role="img" aria-label="Une courbe ouverte au-dessus de deux trous, avant et après : il reste trois morceaux">
<text x="20" y="18" style="font-weight:700">avant : les faces à retirer, en grisé</text>
<clipPath id="clip130672341465072"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip130672341465072)">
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
<text x="20" y="18" style="font-weight:700">après : les faces retirées, en pointillé</text>
<clipPath id="clip130672341465072"><rect x="20" y="30" width="400.0" height="200.0"/></clipPath>
<g clip-path="url(#clip130672341465072)">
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

## Difficultés

| Piège | Solution |
|---|---|
| Le dessus d'une plaque mince tombe sur le dessous | On ne cherche que les places tournées comme la face d'avant. |
| Une fusion efface un numéro sans rien retirer | Le point reste si une face tournée pareil passe sous lui, ailleurs que sur le bord. |
| La corde n'est pas la courbe | *R* est ramené au *t* de la place la plus proche sur la courbe. |
| Sur une surface courbe, la courbe repasse près de *R* ailleurs | La recherche de *t* se limite à trois segments. |
| Une coupe tombe sur un point de contrôle | Elle est ignorée, et le statut du point décide. |
| Un segment traverse un trou sans perdre de point de contrôle | La ligne le voit ; le test en ¼, ½, ¾ le retire. |
| Plusieurs coupes dans un segment | On coupe du plus grand *t* au plus petit, *t* renormalisé. |
| Un maillage sans numéros (un remesh) | Repli : un point part s'il est à plus de 2 *h* de la surface et que sa place la plus proche est sur un bord. |

Les figures et leurs nombres sont calculés par `scripts/curves_cut_figures.py`.

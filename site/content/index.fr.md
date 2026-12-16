<div class="hero">
<div class="hero-text">
<p class="kicker">Extension gratuite pour Blender · open source</p>
<h1>Une retopologie propre, en un clic, dans Blender.</h1>
<p class="lede">Des quads qui suivent la forme, et des boucles d'arêtes qui se ferment autour d'elle. Gratuit et open source.</p>
<p class="actions"><a class="button primary" href="get.fr.md">Télécharger pour Blender</a><!-- try --> <a class="button" href="#voir-en-3d">Voir en 3D</a></p>
</div>
<figure class="pair"><div class="pair-images"><img src="../../docs/models/img/human_male__source.webp" alt="Un corps humain sculpté, {{shot:human_male:Source}}" width="600" height="600"><img src="../../docs/models/img/human_male__openclare.webp" alt="Le même corps remaillé par openclare, {{shot:human_male:openclare}}" width="600" height="600"></div><figcaption><span>{{shot:human_male:Source}}</span><span class="to">→ {{shot:human_male:openclare}}</span></figcaption></figure>
</div>

## Ce qu'elle fait pour vous

Sélectionnez un maillage, demandez un nombre de quads, appuyez sur *Remesh to Quads*. L'original reste tel quel.

<div class="cards uses">
<div class="card" data-art="sculpt"><strong>Une sculpture prête à animer</strong><span>Des quads avec peu de pôles, et des boucles autour des yeux, de la bouche et des articulations, tracées sur le modèle là où vous les voulez.</span></div>
<div class="card" data-art="loops"><strong>Une topologie éditable, sans spirales en excès</strong><span>Les boucles d'arêtes se ferment en anneaux autour des bras et des jambes : un Alt-clic en sélectionne une, et elle fait le tour une fois.</span></div>
<div class="card" data-art="mechanical"><strong>Une pièce mécanique aux arêtes nettes</strong><span>Les arêtes vives et les arêtes marquées sharp gardées comme lignes d'arêtes, les marques sharp reportées.</span></div>
<div class="card" data-art="scan"><strong>Un scan ou un maillage d'IA rendu utilisable</strong><span>Une surface de quads propre et fermée, à partir d'une surface bruitée.</span></div>
<div class="card" data-art="detail"><strong>Du détail là où il compte</strong><span>Des quads plus petits sur le visage et les mains, peints ou tirés de la forme.</span></div>
<div class="card" data-art="seams"><strong>Des UV non destructives</strong><span>Tracez les coutures une fois sur votre modèle haute définition : chaque remaillage les retrouve, prêtes pour les UV.</span></div>
<div class="card" data-art="triangles"><strong>Des triangles pour la simulation</strong><span>Des triangles réguliers, proches de l'équilatéral, pour que le tissu et les corps mous plient partout de la même façon.</span></div>
<div class="card" data-art="paint"><strong>Un maillage où peindre</strong><span>Des sommets répartis régulièrement, en quads d'une seule taille ou en triangles réguliers, pour des couleurs de sommets à la même résolution partout.</span></div>
</div>

## Des boucles qui se ferment

Dans Blender, un Alt-clic sur une arête du bras sélectionne toute la boucle d'arêtes qui l'entoure : avec openclare, elle fait un seul tour du bras et se referme. Les remailleurs automatiques en font souvent une spirale, qui descend de l'épaule au poignet. openclare ferme ces boucles, et préfère peu de pôles à des quads parfaitement carrés.

![Le corps masculin à 10 590 quads, par openclare sans fermeture des boucles, par openclare avec fermeture, fait à la main et par QuadriFlow](../../docs/research/closing-loops/figures/male-overview.fr.png)

*Un corps humain à 10 590 quads : par openclare sans fermeture des boucles, avec fermeture, fait à la main et par QuadriFlow. Les boucles en spirale en vermillon, les boucles fermées en bleu foncé.*

## Vos propres loops

Tracez une loop autour d'un œil ou le long d'un muscle avec l'outil *Loops* : le remaillage suivant lui donne une ligne d'arêtes, marquée sharp ou seam si vous le demandez. Les loops s'éditent avec les touches des courbes de Blender, restent sur le modèle pendant que vous le sculptez, et chaque remaillage les retrouve.

## Des doigts qui restent des doigts

Un corps entier à 3 000 quads laisse peu de quads à chaque main, et beaucoup de remailleurs abandonnent les doigts : ils fondent en moufle. openclare garde au moins six quads autour de chaque partie fine, un doigt ou le bout d'une oreille, avec des quads plus petits là et plus grands ailleurs : la partie garde son volume au lieu de sortir aplatie (*Quads Around Thin Parts*).

![La main droite d'un corps humain à 3 000 quads : la source, openclare avec cinq doigts, Instant Meshes avec une moufle](../../docs/images/fingers.webp)

*La main droite d'un corps humain demandé à 3 000 quads : la source, openclare (3 032 quads), Instant Meshes (2 800 quads). Sur les parties fines, le banc mesure openclare à 0,09 arête de quad de la source, Instant Meshes à 0,84.*

## Voir en 3D

Tournez autour des résultats d'openclare et de deux autres remailleurs, quad par quad.

<div class="viewer" data-models="ogre pig part stonemill human_male"></div>

## Mesuré en public

<!-- section: night -->

Chaque version passe sur un banc public de {{count:all}} modèles, face à QuadriFlow, intégré à Blender, et à AutoRemesher.

<div class="stats">
<div class="stat"><span class="value">{{mark:3000:organic:openclare}}<small> / 100</small></span><span class="label">note moyenne sur {{count:organic}} modèles organiques à 3 000 quads ; AutoRemesher {{mark:3000:organic:autoremesher}}, QuadriFlow {{mark:3000:organic:quadriflow}}</span></div>
<div class="stat"><span class="value">{{mark:3000:mechanical:openclare}}<small> / 100</small></span><span class="label">note moyenne sur les pièces mécaniques à 3 000 quads</span></div>
</div>

Chaque modèle, chaque note, et comment elles sont faites : les [résultats](results.fr.md).

## L'obtenir

Une archive pour Linux, Windows ou macOS, installée depuis les préférences de Blender. Rien d'autre à installer, rien de téléchargé pendant qu'elle tourne.

<p class="actions"><a class="button primary" href="get.fr.md">Télécharger pour Blender</a></p>

## Pour aller plus loin

<div class="cards">
<a class="card" href="articles.fr.md"><strong>Articles</strong><span>Les outils de retopologie de Blender en 2026, les résultats du banc, la théorie et la recherche.</span></a>
<a class="card" href="../../docs/GLOSSARY.fr.md"><strong>Glossaire</strong><span>Les pôles, les boucles d'arêtes, les spirales et les autres mots de la retopologie, en images.</span></a>
<a class="card" href="get.fr.md"><strong>L'obtenir</strong><span>L'extension, réglage par réglage, et la ligne de commande.</span></a>
</div>

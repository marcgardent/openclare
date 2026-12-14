# La méthode des coupes

<p class="subtitle">Slice Method : couper une forme dans tous les sens, et laisser les coupes voter.</p>

On coupe la forme par des piles de plans dans 64 orientations. Là où un sens donne des anneaux courts et bien alignés, c'est le sens du membre. De ces anneaux sort une cage de subdivision, en quelques secondes. Comme base de retopologie, le banc l'a écartée. Elle reste ici comme curiosité, avec une piste : à très haute définition, réduire un sculpt de plusieurs millions de faces avant le moteur principal.

<figure class="plate sl-hero">
<svg viewBox="0 0 1000 230" role="img" aria-label="Les cinq étapes sur un bras plié : couper dans tous les sens, voter, hauteur, anneaux, cage">
<defs>
<linearGradient id="sl-height" x1="0" x2="1"><stop offset="0" stop-color="#0A8F8A" stop-opacity=".15"/><stop offset="1" stop-color="#0A8F8A" stop-opacity=".85"/></linearGradient>
<path id="sl-arm" d="M18 150 C40 120 60 92 92 78 C120 66 150 66 176 60 L182 96 C156 102 132 102 112 112 C90 124 74 146 56 172 Z"/>
<marker id="sl-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" style="fill:var(--b)"/></marker>
</defs>
<g><use href="#sl-arm" fill="#E8F1F2" stroke="currentColor" stroke-width="2"/>
<g stroke="#8796A8" stroke-width="1.2"><line x1="10" y1="60" x2="70" y2="200"/><line x1="40" y1="50" x2="100" y2="190"/><line x1="70" y1="40" x2="130" y2="180"/><line x1="100" y1="30" x2="160" y2="170"/><line x1="130" y1="25" x2="190" y2="160"/></g>
<g style="stroke:var(--a)" stroke-width="1.2"><line x1="0" y1="120" x2="195" y2="40"/><line x1="0" y1="150" x2="195" y2="70"/><line x1="0" y1="180" x2="195" y2="100"/></g></g>
<g transform="translate(200,0)"><use href="#sl-arm" fill="#E8F1F2" stroke="currentColor" stroke-width="2"/>
<g style="stroke:var(--b)" stroke-width="3" fill="none" stroke-linecap="round" marker-end="url(#sl-arrow)"><path d="M40 150 L62 122"/><path d="M80 112 L104 92"/><path d="M122 86 L150 78"/><path d="M150 82 L176 76"/></g></g>
<g transform="translate(400,0)"><use href="#sl-arm" fill="url(#sl-height)" stroke="currentColor" stroke-width="2"/></g>
<g transform="translate(600,0)"><use href="#sl-arm" fill="#E8F1F2" stroke="currentColor" stroke-width="2"/>
<g style="stroke:var(--b)" stroke-width="2.4" fill="none"><path d="M30 132 C40 140 52 152 46 162"/><path d="M52 106 C64 116 76 126 72 136"/><path d="M80 86 C90 96 98 108 96 116"/><path d="M110 72 C116 84 120 94 118 106"/><path d="M140 66 C144 78 146 90 144 100"/><path d="M168 62 C171 74 172 86 170 98"/></g></g>
<g transform="translate(800,0)"><use href="#sl-arm" fill="#E8F1F2" stroke="currentColor" stroke-width="2"/>
<g style="stroke:var(--b)" stroke-width="2" fill="none"><path d="M30 132 C40 140 52 152 46 162"/><path d="M52 106 C64 116 76 126 72 136"/><path d="M80 86 C90 96 98 108 96 116"/><path d="M110 72 C116 84 120 94 118 106"/><path d="M140 66 C144 78 146 90 144 100"/><path d="M168 62 C171 74 172 86 170 98"/><path d="M30 132 L52 106 L80 86 L110 72 L140 66 L168 62"/><path d="M40 146 L62 120 L88 100 L114 88 L142 82 L170 80"/><path d="M46 162 L72 136 L96 116 L118 106 L144 100 L170 98"/></g>
<g style="fill:var(--a)"><circle cx="30" cy="132" r="4"/><circle cx="46" cy="162" r="4"/></g></g>
</svg>
<div class="sl-steps">
<div><b>1. Couper</b>Des piles de plans dans 64 sens : chaque plan donne des contours fermés.</div>
<div><b>2. Voter</b>Chaque triangle garde le sens dont le contour est court et glisse peu d'un plan au suivant.</div>
<div><b>3. Hauteur</b>Une valeur sur la surface qui monte le long du sens voté.</div>
<div><b>4. Anneaux</b>Les lignes de même hauteur, lissées en courbes de Bézier.</div>
<div><b>5. Cage</b>Des quads d'anneau en anneau ; les coins des courbes deviennent des creases.</div>
</div>
</figure>

<div class="sl-verdict">
<div class="bad"><big>11 sur 25</big><p>modèles propres à 3 000 quads, contre 20 pour le Draft d'openclare.</p></div>
<div class="good"><big>3,6 fois</big><p>plus rapide que le Draft en médiane à 3 000 quads ; sur l'ogre, 9,9 s contre 255 s.</p></div>
<div class="bad"><big>29 %</big><p>des arêtes vives gardées, contre 67 % pour le Draft.</p></div>
</div>

## Le vote

Toute retopologie doit savoir dans quel sens courent les boucles. Les méthodes guidées par un champ lisent ce sens dans la courbure, qui change à chaque verrue ou écaille d'un sculpt. Celles à squelette calculent d'abord un squelette. Les coupes le lisent dans des sections aussi larges que le membre entier.

Le vote note chaque contour par sa longueur et par sa **dérive** : de combien il glisse de côté d'un plan au suivant. La dérive fait tout le travail. Sur un tube coupé un peu de biais, l'anneau s'allonge à peine, mais il dérive beaucoup.

<div class="sl-cols">
<figure class="sl-chart">
<p class="sl-legend">Un tube coupé de biais : de combien la note empire <i class="sl-key"></i>longueur seule <i class="sl-key teal"></i>note du vote</p>
<div class="sl-bars">
<p class="sl-group">incliné de 5°</p>
<div class="sl-bar"><span>longueur</span><span class="sl-track"><span class="sl-fill" style="width:1.0%"></span><span class="sl-value">0,19 %</span></span></div>
<div class="sl-bar"><span>note du vote</span><span class="sl-track"><span class="sl-fill teal" style="width:10.9%"></span><span class="sl-value">9,0 %</span></span></div>
<p class="sl-group">incliné de 10°</p>
<div class="sl-bar"><span>longueur</span><span class="sl-track"><span class="sl-fill" style="width:1.0%"></span><span class="sl-value">0,77 %</span></span></div>
<div class="sl-bar"><span>note du vote</span><span class="sl-track"><span class="sl-fill teal" style="width:22.4%"></span><span class="sl-value">18,5 %</span></span></div>
<p class="sl-group">incliné de 15°</p>
<div class="sl-bar"><span>longueur</span><span class="sl-track"><span class="sl-fill" style="width:2.1%"></span><span class="sl-value">1,77 %</span></span></div>
<div class="sl-bar"><span>note du vote</span><span class="sl-track"><span class="sl-fill teal" style="width:35.1%"></span><span class="sl-value">29,0 %</span></span></div>
<p class="sl-group">incliné de 20°</p>
<div class="sl-bar"><span>longueur</span><span class="sl-track"><span class="sl-fill" style="width:3.9%"></span><span class="sl-value">3,23 %</span></span></div>
<div class="sl-bar"><span>note du vote</span><span class="sl-track"><span class="sl-fill teal" style="width:49.4%"></span><span class="sl-value">40,8 %</span></span></div>
<p class="sl-group">incliné de 30°</p>
<div class="sl-bar"><span>longueur</span><span class="sl-track"><span class="sl-fill" style="width:9.5%"></span><span class="sl-value">7,87 %</span></span></div>
<div class="sl-bar"><span>note du vote</span><span class="sl-track"><span class="sl-fill teal" style="width:85.0%"></span><span class="sl-value">70,2 %</span></span></div>
</div>
<figcaption>Tube de rayon 1. À 10°, l'anneau n'est que 0,77 % plus long, mais la note empire de 18,5 %, 24 fois plus.</figcaption>
</figure>
<figure class="sl-chart">
<p class="sl-legend">Sur l'ogre : part des triangles qui votent à moins de 25° de l'axe de leur membre</p>
<div class="sl-bars">
<div class="sl-bar"><span>avant-bras gauche</span><span class="sl-track"><span class="sl-fill teal" style="width:71.8%"></span><span class="sl-value">84,5 %</span></span></div>
<div class="sl-bar"><span>avant-bras droit</span><span class="sl-track"><span class="sl-fill teal" style="width:75.1%"></span><span class="sl-value">88,3 %</span></span></div>
<div class="sl-bar"><span>ventre</span><span class="sl-track"><span class="sl-fill teal" style="width:66.5%"></span><span class="sl-value">78,2 %</span></span></div>
<div class="sl-bar"><span>pied gauche</span><span class="sl-track"><span class="sl-fill teal" style="width:59.8%"></span><span class="sl-value">70,4 %</span></span></div>
<div class="sl-bar"><span>pied droit</span><span class="sl-track"><span class="sl-fill teal" style="width:60.9%"></span><span class="sl-value">71,6 %</span></span></div>
<div class="sl-bar"><span>jambe gauche</span><span class="sl-track"><span class="sl-fill teal" style="width:54.6%"></span><span class="sl-value">64,2 %</span></span></div>
<div class="sl-bar"><span>jambe droite</span><span class="sl-track"><span class="sl-fill teal" style="width:55.0%"></span><span class="sl-value">64,7 %</span></span></div>
<div class="sl-bar"><span>au hasard</span><span class="sl-track"><span class="sl-fill" style="width:8.0%"></span><span class="sl-value">9,4 %</span></span></div>
</div>
<figcaption>Mesuré par <a href="../../crates/openclare-slices/check_parts.py"><code>check_parts.py</code></a> (199 764 triangles). Une direction tirée au hasard y parvient 9,4 % du temps. La tête et les épaules votent le moins net.</figcaption>
</figure>
</div>

## Ce que dit le banc : pas une base de retopologie

Banc de 25 modèles (organiques, pièces mécaniques, moulins à parties fines), à 1 000, 3 000 et 8 000 quads, contre les deux chaînes d'openclare, Draft et Refined. Un résultat est dit **propre** s'il est fermé comme la source, sans face retournée, et sans sommet à plus de 6 arêtes. C'est un critère de topologie, pas de beauté : le cube ci-dessous est « propre » et pourtant raté.

<figure class="sl-bench">
<div class="sl-colhead"><span>source</span><b>coupes</b><span>Draft</span></div>
<div class="sl-rows">
<img src="../assets/curiosities/banc.jpg" alt="Quatre modèles à 3 000 quads : source, coupes, Draft. Le tore bosselé est bon ; le cube a des arêtes en dents de scie ; le moulin est déchiré ; l'ogre est grossier." width="900" height="1146" loading="lazy" decoding="async">
<ol><li>bob : bon</li><li>cube : arêtes en dents de scie</li><li>moulin : déchiré</li><li>ogre : grossier, visage perdu</li></ol>
</div>
<figcaption>À 3 000 quads. Le tore bosselé (bob) est la réussite type : forme lisse et compacte. Sur le cube, les anneaux coupent les arêtes vives au lieu de les suivre.</figcaption>
</figure>

<div class="sl-cols">
<figure class="sl-chart">
<p class="sl-legend">Modèles propres, sur 25 <i class="sl-key teal"></i>coupes <i class="sl-key"></i>Draft</p>
<div class="sl-bars">
<p class="sl-group">1 000 quads</p>
<div class="sl-bar"><span>coupes</span><span class="sl-track"><span class="sl-fill teal" style="width:40.8%"></span><span class="sl-value">12</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:68.0%"></span><span class="sl-value">20</span></span></div>
<p class="sl-group">3 000 quads</p>
<div class="sl-bar"><span>coupes</span><span class="sl-track"><span class="sl-fill teal" style="width:37.4%"></span><span class="sl-value">11</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:68.0%"></span><span class="sl-value">20</span></span></div>
<p class="sl-group">8 000 quads</p>
<div class="sl-bar"><span>coupes</span><span class="sl-track"><span class="sl-fill teal" style="width:30.6%"></span><span class="sl-value">9</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:64.6%"></span><span class="sl-value">19</span></span></div>
</div>
<figcaption>Plus on demande de quads, moins les coupes réussissent dans cette plage : 12, puis 11, puis 9.</figcaption>
</figure>
<figure class="sl-chart">
<p class="sl-legend">Temps total des 25 modèles, en secondes <i class="sl-key teal"></i>coupes <i class="sl-key"></i>Draft</p>
<div class="sl-bars">
<p class="sl-group">1 000 quads</p>
<div class="sl-bar"><span>coupes</span><span class="sl-track"><span class="sl-fill teal" style="width:8.0%"></span><span class="sl-value">245 s</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:19.9%"></span><span class="sl-value">612 s</span></span></div>
<p class="sl-group">3 000 quads</p>
<div class="sl-bar"><span>coupes</span><span class="sl-track"><span class="sl-fill teal" style="width:8.1%"></span><span class="sl-value">248 s</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:52.0%"></span><span class="sl-value">1 596 s</span></span></div>
<p class="sl-group">8 000 quads</p>
<div class="sl-bar"><span>coupes</span><span class="sl-track"><span class="sl-fill teal" style="width:9.6%"></span><span class="sl-value">295 s</span></span></div>
<div class="sl-bar"><span>Draft</span><span class="sl-track"><span class="sl-fill" style="width:85.0%"></span><span class="sl-value">2 610 s</span></span></div>
</div>
<figcaption>Les coupes restent presque au même temps ; le Draft est multiplié par quatre. Temps indicatifs : machine partagée, trois calculs à la fois.</figcaption>
</figure>
</div>

### Où elle casse

- **Les arêtes vives.** Rien ne les suit : les anneaux les coupent en dents de scie (29 % gardées contre 67 %).
- **Les maillages ouverts.** Les quatre modèles à trous (suzanne, jerry, bridge, venturi) perdent leurs bords ; venturi, une voiture, sort en 4 quads.
- **Les parties fines.** Aucun moulin n'est propre ; le moulin à eau a 42 sommets à plus de 6 arêtes à 3 000 quads.
- **Les doigts** sortent en tubes de 4 quads, que la subdivision rend pointus ; sous 1 500 quads, les mains sont coupées et coiffées en moufles.
- **Les boucles fermées** (un tore, une anse) : une hauteur ne peut pas monter tout le tour, il reste des pôles là où elle repart.
- **Les pôles à 7 arêtes**, un défaut connu de l'assemblage aux jonctions, que le prototype n'a pas corrigé.

Le gain de vitesse n'est pas partout : à 3 000 quads, les coupes sont plus lentes que le Draft sur 3 modèles (bob, blob, spot).

## Pourquoi la garder : réduire les très gros maillages

Avec peu de quads, la méthode perd le visage, les doigts et les arêtes : le banc l'a montré. Avec beaucoup de quads, ces pertes deviennent plus petites qu'un quad. L'ogre demandé à 120 000 quads garde ses verrues, sa ceinture et les écailles du pantalon : la cage y devient utilisable.

D'où la piste : une **étape de réduction avant le moteur principal**. Un sculpt de 2 millions de faces passerait d'abord par les coupes pour devenir une cage propre d'environ 100 000 quads, que le moteur d'openclare traiterait ensuite. Au-delà d'un million de faces, ce moteur s'effondre aujourd'hui.

Le coût des coupes vient de la source (couper, voter), presque pas du nombre de quads demandés. Sur l'ogre : 10,0 s à 1 000 quads, 9,9 s à 3 000, 11,8 s à 8 000 ; le Draft passe de 101 s à 389 s. Mais sur la version très dense de l'ogre du banc, les coupes prennent déjà 159 s : à 2 millions de faces, c'est le temps du vote qu'il faudra surveiller.

<div class="sl-cols">
<figure class="sl-ogre">
<img src="../assets/curiosities/ogre-120000.jpg" alt="La cage de l'ogre à 120 000 quads, en haut sur la source, en bas sous une subdivision : verrues, ceinture et écailles du pantalon sont là." width="450" height="1100" loading="lazy" decoding="async">
<figcaption>L'ogre demandé à 120 000 quads : en haut la cage sur la source (creases en rouge), en bas la cage subdivisée. Rendu du prototype, sans mesure.</figcaption>
</figure>
<div>
<div class="sl-note hot"><p><b>Pas encore mesuré.</b> Le banc s'arrête à 8 000 quads, sur des sources bien plus petites que 2 millions de faces. Rien n'est mesuré au-delà : ni validité, ni temps, ni écart à la source. L'image ci-contre est un rendu, pas un résultat de banc.</p></div>
<div class="sl-note"><p><b>Le test qui trancherait.</b> Quelques sculpts de 1 à 2 millions de faces, réduits par les coupes à 50 000, 100 000 et 200 000 quads : temps, validité et écart à la source. Puis le moteur principal sur ces cages, comparé au même moteur sur une source décimée de façon classique.</p><p>Ce que le banc annonce déjà : les arêtes vives, les trous et les parties fines resteront des points faibles à toute densité, car rien dans la méthode ne les suit.</p></div>
</div>
</div>

## Sa famille

Tirer les anneaux d'un maillage des lignes de niveau d'une seule fonction sur la surface est connu depuis 1999 (méthodes de Morse et de Reeb). Le cousin le plus proche, PAM (2014), fait déjà pousser des anneaux de quads et ferme les membres par des capuchons, mais part de pôles posés à la main.

Les coupes suivent ce même schéma ; elles en diffèrent seulement par la façon de choisir le sens de la fonction, par le vote des plans, sans squelette ni pôle posé.

## Pour l'essayer

Le prototype vit dans sa propre crate, [`openclare-slices`](../../crates/openclare-slices/README.md) ; le moteur ne dépend pas d'elle. La ligne de commande la branche par une option :

```sh
openclare remesh modele.obj cage.obj --chain slices --quads 8000 --creases-out creases.txt
```

La chaîne est gelée : elle n'évoluera que si le test de densification lui donne raison.

## D'où viennent les chiffres

Banc du 13 décembre 2026, moteur de main au commit `87012bc` (PR 497 et 499), mesures par `openclare measure` et `openclare detail`. Vote sur l'ogre : README de la crate [`openclare-slices`](../../crates/openclare-slices/README.md).

- Bommes et al., *Quad-Mesh Generation and Processing: A Survey*, Computer Graphics Forum, 2013.
- Usai, Livesu, Puppo, Tarini, Scateni, [Extraction of the Quad Layout of a Triangle Mesh Guided by its Curve-Skeleton](https://vcg.isti.cnr.it/Publications/2015/ULPTS15), ACM TOG, 2015.
- Dong, Bremer, Garland, Pascucci, Hart, [Spectral Surface Quadrangulation](https://mgarland.org/papers/ssq.pdf), SIGGRAPH 2006.

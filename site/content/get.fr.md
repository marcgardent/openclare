# Obtenir openclare

<p class="subtitle">Libre et gratuite, pour les versions LTS de Blender encore maintenues, à partir de la 4.5, et sa dernière version, sous Linux, Windows et macOS. Une seule archive contient tout : rien d'autre à installer, rien de téléchargé pendant qu'elle tourne.</p>

## L'installer

<div class="install">
<section class="option recommended">
<p class="option-tag">Conseillé</p>
<h3>Depuis Blender, avec les mises à jour</h3>
<ol>
<li><em>Edit › Preferences › Get Extensions</em>, puis <em>Repositories › + › Add Remote Repository</em>.</li>
<li>Collez <code>https://openclare.ludopant.com/extensions/index.json</code></li>
<li>Installez <em>openclare</em> depuis <em>Get Extensions</em>.</li>
</ol>
<p class="note">Blender propose ensuite chaque nouvelle version. L'accès en ligne doit être autorisé.</p>
</section>
<section class="option">
<p class="option-tag">Hors ligne</p>
<h3>Depuis une archive</h3>
<ol>
<li>Téléchargez l'archive de votre système dans les <a href="https://github.com/marcgardent/openclare/releases">versions publiées</a>.</li>
<li><em>Edit › Preferences › Get Extensions</em>, la flèche en haut à droite, <em>Install from Disk</em>.</li>
</ol>
<p class="note">Pas de mises à jour ainsi. Pour passer au dépôt plus tard, supprimez d'abord l'extension.</p>
</section>
</div>

## Votre premier remaillage

1. Sélectionnez un maillage.
2. Dans l'éditeur Properties, ouvrez l'onglet des modificateurs, celui avec une clé. Dans *Add Modifier*, choisissez *openclare*, tout en bas : son panneau s'ouvre au-dessus de la pile.
3. Appuyez sur *Remesh to Quads*, ou sur *Draft* à côté pour un essai rapide.

Le maillage de l'objet n'est jamais touché : le modificateur *openclare Show*, dernier de la pile, montre le résultat, et *Source*, *Draft* et *Refined*, sous les réglages, passent de l'un à l'autre. Blender reste libre pendant le calcul ; Échap l'arrête et garde les meilleures boucles trouvées jusque-là.

## Ce qu'elle fait

| Fonction | Ce que vous obtenez |
|---|---|
| **Nombre et taille** | un nombre de quads, ou la plus grande et la plus petite taille ; une pipette choisit une taille sur l'objet |
| **Densité** | des quads plus petits là où la forme se courbe, sur les parties fines, ou là où vous les peignez |
| **Arêtes vives** | arêtes vives, arêtes marquées et frontières entre matériaux gardées comme lignes d'arêtes |
| **Curves** | des courbes tracées sur le modèle deviennent des lignes d'arêtes, marquées sharp ou seam si vous le demandez |
| **Pôles** | des pôles déplacés ou ajoutés sur un résultat, gardés par le remaillage suivant (expérimental) |
| **Résultat** | symétrie, vos marques sharp reportées, ombrage, préréglages, *Remesh Again* |

Les fonctionnalités stables : [Fonctionnalités](../../docs/FEATURES.fr.md) ; les expérimentales : la [feuille de route](../../ROADMAP.fr.md). Réglage par réglage : le [README](../../README.md), en anglais.

## Systèmes

| Système | État |
|---|---|
| Linux | stable, glibc 2.28 ou plus récente |
| Windows | stable |
| macOS | expérimental : pas encore lancé dans un Blender ; signé ad hoc, non notarisé |

<p class="note">Ces pages décrivent l'extension {{addon}}, celle de la branche principale : la dernière version publiée peut être plus ancienne. La <a href="https://openclare.ludopant.com/extensions/">page du dépôt</a> donne la version que Blender installe.</p>

## Pour les développeurs

### Construire l'extension

Avec la [chaîne d'outils Rust](https://www.rust-lang.org/tools/install), depuis la racine du dépôt :

```sh
make addon      # dist/openclare-<version>-linux-x64.zip
make install    # ou directement dans le Blender du PATH
```

`make addon-windows` construit l'archive Windows depuis Linux. `make help` liste tous les raccourcis.

### La ligne de commande

```sh
cargo build --release
./target/release/openclare remesh input.obj output.obj --quads 5000
./target/release/openclare primitive torus torus.obj     # une forme pour l'essayer
```

`openclare --help` liste toutes les commandes. Préréglages, tailles, courbes, la bibliothèque Rust : [USAGE.md](../../USAGE.md), en anglais.

### La bibliothèque C

Chaque version publiée contient le moteur en bibliothèque C avec son en-tête, `openclare-capi-<version>-<plateforme>.tar.gz`, pour d'autres programmes.

<div class="cards">
<a class="card" href="../../USAGE.md"><strong>USAGE.md</strong><span>La ligne de commande, la bibliothèque, l'interface C (en anglais).</span></a>
<a class="card" href="../../CONTRIBUTING.md"><strong>CONTRIBUTING.md</strong><span>Construire, tester, le banc, l'organisation du code (en anglais).</span></a>
<a class="card" href="../../ALGORITHM.md"><strong>ALGORITHM.md</strong><span>Comment ça marche, étape par étape (en anglais).</span></a>
</div>

## Licence

Le code est sous GNU GPL, version 3 ou ultérieure. Les modèles 3D de l'auteur (l'ogre, la voiture) sont sous CC BY-SA 4.0 ; les autres gardent leur licence, listée dans [CREDITS.md](../../CREDITS.md).

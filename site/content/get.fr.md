# Obtenir openclare

<p class="subtitle">Une extension gratuite pour Blender 4.2 ou plus récent, sous Linux, Windows et macOS. Une seule archive contient tout : rien d'autre à installer, rien de téléchargé pendant qu'elle tourne.</p>

## L'installer

### Depuis Blender, avec les mises à jour (conseillé)

1. Dans Blender : *Edit › Preferences › Get Extensions › Repositories › + › Add Remote Repository*.
2. Collez `https://marcgardent.github.io/openclare/extensions/index.json`.
3. Installez *openclare* depuis *Get Extensions*.

Blender propose ensuite chaque nouvelle version. L'accès en ligne doit être autorisé. La [page du dépôt](https://marcgardent.github.io/openclare/extensions/) donne la version qu'il contient.

### Depuis une archive

1. Téléchargez l'archive de votre système dans les [versions publiées](https://github.com/marcgardent/openclare/releases) : `openclare-<version>-linux-x64.zip`, `windows-x64`, `macos-arm64` ou `macos-x64`.
2. Dans Blender : *Edit › Preferences › Get Extensions*, la flèche en haut à droite, *Install from Disk*.

Blender ne met pas à jour une extension installée ainsi. Pour passer au dépôt, supprimez-la d'abord.

## Votre premier remaillage

1. Sélectionnez un maillage.
2. Ouvrez le panneau *openclare* : éditeur Properties, onglet du maillage (*Object Data*).
3. Appuyez sur *Remesh to Quads*.

Le résultat est un nouvel objet à côté de l'original, qui reste tel quel. Blender reste libre pendant le calcul ; Échap l'arrête.

## Ce qu'elle fait

| Fonction | Ce que vous obtenez |
|---|---|
| **Nombre et taille** | un nombre de quads, ou la plus grande et la plus petite taille ; une pipette choisit une taille sur l'objet |
| **Densité** | des quads plus petits là où la forme se courbe, sur les parties fines, ou là où vous les peignez |
| **Arêtes vives** | arêtes vives, arêtes marquées et frontières entre matériaux gardées comme lignes d'arêtes |
| **Loops** | des loops tracées sur le modèle deviennent des lignes d'arêtes, marquées sharp, seam ou crease |
| **Pôles** | des pôles déplacés ou ajoutés sur un résultat, gardés par le remaillage suivant (expérimental) |
| **Résultat** | symétrie, arêtes vives en crease pour un *Subdivision Surface*, ombrage, préréglages, *Remesh Again* |

Chaque réglage, stable ou expérimental : [Fonctions](../../docs/FEATURES.fr.md). Réglage par réglage : le [README](../../README.md), en anglais.

## Systèmes

| Système | État |
|---|---|
| Linux | stable, glibc 2.28 ou plus récente |
| Windows | stable |
| macOS | expérimental : pas encore lancé dans un Blender ; signé ad hoc, non notarisé |

Ces pages décrivent l'extension {{addon}}, celle de la branche principale : la dernière version publiée peut être plus ancienne.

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

`openclare --help` liste toutes les commandes. Préréglages, tailles, loops, la bibliothèque Rust : [USAGE.md](../../USAGE.md), en anglais.

### La bibliothèque C

Chaque version publiée contient le moteur en bibliothèque C avec son en-tête, `openclare-capi-<version>-<plateforme>.tar.gz`, pour d'autres programmes.

## Plus loin (en anglais)

<div class="cards">
<a class="card" href="../../USAGE.md"><strong>USAGE.md</strong><span>La ligne de commande, la bibliothèque, l'interface C.</span></a>
<a class="card" href="../../CONTRIBUTING.md"><strong>CONTRIBUTING.md</strong><span>Construire, tester, le banc, l'organisation du code.</span></a>
<a class="card" href="../../ALGORITHM.md"><strong>ALGORITHM.md</strong><span>Comment ça marche, étape par étape.</span></a>
</div>

## Licence

Le code est sous GNU GPL, version 3 ou ultérieure. Les modèles 3D de l'auteur (l'ogre, la voiture) sont sous CC BY-SA 4.0 ; les autres gardent leur licence, listée dans [CREDITS.md](../../CREDITS.md).

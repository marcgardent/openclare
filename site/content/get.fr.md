# Obtenir openclare

<p class="subtitle">Le code source est sur GitHub, à <a href="https://github.com/marcgardent/openclare">marcgardent/openclare</a>. Sa documentation est en anglais.</p>

## L'extension Blender

C'est l'édition Community de l'extension.

Une seule archive contient tout : l'extension et son moteur, compilé. Il n'y a rien d'autre à installer, ni paquet Python, ni programme à côté, et rien n'est téléchargé pendant qu'elle tourne.

- **Depuis Blender, avec ses mises à jour.** Dans Blender 4.2 ou plus récent, l'accès en ligne autorisé : *Edit › Preferences › Get Extensions*, *Repositories*, *+*, *Add Remote Repository*, et collez `https://marcgardent.github.io/openclare/extensions/index.json`. Installez ensuite *openclare* depuis *Get Extensions* : Blender prend l'archive de son système, et propose chaque nouvelle version. La [page du dépôt](https://marcgardent.github.io/openclare/extensions/) dit quelle version il contient.
- **Ou depuis une archive.** Prenez l'archive de votre système dans les [versions publiées](https://github.com/marcgardent/openclare/releases) : `openclare-<version>-<plateforme>.zip`, la plateforme étant `linux-x64`, `windows-x64`, `macos-arm64` ou `macos-x64`, ou construisez-la vous-même (plus bas). Puis *Edit › Preferences › Get Extensions*, la flèche en haut à droite, *Install from Disk*, et choisissez l'archive. Blender ne met pas à jour une extension installée ainsi. Pour passer au dépôt, supprimez-la d'abord, sinon Blender garde les deux copies.

Ces pages décrivent l'extension {{addon}}, celle de la branche principale : la dernière version publiée peut être plus ancienne.

Un panneau nommé *openclare* apparaît dans l'éditeur Properties, sur l'onglet du maillage (Object Data). Sélectionnez un maillage, réglez ce qui suit, appuyez sur *Remesh to Quads*. Le résultat est un nouvel objet à côté de l'original, qui reste tel quel. Le moteur tourne en arrière-plan : Blender reste libre, et le panneau montre une barre de progression avec un bouton pour l'arrêter.

### Ce qu'elle fait

- **Combien de quads, et où.** Un nombre de quads, ou les tailles du plus grand et du plus petit. Une pipette choisit une taille sur l'objet.
- **La densité.** *Adaptive Size* rend les quads plus petits là où la forme se courbe ; les parties fines (un doigt, une oreille) gardent les quads qui en font le tour. Une densité peinte en Weight Paint dit où ils sont plus petits, et *Density from Shape* écrit la densité de la forme elle-même en un groupe à repeindre.
- **Les lignes d'arêtes.** Les arêtes vives, les arêtes marquées sharp et les frontières entre matériaux sont gardées comme lignes d'arêtes.
- **Des loops tracées sur le modèle.** L'outil *Loops*, dans la barre d'outils de la vue 3D, trace des loops sur le modèle : chacune donne au résultat une ligne d'arêtes, marquée *Sharp*, *Seam* ou *Crease* si on le demande. Son premier mode, *Select*, les édite avec les touches des courbes de Blender : G, R, S, E, X, Ctrl+clic, un glisser ; 1, 2 et 3 choisissent ce que prend un clic, des points, des loops entières ou des pins ; Ctrl E marque les loops choisies *Sharp* ou *Seam*. Les autres modes, groupés selon ce sur quoi ils agissent, servent au stylet. Des pins tiennent les loops ensemble là où elles se rencontrent. Les faces supprimées du maillage coupent les loops qui passaient dessus.
- **Les pôles** (expérimental). L'outil *Poles* déplace, ajoute et épingle les pôles d'un résultat, pour que le remaillage suivant les garde.
- **Le résultat.** La symétrie selon X, Y ou Z. Les arêtes marquées sharp sur l'objet et les loops *Sharp* restent sharp, et seulement elles. L'ombrage par angle, lisse ou plat. Des préréglages enregistrés des réglages. *Remesh Again* refait le résultat à sa place, et le panneau rend compte du calcul.

La version Linux tourne partout où Blender tourne (glibc 2.28 ou plus récente). La version Windows a été installée et lancée dans un Blender pour Windows. Les versions macOS passent les tests de l'interface C sur ce système mais n'ont pas encore tourné dans un Blender ; elles sont signées ad hoc, non notariées. Chaque version publiée contient aussi le moteur en bibliothèque C avec son en-tête, `openclare-capi-<version>-<plateforme>.tar.gz`, pour d'autres programmes.

Ce que propose le panneau, réglage par réglage, est dans le [README](../../README.md).

### Construire l'extension

Avec la [chaîne d'outils Rust](https://www.rust-lang.org/tools/install) installée, depuis la racine du dépôt :

```sh
make addon      # dist/openclare-<version>-linux-x64.zip, à installer depuis Blender
make install    # ou directement dans les extensions du Blender du PATH
```

`make addon-windows` construit l'archive Windows depuis Linux (il faut la cible Rust `x86_64-pc-windows-gnu` et MinGW-w64). `make help` liste tous les raccourcis.

## La ligne de commande

```sh
cargo build --release
./target/release/openclare remesh input.obj output.obj --quads 5000
./target/release/openclare remesh part.obj quads.obj --preset hard-surface --quads 3000
./target/release/openclare primitive torus torus.obj     # une forme pour l'essayer
./target/release/openclare measure input.obj output.obj --target 5000
```

`openclare --help` liste toutes les commandes et options. Les préréglages et réglages enregistrés, les tailles au lieu d'un nombre de quads, les courbes guides, la bibliothèque Rust et l'interface C pour d'autres hôtes sont décrits dans [USAGE.md](../../USAGE.md).

## Plus loin (en anglais)

<div class="cards">
<a class="card" href="../../README.md"><strong>README</strong><span>L'extension, réglage par réglage.</span></a>
<a class="card" href="../../USAGE.md"><strong>USAGE.md</strong><span>La ligne de commande, la bibliothèque, l'interface C, et regarder la chaîne travailler.</span></a>
<a class="card" href="../../CONTRIBUTING.md"><strong>CONTRIBUTING.md</strong><span>Construire, tester, le banc, l'organisation du code.</span></a>
<a class="card" href="../../ALGORITHM.md"><strong>ALGORITHM.md</strong><span>Comment ça marche, étape par étape.</span></a>
<a class="card" href="../../CREDITS.md"><strong>CREDITS.md</strong><span>Auteurs, sources et licences des modèles 3D utilisés.</span></a>
</div>

## Licence

Le code est sous GNU GPL, version 3 ou ultérieure. Les modèles 3D de l'auteur du projet (l'ogre, la voiture) sont sous CC BY-SA 4.0 ; ceux des autres gardent chacun leur licence, listée dans [CREDITS.md](../../CREDITS.md).

# Remailler dans le navigateur : cahier des charges

*[English version](WEB_REMESH.md)*

**État :** validé le 30 novembre 2026, D1 à D11 comme recommandé ; jalon 1
(`crates/openclare-wasm`) fusionné, jalons 2 et 3 (`site/try`) écrits ensemble. Le 1er décembre 2026, Marc a mis la livraison
d'abord : le batch `wasm-native` n'est plus attendu, D5 reste comme recommandé. Le même
jour, Marc a demandé une application plutôt qu'une page du site, à la manière de Blade ; ceci l'emporte sur la suite
là où les deux diffèrent : **(a)** plein écran et sombre, la vue 3D à gauche, les réglages en colonne à droite, un
sélecteur *Source / Les deux / Remesh* sur la vue ; **(b)** un fichier déposé n'importe où est chargé ; **(c)** la barre espace fait
tourner le modèle sur son axe vertical ; **(d)** on demande un nombre de sommets, la moitié de ceux de la source par
défaut, sans maximum (D1, D4 : avertissement au-delà de 10 000, le refus au-delà de 1 500 000 triangles reste) ; **(e)** le STL
est lu par la page et passé en OBJ au moteur (R2) ; **(f)** l'exemple est un nœud fabriqué par la page (D9) ; **(g)** `try.html`
a son propre habillage, pas `style.css` ; **(h)** la page lit le `.blend` (Blender 2.5 et plus) en plus de `.obj` et `.stl`,
et dit dans un panneau ce qu'elle lit de chacun : `crates/openclare-blend` donne les objets maillés, un ou tous, à leur
place, sans les modificateurs, les shape keys ni les fichiers liés, ce que la page dit ; les fichiers big-endian sont refusés ; **(i)** une fenêtre *À propos* dit les limites de la version navigateur. Marc a écarté les threads (D5) ;
**(j)** un troisième réglage, la taille adaptative, de 0 à 100 % (D1), qui part de celle du type de modèle ; **(k)** la page s'appelle *openclare LITE* ; **(l)** on ne perd ni un calcul en cours
ni un résultat non téléchargé sans avertissement : un lien ou un autre modèle demande, l'onglet fait demander au navigateur. La section 1 est
l'étude qui l'a précédé.

Une page du site où chacun essaie le remesh sans rien installer : déposer un modèle, dire combien
de quads, récupérer le maillage. Le remesh seulement.

## 1. Ce qui a été vérifié

Sur `main` à `4797369`, rustc 1.100.0, cible `wasm32-unknown-unknown`, avec un essai jetable qui
n'est pas dans le dépôt.

**Ça compile.** `cargo build --release --target wasm32-unknown-unknown -p openclare` réussit sans
modification, faer et rayon compris.

**Ça ne tourne pas tel quel, pour une seule raison trouvée :** `std::time::Instant::now` y panique
(« time not implemented on this platform »), dès la première étape. L'horloge remplacée dans une
copie du cœur, toutes les exécutions ci-dessous sauf une sont allées au bout. Le reste, lu dans le code ou
vu en marche :

| Quoi | En wasm32 |
|---|---|
| Horloge (`Instant`) | panique : à remplacer. Le remesh ne fait que rapporter des temps, il n'en décide rien, hors qualité lente |
| Threads (`thread::scope`, rayon) | les morceaux sont maillés l'un après l'autre (`available_parallelism` échoue, donc 1) ; rayon tourne sur le thread appelant |
| Fichiers, environnement | interrupteurs de débogage et OBJ par chemin seulement ; `parse_obj` et `write_obj` prennent n'importe quel flux |
| Solveur exact (HiGHS, C++) | hors du cœur : la qualité lente est écartée |
| Paniques | arrêt : l'instance est perdue ; le `catch_unwind` de l'interface C n'attrape rien |
| `usize` 32 bits | aucun échec vu sur les modèles ci-dessous ; pas d'audit |

**Mesuré** avec le préréglage organic, un thread, Node 24 ; la mémoire est la taille de la mémoire
wasm à la fin, qui ne rétrécit jamais, donc le maximum, texte OBJ compris :

| Modèle | Triangles | Quads demandés | Faces, wasm | Faces, natif | Mémoire |
|---|---|---|---|---|---|
| cube | 3 072 | 1 000 | 1 014 | 1 014 | 39 Mio |
| suzanne (3 morceaux) | 15 744 | 3 000 | 2 980 | 2 980 | 61 Mio |
| camera (42 morceaux) | 34 600 | 3 000 | 3 139 | 3 139 | 41 Mio |
| spot | 100 250 | 3 000 | 2 952 | 2 952 | 79 Mio |
| spot | 100 250 | 10 000 | 9 974 | pas lancé | 199 Mio |
| ogre | 199 764 | 3 000 | 2 957 | pas lancé | 288 Mio |
| ogre | 199 764 | 20 000 | pas fini (ci-dessous) | pas lancé | 317 Mio au moins |
| human_male | 1 354 880 | 3 000 | 2 970 | pas lancé | 868 Mio |
| ogre_hp | 4 686 394 | 3 000 | 2 999 | pas lancé | 3 303 Mio |

- **`ogre` à 20 000 quads n'a pas fini** : arrêté en pleine quantification par la borne de 50 minutes de l'essai, machine
  chargée, le processus tenant 1,2 Go. La borne n'est pas une mesure de temps. Le moteur natif n'a
  pas été lancé dessus non plus : wasm n'y est peut-être pour rien. À 3 000 quads, il passe.
- Aucune des exécutions finies n'est passée à la chaîne de repli. Les fichiers ne sont pas identiques
  à l'octet entre wasm et natif (flottants) ; les comptes le sont.
- L'essai pèse 2,5 Mo, 732 ko en gzip, 555 ko en Brotli. SIMD change la taille de moins de 1 %.
- Dans Chrome 145 (sans fenêtre), dans un Worker, sur une page sans en-tête d'isolation : `spot`
  est allé au bout, 2 952 faces, 79 Mio. `SharedArrayBuffer` n'y est pas défini.
- La mémoire suit l'entrée, quelque 0,7 ko par triangle sur les deux gros modèles. Les quads
  comptent aussi, par la quantification : `ogre` prend 116 Mio jusqu'à elle et 288 Mio après.

**Documenté par d'autres, pas essayé ici :**

- wasm32 adresse 4 Gio au plus ; un navigateur peut en permettre moins, un téléphone bien moins.
- Les threads demandent `SharedArrayBuffer`, donc les en-têtes COOP et COEP. GitHub Pages ne
  laisse pas un site les poser
  ([discussion 13309](https://github.com/orgs/community/discussions/13309), encore demandé en
  octobre 2026) ; notre site est servi sans (vérifié). Un service worker peut les ajouter
  (`coi-serviceworker`, MIT), au prix d'un rechargement à la première visite, et pas dans les
  fenêtres privées de Firefox.
- Le wasm à threads demande Rust nightly et une bibliothèque standard reconstruite ; cette
  version n'a **pas** été compilée (`rust-src` n'est pas installé sur nightly).
- wasm64 lèverait les 4 Gio, mais Safari ne le livre pas.

**Inconnu :** le temps. Aucun n'est donné ici, aucun n'ayant été mesuré par lab. Ce que dit le
code : les recherches du point le plus proche se font sur l'entrée entière, sur un thread ; ce
que montre l'essai : les quads demandés, par la quantification, pèsent plus que les triangles.
C'est le risque principal du projet, et le jalon 1 le mesure avant que la page soit écrite.

**Trouvé depuis, au jalon 1.** Une recherche de la quantification peut durer sans fin visible dans
le moteur natif aussi : le corps de `bench/reference/handmade/human_male.obj` à 3 000 quads, arrêté
après 8 minutes sur une machine chargée (une borne, pas un temps), dans `Network::negative_walk`.
Le risque est donc celui du moteur plutôt que de wasm, et *Arrêter* ne suffit pas à une page :
voir #27.

Rien n'existait : ni code wasm, ni issue, ni PR. Repris : le design du site, son three.js et son
visualiseur, déjà servis sans CDN.

## 2. La visite

1. **Déposer** un fichier, ou en choisir un, ou prendre l'exemple. Le modèle s'affiche en 3D, ses
   triangles et ses morceaux comptés.
2. **Régler** le nombre de quads (3 000 par défaut, de 100 à 10 000) et le genre de modèle :
   *Organic* ou *Hard surface*, les préréglages livrés.
3. **Remailler.** L'étape en cours et le temps écoulé s'affichent ; *Arrêter* y met fin aussitôt.
   Rien ne borne le temps du moteur (#27) : passé une minute, la page propose moins de
   quads, et continue.
4. **Regarder** les quads dessinés en quads, sur le modèle ou seuls, les faces, les pôles et les
   morceaux comptés. Un résultat de la chaîne de repli, ou des morceaux manquants, est dit.
5. **Télécharger** `<nom>-quads.obj`. Changer un réglage et remailler sans redéposer le fichier.
   Sous le téléchargement, une ligne : le greffon Blender fait le reste.

Anglais et français, comme toutes les pages. Utilisable au clavier, clair et sombre.

## 3. Exigences

- **R1. Le modèle ne quitte jamais le navigateur.** Ni envoi, ni stockage, ni mesure d'audience.
  La Content-Security-Policy de la page (`default-src 'self'`, plus le moteur, en balise meta, Pages ne posant pas d'en-tête) refuse les requêtes vers d'autres
  hôtes, la page dit en une phrase que le modèle reste sur la machine, et un test échoue à toute
  requête faite une fois le moteur chargé.
- **R2. Formats d'entrée :** OBJ et STL (binaire et texte ; sommets soudés). Les faces de plus de
  trois côtés sont triangulées. Matériaux, UV et normales sont ignorés. Les autres formats sont
  refusés par leur nom.
- **R3. Format de sortie :** OBJ, aux unités et à la place de l'entrée. glTF et STL n'ont pas de
  quads.
- **R4. Un Worker** lit le fichier, calcule et rend le résultat : la page ne se fige jamais.
  *Arrêter*, comme tout plantage, met fin au Worker et en lance un neuf ; le fichier est gardé,
  le visiteur peut réessayer.
- **R5. Progression :** le nom de l'étape, « morceau 3 sur 12 », le temps écoulé. Pas de
  pourcentage : le moteur n'en a pas à donner.
- **R6. Une limite d'entrée**, dite avant le calcul et comptée sur le fichier : avertissement
  au-dessus de 200 000 triangles, refus au-dessus de 1 500 000 triangles ou 150 Mo. Le refus dit
  quoi faire : Decimate dans Blender, ou le greffon. Chiffres à reprendre au jalon 1.
- **R7. Rien n'est chargé avant de servir :** le moteur, au premier fichier ou à l'exemple.
- **R8. Chaque échec a sa phrase**, dans les mots du visiteur, avec quoi faire, et la page reste
  utilisable :

| Cas | Ce que dit la page |
|---|---|
| Ni WebAssembly ni Worker | ce navigateur ne peut pas ; le greffon |
| Pas de WebGL | le remesh et le téléchargement marchent, sans la vue |
| Format inconnu | les formats lus |
| Fichier illisible | la ligne et la cause, données par le moteur |
| Maillage vide ou invalide | la cause donnée par le moteur |
| Trop gros (R6) | la taille, la limite, quoi faire |
| Échec numérique | essayer un autre nombre de quads, ou le signaler |
| Mémoire épuisée | fermer des onglets, un modèle plus léger, ou le greffon |
| Plantage du moteur | ce qui était demandé (sans le modèle), à copier dans une issue |

- **R9. Navigateurs :** Chrome, Edge, Firefox et Safari actuels, sur ordinateur. Un téléphone a la
  page et un mot disant qu'il peut manquer de mémoire.
- **R10. Le même moteur** que le greffon du commit, sa version sur la page et un lien vers sa
  source (GPL).

## 4. Comment c'est fait

- `crates/openclare-wasm` : une crate mince, sa petite interface binaire (donner des octets,
  lancer, lire le résultat, un appel à chaque étape), sans autre dépendance que le cœur.
- `[profile.wasm]` de l'espace de travail : la release sans ses numéros de ligne.
- Dans le cœur, une seule chose : une horloge qui lit zéro sur `wasm32-unknown-unknown`.
- La lecture du STL est dans cette crate, pas dans le cœur.
- La page : modules JavaScript simples, sans cadriciel, sans empaqueteur, sans CDN, le three.js du
  site.
- `pages.yml` construit le wasm depuis le commit et `site/build.py` le place. Jusqu'au jalon 4, la
  page n'est construite qu'avec une option de `build.py`, car `main` est publiée à chaque push.
- Design : « Plan d'atelier », `style.css` tel quel ; teal pour l'action, vermillon pour les pôles
  et les échecs.

## 5. Hors périmètre

Loops et courbes guides, pôles imposés, densité peinte, symétrie, tailles, N-gons, triangles, UV,
bake, Multires, qualité lente, threads, GPU, glTF/FBX/.blend, comptes, sauvegarde, partage, usage
hors ligne, API pour d'autres sites.

## 6. Jalons

Chacun est une PR, revue avant la suivante.

1. **Le moteur en wasm.** Crate, horloge, construction en CI, un test dans Node (les modèles du
   corpus passent, comptes égaux au natif), et un batch lab : wasm contre natif, de 10 000 à
   1 400 000 triangles, de 1 000 à 20 000 quads. *Livré :* un fichier wasm et les chiffres ; R6 et
   D4 se règlent dessus, ou le projet s'arrête.
   Dans Node, les chiffres de lab disent aussi la mémoire au plus haut et les secondes de chaque étape.
2. **Remailler sans 3D.** OBJ en entrée, réglages, Worker, étapes, *Arrêter*, erreurs, OBJ en
   sortie, EN et FR, test de R1. *Livré :* toute la visite sur une construction locale.
3. **3D, STL, exemple.** Le modèle et les quads à l'écran. *Livré :* la page telle que les
   visiteurs l'auront, en local.
4. **Ouverture.** Essais dans Chrome, Firefox et Safari (R9), option retirée, lien dans la
   navigation, l'accueil et le README. *Livré :* la page en ligne, à la fusion par Marc.

## 7. Décisions de Marc

| # | Question | Recommandé |
|---|---|---|
| D1 | Réglages montrés | le nombre de quads, et Organic ou Hard surface ; rien d'autre |
| D2 | Formats d'entrée | OBJ et STL ; GLB plus tard si on le demande |
| D3 | Format de sortie | OBJ seulement |
| D4 | Limites | au plus 10 000 quads ; avertissement à 200 000 triangles, refus à 1 500 000 ; à reprendre après le jalon 1. Le modèle de 4,7 millions est bien passé, à 3,3 Gio sur 4 : trop près |
| D5 | Threads | aucun : un thread, pas d'en-tête spécial ; repris si le jalon 1 est trop lent |
| D6 | Hébergement | le site actuel, GitHub Pages, sous `try.html` |
| D7 | Le wasm servi | construit de `main` à chaque publication, plutôt que de la dernière release |
| D8 | R1 comme exigence | oui, avec CSP et test |
| D9 | Modèle d'exemple | *Spot* (libre d'usage, 100 000 triangles, vérifié ici), plus léger si le jalon 1 le demande |
| D10 | Interface de la crate | à la main, sans wasm-bindgen |
| D11 | Place sur le site | un bouton *Essayer* dans la navigation et sur l'accueil, au jalon 4 |

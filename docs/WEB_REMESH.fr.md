# openclare LITE : remailler dans le navigateur

*[English version](WEB_REMESH.md)*

Une page, `try.html`, où chacun essaie le remesh sans rien installer : déposer un modèle, dire
combien de sommets, récupérer le maillage en quads. Le remesh seulement.

**État :** les jalons 1 à 3 sont fusionnés ; le jalon 4, l'ouverture, met la page en ligne. Les
décisions sont en section 6, l'étude qui a précédé en section 7, le module à threads pour Blade en section 8.

## 1. La visite

La page est une application, plein écran et sombre : la vue 3D à gauche, les réglages en colonne à
droite, une barre d'état dessous.

1. **Donner un modèle** : déposé n'importe où, choisi, ou l'exemple, un nœud fabriqué par la page.
   Il s'affiche en 3D, ses sommets, faces et triangles comptés. D'un `.blend`, on choisit un objet,
   ou tous.
2. **Régler** trois choses : le nombre de sommets, la moitié de ceux de la source par défaut, sans
   maximum ; le type de modèle, *Organique* ou *Mécanique*, les préréglages livrés ; la taille
   adaptative, de 0 à 100 %, qui part de celle du type.
3. **Remailler.** L'étape en cours et le temps écoulé sont dans la barre d'état, dont un appui
   montre tout le journal ; *Arrêter* y met fin aussitôt. Rien ne borne le temps du moteur (#27) :
   passé une minute, la page propose de demander moins de sommets, et continue.
4. **Regarder** la source, le remaillage ou les deux, par un sélecteur sur la vue. Faces, sommets,
   pôles et morceaux sont comptés ; un résultat venu en partie de la chaîne de repli, ou des
   morceaux manquants, est dit. La barre espace tourne le modèle sur son axe vertical.
5. **Télécharger** `<nom>-quads.obj`. Changer un réglage et remailler sans redonner le fichier.

On ne perd ni un calcul en cours ni un résultat non téléchargé sans avertissement : un lien ou un
autre modèle demande, fermer l'onglet fait demander au navigateur. *À propos* dit les limites de la
version navigateur, et mène à la source et aux licences. Anglais et français ; utilisable au clavier
et au doigt.

## 2. Exigences

- **R1. Le modèle ne quitte jamais le navigateur.** Ni envoi, ni stockage, ni mesure d'audience.
  La Content-Security-Policy de la page (une balise meta, Pages ne posant pas d'en-tête) refuse les
  requêtes vers d'autres hôtes, et un test échoue à toute requête faite une fois le moteur chargé.
- **R2. Formats d'entrée :** `.blend` (Blender 2.5 et plus), `.obj`, `.stl` (binaire et texte,
  sommets soudés). Un panneau dit ce qui est lu de chacun. D'un fichier Blender : les objets
  maillés à leur place dans la scène, avec les modificateurs Mirror par lesquels ils commencent ;
  sans les autres modificateurs, les shape keys ni les fichiers liés, ce que la page dit ; les
  fichiers big-endian sont refusés. Matériaux, UV et normales sont ignorés. Les autres formats sont
  refusés par leur nom.
- **R3. Format de sortie :** OBJ, aux unités et à la place de l'entrée ; Y en haut depuis un `.blend`.
- **R4. Un Worker** lit le fichier, calcule et rend le résultat : la page ne se fige jamais.
  *Arrêter*, comme tout plantage, met fin au Worker ; le fichier est gardé, le visiteur peut
  réessayer.
- **R5. Progression :** le nom de l'étape, « morceau 3 sur 12 », le temps écoulé. Pas de
  pourcentage : le moteur n'en a pas à donner.
- **R6. Une limite d'entrée**, dite avant le calcul : avertissement au-dessus de 200 000 triangles
  ou de 10 000 sommets demandés, refus au-dessus de 1 500 000 triangles ou 150 Mo, avec quoi faire.
- **R7. Rien n'est chargé avant de servir :** le moteur, au premier fichier.
- **R8. Chaque échec a sa phrase**, dans les mots du visiteur, avec quoi faire, et la page reste
  utilisable :

| Cas | Ce que dit la page |
|---|---|
| Ni WebAssembly ni Worker | ce navigateur ne peut pas ; le greffon |
| Pas de WebGL | le remesh et le téléchargement marchent, sans la vue |
| Moteur non chargé | vérifier la connexion, réessayer |
| Format inconnu | les formats lus |
| Fichier vide, disparu ou illisible | cela, avec la ligne et la cause s'il y en a |
| Aucune face, ou maillage invalide | cela, avec la cause donnée par le moteur |
| Trop gros (R6) | la limite, quoi faire |
| Nombre de sommets qui n'en est pas un | le moins qu'on puisse demander |
| Échec numérique | essayer un autre nombre de sommets, avec la cause du moteur |
| Mémoire épuisée | fermer des onglets, un modèle plus léger, ou le greffon |
| Plantage du moteur | ce qui était demandé (sans le modèle), à copier dans une issue |

- **R9. Navigateurs :** Chrome, Edge, Firefox et Safari actuels, sur ordinateur. Un téléphone a
  toute la page et un mot disant qu'il peut manquer de mémoire.
- **R10. Le même moteur** que le greffon du commit, sa version sur la page, un lien vers sa source
  (GPL), et les licences de ce qui y est compilé.

## 3. Comment c'est fait

- `crates/openclare-wasm` : une crate mince, sa petite interface binaire (donner des octets,
  lancer, lire le résultat, un appel à chaque étape).
- `crates/blendfile` : lit les fichiers Blender sans Blender, par la disposition qu'ils
  disent d'eux-mêmes ; tout ce qu'ils disent est vérifié.
- Dans le cœur, une seule chose : une horloge qui lit zéro sur `wasm32-unknown-unknown`.
- `[profile.wasm]` de l'espace de travail : la release sans ses numéros de ligne.
- `site/try` : modules JavaScript simples, sans cadriciel, sans empaqueteur, sans CDN, le three.js
  du site. OBJ et STL sont lus par la page, et le moteur reçoit un OBJ.
- `scripts/wasm_licences.py` : les licences des crates compilées dedans, d'après `Cargo.lock`, et
  les mentions de la bibliothèque standard de Rust.
- `site/try_page.py <module>`, après `site/build.py --try`, écrit la page, dans un dossier nommé d'après son contenu,
  pour qu'un navigateur ne mêle jamais deux versions ; `pages.yml` construit le module du commit.
- Tests : `crates/openclare-wasm/node/test.mjs` (le module contre le moteur natif),
  `site/test_try.mjs` (la page dans Chrome et Edge, sur ordinateur et à la taille d'un téléphone) et
  `site/test_try_firefox.mjs` (Firefox).

## 4. Hors périmètre

Courbes guides et vives, pôles imposés, densité peinte, symétrie, taille des quads, N-gons,
triangles, UV, bake, Multires, qualité lente, GPU, glTF et FBX, comptes, sauvegarde,
partage, usage hors ligne, API pour d'autres sites.

## 5. Jalons

1. **Le moteur en wasm** (fait) : crate, horloge, construction en CI, un test dans Node contre le
   moteur natif. Le batch `wasm-native` de lab, ses chiffres, n'est plus attendu depuis le
   1er décembre 2026, où Marc a mis la livraison d'abord.
2. **Remailler sans 3D** (fait) : OBJ, réglages, Worker, étapes, *Arrêter*, erreurs, test de R1.
3. **3D, STL, exemple** (fait), puis les fichiers Blender, À propos, et ce qui est demandé avant
   une perte.
4. **Ouverture** : les licences, les essais dans les navigateurs (R9), `--remesh` dans `pages.yml`,
   un bouton *Essayer* dans la navigation, sur l'accueil et dans le README. Sa fusion met la page
   en ligne.

Essayés le 1er décembre 2026 : Chrome 145 (33 tests) et Firefox 161 (5 tests) en entier, fermeture
d'un onglet comprise ; écrans de téléphone et de tablette émulés dans Chrome ; WebKitGTK 2.52, qui
partage son moteur avec Safari, l'exemple seulement. Pas essayés : Safari lui-même, un vrai
téléphone. Edge passe les tests de Chrome dans la CI.

## 6. Décisions de Marc

Le 30 novembre 2026 comme recommandé, certaines changées le 1er décembre, où Marc a demandé une
application plutôt qu'une page du site, à la manière de Blade.

| # | Question | Décision |
|---|---|---|
| D1 | Réglages montrés | le nombre de sommets, Organique ou Mécanique, la taille adaptative |
| D2 | Formats d'entrée | OBJ, STL et `.blend` ; GLB plus tard si on le demande |
| D3 | Format de sortie | OBJ seulement |
| D4 | Limites | R6 ; pas de maximum à ce qu'on demande. Le modèle de 4,7 millions est bien passé, à 3,3 Gio sur 4 : trop près |
| D5 | Threads | aucun pour la page : un thread, pas d'en-tête spécial. Le 4 décembre 2026, pour Blade sur le serveur de Marc : un second module à threads (section 8), celui d'un thread gardé à côté |
| D6 | Hébergement | le site actuel, GitHub Pages, sous `try.html` |
| D7 | Le wasm servi | construit de `main` à chaque publication, plutôt que de la dernière release |
| D8 | R1 comme exigence | oui, avec CSP et test |
| D9 | Modèle d'exemple | un nœud fabriqué par la page |
| D10 | Interface de la crate | à la main, sans wasm-bindgen |
| D11 | Place sur le site | un bouton *Essayer* dans la navigation et sur l'accueil, au jalon 4 |
| D12 | Nom et habillage | *openclare LITE*, avec son propre habillage, pas `style.css` |

## 7. L'étude qui a précédé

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
  version n'a **pas** été compilée (`rust-src` n'est pas installé sur nightly). Elle l'a été depuis, par le compilateur stable : section 8.
- wasm64 lèverait les 4 Gio, mais Safari ne le livre pas.

**Inconnu :** le temps. Aucun n'est donné ici, aucun n'ayant été mesuré par lab. Ce que dit le
code : les recherches du point le plus proche se font sur l'entrée entière, sur un thread ; ce
que montre l'essai : les quads demandés, par la quantification, pèsent plus que les triangles.
C'est le risque principal du projet.

**Trouvé depuis, au jalon 1.** Une recherche de la quantification peut durer sans fin visible dans
le moteur natif aussi : le corps de `bench/reference/handmade/human_male.obj` à 3 000 quads, arrêté
après 8 minutes sur une machine chargée (une borne, pas un temps), dans `Network::negative_walk`.
Le risque est donc celui du moteur plutôt que de wasm, et *Arrêter* ne suffit pas à une page :
voir #27.

## 8. Threads (pour Blade)

Un second module, `openclare_wasm_threads.wasm`, fait tourner les threads de rayon dans des Workers
de l'hôte, sur une mémoire partagée. Il lui faut une page *isolée* (`crossOriginIsolated` : les
en-têtes `Cross-Origin-Opener-Policy: same-origin` et `Cross-Origin-Embedder-Policy:
require-corp`), que GitHub Pages ne sait pas poser ; ailleurs, et là où la mémoire partagée manque
(certains iPad), l'hôte prend le module d'un thread, inchangé.

**Construit par** `scripts/wasm-threads.sh` : la bibliothèque standard recompilée avec les atomics
de wasm (`-Z build-std`), par le compilateur stable avec `RUSTC_BOOTSTRAP=1`, sans nightly ; la
mémoire est importée et partagée, et le module exporte `__stack_pointer`, `__wasm_init_tls`,
`__tls_size` et `__tls_align` en plus des siens. Les petits blocs viennent d'un cache par thread
(`crates/openclare-wasm/src/alloc.rs`) : l'allocateur de la bibliothèque standard prend un seul
verrou, attendu en tournant, pour toute la mémoire, et avec quatre threads il rendait le calcul plus
lent qu'avec un.

**Le protocole**, sans wasm-bindgen (D10), tel que `crates/openclare-wasm/node/engine.mjs` et
`thread.mjs` le font :

1. L'hôte crée une mémoire partagée (`new WebAssembly.Memory({ initial: 256, maximum: 65536,
   shared: true })`) et instancie le module avec elle en `env.memory`, avec les imports du module
   d'un thread, plus trois : `openclare_spawn(job, stack, tls)`, `openclare_tls_size()` et
   `openclare_tls_align()` (les valeurs des exports `__tls_size` et `__tls_align`).
2. Il appelle une fois `openclare_threads(count)`, avant tout calcul : le nombre de threads créés.
   Pour chacun, le module appelle `openclare_spawn`, et l'hôte démarre un Worker qui reçoit
   `{ module, memory, job, stack, tls }`, instancie le module sur cette mémoire, pose
   `__stack_pointer.value = stack`, appelle `__wasm_init_tls(tls)`, puis `openclare_thread(job)`,
   qui ne rend pas la main.
3. Ensuite le calcul comme avec un thread : `openclare_input`, `openclare_remesh`, les sorties.
   L'instance et ses Workers finissent avec lui ; rien ne survit à un calcul.

Dans un navigateur, le moteur tourne dans un Worker (une attente sur la mémoire partagée est refusée
sur le fil principal), et un Worker démarré depuis lui ne commence qu'une fois celui-ci au repos :
l'hôte laisse aux threads le temps de démarrer avant le calcul, par un `await` après
`openclare_threads`.

**Ce que ça donne.** La fermeture des boucles est bornée à 300 millions d'états par thread
(`CLOSING_WORK`) : avec plus de threads, plus de boucles se ferment dans le même temps. Pablo, le
perroquet de Blade (10 morceaux), à 1857 quads, sous Node 22 sur l'i7-7700K (4 cœurs, 2017) en
charge 3 à 4 : un thread 28 s et 12,9 % des arêtes de boucles en spirale ; quatre threads 22 s et
9,0 %, pour 172 Mio. Sur un tore, le module à un ou trois threads écrit le fichier du module sans
threads, à l'octet près (`test.mjs`).

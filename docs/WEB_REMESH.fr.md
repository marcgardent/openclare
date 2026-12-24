# openclare LITE, le remaillage dans le navigateur : exigences

*[English version](WEB_REMESH.md)*

`try.html` est une page du site où n'importe qui remaille un modèle sans rien installer. Blade et le workflow du module citent la section 8 ; les numéros 5 à 7 ne servent pas.

## 1. La visite

- **V1** On dépose un modèle n'importe où sur la page, on le choisit, ou on prend l'exemple, un nœud fait par la page ; d'un `.blend`, on choisit un objet, ou tous.
- **V2** On règle trois choses : le nombre de sommets, au départ la moitié de ceux de la source et sans plafond ; le type, *Organique* ou *Mécanique* ; la taille adaptative, de 0 à 100 %, qui part de celle du type.
- **V3** *Arrêter* finit le calcul aussitôt, et passé une minute la page propose de demander moins de sommets, et continue.
- **V4** La vue montre la source, le remaillage ou les deux, et la page compte les faces, les sommets, les pôles et les morceaux.
- **V5** Un résultat fait en partie par la méthode de repli, ou auquel il manque des morceaux, le dit.
- **V6** Le résultat se télécharge sous le nom `<nom>-quads.obj`, avec le nom de l'objet après `<nom>` si on en a choisi un, et on peut remailler de nouveau sans redonner le fichier.
- **V7** Un lien, un autre modèle ou la fermeture de l'onglet demande confirmation avant de perdre un calcul ou un résultat non téléchargé ; un autre modèle est refusé pendant un calcul.
- **V8** *À propos* donne les limites de LITE, le code source et les licences.
- **V9** La page est en anglais et en français, et s'utilise au clavier et au doigt.

## 2. Exigences

- **R1** Le modèle ne quitte jamais le navigateur : rien n'est envoyé, gardé ni mesuré, la Content-Security-Policy de la page refuse les autres hôtes, et un test échoue à la moindre requête qui va ailleurs ou qui porte des données.
- **R2** La page lit les `.blend` de Blender 2.5 et après, les `.obj` et les `.stl`, et refuse tout autre format ; un panneau dit ce qui est lu de chacun.
  - D'un `.blend`, elle lit les objets maillés à leur place dans la scène, avec les modificateurs Mirror par lesquels ils commencent, et dit combien d'autres modificateurs et d'objets liés elle laisse de côté.
  - D'un `.stl`, binaire ou texte, elle soude les sommets.
  - Elle ne lit ni matériau, ni UV, ni normale, ni shape key, et refuse les fichiers Blender big-endian.
- **R3** La page écrit un OBJ, dans les unités et à la place de l'entrée, Y vers le haut depuis un `.blend`.
- **R4** Un Worker lit le fichier et calcule, si bien que la page ne se fige jamais ; *Arrêter* et tout plantage finissent le Worker, et le fichier est gardé.
- **R5** La page montre l'étape, le morceau comme « morceau 3 sur 12 » et le temps écoulé, et aucun pourcentage, que le moteur ne sait pas donner.
- **R6** La page prévient au-dessus de 200 000 triangles ou de 10 000 sommets demandés, et refuse un modèle au-dessus de 1 500 000 triangles ou de 150 Mo, avant le calcul.
- **R7** Le moteur est chargé avec le premier fichier, pas avant.
- **R8** Chaque échec de ce tableau a sa phrase, dit quoi faire, et laisse la page utilisable.

| Cas | Ce que dit la page |
|---|---|
| Ni WebAssembly ni Worker | le greffon, ou un navigateur récent |
| Pas de WebGL | le remaillage marche, sans la vue |
| Moteur non chargé | vérifier la connexion, réessayer |
| Format inconnu | les formats lus |
| Fichier vide, disparu ou illisible | cela, avec la cause s'il y en a une |
| Aucune face, ou maillage invalide | cela, avec la cause que donne le moteur |
| Trop gros pour R6 | la limite, et alléger le modèle ou prendre le greffon |
| Nombre de sommets qui n'en est pas un | le moins qu'on puisse demander |
| Échec numérique | essayer un autre nombre de sommets, avec la cause |
| Mémoire épuisée | fermer des onglets, un modèle plus léger, ou le greffon |
| Plantage du moteur | un texte à copier dans un ticket, sans le modèle |

- **R9** La page marche dans les versions actuelles de Chrome, Edge, Firefox et Safari sur un ordinateur ; un téléphone a la page entière, et un avertissement que la mémoire peut manquer.
- **R10** Le moteur est compilé depuis le commit publié ; la page donne sa version, son code source et les licences de ce qui le compose.

## 3. Limites du navigateur

- **L1** WebAssembly en 32 bits adresse 4 Gio au plus, et un navigateur peut permettre moins, les téléphones beaucoup moins.
- **L2** Les threads demandent une mémoire partagée, donc une page servie avec les en-têtes de T1.
- **L3** GitHub Pages ne laisse aucun site régler ces en-têtes, donc LITE calcule sur un seul thread.
- **L4** La qualité lente n'est pas dans le module, car son solveur est écrit en C++.
- **L5** La fermeture des boucles de chaque morceau est bornée par un nombre d'états, `CLOSING_WORK` ; rien ne borne le temps des autres étapes.

## 4. Hors périmètre

Courbes de guidage et courbes vives, pôles imposés, densité peinte, symétrie, tailles de quads, N-gons, triangles, UV, bake, Multires, qualité lente, GPU, glTF et FBX, comptes, enregistrement, partage, usage hors ligne, API pour d'autres sites.

## 8. Threads

Un second module, `openclare_wasm_threads.wasm`, fait tourner les threads du moteur dans des Workers de l'hôte, pour Blade.

- **T1** La page est *cross-origin isolated*, par les en-têtes `Cross-Origin-Opener-Policy: same-origin` et `Cross-Origin-Embedder-Policy: require-corp`.
- **T2** Là où la mémoire partagée manque, l'hôte prend le module à un thread, dont l'interface est la même.
- **T3** `scripts/wasm-threads.sh` compile le module avec le compilateur stable, `RUSTC_BOOTSTRAP=1` lui permettant de recompiler la bibliothèque standard avec les atomiques par `-Z build-std`.
- **T4** L'hôte crée la mémoire par `new WebAssembly.Memory({ initial: 256, maximum: 65536, shared: true })` et la donne au module comme `env.memory`.
- **T5** L'hôte ajoute trois fonctions aux imports du module à un thread : `openclare_spawn(job, stack, tls)`, puis `openclare_tls_size()` et `openclare_tls_align()`, qui rendent les exports `__tls_size` et `__tls_align`.
- **T6** L'hôte appelle `openclare_threads(count)` une fois, avant tout calcul ; elle rend le nombre de threads, et appelle `openclare_spawn` pour chacun.
- **T7** Pour chaque `openclare_spawn`, l'hôte démarre un Worker qui reçoit `{ module, memory, job, stack, tls }`, et qui fait dans cet ordre :
  1. instancier le module sur cette mémoire ;
  2. poser `__stack_pointer.value = stack` ;
  3. appeler `__wasm_init_tls(tls)` ;
  4. appeler `openclare_thread(job)`, qui ne rend pas la main.
- **T8** Dans un navigateur, le moteur tourne dans un Worker, car le thread principal n'a pas le droit d'attendre sur une mémoire partagée.
- **T9** Ce Worker est laissé au repos après `openclare_threads`, par un `await`, car les Workers qu'il démarre ne peuvent commencer qu'à ce moment.
- **T10** Le calcul se fait ensuite comme avec un thread, et son instance et ses Workers finissent avec lui.
- **T11** Les petits blocs de mémoire viennent d'un cache de chaque thread, `crates/openclare-wasm/src/alloc.rs` : l'allocateur de la bibliothèque standard n'a qu'un verrou, et rend quatre threads plus lents qu'un seul.
- **T12** Sur le tore des tests, le module écrit le même fichier, à l'octet près, que le module à un thread.

`crates/openclare-wasm/node/engine.mjs` et `thread.mjs` sont un hôte qui suit T4 à T10.

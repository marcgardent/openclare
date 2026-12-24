# lab

Le registre et le lanceur des calculs d'openclare : chaque banc, suite de tests, construction Lean et
expérience des papiers se lance d'ici, et chaque exécution est notée avec son hash, la machine, la charge,
le verdict de calme et le papier qu'elle étaye. La spécification est `SPEC.fr.md` (anglais : `SPEC.md`).

```sh
make lab-install
```

depuis la racine du dépôt met le binaire dans `~/.local/bin/lab` et une entrée « openclare lab » dans le
menu du bureau (KDE, et tout ce qui lit `~/.local/share/applications`) ; `make lab-uninstall` le défait.
Pendant le développement de lab, `cd lab && cargo run --release`.

lab n'a besoin d'aucun clone. Il garde un **miroir** du dépôt dans `~/.openclare-lab/repo.git`, créé au
premier démarrage (depuis le clone où il est lancé quand il y en a un, ses objets LFS liés ; sinon depuis
GitHub par SSH) et récupéré avant chaque file et par le bouton Fetch. Chaque tâche tourne sur une
**référence**, un tag (`v0.7.0`), une branche (`main`), une pull request (`pull/301`) ou un hash, résolue
dans le miroir et extraite une fois dans `~/.openclare-lab/checkouts/<hash>/` ; un dossier de la machine
(`~/…`) est la porte de secours pour une expérience non commise, ses exécutions notées « local ». Le
catalogue montré est le `lab/jobs.toml` de `main`. Chaque machine garde sa propre mémoire et la pousse
vers sa branche `lab/runs-<machine>` du dépôt (le bouton Push de la barre du haut, ou `push = "auto"`
dans les réglages) ; chaque machine lit les branches des autres à chaque récupération, et les écrans
montrent toutes les exécutions, où qu'elles aient tourné. Il tourne sous Linux (il lit /proc) ;
`nvidia-smi`, s'il est là, donne le GPU.

## Les écrans

- **State** s'ouvre en premier : la dernière exécution de chaque tâche, marquée de son tag (`v0.7.0`) ou
  `off-tag <hash>`, sa date, sa durée (`no time` quand elle n'a pas été mesurée) et la charge à son début.
  Une exécution est sur un tag quand le seul hash qu'elle note est celui du tag ; sinon elle est hors tag,
  ou `orphan <hash>` quand aucune branche ni tag du dépôt distant n'atteint ce commit ; ni l'une ni
  l'autre ne peut étayer un papier. Le filtre Tag montre la dernière exécution de chaque tâche sur un seul
  tag ; le filtre Machine, les exécutions notées par une machine. Les tâches cochées, ou toutes celles
  jamais lancées, partent dans la file d'un clic. Un
  chronomètre ⏱ à côté d'une tâche dit que son temps compte : sa durée
  n'est en clair que si le temps de l'exécution est valide, grisée quand son calme n'a pas été mesuré,
  barrée quand la machine n'était pas calme. Une tâche sans chronomètre tourne sous n'importe quelle
  charge ; sa durée est un ordre de grandeur.
- **Queue** : tâches et séquences prises dans le catalogue, réordonnées par leur poignée, leurs
  paramètres et leur référence modifiables (… liste les tags et les branches), chacune disant si elle
  sera sur un tag, hors tag ou orpheline et si son commit est déjà extrait ; chacune montre son estimation
  (la médiane des exécutions passées de la tâche, avec leur nombre et leur charge), le cumul et l'heure de
  fin prévue. Run récupère le miroir et les lance une à une, chacune dans son groupe de processus, la
  préparation une fois par checkout ; Stop envoie SIGTERM, puis SIGKILL. Une tâche dont le temps compte
  (⏱) part tout de suite comme les autres, et son temps ne compte pas si la machine n'était pas calme ;
  avec `wait = true` sous `[calm]` dans les réglages elle attend une machine calme, et « Start anyway »
  la lance. Une référence que le miroir ne connaît pas tourne sur `main`, avec un avertissement : lab
  avertit, il n'empêche jamais un Run. Chaque job tourne sur un CPU, épinglé
  sur un cœur à lui : tous les cœurs sauf le premier par défaut, gardé pour le bureau (`job_cpus` sous
  `[calm]`, « Job processors » dans l'écran Machine) ; le calme se juge sur ces processeurs seuls, et
  pendant que quelque chose tourne, lab garde le bureau sur le cœur 0 et lui rend tous les processeurs
  après ; la barre du haut dit lequel (SPEC.fr.md §7.5). kwin et les services du système, il les
  déplace par `sudo -n`, avec une liste blanche de quatre commandes dans sudoers (§7.5).
- **Batches** : les jobs d'un batch, une ligne chacun, numérotés (les valeurs de ses axes, son état,
  sa dernière exécution) ; chacun son état en cours ou sa dernière fiche (`ok 41 s`, `failed`,
  `timed out`, `—` jamais lancée), son estimation au survol, sa fiche et la fin de son journal une fois
  cliquée. On choisit des cases (une à une, ou celles en échec, jamais lancées, toutes) et on met le
  batch en file réduit à elles, avec un délai pour ce lancement.
- **History** : toutes les exécutions notées par lab et tous les résultats que les résumés du dépôt
  contiennent, triables et filtrées ; le détail d'une exécution ; son commentaire et son papier
  modifiables ; les exécutions affichées copiées en Markdown (avec la ligne de matériel) ou en CSV ; une
  exécution passée saisie à la main ; l'historique de toutes les machines copié dans le dépôt.
- **Catalogue** : les tâches de `jobs.toml` et les commandes telles qu'elles partiraient. Modifiez
  `jobs.toml` à la main : celui du miroir est relu à la récupération suivante, un fichier donné par
  `--catalogue` dans les deux secondes.
- **Machine** : CPU total et par thread, charge, mémoire, VRAM, les processus les plus lourds (à nous, de lab
  lui-même, ou étrangers), l'indicateur de calme et ses seuils ; les checkouts du miroir, leur taille à la demande, et
  Clean, qui retire ceux hors de tout tag avec ce qui y a été construit (rien n'est retiré tout seul).

L'indicateur de calme, dans la barre du haut : vert quand, sur les 60 dernières secondes, le CPU étranger
reste sous 5 % en moyenne et sous 25 % à chaque mesure, et load1 sous 1,0 (load1 n'est pas regardé pendant
5 minutes après une exécution à nous) ; ambre quand seule notre exécution occupe la machine ; rouge quand
autre chose la charge.

## Les fichiers

| Fichier | Suivi | Contenu |
|---|---|---|
| `lab/jobs.toml` | oui | le catalogue : commandes, préparations, threads, plafonds mémoire, le résumé que chaque tâche écrit |
| `lab/runs.jsonl` | oui | un instantané de l'historique, écrit par « Copy history to the repo » |
| `~/.openclare-lab/runs.jsonl` | non | l'historique vivant de cette machine, une exécution par ligne |
| `~/.openclare-lab/logs/` | non | le journal de chaque exécution |
| `~/.openclare-lab/state.json` | non | la file en cours, pour reprendre une exécution laissée par une application morte |
| `~/.openclare-lab/settings.toml` | non | le dépôt distant, le nom de la machine, la politique de push, réglage de threads, limite de confort, seuils du calme, politiques |
| `~/.openclare-lab/repo.git/` | non | le miroir du dépôt |
| `~/.openclare-lab/machines/<machine>.jsonl` | non | la mémoire de chaque machine, telle que sa branche `lab/runs-<machine>` l'avait à la dernière récupération |
| `~/.openclare-lab/checkouts/<hash>/` | non | un checkout détaché par commit lancé, avec son `target/`, son `.lake/` et `.lab-prepared`, les préparations faites dedans |

`~/.openclare-lab` est le seul dossier de tout ce que lab garde sur la machine. Le premier démarrage y
déplace une fois les fichiers des anciens dossiers, `~/.local/share/openclare-lab` et
`~/.config/openclare-lab`.

Aucune fiche ne nomme un chemin local : le checkout s'écrit `{repo}`, le dossier personnel `~` ; une fiche
qui en nomme encore un va dans `refused.jsonl`.

## Options

`--data <dossier>` utilise un autre dossier que `~/.openclare-lab` (`tests/fixtures` montre l'historique
sur des exécutions inventées) ; `--catalogue <fichier>` lit le catalogue dans ce fichier à la place de
celui du miroir ; `--tab <state|queue|history|catalogue|machine>` ; `--queue <tâche ou séquence>`
(répétable) ; `--start` appuie sur Run ; `--run <id>` choisit une exécution ;
`--screenshot <fichier.ppm> [--after <secondes>]` écrit une image de la fenêtre elle-même, jamais de
l'écran, puis la ferme.

## Sans fenêtre

```sh
lab run test-release --ref v0.46.2
```

lance une tâche avec le même lanceur, le même moniteur et les mêmes fiches, son journal sur la sortie
standard, et sort avec le statut de la tâche ; `--ref` est par défaut la référence de la tâche, `--force`
la lance bien que la machine ne soit pas calme quand le réglage `wait` la fait attendre (son temps ne
compte alors pas), `--threads <n>` fixe le
nombre de threads, `--push` pousse la mémoire de cette machine vers sa branche après l'exécution, quel
que soit le réglage. Ctrl-C arrête l'exécution et la note arrêtée. `lab fetch` crée ou récupère le miroir
et lit les mémoires des autres machines ; `lab push` récupère puis pousse la mémoire de cette machine ;
`lab status` dit où en sont le miroir, les checkouts, les machines, la file et l'historique.
La fenêtre et la ligne de commande partagent une file, tenue par un service (`lab serve`, SPEC.fr.md §8.6)
que la première des deux lance par systemd : une chose à la fois, un second `lab run` attend son tour, et
fermer la fenêtre ou le terminal n'arrête rien ; Ctrl-C arrête son exécution, `--detach` rend la main
aussitôt. `lab queue` liste les soumissions, `lab log` montre le journal de ce qui tourne, `lab stop [<n>]`,
`lab pause <n>` et `lab resume <n>` agissent sur l'une, `lab orphan wait|kill` décide de ce qu'un service
mort a laissé tourner.

## Batches

Un `[[batch]]` de `jobs.toml` est une grille de jobs, un calcul chacun (SPEC.md, §6b) :

```sh
lab run three-budgets
lab run three-budgets --axis model=ogre --axis budget=3000 --timeout 1h
```

lance chaque case de la grille, chaque job sur un CPU, autant côte à côte que le dit le réglage de
threads, chacun épinglé sur un cœur à lui (⏱ ou non : un temps pour un papier est celui d'un job seul
sur son cœur ; SPEC.fr.md §7.5), chacun avec son journal, son dossier
(`{out}`), son délai (30 minutes sauf si le batch en donne un) et son verdict de calme, chacun noté à
sa fin ; un job en échec ou en dépassement est une case en échec et le batch continue. Il écrit une
ligne par job qui commence et qui finit, puis les comptes, et sort avec 0 quand tous les jobs sont ok.
`--axis` garde certaines valeurs d'un axe (toute référence pour `ref`), `--timeout` remplace le délai
de chaque job pour ce lancement. La fenêtre liste les batches dans son catalogue mais ne les met pas
encore en file.

Un batch qui a besoin (`needs`) d'une `[[dependency]]` (le moteur d'un commit, la source d'une scène) la
fait faire une fois par clé, avant ses jobs, et la garde dans `~/.openclare-lab/cache/<nom>/<clé>/` ;
les lancements suivants, de ce batch ou d'un autre, l'y trouvent. La clé lit la commande de la
dépendance, les objets git des chemins de `key` et les versions de ses `tools` : deux commits aux mêmes
sources du moteur partagent un moteur. Rien ne vide le cache tout seul : retirer le dossier à la main.

Un job déjà fait (même commande, commit, outils et dépendances, fini ok, et dans un batch ⏱ son temps
comptant) est sauté, dit `done before` ; `--again` le relance quand même. La ligne d'un job qui commence donne son estimation, la
médiane des temps passés de sa case. Dans la fenêtre, un batch est un élément de la file (une séquence
peut nommer des batches), ses lignes dans `logs/<lancement>.log`, ses cases dans l'écran Batches à
mesure qu'elles commencent et finissent.

```sh
lab report three-budgets
```

écrit la dernière fiche de chaque case du batch dans `~/.openclare-lab/reports/<batch>/<heure>/records.json`
et lance le `report` du batch dessus, qui lit les fichiers laissés par les jobs et affiche le tableau :
refait en quelques secondes, rien n'est relancé. `bench/before_after.py` est le rapport des comparaisons
(deux références, moyennes sur les cases ok des deux côtés). L'écran Batches a un bouton
Report.

Une séquence entière se met en file sur une seule référence, quoi que devienne `main` entre-temps, par :

```sh
python3 lab/campaign.py campaign-1x --ref v1.0.0 --dry-run
python3 lab/campaign.py campaign-1x --ref v1.0.0
```

`--from <entrée>` reprend une séquence à partir de là.

## Tests

```sh
cd lab && cargo test --release
```

Ils lancent de vrais processus (`sleep`, `false`, un shell qui ignore SIGTERM), lisent les tags et les
résumés de ce dépôt, et lisent /proc. La CI construit et teste lab quand `lab/` change
(`.github/workflows/lab.yml`).

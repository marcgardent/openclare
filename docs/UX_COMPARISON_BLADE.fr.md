# Dessiner des courbes sur un maillage : openclare et Blade comparés

*[English version](UX_COMPARISON_BLADE.md)*

<p class="subtitle">Ce que font openclare et Blade pour dessiner des courbes sur un maillage, ligne par ligne, où ils diffèrent, et comment en faire une seule UX.</p>

Une ligne par chose que l'utilisateur veut faire, ce que chaque projet fait pour elle, où ils diffèrent,
et une proposition pour les rendre pareils. Le but est une seule UX pour les deux, pour qu'un artiste
qui connaît l'un connaisse l'autre.

Sources, chacune lue en entier :

- openclare : [UX_USE_CASES.md](UX_USE_CASES.md) (PR #417, greffon 0.40.0 sur `main`), cas cités
  `CURVES-DRAW`, `KEYS-ADD`… ; et [PINS.fr.md](PINS.fr.md) (PR #414, pas encore fusionnée), cas cités
  `PIN-UC1`… Les lignes marquées **(#414)** décrivent cette PR, pas `main`.
- Blade : `docs/ux/draw-on-mesh-use-cases.md` dans le dépôt de Blade (lu dans le code à `fcfe23d`), cas
  cités `UC-DOM-05`… et ses propres écarts `INC-nn`.

Les deux sont écrits depuis le code, en cas d'utilisation Unified Process. Là où une ligne dit
« aucun », les deux sont d'accord.

Cette comparaison décrit openclare tel qu'il était alors. Depuis le 16 décembre 2026, il suit les
lignes 1 et 2.1 : ses loops sont les courbes d'un **calque** (Mesh Overlay), plusieurs par maillage,
un actif ([MESH_OVERLAY.fr.md](MESH_OVERLAY.fr.md)), son outil s'appelle *Draw on Mesh*, et ses cas
`LOOPS-*` sont devenus `CURVES-*`.

## 1. Les mots

| openclare | Blade | Proposition |
|---|---|---|
| loop | curve | **curve** pour la chose dessinée (c'est une courbe de Bézier dans les deux) ; *loop* seulement pour une courbe fermée, comme les edge loops de Blender |
| la liste des loops de l'objet (une par objet) | Curve Layers (plusieurs par maillage, un actif) | garder les deux idées, un seul mot : **Curve Layer** ; la liste d'openclare devient les courbes de son unique calque, jusqu'à ce qu'il en faille plus |
| point de contrôle, poignée, ligne | point de contrôle, poignée (bout), ligne | aucun |
| choisi (points) | sélectionné | **sélectionné**, le mot de Blender |
| loop éditée, point appuyé (orange) | pas cette idée : chaque point sélectionné montre ses poignées | voir la ligne 4.6 |
| pin dur, pin mou | pin T, pin X | voir la section 6 |

## 2. Accéder aux outils

| Intention | openclare | Blade | Écart | Proposition |
|---|---|---|---|---|
| 2.1 Commencer à dessiner sur un maillage | Barre d'outils de l'Object Mode : l'outil *Loops* ; agit sur le maillage actif sélectionné (`CURVES-TOOL`) | Un mode à lui, *Draw on Mesh*, par Ctrl Tab ou la liste des modes (`UC-DOM-01`) | Un outil de l'Object Mode contre un mode | Garder chacun : Blender ne donne pas de nouveau mode à un greffon. Nommer l'outil d'openclare *Draw on Mesh* pour que les deux se lisent pareil |
| 2.2 L'état par défaut | Aucun mode allumé, le *mode clavier* : un clic sélectionne, un glisser édite, les touches des courbes de Blender (`CURVES-TOOL`, `KEYS-*`) | L'outil *Edit Curve*, allumé (`UC-DOM-04`) | Même comportement, mais openclare a aussi un mode *Edit Loop* à part qui glisse sans sélectionner | Faire du défaut d'openclare un bouton **Edit Curve** allumé, et retirer le mode *Edit Loop* qu'il double (son Edge Snap et le rayon F passent dans Edit Curve) |
| 2.3 Les outils offerts | Colonne de 8 modes : Draw, Ring, Delete Loop ; Edit, Slide ; Add Point, Delete Point, Simplify ; + Pin (#414) | Barre de 7 : Draw Curve, Delete Curve ; Edit Curve ; Add Point, Delete Point ; Pin, Unpin (`UC-DOM-04`) | openclare a Ring, Slide, Simplify ; Blade a Unpin | Une seule liste, mêmes ordre et noms : Draw, Ring, Delete Curve ; Edit, Slide ; Add Point, Delete Point, Simplify ; Pin, Unpin. Blade ajoute Ring, Slide, Simplify quand il peut ; openclare ajoute Unpin (Alt P le fait déjà) |
| 2.4 Revenir au défaut | Recliquer le mode allumé, ou le bouton de l'outil (`CURVES-TOOL` 5a) | Seulement par la barre d'outils ; Ctrl P ne bascule pas (`INC-10`) | openclare bascule, Blade non | Les deux : cliquer l'outil allumé, ou Échap hors d'un geste, revient à Edit Curve |
| 2.5 Les touches quand un autre outil est allumé | Passées à l'Object Mode de Blender : X supprime l'objet (UX_USE_CASES §8, point 2) | Chaque touche du mode marche quel que soit l'outil (`R2`) | Celui d'openclare est un piège | La règle de Blade dans les deux : G, X, A… agissent sur les courbes dans tout outil |
| 2.6 Choisir un outil au clavier | Aucun | Ctrl P pour Pin seulement (`UC-DOM-27`) | — | Shift Space ouvre la liste des outils dans les deux (le menu de la barre d'outils de Blender) ; Ctrl P voir 6.1 |
| 2.7 L'aide d'un outil | Survoler le bouton : nom et aide ; l'en-tête montre les réglages de l'outil (`CURVES-TOOL` 4, 6) | Survol : nom et description (`UC-DOM-04`) | aucun | — |

## 3. Dessiner et supprimer des courbes

| Intention | openclare | Blade | Écart | Proposition |
|---|---|---|---|---|
| 3.1 Dessiner une courbe | Draw : glisser sur l'objet ; le point suit au bout d'une corde de 30 px ; revenir en arrière efface ; le relâché ajuste une Bézier à *Fit* px près (`CURVES-DRAW`) | Draw Curve : glisser ; un échantillon tous les 3 px, simplifié à 6 px, poignées Automatic (`UC-DOM-24`) | Pas de corde ni d'effacement en arrière dans Blade | Le trait d'openclare dans les deux (corde, effacement en arrière) |
| 3.2 Fermer une courbe en dessinant | Un anneau pointillé autour du départ une fois le trait long ; plein avec « Close » quand on est dessus ; le relâché ferme (`CURVES-DRAW` 4a, 7a) | Se ferme toute seule si elle finit à moins de 12 px de son départ et fait plus de 48 px (`UC-DOM-24`) | Montré et choisi contre silencieux | Celui d'openclare : l'utilisateur voit qu'elle va se fermer avant de lâcher |
| 3.3 Reprendre depuis le bout d'une courbe | Appuyer à moins de 15 px d'un bout ouvert : la courbe reprend de là (`CURVES-DRAW` 3b) | Pas fait (`UC-DOM-24` 2a) | — | Celui d'openclare dans les deux |
| 3.4 Appuyer hors du maillage | Rien de dessiné, aucun mot ; et un bogue arrête tous les repères (UX_USE_CASES §8, point 1) | Dit « Draw on the model » (`UC-DOM-24` 1a) | — | Le message de Blade dans les deux ; corriger le bogue d'openclare |
| 3.5 Tenir un trait sur un pli ou une arête vive | Menu S, ou V / R / E : Valley, Ridge, Edge ; F règle le rayon (`CURVES-DRAW-SNAP`, `CURVES-RADIUS`) | Aucun (`INC-25`) | — | Blade prend les accroches et les touches d'openclare |
| 3.6 Croiser une autre courbe ou finir dessus en dessinant | **(#414)** Épinglé à chaque croisement ; un bout qui s'arrête sur une courbe s'y accroche et s'y épingle (`PIN-UC7`) | Rien (`UC-DOM-24` 2a) | — | Celui d'openclare dans les deux |
| 3.7 Ceinturer un membre | Ring : une ligne en travers du membre fait une courbe fermée tout autour (`CURVES-RING`) | Aucun | — | Blade l'ajoute plus tard |
| 3.8 Supprimer une courbe | Delete Loop : le survol l'allume en rouge avec « Delete » ; un clic (au relâché) la supprime ; 15 px (`CURVES-DELETE`) | Delete Curve : survol rouge ; supprime **à l'appui** ; 12 px (`UC-DOM-25`) | Appui contre relâché ; mot ; portée | Au relâché dans les deux (un appui glissé ailleurs renonce, `INC-09`) ; le mot à côté de la souris dans les deux |
| 3.9 Supprimer toutes les courbes | *Clear* dans le panneau, sans confirmation (`LIST-CLEAR`) | − retire un calque entier (`UC-DOM-34`) | — | Les deux demandent avant de supprimer plus d'une courbe |
| 3.10 Renommer, cacher, mettre de côté une courbe | Panneau Loops : renommer, œil, case à cocher (`LIST-CHOOSE`) | Par calque seulement : renommer ; pas de masquage (`UC-DOM-34`, `INC-32`) | Par courbe contre par calque | Cacher et renommer par calque dans les deux ; les réglages par courbe d'openclare (marques, miroir, verrou) restent à openclare, ils servent le remaillage |

## 4. Sélectionner et éditer

| Intention | openclare | Blade | Écart | Proposition |
|---|---|---|---|---|
| 4.1 Sélectionner un point | Clic ; Shift+clic ajoute ou retire (`KEYS-SELECT`) | Pareil, à moins de 12 px, un clic qui bouge de moins de 6 px (`UC-DOM-05`) | aucun | — |
| 4.2 Sélectionner une courbe entière | Cliquer sa ligne ; Shift+clic sur une courbe toute sélectionnée la retire (`KEYS-SELECT` 1a) | Cliquer sa ligne ; Shift ajoute ; calques inactifs ignorés (`UC-DOM-06`) | Shift sur une courbe sélectionnée | Shift+clic bascule, comme pour un point ; ajouter L / Ctrl L (Select Linked, `INC-18`) dans les deux |
| 4.3 Ne rien sélectionner | Clic dans le vide ; Alt A (`KEYS-SELECT`) | Clic dans le vide ; Alt A (`UC-DOM-07`, `UC-DOM-09`) | aucun | — |
| 4.4 Tout sélectionner, inverser | A ; pas d'inversion | A ; Ctrl I (`UC-DOM-09`) | Ctrl I | openclare ajoute Ctrl I |
| 4.5 Sélectionner une zone | **(#414)** Glisser depuis le vide : un lasso ; Shift ajoute, Ctrl retire | Glisser depuis le vide : un rectangle ; Shift ajoute, Ctrl retire (`UC-DOM-08`) | Lasso contre rectangle | Le lasso dans les deux (une courbe sur un maillage courbe va mieux à un lasso) ; B pour un rectangle plus tard |
| 4.6 Quelles poignées sont montrées | Celles de la courbe éditée en dernier ; V règle le seul point appuyé en dernier (`CURVES-EDIT` 2) | Celles de chaque point sélectionné (`UC-DOM-05`) | Deux idées de « courant » | Celle de Blade (et de Blender) : les poignées des points sélectionnés |
| 4.7 Glisser un point | Le glisser ; il suit sur la surface ; Ctrl inverse Edge Snap (`CURVES-EDIT`, `KEYS-DRAG`) | Le glisser ; glisse toute la sélection (`UC-DOM-10`) | Un point contre la sélection | Celui de Blade : un glisser déplace la sélection, comme G. Edge Snap passe dans Blade |
| 4.8 Glisser une poignée | Glisser son bout sur la surface ; l'autre poignée reste dans l'axe sauf en un coin (`CURVES-EDIT` 6) | Pareil ; Automatic devient Aligned, Vector devient Free (`UC-DOM-13`) | Changement de type écrit dans Blade seulement | La même règle dans les deux, écrite ; Alt casse l'alignement tant qu'il est tenu (`INC-26`) |
| 4.9 Courber la ligne entre deux points | Glisser la ligne : elle se courbe par la souris (`CURVES-EDIT` 6) | Impossible : un appui sur une ligne sélectionne | — | Le glisser de ligne d'openclare dans les deux |
| 4.10 Faire glisser toute une courbe | Slide : la glisser le long de la surface (`CURVES-SLIDE`) | Aucun | — | Blade l'ajoute plus tard |
| 4.11 Déplacer, tourner, mettre à l'échelle | G, R, S à l'écran, chaque point posé sur la surface ; R/S sur un seul point tourne ses poignées ; Entrée, Espace ou clic gardent, Échap ou bouton droit remettent (`KEYS-TRANSFORM`) | Pareil, plus un gizmo dans l'en-tête ; Espace ne valide pas (`UC-DOM-11`, `UC-DOM-12`) | Espace ; gizmo | Espace valide aussi dans Blade ; le gizmo reste à Blade (les gizmos de Blender n'éditent pas les courbes d'un greffon) |
| 4.12 Choisir le type des poignées | V : Automatic, Vector, Aligned, Free ; sur le seul point appuyé en dernier (`CURVES-HANDLE-TYPE`) | V : sur chaque point sélectionné ; aussi dans la barre latérale N (`UC-DOM-21`, `UC-DOM-22`) | Un point contre la sélection | Celui de Blade : chaque point sélectionné |
| 4.13 Là où une courbe ne peut pas être posée | Gardée comme posée en dernier ; l'en-tête dit « it stays where it was » (`CURVES-EDIT` 6a) | Un point hors du modèle reste ; rien n'est dit (`UC-DOM-11` 4a) | — | Le message d'openclare dans les deux |
| 4.14 Moins de points de contrôle | Simplify : chaque clic en retire (`CURVES-SIMPLIFY`) | Aucun | — | Blade l'ajoute plus tard |

## 5. Les points

| Intention | openclare | Blade | Écart | Proposition |
|---|---|---|---|---|
| 5.1 Insérer un point sur une courbe | Add Point : cliquer la ligne (`CURVES-ADD-POINT`) ; mode clavier : Ctrl+clic sur la ligne (`KEYS-ADD`) ; **(#414)** Alt+clic (`PIN-UC5`) | Add Point : clic ; partout : **Alt + bouton droit** sur la ligne (`UC-DOM-23`) | Alt+gauche contre Alt+droit | **Alt+clic** (gauche) dans les deux, comme le veut PINS.md ; Blade garde Alt+droit comme alias |
| 5.2 Prolonger un bout jusqu'à un clic | Un bout sélectionné seul, Ctrl+clic hors des courbes (`KEYS-ADD` 1a ; `PIN-UC4` 3a) | Un bout sélectionné, Ctrl+clic n'importe où (`UC-DOM-14`) | aucun | — |
| 5.3 Commencer une courbe par clics | **(#414)** Rien de sélectionné, Ctrl+clic : un point seul, une courbe à extruder (`PIN-UC4` 1a) | Rien de sélectionné, Ctrl+clic : un point jaune *en attente*, non enregistré ; un second Ctrl+clic fait une courbe de 2 points (`UC-DOM-14`) | Un vrai point contre un point en attente | Celui d'openclare (et de Blender) : le premier clic crée le point (`INC-14`) |
| 5.4 Extruder : Ctrl+clic OU E | Ctrl+clic : un bout sélectionné seul ; **(#414)** Ctrl+clic OU E sur un point intérieur : une nouvelle courbe depuis lui, son premier point épinglé (`PIN-UC4` 3b). E : un bout seul ; Échap garde le nouveau point ; deux pas d'annulation (`KEYS-EXTRUDE`) | E : chaque point sélectionné ; depuis un point intérieur, une nouvelle courbe de 2 points épinglée en X ; Échap les laisse empilés ; le pas s'appelle « Move » (`UC-DOM-17`, `INC-11`) ; Ctrl+clic ne fait pas de branche | Ctrl+clic et E diffèrent ; un point contre plusieurs ; Échap | Règle de Marc, un seul cas (DOM-13) : Ctrl+clic OU E extrudent comme dans Blender, sur chaque point sélectionné ; depuis un point intérieur la nouvelle courbe est épinglée à lui, depuis un bout la courbe se prolonge ; le clic ne s'accroche jamais à une autre courbe ; Échap retire ce qui a été créé ; un seul pas « Extrude » |
| 5.5 Ctrl+glisser | Rien | Un rectangle qui désélectionne (`UC-DOM-08` 1b) ; un Ctrl+clic tremblé en devient un (`INC-06`) | — | Ctrl+glisser reste le lasso qui retire de 4.5, seulement après un seuil de glisser, dans les deux |
| 5.6 Supprimer des points : X OU Suppr OU un clic dans Delete Point | X ou Suppr, aussitôt ; une courbe sous deux points part (`KEYS-DELETE`). Delete Point : clic ; prévient si la courbe garderait moins de deux points (`CURVES-DELETE-POINT`) | X ou Suppr, pareil ; une courbe fermée laissée à deux points s'ouvre (`UC-DOM-20`). Delete Point : allume en rouge, supprime à l'appui, en silence (`UC-DOM-26`) | Appui ; message | Un seul cas (DOM-15) : X sans menu (celui de Blender n'offrirait ici que *Vertices*), au relâché, avec le message d'openclare |
| 5.7 Fermer une courbe, en joindre deux | **(#414)** F : les deux bouts d'une courbe la ferment ; un point de chacune de deux courbes : une courbe se prolonge d'un nouveau point sur l'autre, épinglé à lui ; rien n'est fusionné ni déplacé (`PIN-UC3`) | F, Make Segment : deux bouts de deux courbes n'en font qu'une ; Alt C bascule fermé/ouvert (`UC-DOM-18`, `UC-DOM-19`) | Deux courbes : prolonger et épingler contre fusionner ; Alt C | Le F d'openclare dans les deux (les courbes restent deux, tenues par un pin) ; fermer : F OU Alt C, un seul cas (DOM-14) |

## 6. Les pins

C'est là que les deux projets diffèrent le plus : openclare épingle **des points à des points**, Blade
épingle aussi **un bout à une ligne**.

| Intention | openclare **(#414)** | Blade | Écart | Proposition |
|---|---|---|---|---|
| 6.1 Prendre l'outil d'épingle | Bouton Pin dans la colonne (`PIN-UC1`) | Pin dans la barre d'outils, ou Ctrl P (`UC-DOM-27`) | Ctrl P | Ctrl P épingle aussitôt les points sélectionnés, comme F (`INC-17` de Blade), pas un changement d'outil |
| 6.2 Ce qu'est un pin | Deux points ou plus tenus en un seul endroit, jamais deux d'une même courbe (R1) ; un point et une courbe : un point est posé sur la courbe, puis les deux points épinglés (R2) | Pin X : deux points tenus ensemble. Pin T : un bout repose sur un segment à un paramètre et glisse le long (`pin.rs`) | Pas de pin T dans openclare ; pas de pin à n points dans Blade | La règle de Marc (PINS.md R2) dans les deux : des points seulement, n points ; le T de Blade devient un point posé sur la courbe et épinglé. Savoir si un bout doit glisser le long d'une courbe reste ouvert |
| 6.3 Épingler en glissant un point | Glisser sur un point d'une autre courbe (pin) ou sur une courbe (point posé là, pin) ; un bout sur un bout **fusionne** (R3) (`PIN-UC1`) | Glisser sur un point (X) ou une ligne (T) ; un bout sur un bout donne un pin X (`UC-DOM-28`) | Bout sur bout : fusion contre pin | La fusion d'openclare (R3) : deux bouts pris seuls sont une courbe que l'utilisateur voulait |
| 6.4 Épingler au lasso | P en mode clavier, ou un glisser depuis le vide dans Pin ; prend chaque point dedans et les courbes qui le traversent ; tout épinglé à leur milieu ; deux bouts seuls fusionnent (`PIN-UC2`) | Glisser depuis le vide dans Pin ; exactement deux points, un point et une ligne, ou des croisements ; sinon refusé avec un message (`UC-DOM-29`) | n points contre 2 ; touche P | Le lasso à n points et la touche P d'openclare dans les deux ; le message de refus de Blade pour ce qui ne peut pas s'épingler |
| 6.5 Épingler à un croisement | Un lasso autour (`PIN-UC2` 4a ; `PIN-UC9`) | Ctrl+clic dessus, ou un lasso (`UC-DOM-16`, `UC-DOM-29`) | Ctrl+clic | **Alt+clic** sur un croisement l'épingle, dans les deux ; Ctrl+clic ne s'accroche jamais à une autre courbe (règle de Marc : Ctrl+clic est celui de Blender) |
| 6.6 Joindre la sélection | F : un nouveau point sur l'autre point, épinglé à lui ; plus de deux points : épinglés comme le ferait un lasso (`PIN-UC3`) | F joint ou ferme des bouts seulement, sans pin (`UC-DOM-18`) | F épingle dans openclare | Le F d'openclare dans les deux |
| 6.7 Désépingler | Alt P sur les points sélectionnés (`PIN-UC6`) | Alt P, aussi Y ; outil Unpin, clic (`UC-DOM-30`, `UC-DOM-31`) | Y ; outil Unpin | Alt P dans les deux ; retirer Y (Split dans Blender, `INC-17`) ; l'outil Unpin dans les deux |
| 6.8 Les croisements qu'aucun pin ne tient | Montrés en point pâle, un *pin mou*, rendu dur par un lasso (`PIN-UC9`) | Pas montrés | — | Le pin mou d'openclare dans les deux |
| 6.9 Glisser un point épinglé | Les autres points de son pin suivent (`PIN-UC8`) | Pareil ; un bout en T glisse avec sa courbe (`UC-DOM-10`, `R5`) | aucun | — |
| 6.10 Le dessin d'un pin | PINS.md ne le dit pas | Point rose, caché quand il est sélectionné (`INC-28`) | — | Un anneau dans les deux, gardé sur un point sélectionné |

## 7. Le maillage change, annuler, retours

| Intention | openclare | Blade | Écart | Proposition |
|---|---|---|---|---|
| 7.1 Les courbes suivent une sculpture ou une édition | Mêmes faces : elles bougent avec leur triangle ; sinon l'endroit le plus proche, perdues au-delà de 2 % de la taille (`CURVES-FOLLOW`) | Même règle (`UC-DOM-33`) | openclare ne dit les pertes que dans la console | Celui de Blade : dire combien de points sont perdus, dans la barre d'état |
| 7.2 Annuler | L'annulation de Blender, un pas par geste ; la sélection n'est pas un pas | Pas nommés, sélection comprise (« Select ») (`UC-DOM-32`) | La sélection dans l'annulation | Suivre Blender : la sélection est un pas d'annulation en Edit Mode, donc dans openclare aussi là où Blender le permet |
| 7.3 Annuler un geste | Échap ou bouton droit dans chaque glisser (tableau des touches du §4) | Échap et bouton droit dans la plupart ; le rectangle sur Échap seulement (`INC-01`) | Blade inégal | Échap et bouton droit partout |
| 7.4 Les indications pendant un geste | Texte d'en-tête dans chaque geste (Draw, Ring, G, rayon…) | Barre d'état pour G/R/S et le glisser de poignée seulement (`INC-02`) | — | Chaque geste montre ses touches, dans la barre d'état |
| 7.5 Ce que ferait un clic | Chaque mode entoure la cible et écrit son mot (« Edit », « Slide », « Delete ») à côté de la souris | Allumé dans certains outils seulement (`INC-08`) | — | L'anneau et le mot d'openclare dans les deux |
| 7.6 Un geste qui ne fait rien | La plupart préviennent avec une raison | Certains silencieux (`INC-04`) | — | Toujours dire pourquoi |
| 7.7 La portée d'une prise | 12 px pour les points et les lignes, 15 px pour supprimer et les bouts | 12 px partout (`PICK`) | 15 contre 12 | Une seule portée, 12 px |

## 8. Par quoi commencer

1. Les mêmes touches pour le même acte : Alt+clic insère un point et épingle un croisement (5.1, 6.5),
   Ctrl+clic extrude comme dans Blender, épinglé à sa source seulement depuis un point intérieur (5.3, 5.4), Ctrl P épingle la sélection (6.1), Y
   libéré (6.7).
2. Un seul modèle de pins, celui de PINS.md : des points seulement, deux ou plus, fusion de deux bouts
   (6.2 à 6.4).
3. openclare : les touches des courbes dans tout outil (2.5), un seul défaut *Edit Curve* (2.2), V et le
   glisser sur la sélection (4.7, 4.12).
4. Blade : le trait d'openclare (corde, effacement en arrière, anneau de fermeture, reprise d'un bout,
   accroches, pins en dessinant : 3.1 à 3.6).
5. Les deux : Échap et bouton droit annulent tout, chaque geste dit ses touches et pourquoi il n'a rien
   fait (7.3 à 7.6).

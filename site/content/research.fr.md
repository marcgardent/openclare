# Recherche

<p class="subtitle">Ce travail est né d'un projet de programmation, openclare, un remailleur en quads libre, et il est devenu une recherche quand l'ingénierie seule ne suffisait plus à dire quels résultats pouvaient être garantis et quels calculs pouvaient être épargnés.</p>

## La méthode

L'auteur de ce travail vient du génie logiciel, et il n'a pas changé d'habitudes en passant à la recherche : un énoncé s'y traite comme du code, qu'on écrit, qu'on teste et qu'on essaie de casser avant d'y croire. Chacune des cinq étapes ci-dessous reprend une pratique de ce métier, et une intégration continue les rejoue toutes à chaque changement.

<div class="method-grid">
<section class="rule"><p class="rule-step">Étape 1</p><h3>Lean d'abord</h3><p><b>Pourquoi</b> Le code formel est la seule source de vérité ; la prose ne fait que l'expliquer.</p><p><b>Comment</b> Chaque énoncé est écrit et démontré en Lean 4 avec Mathlib, avec les trois seuls axiomes standard de Lean et sans preuve laissée ouverte.</p><p class="origin"><b>Du génie logiciel</b> La source fait foi, la documentation la suit.</p></section>
<section class="rule"><p class="rule-step">Étape 2</p><h3>Cas d'école et cas limites</h3><p><b>Pourquoi</b> Un énoncé doit tenir là où l'on connaît la réponse, et à ses bornes.</p><p><b>Comment</b> Des exemples à réponse connue, comme le cube et la sphère, et des cas dégénérés, vérifiés par calcul dans Lean même.</p><p class="origin"><b>Du génie logiciel</b> Les tests unitaires.</p></section>
<section class="rule"><p class="rule-step">Étape 3</p><h3>Tests aléatoires</h3><p><b>Pourquoi</b> Le hasard trouve les cas qu'on n'a pas imaginés.</p><p><b>Comment</b> Des T-meshes tirés au hasard, construits sans le moteur, confrontés aux définitions de Lean énoncé par énoncé.</p><p class="origin"><b>Du génie logiciel</b> Les tests de propriétés (<em>property-based testing</em>).</p></section>
<section class="rule"><p class="rule-step">Étape 4</p><h3>Criblage</h3><p><b>Pourquoi</b> Un test qui ne peut pas échouer est aveugle, et un théorème qui ne contraint rien ne prouve rien.</p><p><b>Comment</b> On altère une définition : le théorème qui la certifie doit casser. On retire une hypothèse : la preuve doit casser, sinon l'hypothèse était superflue.</p><p class="origin"><b>Du génie logiciel</b> Les tests de mutation.</p></section>
<section class="rule"><p class="rule-step">Étape 5</p><h3>La prose</h3><p><b>Pourquoi</b> L'article est une interface : il rend la preuve lisible, il n'ajoute rien.</p><p><b>Comment</b> Chaque énoncé de l'article est écrit depuis sa source Lean et renvoie au théorème qui le porte.</p><p class="origin"><b>Du génie logiciel</b> La documentation tirée du code.</p></section>
<section class="rule"><p class="rule-step">À chaque changement</p><h3>Intégration continue</h3><p><b>Pourquoi</b> L'infrastructure remplace la confiance : une régression se voit tout de suite, sans qu'on la cherche.</p><p><b>Comment</b> Chaque changement reconstruit les preuves sur une version figée de Mathlib et relance les tests ; une étape qui casse bloque la fusion.</p><p class="origin"><b>Du génie logiciel</b> L'intégration continue.</p></section>
</div>

## Les articles

Les deux brouillons nés de ce travail, *Closing Edge Loops at Quantization Time* (appliqué) et *Turns of a T-Mesh* (théorie), ont été retirés le 16 décembre 2026. Ils seront réécrits à partir des sources Lean, comme le veut l'étape 5. D'ici là, les résultats sont dans les [preuves Lean](../../docs/research/turns-of-a-t-mesh/lean/README.md) et dans les [expériences](../../docs/research/README.md) qui les mesurent sur le moteur.

## Assistance par IA

Les preuves, les expériences et le logiciel ont été faits par un auteur humain travaillant avec des systèmes d'IA, qui n'en sont pas auteurs. Suivant la pratique recommandée par l'ACM et par Nature, cette section dit comment le travail s'est partagé.

**L'auteur humain a fait de sa méthode un processus de doute.** Une IA écrit vite et avec assurance, y compris ce qui est faux. Plutôt que de croire le texte, l'auteur a exigé que chaque énoncé passe les cinq étapes de [la méthode](#la-méthode) : écrit en Lean, essayé sur des cas connus puis au hasard, attaqué par criblage, et seulement ensuite raconté en prose. Il a aussi choisi le problème et ses buts : des boucles d'arêtes qui se ferment en anneaux, la sphère en quads aux huit pôles d'un cube comme cible et, en artiste, peu de sommets singuliers plutôt que des quads parfaitement carrés. Il a fixé l'ordre du travail, décidé quels résultats poursuivre et quels changements fusionner dans le moteur, et jugé les résultats sur les mesures, les images et les brouillons.

**Les systèmes d'IA**, Claude Opus 5.5 et Claude Fable 5.1 (Anthropic), utilisés via Claude Code avec plusieurs sous-agents en parallèle, ont fait le reste : les changements du moteur et les scripts d'expérience, les expériences et le banc, les calculs exacts, la recherche bibliographique, les énoncés et les preuves, la formalisation en Lean et les brouillons du texte.

**Ce qui a été vérifié, et comment.** Les cœurs algébriques sont vérifiés par machine en Lean, avec les seuls axiomes standard de Lean. Les hypothèses topologiques que Lean prend pour acquises, et les preuves données seulement sur papier, ont été vérifiées par des agents d'IA qui les ont relues et testées sur les données, pas par un expert humain. Chaque chiffre mesuré peut être reproduit à partir des scripts des expériences. Rien ici n'a été relu par des pairs ; des erreurs restent possibles, et l'auteur, qui le publie, est responsable de son contenu.

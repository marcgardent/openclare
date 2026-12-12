# Des courbes aux patchs

*[English version](PATCHES.md)*

<p class="subtitle">Les courbes dessinées sur le maillage découpent sa surface en régions. openclare trouve ces régions, garde celles que le dessin ferme et remplit chacune de quads. Cette page explique comment un réseau de frontières devient des patchs cohérents. Elle décrit le code au commit <code>f29bf40</code>, plus une règle nouvelle, pas encore codée : celle des régions à plusieurs bords. Le modèle des courbes est dans le <a href="DOM.fr.md">DOM</a> (1.3.1).</p>

> **Patch** : une région de la surface fermée par les courbes, d'un seul morceau, sans trou et assez petite pour être remplie d'une grille de quads. Un **anneau** est la région entre deux boucles : un patch percé d'un trou.

<figure class="plate">
<!-- figure:concentric -->
<svg viewBox="0 0 610 378" font-size="13" role="img" aria-label="Deux boucles concentriques : aujourd'hui la grande boucle est lue comme un disque plein par-dessus la petite ; avec la règle, un disque et un anneau">
<text x="20" y="18" style="font-weight:700">aujourd'hui</text>
<path d="M272.0,170.0L271.8,162.7L271.0,155.4L269.8,148.1L268.2,141.0L266.1,134.0L263.5,127.1L260.4,120.5L257.0,114.0L253.1,107.8L248.9,101.8L244.2,96.2L239.2,90.8L233.8,85.8L228.2,81.1L222.2,76.9L216.0,73.0L209.5,69.6L202.9,66.5L196.0,63.9L189.0,61.8L181.9,60.2L174.6,59.0L167.3,58.2L160.0,58.0L152.7,58.2L145.4,59.0L138.1,60.2L131.0,61.8L124.0,63.9L117.1,66.5L110.5,69.6L104.0,73.0L97.8,76.9L91.8,81.1L86.2,85.8L80.8,90.8L75.8,96.2L71.1,101.8L66.9,107.8L63.0,114.0L59.6,120.5L56.5,127.1L53.9,134.0L51.8,141.0L50.2,148.1L49.0,155.4L48.2,162.7L48.0,170.0L48.2,177.3L49.0,184.6L50.2,191.9L51.8,199.0L53.9,206.0L56.5,212.9L59.6,219.5L63.0,226.0L66.9,232.2L71.1,238.2L75.8,243.8L80.8,249.2L86.2,254.2L91.8,258.9L97.8,263.1L104.0,267.0L110.5,270.4L117.1,273.5L124.0,276.1L131.0,278.2L138.1,279.8L145.4,281.0L152.7,281.8L160.0,282.0L167.3,281.8L174.6,281.0L181.9,279.8L189.0,278.2L196.0,276.1L202.9,273.5L209.5,270.4L216.0,267.0L222.2,263.1L228.2,258.9L233.8,254.2L239.2,249.2L244.2,243.8L248.9,238.2L253.1,232.2L257.0,226.0L260.4,219.5L263.5,212.9L266.1,206.0L268.2,199.0L269.8,191.9L271.0,184.6L271.8,177.3Z" fill-rule="evenodd" style="fill:var(--a)" fill-opacity=".2"/>
<path d="M202.0,170.0L201.6,164.5L200.6,159.1L198.8,153.9L196.4,149.0L193.3,144.4L189.7,140.3L185.6,136.7L181.0,133.6L176.1,131.2L170.9,129.4L165.5,128.4L160.0,128.0L154.5,128.4L149.1,129.4L143.9,131.2L139.0,133.6L134.4,136.7L130.3,140.3L126.7,144.4L123.6,149.0L121.2,153.9L119.4,159.1L118.4,164.5L118.0,170.0L118.4,175.5L119.4,180.9L121.2,186.1L123.6,191.0L126.7,195.6L130.3,199.7L134.4,203.3L139.0,206.4L143.9,208.8L149.1,210.6L154.5,211.6L160.0,212.0L165.5,211.6L170.9,210.6L176.1,208.8L181.0,206.4L185.6,203.3L189.7,199.7L193.3,195.6L196.4,191.0L198.8,186.1L200.6,180.9L201.6,175.5Z" fill-rule="evenodd" style="fill:var(--b)" fill-opacity=".35"/>
<path d="M202.0,170.0L201.6,164.5L200.6,159.1L198.8,153.9L196.4,149.0L193.3,144.4L189.7,140.3L185.6,136.7L181.0,133.6L176.1,131.2L170.9,129.4L165.5,128.4L160.0,128.0L154.5,128.4L149.1,129.4L143.9,131.2L139.0,133.6L134.4,136.7L130.3,140.3L126.7,144.4L123.6,149.0L121.2,153.9L119.4,159.1L118.4,164.5L118.0,170.0L118.4,175.5L119.4,180.9L121.2,186.1L123.6,191.0L126.7,195.6L130.3,199.7L134.4,203.3L139.0,206.4L143.9,208.8L149.1,210.6L154.5,211.6L160.0,212.0L165.5,211.6L170.9,210.6L176.1,208.8L181.0,206.4L185.6,203.3L189.7,199.7L193.3,195.6L196.4,191.0L198.8,186.1L200.6,180.9L201.6,175.5Z" fill="none" style="stroke:var(--a)" stroke-width="7" stroke-opacity=".35"/>
<path d="M202.0,170.0L201.6,164.5L200.6,159.1L198.8,153.9L196.4,149.0L193.3,144.4L189.7,140.3L185.6,136.7L181.0,133.6L176.1,131.2L170.9,129.4L165.5,128.4L160.0,128.0L154.5,128.4L149.1,129.4L143.9,131.2L139.0,133.6L134.4,136.7L130.3,140.3L126.7,144.4L123.6,149.0L121.2,153.9L119.4,159.1L118.4,164.5L118.0,170.0L118.4,175.5L119.4,180.9L121.2,186.1L123.6,191.0L126.7,195.6L130.3,199.7L134.4,203.3L139.0,206.4L143.9,208.8L149.1,210.6L154.5,211.6L160.0,212.0L165.5,211.6L170.9,210.6L176.1,208.8L181.0,206.4L185.6,203.3L189.7,199.7L193.3,195.6L196.4,191.0L198.8,186.1L200.6,180.9L201.6,175.5Z" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M272.0,170.0L271.8,162.7L271.0,155.4L269.8,148.1L268.2,141.0L266.1,134.0L263.5,127.1L260.4,120.5L257.0,114.0L253.1,107.8L248.9,101.8L244.2,96.2L239.2,90.8L233.8,85.8L228.2,81.1L222.2,76.9L216.0,73.0L209.5,69.6L202.9,66.5L196.0,63.9L189.0,61.8L181.9,60.2L174.6,59.0L167.3,58.2L160.0,58.0L152.7,58.2L145.4,59.0L138.1,60.2L131.0,61.8L124.0,63.9L117.1,66.5L110.5,69.6L104.0,73.0L97.8,76.9L91.8,81.1L86.2,85.8L80.8,90.8L75.8,96.2L71.1,101.8L66.9,107.8L63.0,114.0L59.6,120.5L56.5,127.1L53.9,134.0L51.8,141.0L50.2,148.1L49.0,155.4L48.2,162.7L48.0,170.0L48.2,177.3L49.0,184.6L50.2,191.9L51.8,199.0L53.9,206.0L56.5,212.9L59.6,219.5L63.0,226.0L66.9,232.2L71.1,238.2L75.8,243.8L80.8,249.2L86.2,254.2L91.8,258.9L97.8,263.1L104.0,267.0L110.5,270.4L117.1,273.5L124.0,276.1L131.0,278.2L138.1,279.8L145.4,281.0L152.7,281.8L160.0,282.0L167.3,281.8L174.6,281.0L181.9,279.8L189.0,278.2L196.0,276.1L202.9,273.5L209.5,270.4L216.0,267.0L222.2,263.1L228.2,258.9L233.8,254.2L239.2,249.2L244.2,243.8L248.9,238.2L253.1,232.2L257.0,226.0L260.4,219.5L263.5,212.9L266.1,206.0L268.2,199.0L269.8,191.9L271.0,184.6L271.8,177.3Z" fill="none" stroke="currentColor" stroke-width="2.5"/>
<text x="160.0" y="242.2" text-anchor="middle">couvert deux fois</text>
<text x="310" y="18" style="font-weight:700">avec la règle</text>
<path d="M562.0,170.0L561.8,162.7L561.0,155.4L559.8,148.1L558.2,141.0L556.1,134.0L553.5,127.1L550.4,120.5L547.0,114.0L543.1,107.8L538.9,101.8L534.2,96.2L529.2,90.8L523.8,85.8L518.2,81.1L512.2,76.9L506.0,73.0L499.5,69.6L492.9,66.5L486.0,63.9L479.0,61.8L471.9,60.2L464.6,59.0L457.3,58.2L450.0,58.0L442.7,58.2L435.4,59.0L428.1,60.2L421.0,61.8L414.0,63.9L407.1,66.5L400.5,69.6L394.0,73.0L387.8,76.9L381.8,81.1L376.2,85.8L370.8,90.8L365.8,96.2L361.1,101.8L356.9,107.8L353.0,114.0L349.6,120.5L346.5,127.1L343.9,134.0L341.8,141.0L340.2,148.1L339.0,155.4L338.2,162.7L338.0,170.0L338.2,177.3L339.0,184.6L340.2,191.9L341.8,199.0L343.9,206.0L346.5,212.9L349.6,219.5L353.0,226.0L356.9,232.2L361.1,238.2L365.8,243.8L370.8,249.2L376.2,254.2L381.8,258.9L387.8,263.1L394.0,267.0L400.5,270.4L407.1,273.5L414.0,276.1L421.0,278.2L428.1,279.8L435.4,281.0L442.7,281.8L450.0,282.0L457.3,281.8L464.6,281.0L471.9,279.8L479.0,278.2L486.0,276.1L492.9,273.5L499.5,270.4L506.0,267.0L512.2,263.1L518.2,258.9L523.8,254.2L529.2,249.2L534.2,243.8L538.9,238.2L543.1,232.2L547.0,226.0L550.4,219.5L553.5,212.9L556.1,206.0L558.2,199.0L559.8,191.9L561.0,184.6L561.8,177.3ZM492.0,170.0L491.6,164.5L490.6,159.1L488.8,153.9L486.4,149.0L483.3,144.4L479.7,140.3L475.6,136.7L471.0,133.6L466.1,131.2L460.9,129.4L455.5,128.4L450.0,128.0L444.5,128.4L439.1,129.4L433.9,131.2L429.0,133.6L424.4,136.7L420.3,140.3L416.7,144.4L413.6,149.0L411.2,153.9L409.4,159.1L408.4,164.5L408.0,170.0L408.4,175.5L409.4,180.9L411.2,186.1L413.6,191.0L416.7,195.6L420.3,199.7L424.4,203.3L429.0,206.4L433.9,208.8L439.1,210.6L444.5,211.6L450.0,212.0L455.5,211.6L460.9,210.6L466.1,208.8L471.0,206.4L475.6,203.3L479.7,199.7L483.3,195.6L486.4,191.0L488.8,186.1L490.6,180.9L491.6,175.5Z" fill-rule="evenodd" style="fill:var(--c)" fill-opacity=".3"/>
<path d="M492.0,170.0L491.6,164.5L490.6,159.1L488.8,153.9L486.4,149.0L483.3,144.4L479.7,140.3L475.6,136.7L471.0,133.6L466.1,131.2L460.9,129.4L455.5,128.4L450.0,128.0L444.5,128.4L439.1,129.4L433.9,131.2L429.0,133.6L424.4,136.7L420.3,140.3L416.7,144.4L413.6,149.0L411.2,153.9L409.4,159.1L408.4,164.5L408.0,170.0L408.4,175.5L409.4,180.9L411.2,186.1L413.6,191.0L416.7,195.6L420.3,199.7L424.4,203.3L429.0,206.4L433.9,208.8L439.1,210.6L444.5,211.6L450.0,212.0L455.5,211.6L460.9,210.6L466.1,208.8L471.0,206.4L475.6,203.3L479.7,199.7L483.3,195.6L486.4,191.0L488.8,186.1L490.6,180.9L491.6,175.5Z" fill-rule="evenodd" style="fill:var(--b)" fill-opacity=".35"/>
<path d="M492.0,170.0L491.6,164.5L490.6,159.1L488.8,153.9L486.4,149.0L483.3,144.4L479.7,140.3L475.6,136.7L471.0,133.6L466.1,131.2L460.9,129.4L455.5,128.4L450.0,128.0L444.5,128.4L439.1,129.4L433.9,131.2L429.0,133.6L424.4,136.7L420.3,140.3L416.7,144.4L413.6,149.0L411.2,153.9L409.4,159.1L408.4,164.5L408.0,170.0L408.4,175.5L409.4,180.9L411.2,186.1L413.6,191.0L416.7,195.6L420.3,199.7L424.4,203.3L429.0,206.4L433.9,208.8L439.1,210.6L444.5,211.6L450.0,212.0L455.5,211.6L460.9,210.6L466.1,208.8L471.0,206.4L475.6,203.3L479.7,199.7L483.3,195.6L486.4,191.0L488.8,186.1L490.6,180.9L491.6,175.5Z" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M562.0,170.0L561.8,162.7L561.0,155.4L559.8,148.1L558.2,141.0L556.1,134.0L553.5,127.1L550.4,120.5L547.0,114.0L543.1,107.8L538.9,101.8L534.2,96.2L529.2,90.8L523.8,85.8L518.2,81.1L512.2,76.9L506.0,73.0L499.5,69.6L492.9,66.5L486.0,63.9L479.0,61.8L471.9,60.2L464.6,59.0L457.3,58.2L450.0,58.0L442.7,58.2L435.4,59.0L428.1,60.2L421.0,61.8L414.0,63.9L407.1,66.5L400.5,69.6L394.0,73.0L387.8,76.9L381.8,81.1L376.2,85.8L370.8,90.8L365.8,96.2L361.1,101.8L356.9,107.8L353.0,114.0L349.6,120.5L346.5,127.1L343.9,134.0L341.8,141.0L340.2,148.1L339.0,155.4L338.2,162.7L338.0,170.0L338.2,177.3L339.0,184.6L340.2,191.9L341.8,199.0L343.9,206.0L346.5,212.9L349.6,219.5L353.0,226.0L356.9,232.2L361.1,238.2L365.8,243.8L370.8,249.2L376.2,254.2L381.8,258.9L387.8,263.1L394.0,267.0L400.5,270.4L407.1,273.5L414.0,276.1L421.0,278.2L428.1,279.8L435.4,281.0L442.7,281.8L450.0,282.0L457.3,281.8L464.6,281.0L471.9,279.8L479.0,278.2L486.0,276.1L492.9,273.5L499.5,270.4L506.0,267.0L512.2,263.1L518.2,258.9L523.8,254.2L529.2,249.2L534.2,243.8L538.9,238.2L543.1,232.2L547.0,226.0L550.4,219.5L553.5,212.9L556.1,206.0L558.2,199.0L559.8,191.9L561.0,184.6L561.8,177.3Z" fill="none" stroke="currentColor" stroke-width="2.5"/>
<text x="450.0" y="175.0" text-anchor="middle">disque</text>
<text x="450.0" y="253.4" text-anchor="middle">anneau</text>
<rect x="26.0" y="318.0" width="16" height="14" style="fill:var(--a)" fill-opacity=".45"/>
<text x="50.0" y="330.0">le grand disque, pris en entier</text>
<rect x="311.8" y="318.0" width="16" height="14" style="fill:var(--b)" fill-opacity=".45"/>
<text x="335.8" y="330.0">le petit disque</text>
<rect x="26.0" y="342.0" width="16" height="14" style="fill:var(--c)" fill-opacity=".45"/>
<text x="50.0" y="354.0">l'anneau entre les boucles</text>
</svg>
<!-- /figure:concentric -->
<figcaption>Deux boucles concentriques, de rayons 0,3 et 0,8. Aujourd'hui, chaque bord fermé est lu seul. La grande boucle croit fermer un disque plein et le remplit par-dessus la petite. Mesuré sur le moteur avec des quads de 0,1, la petite boucle reçoit 25 quads de son propre patch, plus 16 quads du grand disque. Avec la règle, les deux bords qui entourent l'espace entre les boucles forment une seule région : un anneau.</figcaption>
</figure>

Le passage se fait en cinq étapes : couper les courbes en graphe, faire le tour des bords, réunir les bords d'une même région, juger chaque région, puis compter et remplir. Les étapes 1, 2 et 5 existent déjà. L'étape 3 est la règle nouvelle, et l'étape 4 change pour la suivre.

## 1. Couper les courbes en graphe

Les courbes arrivent posées sur la surface en petits pas. Elles sont coupées en **nœuds** ([Graph::build()](https://github.com/marcgardent/openclare/blob/f29bf40bf24d259098d055053f4cc389adff0cef/crates/openclare/src/patches/graph.rs#L186-L239)) :

- un **croisement** de deux courbes ;
- un **T**, quand le bout d'une courbe s'arrête à moins de 0,15 *h* d'une autre ;
- un **coin**, quand une courbe tourne de plus de 40° en un point.

*h* est la taille de quad demandée. Deux nœuds à moins de 0,1 *h* l'un de l'autre n'en font qu'un, et une boucle sans nœud en reçoit un à son premier point. Les morceaux de courbe entre deux nœuds sont les **arêtes** du graphe. Une arête qui finit sur un bout libre ne ferme rien : elle est retirée, et on recommence jusqu'à ce qu'il n'en reste plus ([prune()](https://github.com/marcgardent/openclare/blob/f29bf40bf24d259098d055053f4cc389adff0cef/crates/openclare/src/patches/graph.rs#L242-L257)).

<figure class="plate">
<!-- figure:graph -->
<svg viewBox="0 0 415 422" font-size="13" role="img" aria-label="Un cadre traversé par un trait, une tige qui s'arrête dessus et un bout libre : les nœuds et les arêtes">
<text x="20" y="18" style="font-weight:700">le graphe d'un dessin</text>
<path d="M177.5,307.5L177.5,300.0L177.5,292.5L177.5,285.0L177.5,277.5L177.5,270.0L177.5,262.5L177.5,262.5" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="4 4" opacity=".5"/>
<path d="M177.5,97.5L177.5,97.5L177.5,90.0L177.5,82.5L177.5,75.0L177.5,67.5L177.5,60.0L177.5,52.5" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="4 4" opacity=".5"/>
<path d="M177.5,180.0L177.5,180.0" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="4 4" opacity=".5"/>
<path d="M342.5,180.0L342.5,180.0" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="4 4" opacity=".5"/>
<path d="M260.0,262.5L260.0,262.5" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="4 4" opacity=".5"/>
<path d="M260.0,262.5L260.0,262.5L260.0,270.0L260.0,277.5L260.0,285.0L260.0,292.5L260.0,300.0L260.0,307.5" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="4 4" opacity=".5"/>
<path d="M72.5,262.5L80.0,262.5L87.5,262.5L95.0,262.5L102.5,262.5L110.0,262.5L117.5,262.5L125.0,262.5L132.5,262.5L140.0,262.5L147.5,262.5L155.0,262.5L162.5,262.5L170.0,262.5L177.5,262.5" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M177.5,262.5L185.0,262.5L192.5,262.5L200.0,262.5L207.5,262.5L215.0,262.5L222.5,262.5L230.0,262.5L237.5,262.5L245.0,262.5L252.5,262.5L260.0,262.5" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M260.0,262.5L267.5,262.5L275.0,262.5L282.5,262.5L290.0,262.5L297.5,262.5L305.0,262.5L312.5,262.5L320.0,262.5L327.5,262.5L335.0,262.5L342.5,262.5" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M342.5,262.5L342.5,255.0L342.5,247.5L342.5,240.0L342.5,232.5L342.5,225.0L342.5,217.5L342.5,210.0L342.5,202.5L342.5,195.0L342.5,187.5L342.5,180.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M342.5,180.0L342.5,172.5L342.5,165.0L342.5,157.5L342.5,150.0L342.5,142.5L342.5,135.0L342.5,127.5L342.5,120.0L342.5,112.5L342.5,105.0L342.5,97.5" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M342.5,97.5L335.0,97.5L327.5,97.5L320.0,97.5L312.5,97.5L305.0,97.5L297.5,97.5L290.0,97.5L282.5,97.5L275.0,97.5L267.5,97.5L260.0,97.5L252.5,97.5L245.0,97.5L237.5,97.5L230.0,97.5L222.5,97.5L215.0,97.5L207.5,97.5L200.0,97.5L192.5,97.5L185.0,97.5L177.5,97.5" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M177.5,97.5L170.0,97.5L162.5,97.5L155.0,97.5L147.5,97.5L140.0,97.5L132.5,97.5L125.0,97.5L117.5,97.5L110.0,97.5L102.5,97.5L95.0,97.5L87.5,97.5L80.0,97.5L72.5,97.5" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M72.5,97.5L72.5,105.0L72.5,112.5L72.5,120.0L72.5,127.5L72.5,135.0L72.5,142.5L72.5,150.0L72.5,157.5L72.5,165.0L72.5,172.5L72.5,180.0L72.5,187.5L72.5,195.0L72.5,202.5L72.5,210.0L72.5,217.5L72.5,225.0L72.5,232.5L72.5,240.0L72.5,247.5L72.5,255.0L72.5,262.5" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M177.5,262.5L177.5,255.0L177.5,247.5L177.5,240.0L177.5,232.5L177.5,225.0L177.5,217.5L177.5,210.0L177.5,202.5L177.5,195.0L177.5,187.5L177.5,180.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M177.5,180.0L177.5,172.5L177.5,165.0L177.5,157.5L177.5,150.0L177.5,142.5L177.5,135.0L177.5,127.5L177.5,120.0L177.5,112.5L177.5,105.0L177.5,97.5" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M177.5,180.0L185.0,180.0L192.5,180.0L200.0,180.0L207.5,180.0L215.0,180.0L222.5,180.0L230.0,180.0L237.5,180.0L245.0,180.0L252.5,180.0L260.0,180.0L267.5,180.0L275.0,180.0L282.5,180.0L290.0,180.0L297.5,180.0L305.0,180.0L312.5,180.0L320.0,180.0L327.5,180.0L335.0,180.0L342.5,180.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="177.5" cy="262.5" r="6" style="fill:var(--c)"/>
<circle cx="260.0" cy="262.5" r="6" style="fill:var(--b)"/>
<circle cx="342.5" cy="180.0" r="6" style="fill:var(--b)"/>
<circle cx="177.5" cy="97.5" r="6" style="fill:var(--c)"/>
<circle cx="177.5" cy="180.0" r="6" style="fill:var(--b)"/>
<circle cx="72.5" cy="262.5" r="6" style="fill:var(--a)"/>
<circle cx="342.5" cy="262.5" r="6" style="fill:var(--a)"/>
<circle cx="342.5" cy="97.5" r="6" style="fill:var(--a)"/>
<circle cx="72.5" cy="97.5" r="6" style="fill:var(--a)"/>
<circle cx="33.0" cy="346.0" r="5" style="fill:var(--c)"/>
<text x="50.0" y="350.0">croisement</text>
<circle cx="33.0" cy="370.0" r="5" style="fill:var(--b)"/>
<text x="50.0" y="374.0">T : un bout s'arrête sur une courbe</text>
<circle cx="350.0" cy="370.0" r="5" style="fill:var(--a)"/>
<text x="367.0" y="374.0">coin</text>
<path d="M26.0,394.0h18" stroke="currentColor" stroke-width="2" stroke-dasharray="4 4" opacity=".5" fill="none"/>
<text x="50.0" y="398.0">ne mène nulle part : retiré</text>
</svg>
<!-- /figure:graph -->
<figcaption>Un cadre traversé par un trait, une tige qui part du trait et s'arrête sur le cadre, et un bout libre qui part du cadre. Le graphe a 9 nœuds (2 croisements, 3 T, 4 coins) et 11 arêtes. Les bouts du trait hors du cadre et le bout libre sont retirés.</figcaption>
</figure>

## 2. Faire le tour des bords

Chaque arête a deux côtés. Autour de chaque nœud, les arêtes qui en partent sont rangées dans l'ordre où elles tournent autour de la normale de la surface ([rotations()](https://github.com/marcgardent/openclare/blob/f29bf40bf24d259098d055053f4cc389adff0cef/crates/openclare/src/patches/faces.rs#L113-L131)). Un **tour de bord** suit une arête jusqu'au nœud suivant, puis repart par l'arête suivante dans le sens des aiguilles d'une montre. Il garde ainsi sa région à **gauche** et finit par revenir à son départ. Chaque côté de chaque arête est parcouru par un seul tour ([Faces::find()](https://github.com/marcgardent/openclare/blob/f29bf40bf24d259098d055053f4cc389adff0cef/crates/openclare/src/patches/faces.rs#L81-L109)).

On mesure aussi de combien un tour **tourne** : un virage à gauche compte en plus, un virage à droite en moins ([turning()](https://github.com/marcgardent/openclare/blob/f29bf40bf24d259098d055053f4cc389adff0cef/crates/openclare/src/patches/faces.rs#L166-L183)). Sur une surface plate, un tour qui entoure sa région fait un tour complet (+1). Un tour qui la laisse dehors fait un tour à l'envers (−1). Les **coins** d'un tour sont les nœuds où il tourne de plus de 40°, et ils séparent ses **côtés**.

<figure class="plate">
<!-- figure:walks -->
<svg viewBox="0 0 440 446" font-size="13" role="img" aria-label="Chaque boucle a deux côtés ; quatre tours, chacun avec sa région à gauche, et de combien chacun tourne">
<text x="20" y="18" style="font-weight:700">les quatre tours de bord de deux boucles</text>
<path d="M280.0,230.0L279.5,222.2L278.0,214.5L275.4,207.0L272.0,200.0L267.6,193.5L262.4,187.6L256.5,182.4L250.0,178.0L243.0,174.6L235.5,172.0L227.8,170.5L220.0,170.0L212.2,170.5L204.5,172.0L197.0,174.6L190.0,178.0L183.5,182.4L177.6,187.6L172.4,193.5L168.0,200.0L164.6,207.0L162.0,214.5L160.5,222.2L160.0,230.0L160.5,237.8L162.0,245.5L164.6,253.0L168.0,260.0L172.4,266.5L177.6,272.4L183.5,277.6L190.0,282.0L197.0,285.4L204.5,288.0L212.2,289.5L220.0,290.0L227.8,289.5L235.5,288.0L243.0,285.4L250.0,282.0L256.5,277.6L262.4,272.4L267.6,266.5L272.0,260.0L275.4,253.0L278.0,245.5L279.5,237.8Z" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M380.0,230.0L379.7,219.5L378.6,209.1L376.9,198.8L374.5,188.6L371.5,178.6L367.8,168.8L363.5,159.2L358.6,150.0L353.0,141.1L346.9,132.6L340.3,124.5L333.1,116.9L325.5,109.7L317.4,103.1L308.9,97.0L300.0,91.4L290.8,86.5L281.2,82.2L271.4,78.5L261.4,75.5L251.2,73.1L240.9,71.4L230.5,70.3L220.0,70.0L209.5,70.3L199.1,71.4L188.8,73.1L178.6,75.5L168.6,78.5L158.8,82.2L149.2,86.5L140.0,91.4L131.1,97.0L122.6,103.1L114.5,109.7L106.9,116.9L99.7,124.5L93.1,132.6L87.0,141.1L81.4,150.0L76.5,159.2L72.2,168.8L68.5,178.6L65.5,188.6L63.1,198.8L61.4,209.1L60.3,219.5L60.0,230.0L60.3,240.5L61.4,250.9L63.1,261.2L65.5,271.4L68.5,281.4L72.2,291.2L76.5,300.8L81.4,310.0L87.0,318.9L93.1,327.4L99.7,335.5L106.9,343.1L114.5,350.3L122.6,356.9L131.1,363.0L140.0,368.6L149.2,373.5L158.8,377.8L168.6,381.5L178.6,384.5L188.8,386.9L199.1,388.6L209.5,389.7L220.0,390.0L230.5,389.7L240.9,388.6L251.2,386.9L261.4,384.5L271.4,381.5L281.2,377.8L290.8,373.5L300.0,368.6L308.9,363.0L317.4,356.9L325.5,350.3L333.1,343.1L340.3,335.5L346.9,327.4L353.0,318.9L358.6,310.0L363.5,300.8L367.8,291.2L371.5,281.4L374.5,271.4L376.9,261.2L378.6,250.9L379.7,240.5Z" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M270.0,230.0L269.6,223.5L268.3,217.1L266.2,210.9L263.3,205.0L259.7,199.6L255.4,194.6L250.4,190.3L245.0,186.7L239.1,183.8L232.9,181.7L226.5,180.4L220.0,180.0L213.5,180.4L207.1,181.7L200.9,183.8L195.0,186.7L189.6,190.3L184.6,194.6L180.3,199.6L176.7,205.0L173.8,210.9L171.7,217.1L170.4,223.5L170.0,230.0L170.4,236.5L171.7,242.9L173.8,249.1L176.7,255.0L180.3,260.4L184.6,265.4L189.6,269.7L195.0,273.3L200.9,276.2L207.1,278.3L213.5,279.6L220.0,280.0L226.5,279.6L232.9,278.3L239.1,276.2L245.0,273.3L250.4,269.7L255.4,265.4L259.7,260.4L263.3,255.0L266.2,249.1L268.3,242.9L269.6,236.5Z" fill="none" style="stroke:var(--b)" stroke-width="1.6" stroke-dasharray="5 4"/>
<path d="M269.1,216.0L262.4,236.5L278.4,235.5Z" style="fill:var(--b)"/>
<path d="M206.0,180.9L226.5,187.6L225.5,171.6Z" style="fill:var(--b)"/>
<path d="M170.9,244.0L177.6,223.5L161.6,224.5Z" style="fill:var(--b)"/>
<path d="M234.0,279.1L213.5,272.4L214.5,288.4Z" style="fill:var(--b)"/>
<text style="fill:var(--b);font-weight:700" x="220.0" y="235.0" text-anchor="middle">a : +1 tour</text>
<path d="M290.0,230.0L289.4,239.1L287.6,248.1L284.7,256.8L280.6,265.0L275.5,272.6L269.5,279.5L262.6,285.5L255.0,290.6L246.8,294.7L238.1,297.6L229.1,299.4L220.0,300.0L210.9,299.4L201.9,297.6L193.2,294.7L185.0,290.6L177.4,285.5L170.5,279.5L164.5,272.6L159.4,265.0L155.3,256.8L152.4,248.1L150.6,239.1L150.0,230.0L150.6,220.9L152.4,211.9L155.3,203.2L159.4,195.0L164.5,187.4L170.5,180.5L177.4,174.5L185.0,169.4L193.2,165.3L201.9,162.4L210.9,160.6L220.0,160.0L229.1,160.6L238.1,162.4L246.8,165.3L255.0,169.4L262.6,174.5L269.5,180.5L275.5,187.4L280.6,195.0L284.7,203.2L287.6,211.9L289.4,220.9Z" fill="none" style="stroke:var(--c)" stroke-width="1.6" stroke-dasharray="5 4"/>
<path d="M289.1,244.0L298.4,224.5L282.4,223.5Z" style="fill:var(--c)"/>
<path d="M206.0,299.1L225.5,308.4L226.5,292.4Z" style="fill:var(--c)"/>
<path d="M150.9,216.0L141.6,235.5L157.6,236.5Z" style="fill:var(--c)"/>
<path d="M234.0,160.9L214.5,151.6L213.5,167.6Z" style="fill:var(--c)"/>
<text style="fill:var(--c);font-weight:700" x="220.0" y="329.0" text-anchor="middle">b : -1 tour</text>
<path d="M370.0,230.0L369.7,220.2L368.7,210.4L367.1,200.7L364.9,191.2L362.0,181.8L358.6,172.6L354.5,163.7L349.9,155.0L344.7,146.7L339.0,138.7L332.8,131.1L326.1,123.9L318.9,117.2L311.3,111.0L303.3,105.3L295.0,100.1L286.3,95.5L277.4,91.4L268.2,88.0L258.8,85.1L249.3,82.9L239.6,81.3L229.8,80.3L220.0,80.0L210.2,80.3L200.4,81.3L190.7,82.9L181.2,85.1L171.8,88.0L162.6,91.4L153.7,95.5L145.0,100.1L136.7,105.3L128.7,111.0L121.1,117.2L113.9,123.9L107.2,131.1L101.0,138.7L95.3,146.7L90.1,155.0L85.5,163.7L81.4,172.6L78.0,181.8L75.1,191.2L72.9,200.7L71.3,210.4L70.3,220.2L70.0,230.0L70.3,239.8L71.3,249.6L72.9,259.3L75.1,268.8L78.0,278.2L81.4,287.4L85.5,296.3L90.1,305.0L95.3,313.3L101.0,321.3L107.2,328.9L113.9,336.1L121.1,342.8L128.7,349.0L136.7,354.7L145.0,359.9L153.7,364.5L162.6,368.6L171.8,372.0L181.2,374.9L190.7,377.1L200.4,378.7L210.2,379.7L220.0,380.0L229.8,379.7L239.6,378.7L249.3,377.1L258.8,374.9L268.2,372.0L277.4,368.6L286.3,364.5L295.0,359.9L303.3,354.7L311.3,349.0L318.9,342.8L326.1,336.1L332.8,328.9L339.0,321.3L344.7,313.3L349.9,305.0L354.5,296.3L358.6,287.4L362.0,278.2L364.9,268.8L367.1,259.3L368.7,249.6L369.7,239.8Z" fill="none" style="stroke:var(--c)" stroke-width="1.6" stroke-dasharray="5 4"/>
<path d="M369.5,216.0L362.2,236.3L378.2,235.7Z" style="fill:var(--c)"/>
<path d="M206.0,80.5L226.3,87.8L225.7,71.8Z" style="fill:var(--c)"/>
<path d="M70.5,244.0L77.8,223.7L61.8,224.3Z" style="fill:var(--c)"/>
<path d="M234.0,379.5L213.7,372.2L214.3,388.2Z" style="fill:var(--c)"/>
<text style="fill:var(--c);font-weight:700" x="220.0" y="115.0" text-anchor="middle">c : +1 tour</text>
<path d="M390.0,230.0L389.6,241.1L388.5,252.2L386.7,263.2L384.2,274.0L381.0,284.6L377.1,295.1L372.5,305.2L367.2,315.0L361.3,324.4L354.9,333.5L347.8,342.1L340.2,350.2L332.1,357.8L323.5,364.9L314.4,371.3L305.0,377.2L295.2,382.5L285.1,387.1L274.6,391.0L264.0,394.2L253.2,396.7L242.2,398.5L231.1,399.6L220.0,400.0L208.9,399.6L197.8,398.5L186.8,396.7L176.0,394.2L165.4,391.0L154.9,387.1L144.8,382.5L135.0,377.2L125.6,371.3L116.5,364.9L107.9,357.8L99.8,350.2L92.2,342.1L85.1,333.5L78.7,324.4L72.8,315.0L67.5,305.2L62.9,295.1L59.0,284.6L55.8,274.0L53.3,263.2L51.5,252.2L50.4,241.1L50.0,230.0L50.4,218.9L51.5,207.8L53.3,196.8L55.8,186.0L59.0,175.4L62.9,164.9L67.5,154.8L72.8,145.0L78.7,135.6L85.1,126.5L92.2,117.9L99.8,109.8L107.9,102.2L116.5,95.1L125.6,88.7L135.0,82.8L144.8,77.5L154.9,72.9L165.4,69.0L176.0,65.8L186.8,63.3L197.8,61.5L208.9,60.4L220.0,60.0L231.1,60.4L242.2,61.5L253.2,63.3L264.0,65.8L274.6,69.0L285.1,72.9L295.2,77.5L305.0,82.8L314.4,88.7L323.5,95.1L332.1,102.2L340.2,109.8L347.8,117.9L354.9,126.5L361.3,135.6L367.2,145.0L372.5,154.8L377.1,164.9L381.0,175.4L384.2,186.0L386.7,196.8L388.5,207.8L389.6,218.9Z" fill="none" style="stroke:var(--a)" stroke-width="1.6" stroke-dasharray="5 4"/>
<path d="M389.5,244.0L398.2,224.3L382.2,223.7Z" style="fill:var(--a)"/>
<path d="M206.0,399.5L225.7,408.2L226.3,392.2Z" style="fill:var(--a)"/>
<path d="M50.5,216.0L41.8,235.7L57.8,236.3Z" style="fill:var(--a)"/>
<path d="M234.0,60.5L214.3,51.8L213.7,67.8Z" style="fill:var(--a)"/>
<text style="fill:var(--a);font-weight:700" x="344.0" y="415.0" text-anchor="middle">d : -1 tour</text>
</svg>
<!-- /figure:walks -->
<figcaption>Deux boucles sans nœud commun donnent quatre tours. <em>a</em> et <em>c</em> entourent l'intérieur de leur boucle, à +1 tour. <em>b</em> et <em>d</em> longent l'extérieur, à −1 tour. L'espace entre les boucles est à gauche de <em>b</em> et de <em>c</em> à la fois.</figcaption>
</figure>

## 3. Réunir les bords d'une même région

L'erreur est à cette étape. Aujourd'hui, **chaque tour est une région à lui seul**. Il devient un patch s'il tourne de plus d'un demi-tour et ne passe pas deux fois par le même nœud ([faces.rs, ligne 104](https://github.com/marcgardent/openclare/blob/f29bf40bf24d259098d055053f4cc389adff0cef/crates/openclare/src/patches/faces.rs#L104)). Cela marche tant que toutes les courbes se touchent. Avec deux boucles concentriques, *b* et *c* bordent pourtant la même région, l'anneau. Pris seul, *c* tourne de +1 tour et passe pour le bord d'un disque plein : le grand disque est rempli par-dessus le petit.

**La règle.** Deux tours bordent la même région quand on peut aller de l'un à l'autre sur la surface sans traverser de courbe. Une région peut donc avoir plusieurs bords.

**Le calcul.** Sur le maillage de la surface, deux sommets reliés par une arête qu'aucune courbe ne traverse sont dans la même région. De proche en proche, chaque sommet reçoit sa région. Un tour prend la région du sommet situé à sa gauche, à un endroit où il traverse une arête du maillage. Un tour qui ne traverse aucune arête tient dans un seul triangle : il forme une région à lui seul.

<figure class="plate">
<!-- figure:regions -->
<svg viewBox="0 0 440 532" font-size="13" role="img" aria-label="Les sommets du maillage colorés selon la région qu'ils atteignent sans traverser de courbe">
<text x="20" y="18" style="font-weight:700">les régions, sommet par sommet</text>
<path d="M20.0,440.0L70.0,440.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,440.0L20.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,440.0L70.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,440.0L120.0,440.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,440.0L70.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,440.0L120.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,440.0L170.0,440.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,440.0L120.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,440.0L170.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,440.0L220.0,440.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,440.0L170.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,440.0L220.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,440.0L270.0,440.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,440.0L220.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,440.0L270.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,440.0L320.0,440.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,440.0L270.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,440.0L320.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,440.0L370.0,440.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,440.0L320.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,440.0L370.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,440.0L420.0,440.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,440.0L370.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,440.0L420.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M420.0,440.0L420.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,390.0L70.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,390.0L20.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,390.0L70.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,390.0L120.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,390.0L70.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,390.0L120.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,390.0L170.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,390.0L120.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,390.0L170.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,390.0L220.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,390.0L170.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,390.0L220.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,390.0L270.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,390.0L220.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,390.0L270.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,390.0L320.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,390.0L270.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,390.0L320.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,390.0L370.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,390.0L320.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,390.0L370.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,390.0L420.0,390.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,390.0L370.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,390.0L420.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M420.0,390.0L420.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,340.0L70.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,340.0L20.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,340.0L70.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,340.0L120.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,340.0L70.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,340.0L120.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,340.0L170.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,340.0L120.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,340.0L170.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,340.0L220.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,340.0L170.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,340.0L220.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,340.0L270.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,340.0L220.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,340.0L270.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,340.0L320.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,340.0L270.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,340.0L320.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,340.0L370.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,340.0L320.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,340.0L370.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,340.0L420.0,340.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,340.0L370.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,340.0L420.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M420.0,340.0L420.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,290.0L70.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,290.0L20.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,290.0L70.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,290.0L120.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,290.0L70.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,290.0L120.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,290.0L170.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,290.0L120.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,290.0L170.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,290.0L220.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,290.0L170.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,290.0L220.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,290.0L270.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,290.0L220.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,290.0L270.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,290.0L320.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,290.0L270.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,290.0L320.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,290.0L370.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,290.0L320.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,290.0L370.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,290.0L420.0,290.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,290.0L370.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,290.0L420.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M420.0,290.0L420.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,240.0L70.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,240.0L20.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,240.0L70.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,240.0L120.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,240.0L70.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,240.0L120.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,240.0L170.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,240.0L120.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,240.0L170.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,240.0L220.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,240.0L170.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,240.0L220.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,240.0L270.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,240.0L220.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,240.0L270.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,240.0L320.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,240.0L270.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,240.0L320.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,240.0L370.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,240.0L320.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,240.0L370.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,240.0L420.0,240.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,240.0L370.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,240.0L420.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M420.0,240.0L420.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,190.0L70.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,190.0L20.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,190.0L70.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,190.0L120.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,190.0L70.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,190.0L120.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,190.0L170.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,190.0L120.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,190.0L170.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,190.0L220.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,190.0L170.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,190.0L220.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,190.0L270.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,190.0L220.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,190.0L270.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,190.0L320.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,190.0L270.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,190.0L320.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,190.0L370.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,190.0L320.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,190.0L370.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,190.0L420.0,190.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,190.0L370.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,190.0L420.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M420.0,190.0L420.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,140.0L70.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,140.0L20.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,140.0L70.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,140.0L120.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,140.0L70.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,140.0L120.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,140.0L170.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,140.0L120.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,140.0L170.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,140.0L220.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,140.0L170.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,140.0L220.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,140.0L270.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,140.0L220.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,140.0L270.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,140.0L320.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,140.0L270.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,140.0L320.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,140.0L370.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,140.0L320.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,140.0L370.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,140.0L420.0,140.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,140.0L370.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,140.0L420.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M420.0,140.0L420.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,90.0L70.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,90.0L20.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,90.0L70.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,90.0L120.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,90.0L70.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,90.0L120.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,90.0L170.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,90.0L120.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,90.0L170.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,90.0L220.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,90.0L170.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,90.0L220.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,90.0L270.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,90.0L220.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,90.0L270.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,90.0L320.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,90.0L270.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,90.0L320.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,90.0L370.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,90.0L320.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,90.0L370.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,90.0L420.0,90.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,90.0L370.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,90.0L420.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M420.0,90.0L420.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M20.0,40.0L70.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M70.0,40.0L120.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,40.0L170.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M170.0,40.0L220.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M220.0,40.0L270.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M270.0,40.0L320.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M320.0,40.0L370.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M370.0,40.0L420.0,40.0" stroke="currentColor" stroke-opacity=".18" stroke-width="1"/>
<path d="M120.0,440.0L170.0,390.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M170.0,440.0L170.0,390.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M170.0,440.0L220.0,390.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M220.0,440.0L220.0,390.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M220.0,440.0L270.0,390.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M270.0,440.0L270.0,390.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M70.0,390.0L120.0,340.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M120.0,390.0L170.0,390.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M120.0,390.0L120.0,340.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M120.0,390.0L170.0,340.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M270.0,390.0L320.0,390.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M320.0,390.0L320.0,340.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M20.0,340.0L70.0,290.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M70.0,340.0L120.0,340.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M70.0,340.0L70.0,290.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M70.0,340.0L120.0,290.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M170.0,340.0L220.0,290.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M220.0,340.0L220.0,290.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M320.0,340.0L370.0,340.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M370.0,340.0L370.0,290.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M20.0,290.0L70.0,290.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M20.0,290.0L70.0,240.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M120.0,290.0L170.0,240.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M170.0,290.0L220.0,290.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M170.0,290.0L170.0,240.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M170.0,290.0L220.0,240.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M220.0,290.0L270.0,290.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M270.0,290.0L270.0,240.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M370.0,290.0L420.0,290.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M370.0,290.0L420.0,240.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M20.0,240.0L70.0,240.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M20.0,240.0L70.0,190.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M120.0,240.0L170.0,240.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M170.0,240.0L170.0,190.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M220.0,240.0L270.0,190.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M270.0,240.0L320.0,240.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M270.0,240.0L270.0,190.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M270.0,240.0L320.0,190.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M370.0,240.0L420.0,240.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M370.0,240.0L420.0,190.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M20.0,190.0L70.0,190.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M70.0,190.0L70.0,140.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M170.0,190.0L220.0,190.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M220.0,190.0L270.0,190.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M220.0,190.0L220.0,140.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M220.0,190.0L270.0,140.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M320.0,190.0L370.0,140.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M370.0,190.0L420.0,190.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M370.0,190.0L370.0,140.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M370.0,190.0L420.0,140.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M70.0,140.0L120.0,140.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M120.0,140.0L120.0,90.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M270.0,140.0L320.0,90.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M320.0,140.0L370.0,140.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M320.0,140.0L320.0,90.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M320.0,140.0L370.0,90.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M120.0,90.0L170.0,90.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M170.0,90.0L170.0,40.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M170.0,90.0L220.0,40.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M220.0,90.0L220.0,40.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M220.0,90.0L270.0,40.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M270.0,90.0L320.0,90.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M270.0,90.0L270.0,40.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M270.0,90.0L320.0,40.0" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<path d="M280.0,240.0L279.5,232.2L278.0,224.5L275.4,217.0L272.0,210.0L267.6,203.5L262.4,197.6L256.5,192.4L250.0,188.0L243.0,184.6L235.5,182.0L227.8,180.5L220.0,180.0L212.2,180.5L204.5,182.0L197.0,184.6L190.0,188.0L183.5,192.4L177.6,197.6L172.4,203.5L168.0,210.0L164.6,217.0L162.0,224.5L160.5,232.2L160.0,240.0L160.5,247.8L162.0,255.5L164.6,263.0L168.0,270.0L172.4,276.5L177.6,282.4L183.5,287.6L190.0,292.0L197.0,295.4L204.5,298.0L212.2,299.5L220.0,300.0L227.8,299.5L235.5,298.0L243.0,295.4L250.0,292.0L256.5,287.6L262.4,282.4L267.6,276.5L272.0,270.0L275.4,263.0L278.0,255.5L279.5,247.8Z" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M380.0,240.0L379.7,229.5L378.6,219.1L376.9,208.8L374.5,198.6L371.5,188.6L367.8,178.8L363.5,169.2L358.6,160.0L353.0,151.1L346.9,142.6L340.3,134.5L333.1,126.9L325.5,119.7L317.4,113.1L308.9,107.0L300.0,101.4L290.8,96.5L281.2,92.2L271.4,88.5L261.4,85.5L251.2,83.1L240.9,81.4L230.5,80.3L220.0,80.0L209.5,80.3L199.1,81.4L188.8,83.1L178.6,85.5L168.6,88.5L158.8,92.2L149.2,96.5L140.0,101.4L131.1,107.0L122.6,113.1L114.5,119.7L106.9,126.9L99.7,134.5L93.1,142.6L87.0,151.1L81.4,160.0L76.5,169.2L72.2,178.8L68.5,188.6L65.5,198.6L63.1,208.8L61.4,219.1L60.3,229.5L60.0,240.0L60.3,250.5L61.4,260.9L63.1,271.2L65.5,281.4L68.5,291.4L72.2,301.2L76.5,310.8L81.4,320.0L87.0,328.9L93.1,337.4L99.7,345.5L106.9,353.1L114.5,360.3L122.6,366.9L131.1,373.0L140.0,378.6L149.2,383.5L158.8,387.8L168.6,391.5L178.6,394.5L188.8,396.9L199.1,398.6L209.5,399.7L220.0,400.0L230.5,399.7L240.9,398.6L251.2,396.9L261.4,394.5L271.4,391.5L281.2,387.8L290.8,383.5L300.0,378.6L308.9,373.0L317.4,366.9L325.5,360.3L333.1,353.1L340.3,345.5L346.9,337.4L353.0,328.9L358.6,320.0L363.5,310.8L367.8,301.2L371.5,291.4L374.5,281.4L376.9,271.2L378.6,260.9L379.7,250.5Z" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="20.0" cy="440.0" r="4.5" style="fill:currentColor"/>
<circle cx="70.0" cy="440.0" r="4.5" style="fill:currentColor"/>
<circle cx="120.0" cy="440.0" r="4.5" style="fill:currentColor"/>
<circle cx="170.0" cy="440.0" r="4.5" style="fill:currentColor"/>
<circle cx="220.0" cy="440.0" r="4.5" style="fill:currentColor"/>
<circle cx="270.0" cy="440.0" r="4.5" style="fill:currentColor"/>
<circle cx="320.0" cy="440.0" r="4.5" style="fill:currentColor"/>
<circle cx="370.0" cy="440.0" r="4.5" style="fill:currentColor"/>
<circle cx="420.0" cy="440.0" r="4.5" style="fill:currentColor"/>
<circle cx="20.0" cy="390.0" r="4.5" style="fill:currentColor"/>
<circle cx="70.0" cy="390.0" r="4.5" style="fill:currentColor"/>
<circle cx="120.0" cy="390.0" r="4.5" style="fill:currentColor"/>
<circle cx="170.0" cy="390.0" r="4.5" style="fill:var(--c)"/>
<circle cx="220.0" cy="390.0" r="4.5" style="fill:var(--c)"/>
<circle cx="270.0" cy="390.0" r="4.5" style="fill:var(--c)"/>
<circle cx="320.0" cy="390.0" r="4.5" style="fill:currentColor"/>
<circle cx="370.0" cy="390.0" r="4.5" style="fill:currentColor"/>
<circle cx="420.0" cy="390.0" r="4.5" style="fill:currentColor"/>
<circle cx="20.0" cy="340.0" r="4.5" style="fill:currentColor"/>
<circle cx="70.0" cy="340.0" r="4.5" style="fill:currentColor"/>
<circle cx="120.0" cy="340.0" r="4.5" style="fill:var(--c)"/>
<circle cx="170.0" cy="340.0" r="4.5" style="fill:var(--c)"/>
<circle cx="220.0" cy="340.0" r="4.5" style="fill:var(--c)"/>
<circle cx="270.0" cy="340.0" r="4.5" style="fill:var(--c)"/>
<circle cx="320.0" cy="340.0" r="4.5" style="fill:var(--c)"/>
<circle cx="370.0" cy="340.0" r="4.5" style="fill:currentColor"/>
<circle cx="420.0" cy="340.0" r="4.5" style="fill:currentColor"/>
<circle cx="20.0" cy="290.0" r="4.5" style="fill:currentColor"/>
<circle cx="70.0" cy="290.0" r="4.5" style="fill:var(--c)"/>
<circle cx="120.0" cy="290.0" r="4.5" style="fill:var(--c)"/>
<circle cx="170.0" cy="290.0" r="4.5" style="fill:var(--c)"/>
<circle cx="220.0" cy="290.0" r="4.5" style="fill:var(--b)"/>
<circle cx="270.0" cy="290.0" r="4.5" style="fill:var(--c)"/>
<circle cx="320.0" cy="290.0" r="4.5" style="fill:var(--c)"/>
<circle cx="370.0" cy="290.0" r="4.5" style="fill:var(--c)"/>
<circle cx="420.0" cy="290.0" r="4.5" style="fill:currentColor"/>
<circle cx="20.0" cy="240.0" r="4.5" style="fill:currentColor"/>
<circle cx="70.0" cy="240.0" r="4.5" style="fill:var(--c)"/>
<circle cx="120.0" cy="240.0" r="4.5" style="fill:var(--c)"/>
<circle cx="170.0" cy="240.0" r="4.5" style="fill:var(--b)"/>
<circle cx="220.0" cy="240.0" r="4.5" style="fill:var(--b)"/>
<circle cx="270.0" cy="240.0" r="4.5" style="fill:var(--b)"/>
<circle cx="320.0" cy="240.0" r="4.5" style="fill:var(--c)"/>
<circle cx="370.0" cy="240.0" r="4.5" style="fill:var(--c)"/>
<circle cx="420.0" cy="240.0" r="4.5" style="fill:currentColor"/>
<circle cx="20.0" cy="190.0" r="4.5" style="fill:currentColor"/>
<circle cx="70.0" cy="190.0" r="4.5" style="fill:var(--c)"/>
<circle cx="120.0" cy="190.0" r="4.5" style="fill:var(--c)"/>
<circle cx="170.0" cy="190.0" r="4.5" style="fill:var(--c)"/>
<circle cx="220.0" cy="190.0" r="4.5" style="fill:var(--b)"/>
<circle cx="270.0" cy="190.0" r="4.5" style="fill:var(--c)"/>
<circle cx="320.0" cy="190.0" r="4.5" style="fill:var(--c)"/>
<circle cx="370.0" cy="190.0" r="4.5" style="fill:var(--c)"/>
<circle cx="420.0" cy="190.0" r="4.5" style="fill:currentColor"/>
<circle cx="20.0" cy="140.0" r="4.5" style="fill:currentColor"/>
<circle cx="70.0" cy="140.0" r="4.5" style="fill:currentColor"/>
<circle cx="120.0" cy="140.0" r="4.5" style="fill:var(--c)"/>
<circle cx="170.0" cy="140.0" r="4.5" style="fill:var(--c)"/>
<circle cx="220.0" cy="140.0" r="4.5" style="fill:var(--c)"/>
<circle cx="270.0" cy="140.0" r="4.5" style="fill:var(--c)"/>
<circle cx="320.0" cy="140.0" r="4.5" style="fill:var(--c)"/>
<circle cx="370.0" cy="140.0" r="4.5" style="fill:currentColor"/>
<circle cx="420.0" cy="140.0" r="4.5" style="fill:currentColor"/>
<circle cx="20.0" cy="90.0" r="4.5" style="fill:currentColor"/>
<circle cx="70.0" cy="90.0" r="4.5" style="fill:currentColor"/>
<circle cx="120.0" cy="90.0" r="4.5" style="fill:currentColor"/>
<circle cx="170.0" cy="90.0" r="4.5" style="fill:var(--c)"/>
<circle cx="220.0" cy="90.0" r="4.5" style="fill:var(--c)"/>
<circle cx="270.0" cy="90.0" r="4.5" style="fill:var(--c)"/>
<circle cx="320.0" cy="90.0" r="4.5" style="fill:currentColor"/>
<circle cx="370.0" cy="90.0" r="4.5" style="fill:currentColor"/>
<circle cx="420.0" cy="90.0" r="4.5" style="fill:currentColor"/>
<circle cx="20.0" cy="40.0" r="4.5" style="fill:currentColor"/>
<circle cx="70.0" cy="40.0" r="4.5" style="fill:currentColor"/>
<circle cx="120.0" cy="40.0" r="4.5" style="fill:currentColor"/>
<circle cx="170.0" cy="40.0" r="4.5" style="fill:currentColor"/>
<circle cx="220.0" cy="40.0" r="4.5" style="fill:currentColor"/>
<circle cx="270.0" cy="40.0" r="4.5" style="fill:currentColor"/>
<circle cx="320.0" cy="40.0" r="4.5" style="fill:currentColor"/>
<circle cx="370.0" cy="40.0" r="4.5" style="fill:currentColor"/>
<circle cx="420.0" cy="40.0" r="4.5" style="fill:currentColor"/>
<circle cx="33.0" cy="456.0" r="5" style="fill:var(--b)"/>
<text x="50.0" y="460.0">dans la petite boucle</text>
<circle cx="240.8" cy="456.0" r="5" style="fill:var(--c)"/>
<text x="257.8" y="460.0">entre les boucles</text>
<circle cx="33.0" cy="480.0" r="5" style="fill:currentColor"/>
<text x="50.0" y="484.0">dehors : atteint le bord du maillage</text>
<path d="M26.0,504.0h18" style="stroke:var(--a)" stroke-width="1.5" stroke-opacity=".55" fill="none"/>
<text x="50.0" y="508.0">arête coupée par une courbe</text>
</svg>
<!-- /figure:regions -->
<figcaption>Un maillage plat de 81 sommets, en carrés de 0,25 coupés en deux triangles. Les courbes coupent 64 de ses 208 arêtes. Il y a 5 sommets dans la petite boucle, 32 entre les boucles et 44 dehors. Les tours <em>b</em> et <em>c</em> tombent tous les deux sur les 32 sommets du milieu : ils bordent une seule région, qui a deux bords.</figcaption>
</figure>

## 4. Juger chaque région

Prenons une région qui a *k* bords et pas d'anse. La somme des tours de ses bords, plus la courbure de la surface dans la région, vaut toujours 2 − *k* tours : c'est le théorème de Gauss-Bonnet. Sur du plat, un disque fait +1 et un anneau +1 − 1 = 0. On en tire la courbure de la région sans la mesurer :

**courbure = (2 − *k*) − somme des tours**, en tours.

Une sphère entière a une courbure de 2 tours. Une région est **petite** quand sa courbure reste sous un demi-tour, soit le quart d'une sphère. Pour un seul bord, c'est la règle d'aujourd'hui : le bord tourne de plus d'un demi-tour. Elle vaut désormais quel que soit *k*. Une région qui cache une anse obtient une courbure plus grande d'au moins 2 tours par ce calcul : elle n'est jamais prise pour petite.

Chaque région reçoit un verdict, dans cet ordre :

1. elle touche le bord du maillage : **ouverte**, rien n'est fait ;
2. sa courbure atteint un demi-tour : c'est **le reste du modèle**, rien n'est fait ;
3. un de ses bords passe deux fois par le même nœud : **rouge** ;
4. un seul bord : **disque**, rempli selon son nombre de côtés ; au-delà de six côtés, rouge ;
5. deux bords : **anneau**, rempli en rangées ;
6. trois bords ou plus : **rouge**, avec le message « relie ses bords par une courbe ».

Une région rouge est montrée et laissée vide.

| Région | Bords | Somme des tours | Courbure | Verdict |
|---|---|---|---|---|
| plan, dans la petite boucle | 1 | +1,00 | 0,00 | disque |
| plan, entre les deux boucles | 2 | 0,00 | 0,00 | anneau |
| plan, hors des boucles | 1 | −1,00 | | ouverte |
| plan, autour de deux yeux | 3 | −1,00 | 0,00 | rouge |
| sphère, calotte à 30° du pôle | 1 | +0,87 | 0,13 | disque |
| sphère, entre 30° et 60° | 2 | −0,37 | 0,37 | anneau |
| sphère, au-delà de 60° | 1 | −0,50 | 1,50 | reste du modèle |
| bras, entre deux anneaux | 2 | 0,00 | 0,00 | anneau |

Les tours sont mesurés le long des courbes, sur la surface, et la courbure en est déduite ; elle est égale à la vraie au centième près. Sur la sphère (rayon 1) et le bras (cylindre de rayon 0,3), les régions sont données par construction.

<figure class="plate">
<!-- figure:cases -->
<svg viewBox="0 0 440 440" font-size="13" role="img" aria-label="Quatre dessins et le verdict de chaque région">
<text x="20" y="18" style="font-weight:700">un bord : un disque</text>
<rect x="20" y="30" width="140" height="140" fill="none" stroke="currentColor" stroke-opacity=".3"/>
<path d="M55.0,135.0L58.5,135.0L62.0,135.0L65.5,135.0L69.0,135.0L72.5,135.0L76.0,135.0L79.5,135.0L83.0,135.0L86.5,135.0L90.0,135.0L93.5,135.0L97.0,135.0L100.5,135.0L104.0,135.0L107.5,135.0L111.0,135.0L114.5,135.0L118.0,135.0L121.5,135.0L125.0,135.0L125.0,131.5L125.0,128.0L125.0,124.5L125.0,121.0L125.0,117.5L125.0,114.0L125.0,110.5L125.0,107.0L125.0,103.5L125.0,100.0L125.0,96.5L125.0,93.0L125.0,89.5L125.0,86.0L125.0,82.5L125.0,79.0L125.0,75.5L125.0,72.0L125.0,68.5L125.0,65.0L121.5,65.0L118.0,65.0L114.5,65.0L111.0,65.0L107.5,65.0L104.0,65.0L100.5,65.0L97.0,65.0L93.5,65.0L90.0,65.0L86.5,65.0L83.0,65.0L79.5,65.0L76.0,65.0L72.5,65.0L69.0,65.0L65.5,65.0L62.0,65.0L58.5,65.0L55.0,65.0L55.0,68.5L55.0,72.0L55.0,75.5L55.0,79.0L55.0,82.5L55.0,86.0L55.0,89.5L55.0,93.0L55.0,96.5L55.0,100.0L55.0,103.5L55.0,107.0L55.0,110.5L55.0,114.0L55.0,117.5L55.0,121.0L55.0,124.5L55.0,128.0L55.0,131.5Z" fill-rule="evenodd" style="fill:var(--b)" fill-opacity=".35"/>
<path d="M55.0,135.0L58.5,135.0L62.0,135.0L65.5,135.0L69.0,135.0L72.5,135.0L76.0,135.0L79.5,135.0L83.0,135.0L86.5,135.0L90.0,135.0L93.5,135.0L97.0,135.0L100.5,135.0L104.0,135.0L107.5,135.0L111.0,135.0L114.5,135.0L118.0,135.0L121.5,135.0L125.0,135.0" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M125.0,135.0L125.0,131.5L125.0,128.0L125.0,124.5L125.0,121.0L125.0,117.5L125.0,114.0L125.0,110.5L125.0,107.0L125.0,103.5L125.0,100.0L125.0,96.5L125.0,93.0L125.0,89.5L125.0,86.0L125.0,82.5L125.0,79.0L125.0,75.5L125.0,72.0L125.0,68.5L125.0,65.0" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M125.0,65.0L121.5,65.0L118.0,65.0L114.5,65.0L111.0,65.0L107.5,65.0L104.0,65.0L100.5,65.0L97.0,65.0L93.5,65.0L90.0,65.0L86.5,65.0L83.0,65.0L79.5,65.0L76.0,65.0L72.5,65.0L69.0,65.0L65.5,65.0L62.0,65.0L58.5,65.0L55.0,65.0" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M55.0,65.0L55.0,68.5L55.0,72.0L55.0,75.5L55.0,79.0L55.0,82.5L55.0,86.0L55.0,89.5L55.0,93.0L55.0,96.5L55.0,100.0L55.0,103.5L55.0,107.0L55.0,110.5L55.0,114.0L55.0,117.5L55.0,121.0L55.0,124.5L55.0,128.0L55.0,131.5L55.0,135.0" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="230" y="18" style="font-weight:700">deux bords : un anneau</text>
<rect x="230" y="30" width="140" height="140" fill="none" stroke="currentColor" stroke-opacity=".3"/>
<path d="M321.0,100.0L320.8,97.3L320.3,94.6L319.4,92.0L318.2,89.5L316.7,87.2L314.8,85.2L312.8,83.3L310.5,81.8L308.0,80.6L305.4,79.7L302.7,79.2L300.0,79.0L297.3,79.2L294.6,79.7L292.0,80.6L289.5,81.8L287.2,83.3L285.2,85.2L283.3,87.2L281.8,89.5L280.6,92.0L279.7,94.6L279.2,97.3L279.0,100.0L279.2,102.7L279.7,105.4L280.6,108.0L281.8,110.5L283.3,112.8L285.2,114.8L287.2,116.7L289.5,118.2L292.0,119.4L294.6,120.3L297.3,120.8L300.0,121.0L302.7,120.8L305.4,120.3L308.0,119.4L310.5,118.2L312.8,116.7L314.8,114.8L316.7,112.8L318.2,110.5L319.4,108.0L320.3,105.4L320.8,102.7Z" fill-rule="evenodd" style="fill:var(--b)" fill-opacity=".35"/>
<path d="M321.0,100.0L320.8,102.7L320.3,105.4L319.4,108.0L318.2,110.5L316.7,112.8L314.8,114.8L312.8,116.7L310.5,118.2L308.0,119.4L305.4,120.3L302.7,120.8L300.0,121.0L297.3,120.8L294.6,120.3L292.0,119.4L289.5,118.2L287.2,116.7L285.2,114.8L283.3,112.8L281.8,110.5L280.6,108.0L279.7,105.4L279.2,102.7L279.0,100.0L279.2,97.3L279.7,94.6L280.6,92.0L281.8,89.5L283.3,87.2L285.2,85.2L287.2,83.3L289.5,81.8L292.0,80.6L294.6,79.7L297.3,79.2L300.0,79.0L302.7,79.2L305.4,79.7L308.0,80.6L310.5,81.8L312.8,83.3L314.8,85.2L316.7,87.2L318.2,89.5L319.4,92.0L320.3,94.6L320.8,97.3ZM356.0,100.0L355.9,96.3L355.5,92.7L354.9,89.1L354.1,85.5L353.0,82.0L351.7,78.6L350.2,75.2L348.5,72.0L346.6,68.9L344.4,65.9L342.1,63.1L339.6,60.4L336.9,57.9L334.1,55.6L331.1,53.4L328.0,51.5L324.8,49.8L321.4,48.3L318.0,47.0L314.5,45.9L310.9,45.1L307.3,44.5L303.7,44.1L300.0,44.0L296.3,44.1L292.7,44.5L289.1,45.1L285.5,45.9L282.0,47.0L278.6,48.3L275.2,49.8L272.0,51.5L268.9,53.4L265.9,55.6L263.1,57.9L260.4,60.4L257.9,63.1L255.6,65.9L253.4,68.9L251.5,72.0L249.8,75.2L248.3,78.6L247.0,82.0L245.9,85.5L245.1,89.1L244.5,92.7L244.1,96.3L244.0,100.0L244.1,103.7L244.5,107.3L245.1,110.9L245.9,114.5L247.0,118.0L248.3,121.4L249.8,124.8L251.5,128.0L253.4,131.1L255.6,134.1L257.9,136.9L260.4,139.6L263.1,142.1L265.9,144.4L268.9,146.6L272.0,148.5L275.2,150.2L278.6,151.7L282.0,153.0L285.5,154.1L289.1,154.9L292.7,155.5L296.3,155.9L300.0,156.0L303.7,155.9L307.3,155.5L310.9,154.9L314.5,154.1L318.0,153.0L321.4,151.7L324.8,150.2L328.0,148.5L331.1,146.6L334.1,144.4L336.9,142.1L339.6,139.6L342.1,136.9L344.4,134.1L346.6,131.1L348.5,128.0L350.2,124.8L351.7,121.4L353.0,118.0L354.1,114.5L354.9,110.9L355.5,107.3L355.9,103.7Z" fill-rule="evenodd" style="fill:var(--c)" fill-opacity=".35"/>
<path d="M321.0,100.0L320.8,97.3L320.3,94.6L319.4,92.0L318.2,89.5L316.7,87.2L314.8,85.2L312.8,83.3L310.5,81.8L308.0,80.6L305.4,79.7L302.7,79.2L300.0,79.0L297.3,79.2L294.6,79.7L292.0,80.6L289.5,81.8L287.2,83.3L285.2,85.2L283.3,87.2L281.8,89.5L280.6,92.0L279.7,94.6L279.2,97.3L279.0,100.0L279.2,102.7L279.7,105.4L280.6,108.0L281.8,110.5L283.3,112.8L285.2,114.8L287.2,116.7L289.5,118.2L292.0,119.4L294.6,120.3L297.3,120.8L300.0,121.0L302.7,120.8L305.4,120.3L308.0,119.4L310.5,118.2L312.8,116.7L314.8,114.8L316.7,112.8L318.2,110.5L319.4,108.0L320.3,105.4L320.8,102.7L321.0,100.0" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M356.0,100.0L355.9,96.3L355.5,92.7L354.9,89.1L354.1,85.5L353.0,82.0L351.7,78.6L350.2,75.2L348.5,72.0L346.6,68.9L344.4,65.9L342.1,63.1L339.6,60.4L336.9,57.9L334.1,55.6L331.1,53.4L328.0,51.5L324.8,49.8L321.4,48.3L318.0,47.0L314.5,45.9L310.9,45.1L307.3,44.5L303.7,44.1L300.0,44.0L296.3,44.1L292.7,44.5L289.1,45.1L285.5,45.9L282.0,47.0L278.6,48.3L275.2,49.8L272.0,51.5L268.9,53.4L265.9,55.6L263.1,57.9L260.4,60.4L257.9,63.1L255.6,65.9L253.4,68.9L251.5,72.0L249.8,75.2L248.3,78.6L247.0,82.0L245.9,85.5L245.1,89.1L244.5,92.7L244.1,96.3L244.0,100.0L244.1,103.7L244.5,107.3L245.1,110.9L245.9,114.5L247.0,118.0L248.3,121.4L249.8,124.8L251.5,128.0L253.4,131.1L255.6,134.1L257.9,136.9L260.4,139.6L263.1,142.1L265.9,144.4L268.9,146.6L272.0,148.5L275.2,150.2L278.6,151.7L282.0,153.0L285.5,154.1L289.1,154.9L292.7,155.5L296.3,155.9L300.0,156.0L303.7,155.9L307.3,155.5L310.9,154.9L314.5,154.1L318.0,153.0L321.4,151.7L324.8,150.2L328.0,148.5L331.1,146.6L334.1,144.4L336.9,142.1L339.6,139.6L342.1,136.9L344.4,134.1L346.6,131.1L348.5,128.0L350.2,124.8L351.7,121.4L353.0,118.0L354.1,114.5L354.9,110.9L355.5,107.3L355.9,103.7L356.0,100.0" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="20" y="208" style="font-weight:700">trois bords : rouge</text>
<rect x="20" y="220" width="140" height="140" fill="none" stroke="currentColor" stroke-opacity=".3"/>
<path d="M146.0,290.0L145.9,286.3L145.5,282.7L144.9,279.1L144.1,275.5L143.0,272.0L141.7,268.6L140.2,265.2L138.5,262.0L136.6,258.9L134.4,255.9L132.1,253.1L129.6,250.4L126.9,247.9L124.1,245.6L121.1,243.4L118.0,241.5L114.8,239.8L111.4,238.3L108.0,237.0L104.5,235.9L100.9,235.1L97.3,234.5L93.7,234.1L90.0,234.0L86.3,234.1L82.7,234.5L79.1,235.1L75.5,235.9L72.0,237.0L68.6,238.3L65.2,239.8L62.0,241.5L58.9,243.4L55.9,245.6L53.1,247.9L50.4,250.4L47.9,253.1L45.6,255.9L43.4,258.9L41.5,262.0L39.8,265.2L38.3,268.6L37.0,272.0L35.9,275.5L35.1,279.1L34.5,282.7L34.1,286.3L34.0,290.0L34.1,293.7L34.5,297.3L35.1,300.9L35.9,304.5L37.0,308.0L38.3,311.4L39.8,314.8L41.5,318.0L43.4,321.1L45.6,324.1L47.9,326.9L50.4,329.6L53.1,332.1L55.9,334.4L58.9,336.6L62.0,338.5L65.2,340.2L68.6,341.7L72.0,343.0L75.5,344.1L79.1,344.9L82.7,345.5L86.3,345.9L90.0,346.0L93.7,345.9L97.3,345.5L100.9,344.9L104.5,344.1L108.0,343.0L111.4,341.7L114.8,340.2L118.0,338.5L121.1,336.6L124.1,334.4L126.9,332.1L129.6,329.6L132.1,326.9L134.4,324.1L136.6,321.1L138.5,318.0L140.2,314.8L141.7,311.4L143.0,308.0L144.1,304.5L144.9,300.9L145.5,297.3L145.9,293.7ZM78.8,290.0L78.6,292.7L77.9,295.3L76.7,297.7L75.2,299.9L73.3,301.8L71.1,303.3L68.7,304.5L66.1,305.2L63.4,305.4L60.7,305.2L58.1,304.5L55.7,303.3L53.5,301.8L51.6,299.9L50.1,297.7L48.9,295.3L48.2,292.7L48.0,290.0L48.2,287.3L48.9,284.7L50.1,282.3L51.6,280.1L53.5,278.2L55.7,276.7L58.1,275.5L60.7,274.8L63.4,274.6L66.1,274.8L68.7,275.5L71.1,276.7L73.3,278.2L75.2,280.1L76.7,282.3L77.9,284.7L78.6,287.3ZM132.0,290.0L131.8,292.7L131.1,295.3L129.9,297.7L128.4,299.9L126.5,301.8L124.3,303.3L121.9,304.5L119.3,305.2L116.6,305.4L113.9,305.2L111.3,304.5L108.9,303.3L106.7,301.8L104.8,299.9L103.3,297.7L102.1,295.3L101.4,292.7L101.2,290.0L101.4,287.3L102.1,284.7L103.3,282.3L104.8,280.1L106.7,278.2L108.9,276.7L111.3,275.5L113.9,274.8L116.6,274.6L119.3,274.8L121.9,275.5L124.3,276.7L126.5,278.2L128.4,280.1L129.9,282.3L131.1,284.7L131.8,287.3Z" fill-rule="evenodd" style="fill:var(--a)" fill-opacity=".35"/>
<path d="M78.8,290.0L78.6,287.3L77.9,284.7L76.7,282.3L75.2,280.1L73.3,278.2L71.1,276.7L68.7,275.5L66.1,274.8L63.4,274.6L60.7,274.8L58.1,275.5L55.7,276.7L53.5,278.2L51.6,280.1L50.1,282.3L48.9,284.7L48.2,287.3L48.0,290.0L48.2,292.7L48.9,295.3L50.1,297.7L51.6,299.9L53.5,301.8L55.7,303.3L58.1,304.5L60.7,305.2L63.4,305.4L66.1,305.2L68.7,304.5L71.1,303.3L73.3,301.8L75.2,299.9L76.7,297.7L77.9,295.3L78.6,292.7Z" fill-rule="evenodd" style="fill:var(--b)" fill-opacity=".35"/>
<path d="M132.0,290.0L131.8,287.3L131.1,284.7L129.9,282.3L128.4,280.1L126.5,278.2L124.3,276.7L121.9,275.5L119.3,274.8L116.6,274.6L113.9,274.8L111.3,275.5L108.9,276.7L106.7,278.2L104.8,280.1L103.3,282.3L102.1,284.7L101.4,287.3L101.2,290.0L101.4,292.7L102.1,295.3L103.3,297.7L104.8,299.9L106.7,301.8L108.9,303.3L111.3,304.5L113.9,305.2L116.6,305.4L119.3,305.2L121.9,304.5L124.3,303.3L126.5,301.8L128.4,299.9L129.9,297.7L131.1,295.3L131.8,292.7Z" fill-rule="evenodd" style="fill:var(--b)" fill-opacity=".35"/>
<path d="M146.0,290.0L145.9,286.3L145.5,282.7L144.9,279.1L144.1,275.5L143.0,272.0L141.7,268.6L140.2,265.2L138.5,262.0L136.6,258.9L134.4,255.9L132.1,253.1L129.6,250.4L126.9,247.9L124.1,245.6L121.1,243.4L118.0,241.5L114.8,239.8L111.4,238.3L108.0,237.0L104.5,235.9L100.9,235.1L97.3,234.5L93.7,234.1L90.0,234.0L86.3,234.1L82.7,234.5L79.1,235.1L75.5,235.9L72.0,237.0L68.6,238.3L65.2,239.8L62.0,241.5L58.9,243.4L55.9,245.6L53.1,247.9L50.4,250.4L47.9,253.1L45.6,255.9L43.4,258.9L41.5,262.0L39.8,265.2L38.3,268.6L37.0,272.0L35.9,275.5L35.1,279.1L34.5,282.7L34.1,286.3L34.0,290.0L34.1,293.7L34.5,297.3L35.1,300.9L35.9,304.5L37.0,308.0L38.3,311.4L39.8,314.8L41.5,318.0L43.4,321.1L45.6,324.1L47.9,326.9L50.4,329.6L53.1,332.1L55.9,334.4L58.9,336.6L62.0,338.5L65.2,340.2L68.6,341.7L72.0,343.0L75.5,344.1L79.1,344.9L82.7,345.5L86.3,345.9L90.0,346.0L93.7,345.9L97.3,345.5L100.9,344.9L104.5,344.1L108.0,343.0L111.4,341.7L114.8,340.2L118.0,338.5L121.1,336.6L124.1,334.4L126.9,332.1L129.6,329.6L132.1,326.9L134.4,324.1L136.6,321.1L138.5,318.0L140.2,314.8L141.7,311.4L143.0,308.0L144.1,304.5L144.9,300.9L145.5,297.3L145.9,293.7L146.0,290.0" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M78.8,290.0L78.6,287.3L77.9,284.7L76.7,282.3L75.2,280.1L73.3,278.2L71.1,276.7L68.7,275.5L66.1,274.8L63.4,274.6L60.7,274.8L58.1,275.5L55.7,276.7L53.5,278.2L51.6,280.1L50.1,282.3L48.9,284.7L48.2,287.3L48.0,290.0L48.2,292.7L48.9,295.3L50.1,297.7L51.6,299.9L53.5,301.8L55.7,303.3L58.1,304.5L60.7,305.2L63.4,305.4L66.1,305.2L68.7,304.5L71.1,303.3L73.3,301.8L75.2,299.9L76.7,297.7L77.9,295.3L78.6,292.7L78.8,290.0" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M132.0,290.0L131.8,287.3L131.1,284.7L129.9,282.3L128.4,280.1L126.5,278.2L124.3,276.7L121.9,275.5L119.3,274.8L116.6,274.6L113.9,274.8L111.3,275.5L108.9,276.7L106.7,278.2L104.8,280.1L103.3,282.3L102.1,284.7L101.4,287.3L101.2,290.0L101.4,292.7L102.1,295.3L103.3,297.7L104.8,299.9L106.7,301.8L108.9,303.3L111.3,304.5L113.9,305.2L116.6,305.4L119.3,305.2L121.9,304.5L124.3,303.3L126.5,301.8L128.4,299.9L129.9,297.7L131.1,295.3L131.8,292.7L132.0,290.0" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="230" y="208" style="font-weight:700">un réseau</text>
<rect x="230" y="220" width="175" height="140" fill="none" stroke="currentColor" stroke-opacity=".3"/>
<path d="M254.5,328.5L258.0,328.5L261.5,328.5L265.0,328.5L268.5,328.5L272.0,328.5L275.5,328.5L279.0,328.5L282.5,328.5L286.0,328.5L289.5,328.5L293.0,328.5L296.5,328.5L300.0,328.5L303.5,328.5L303.5,325.0L303.5,321.5L303.5,318.0L303.5,314.5L303.5,311.0L303.5,307.5L303.5,304.0L303.5,300.5L303.5,297.0L303.5,293.5L303.5,290.0L303.5,286.5L303.5,283.0L303.5,279.5L303.5,276.0L303.5,272.5L303.5,269.0L303.5,265.5L303.5,262.0L303.5,258.5L303.5,255.0L303.5,251.5L300.0,251.5L296.5,251.5L293.0,251.5L289.5,251.5L286.0,251.5L282.5,251.5L279.0,251.5L275.5,251.5L272.0,251.5L268.5,251.5L265.0,251.5L261.5,251.5L258.0,251.5L254.5,251.5L254.5,255.0L254.5,258.5L254.5,262.0L254.5,265.5L254.5,269.0L254.5,272.5L254.5,276.0L254.5,279.5L254.5,283.0L254.5,286.5L254.5,290.0L254.5,293.5L254.5,297.0L254.5,300.5L254.5,304.0L254.5,307.5L254.5,311.0L254.5,314.5L254.5,318.0L254.5,321.5L254.5,325.0Z" fill-rule="evenodd" style="fill:var(--b)" fill-opacity=".35"/>
<path d="M303.5,328.5L307.0,328.5L310.5,328.5L314.0,328.5L317.5,328.5L321.0,328.5L324.5,328.5L328.0,328.5L331.5,328.5L335.0,328.5L338.5,328.5L342.0,328.5L345.5,328.5L349.0,328.5L352.5,328.5L356.0,328.5L359.5,328.5L363.0,328.5L366.5,328.5L370.0,328.5L373.5,328.5L377.0,328.5L380.5,328.5L380.5,325.0L380.5,321.5L380.5,318.0L380.5,314.5L380.5,311.0L380.5,307.5L380.5,304.0L380.5,300.5L380.5,297.0L380.5,293.5L380.5,290.0L377.0,290.0L373.5,290.0L370.0,290.0L366.5,290.0L363.0,290.0L359.5,290.0L356.0,290.0L352.5,290.0L349.0,290.0L345.5,290.0L342.0,290.0L338.5,290.0L335.0,290.0L331.5,290.0L328.0,290.0L324.5,290.0L321.0,290.0L317.5,290.0L314.0,290.0L310.5,290.0L307.0,290.0L303.5,290.0L303.5,293.5L303.5,297.0L303.5,300.5L303.5,304.0L303.5,307.5L303.5,311.0L303.5,314.5L303.5,318.0L303.5,321.5L303.5,325.0Z" fill-rule="evenodd" style="fill:var(--b)" fill-opacity=".35"/>
<path d="M380.5,290.0L380.5,286.5L380.5,283.0L380.5,279.5L380.5,276.0L380.5,272.5L380.5,269.0L380.5,265.5L380.5,262.0L380.5,258.5L380.5,255.0L380.5,251.5L377.0,251.5L373.5,251.5L370.0,251.5L366.5,251.5L363.0,251.5L359.5,251.5L356.0,251.5L352.5,251.5L349.0,251.5L345.5,251.5L342.0,251.5L338.5,251.5L335.0,251.5L331.5,251.5L328.0,251.5L324.5,251.5L321.0,251.5L317.5,251.5L314.0,251.5L310.5,251.5L307.0,251.5L303.5,251.5L303.5,255.0L303.5,258.5L303.5,262.0L303.5,265.5L303.5,269.0L303.5,272.5L303.5,276.0L303.5,279.5L303.5,283.0L303.5,286.5L303.5,290.0L307.0,290.0L310.5,290.0L314.0,290.0L317.5,290.0L321.0,290.0L324.5,290.0L328.0,290.0L331.5,290.0L335.0,290.0L338.5,290.0L342.0,290.0L345.5,290.0L349.0,290.0L352.5,290.0L356.0,290.0L359.5,290.0L363.0,290.0L366.5,290.0L370.0,290.0L373.5,290.0L377.0,290.0Z" fill-rule="evenodd" style="fill:var(--b)" fill-opacity=".35"/>
<path d="M254.5,328.5L258.0,328.5L261.5,328.5L265.0,328.5L268.5,328.5L272.0,328.5L275.5,328.5L279.0,328.5L282.5,328.5L286.0,328.5L289.5,328.5L293.0,328.5L296.5,328.5L300.0,328.5L303.5,328.5" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M303.5,328.5L307.0,328.5L310.5,328.5L314.0,328.5L317.5,328.5L321.0,328.5L324.5,328.5L328.0,328.5L331.5,328.5L335.0,328.5L338.5,328.5L342.0,328.5" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M342.0,328.5L345.5,328.5L349.0,328.5L352.5,328.5L356.0,328.5L359.5,328.5L363.0,328.5L366.5,328.5L370.0,328.5L373.5,328.5L377.0,328.5L380.5,328.5" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M380.5,328.5L380.5,325.0L380.5,321.5L380.5,318.0L380.5,314.5L380.5,311.0L380.5,307.5L380.5,304.0L380.5,300.5L380.5,297.0L380.5,293.5L380.5,290.0" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M380.5,290.0L380.5,286.5L380.5,283.0L380.5,279.5L380.5,276.0L380.5,272.5L380.5,269.0L380.5,265.5L380.5,262.0L380.5,258.5L380.5,255.0L380.5,251.5" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M380.5,251.5L377.0,251.5L373.5,251.5L370.0,251.5L366.5,251.5L363.0,251.5L359.5,251.5L356.0,251.5L352.5,251.5L349.0,251.5L345.5,251.5L342.0,251.5L338.5,251.5L335.0,251.5L331.5,251.5L328.0,251.5L324.5,251.5L321.0,251.5L317.5,251.5L314.0,251.5L310.5,251.5L307.0,251.5L303.5,251.5" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M303.5,251.5L300.0,251.5L296.5,251.5L293.0,251.5L289.5,251.5L286.0,251.5L282.5,251.5L279.0,251.5L275.5,251.5L272.0,251.5L268.5,251.5L265.0,251.5L261.5,251.5L258.0,251.5L254.5,251.5" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M254.5,251.5L254.5,255.0L254.5,258.5L254.5,262.0L254.5,265.5L254.5,269.0L254.5,272.5L254.5,276.0L254.5,279.5L254.5,283.0L254.5,286.5L254.5,290.0L254.5,293.5L254.5,297.0L254.5,300.5L254.5,304.0L254.5,307.5L254.5,311.0L254.5,314.5L254.5,318.0L254.5,321.5L254.5,325.0L254.5,328.5" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M303.5,328.5L303.5,325.0L303.5,321.5L303.5,318.0L303.5,314.5L303.5,311.0L303.5,307.5L303.5,304.0L303.5,300.5L303.5,297.0L303.5,293.5L303.5,290.0" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M303.5,290.0L303.5,286.5L303.5,283.0L303.5,279.5L303.5,276.0L303.5,272.5L303.5,269.0L303.5,265.5L303.5,262.0L303.5,258.5L303.5,255.0L303.5,251.5" fill="none" stroke="currentColor" stroke-width="2"/>
<path d="M303.5,290.0L307.0,290.0L310.5,290.0L314.0,290.0L317.5,290.0L321.0,290.0L324.5,290.0L328.0,290.0L331.5,290.0L335.0,290.0L338.5,290.0L342.0,290.0L345.5,290.0L349.0,290.0L352.5,290.0L356.0,290.0L359.5,290.0L363.0,290.0L366.5,290.0L370.0,290.0L373.5,290.0L377.0,290.0L380.5,290.0" fill="none" stroke="currentColor" stroke-width="2"/>
<rect x="26.0" y="380.0" width="16" height="14" style="fill:var(--b)" fill-opacity=".45"/>
<text x="50.0" y="392.0">patch disque</text>
<rect x="163.6" y="380.0" width="16" height="14" style="fill:var(--c)" fill-opacity=".45"/>
<text x="187.6" y="392.0">anneau</text>
<rect x="26.0" y="404.0" width="16" height="14" style="fill:var(--a)" fill-opacity=".45"/>
<text x="50.0" y="416.0">rouge : impossible à remplir</text>
</svg>
<!-- /figure:cases -->
<figcaption>Quatre dessins sur un plan. Un carré ferme un disque à 4 côtés. Deux boucles concentriques donnent un disque et un anneau. Un visage avec deux yeux donne deux disques et une région à trois bords, rouge. Le réseau de l'étape 1 ferme trois disques à 4 côtés. Dans chaque dessin, la région du dehors touche le bord du maillage : elle est ouverte.</figcaption>
</figure>

## 5. Compter les quads

Chaque arête du graphe reçoit un nombre de quads proche de sa longueur divisée par *h*, sous les contraintes qui rendent chaque patch remplissable ([counts.rs](https://github.com/marcgardent/openclare/blob/f29bf40bf24d259098d055053f4cc389adff0cef/crates/openclare/src/patches/counts.rs)) :

- un nombre pair autour de chaque patch ;
- autant de quads sur les côtés opposés d'un patch à 4 côtés ;
- autour d'un patch à 3, 5 ou 6 côtés, des nombres qu'un pôle central peut relier ;
- au moins 4 quads autour d'un patch à 2 côtés ou moins.

Un patch impair est rendu pair par une bande de quads ajoutée jusqu'à un autre patch impair.

**L'anneau** ajoute une contrainte : ses deux bords portent le même nombre de quads, puisque chaque rangée fait le tour complet. Ce nombre commun est le plus proche des deux longueurs, c'est-à-dire leur moyenne, arrondie à un nombre pair quand le disque intérieur l'exige. Le nombre de rangées est l'écart moyen entre les bords, divisé par *h*.

Dans le cas des deux cercles, la petite boucle mesure 18,8 *h* et la grande 50,3 *h*. Le nombre commun est 34, avec 5 rangées : 170 quads. Un quad mesure 0,055 de large sur la petite boucle et 0,148 sur la grande, soit 2,7 fois plus. C'est le prix d'un anneau sans pôle.

## 6. Remplir

Chaque arête est coupée une seule fois en pas égaux. Les deux patchs qui la bordent partagent donc ses sommets, et l'ensemble forme un seul maillage ([fill.rs](https://github.com/marcgardent/openclare/blob/f29bf40bf24d259098d055053f4cc389adff0cef/crates/openclare/src/patches/fill.rs)) :

- 4 côtés : une grille, placée d'abord par le patch de Coons de ses quatre côtés ;
- 3, 5 ou 6 côtés : des quads autour d'un pôle au milieu ;
- 2 côtés ou moins : une grille sur quatre coins posés le long du bord ;
- **anneau** : des rangées. Les deux bords sont coupés en autant de pas, puis appariés en partant de la paire de points la plus proche, pour que les rayons ne se tordent pas. Chaque rangée est posée entre les deux bords.

Les sommets intérieurs sont ensuite lissés sur la surface, en 6 passes.

<figure class="plate">
<!-- figure:ring -->
<svg viewBox="0 0 448 454" font-size="13" role="img" aria-label="L'anneau rempli de rangées de quads, autant sur la petite boucle que sur la grande">
<text x="20" y="18" style="font-weight:700">l'anneau : 34 quads autour, 5 rangées</text>
<path d="M296.0,234.0L295.4,224.6L293.5,215.4L290.5,206.4L286.4,198.0L281.1,190.2L274.9,183.1L267.8,176.9L260.0,171.6L251.6,167.5L242.6,164.5L233.4,162.6L224.0,162.0L214.6,162.6L205.4,164.5L196.4,167.5L188.0,171.6L180.2,176.9L173.1,183.1L166.9,190.2L161.6,198.0L157.5,206.4L154.5,215.4L152.6,224.6L152.0,234.0L152.6,243.4L154.5,252.6L157.5,261.6L161.6,270.0L166.9,277.8L173.1,284.9L180.2,291.1L188.0,296.4L196.4,300.5L205.4,303.5L214.6,305.4L224.0,306.0L233.4,305.4L242.6,303.5L251.6,300.5L260.0,296.4L267.8,291.1L274.9,284.9L281.1,277.8L286.4,270.0L290.5,261.6L293.5,252.6L295.4,243.4Z" fill-rule="evenodd" style="fill:var(--b)" fill-opacity=".3"/>
<path d="M296.0,234.0L294.8,220.8L291.1,208.0L285.2,196.1L277.2,185.5L267.4,176.5L256.1,169.5L243.7,164.7L230.6,162.3L217.4,162.3L204.3,164.7L191.9,169.5L180.6,176.5L170.8,185.5L162.8,196.1L156.9,208.0L153.2,220.8L152.0,234.0L153.2,247.2L156.9,260.0L162.8,271.9L170.8,282.5L180.6,291.5L191.9,298.5L204.3,303.3L217.4,305.7L230.6,305.7L243.7,303.3L256.1,298.5L267.4,291.5L277.2,282.5L285.2,271.9L291.1,260.0L294.8,247.2Z" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M320.0,234.0L318.4,216.4L313.5,199.3L305.6,183.5L294.9,169.3L281.9,157.4L266.8,148.1L250.3,141.7L232.9,138.4L215.1,138.4L197.7,141.7L181.2,148.1L166.1,157.4L153.1,169.3L142.4,183.5L134.5,199.3L129.6,216.4L128.0,234.0L129.6,251.6L134.5,268.7L142.4,284.5L153.1,298.7L166.1,310.6L181.2,319.9L197.7,326.3L215.1,329.6L232.9,329.6L250.3,326.3L266.8,319.9L281.9,310.6L294.9,298.7L305.6,284.5L313.5,268.7L318.4,251.6Z" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M344.0,234.0L342.0,212.0L335.9,190.7L326.0,170.8L312.7,153.2L296.3,138.2L277.5,126.6L256.8,118.6L235.1,114.5L212.9,114.5L191.2,118.6L170.5,126.6L151.7,138.2L135.3,153.2L122.0,170.8L112.1,190.7L106.0,212.0L104.0,234.0L106.0,256.0L112.1,277.3L122.0,297.2L135.3,314.8L151.7,329.8L170.5,341.4L191.2,349.4L212.9,353.5L235.1,353.5L256.8,349.4L277.5,341.4L296.3,329.8L312.7,314.8L326.0,297.2L335.9,277.3L342.0,256.0Z" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M368.0,234.0L365.5,207.5L358.3,182.0L346.4,158.2L330.4,137.0L310.8,119.1L288.2,105.1L263.4,95.5L237.3,90.6L210.7,90.6L184.6,95.5L159.8,105.1L137.2,119.1L117.6,137.0L101.6,158.2L89.7,182.0L82.5,207.5L80.0,234.0L82.5,260.5L89.7,286.0L101.6,309.8L117.6,331.0L137.2,348.9L159.8,362.9L184.6,372.5L210.7,377.4L237.3,377.4L263.4,372.5L288.2,362.9L310.8,348.9L330.4,331.0L346.4,309.8L358.3,286.0L365.5,260.5Z" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M392.0,234.0L389.1,203.1L380.7,173.3L366.8,145.6L348.2,120.8L325.2,99.9L298.9,83.6L270.0,72.4L239.5,66.7L208.5,66.7L178.0,72.4L149.1,83.6L122.8,99.9L99.8,120.8L81.2,145.6L67.3,173.3L58.9,203.1L56.0,234.0L58.9,264.9L67.3,294.7L81.2,322.4L99.8,347.2L122.8,368.1L149.1,384.4L178.0,395.6L208.5,401.3L239.5,401.3L270.0,395.6L298.9,384.4L325.2,368.1L348.2,347.2L366.8,322.4L380.7,294.7L389.1,264.9Z" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M416.0,234.0L412.7,198.7L403.0,164.6L387.2,132.9L365.9,104.7L339.7,80.8L309.6,62.1L276.5,49.3L241.7,42.8L206.3,42.8L171.5,49.3L138.4,62.1L108.3,80.8L82.1,104.7L60.8,132.9L45.0,164.6L35.3,198.7L32.0,234.0L35.3,269.3L45.0,303.4L60.8,335.1L82.1,363.3L108.3,387.2L138.4,405.9L171.5,418.7L206.3,425.2L241.7,425.2L276.5,418.7L309.6,405.9L339.7,387.2L365.9,363.3L387.2,335.1L403.0,303.4L412.7,269.3Z" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M296.0,234.0L416.0,234.0" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M294.8,220.8L412.7,198.7" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M291.1,208.0L403.0,164.6" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M285.2,196.1L387.2,132.9" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M277.2,185.5L365.9,104.7" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M267.4,176.5L339.7,80.8" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M256.1,169.5L309.6,62.1" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M243.7,164.7L276.5,49.3" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M230.6,162.3L241.7,42.8" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M217.4,162.3L206.3,42.8" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M204.3,164.7L171.5,49.3" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M191.9,169.5L138.4,62.1" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M180.6,176.5L108.3,80.8" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M170.8,185.5L82.1,104.7" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M162.8,196.1L60.8,132.9" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M156.9,208.0L45.0,164.6" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M153.2,220.8L35.3,198.7" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M152.0,234.0L32.0,234.0" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M153.2,247.2L35.3,269.3" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M156.9,260.0L45.0,303.4" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M162.8,271.9L60.8,335.1" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M170.8,282.5L82.1,363.3" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M180.6,291.5L108.3,387.2" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M191.9,298.5L138.4,405.9" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M204.3,303.3L171.5,418.7" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M217.4,305.7L206.3,425.2" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M230.6,305.7L241.7,425.2" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M243.7,303.3L276.5,418.7" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M256.1,298.5L309.6,405.9" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M267.4,291.5L339.7,387.2" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M277.2,282.5L365.9,363.3" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M285.2,271.9L387.2,335.1" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M291.1,260.0L403.0,303.4" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M294.8,247.2L412.7,269.3" fill="none" style="stroke:var(--c)" stroke-width="1.3"/>
<path d="M296.0,234.0L295.4,224.6L293.5,215.4L290.5,206.4L286.4,198.0L281.1,190.2L274.9,183.1L267.8,176.9L260.0,171.6L251.6,167.5L242.6,164.5L233.4,162.6L224.0,162.0L214.6,162.6L205.4,164.5L196.4,167.5L188.0,171.6L180.2,176.9L173.1,183.1L166.9,190.2L161.6,198.0L157.5,206.4L154.5,215.4L152.6,224.6L152.0,234.0L152.6,243.4L154.5,252.6L157.5,261.6L161.6,270.0L166.9,277.8L173.1,284.9L180.2,291.1L188.0,296.4L196.4,300.5L205.4,303.5L214.6,305.4L224.0,306.0L233.4,305.4L242.6,303.5L251.6,300.5L260.0,296.4L267.8,291.1L274.9,284.9L281.1,277.8L286.4,270.0L290.5,261.6L293.5,252.6L295.4,243.4Z" fill="none" stroke="currentColor" stroke-width="2.5"/>
<path d="M416.0,234.0L415.6,221.4L414.4,208.9L412.3,196.5L409.5,184.3L405.8,172.3L401.4,160.5L396.2,149.1L390.3,138.0L383.6,127.3L376.3,117.1L368.4,107.4L359.8,98.2L350.6,89.6L340.9,81.7L330.7,74.4L320.0,67.7L308.9,61.8L297.5,56.6L285.7,52.2L273.7,48.5L261.5,45.7L249.1,43.6L236.6,42.4L224.0,42.0L211.4,42.4L198.9,43.6L186.5,45.7L174.3,48.5L162.3,52.2L150.5,56.6L139.1,61.8L128.0,67.7L117.3,74.4L107.1,81.7L97.4,89.6L88.2,98.2L79.6,107.4L71.7,117.1L64.4,127.3L57.7,138.0L51.8,149.1L46.6,160.5L42.2,172.3L38.5,184.3L35.7,196.5L33.6,208.9L32.4,221.4L32.0,234.0L32.4,246.6L33.6,259.1L35.7,271.5L38.5,283.7L42.2,295.7L46.6,307.5L51.8,318.9L57.7,330.0L64.4,340.7L71.7,350.9L79.6,360.6L88.2,369.8L97.4,378.4L107.1,386.3L117.3,393.6L128.0,400.3L139.1,406.2L150.5,411.4L162.3,415.8L174.3,419.5L186.5,422.3L198.9,424.4L211.4,425.6L224.0,426.0L236.6,425.6L249.1,424.4L261.5,422.3L273.7,419.5L285.7,415.8L297.5,411.4L308.9,406.2L320.0,400.3L330.7,393.6L340.9,386.3L350.6,378.4L359.8,369.8L368.4,360.6L376.3,350.9L383.6,340.7L390.3,330.0L396.2,318.9L401.4,307.5L405.8,295.7L409.5,283.7L412.3,271.5L414.4,259.1L415.6,246.6Z" fill="none" stroke="currentColor" stroke-width="2.5"/>
<text x="224.0" y="239.0" text-anchor="middle">disque</text>
</svg>
<!-- /figure:ring -->
<figcaption>L'anneau des deux cercles : 34 quads par tour et 5 rangées, autant sur la petite boucle que sur la grande. Le disque intérieur garde son remplissage actuel, avec 34 quads sur son bord.</figcaption>
</figure>

## 7. Et au Remesh ?

Aujourd'hui, Remesh ne lit pas les patchs. Il lit les courbes, et chacune devient une ligne d'arêtes que le moteur grave dans son maillage de travail ([imprint()](https://github.com/marcgardent/openclare/blob/f29bf40bf24d259098d055053f4cc389adff0cef/crates/openclare/src/preprocess/imprint.rs#L100)). Le moteur refait ensuite tout lui-même : le champ de directions, le T-mesh et le nombre de quads de chaque côté. Il ne garde ni les patchs, ni leurs nombres, et il peut ajouter un pôle dans un patch fermé.

Les patchs servent à l'aperçu **Live Patches**, et au bouton **Make Mesh**, qui en fait un objet tel quel ([OPENCLARE_OT_patches_to_mesh](https://github.com/marcgardent/openclare/blob/f29bf40bf24d259098d055053f4cc389adff0cef/blender/openclare/live_patches.py#L217-L245)). Le lien entre les deux est le jalon G4 de [Draw on Mesh](DRAW_ON_MESH.md) : les traits entreraient dans le moteur comme des murs à nœuds fixes, chaque patch fermé garderait ses nombres sans pôle ajouté, et le moteur remplirait le reste, pour donner un seul maillage.

## Ce qui change dans le code

- `patches/regions.rs`, nouveau : la région de chaque sommet du maillage, et celle de chaque tour.
- `patches/faces.rs` : un `Face` connaît sa région ; le verdict est rendu par région, plus par tour.
- `patches/counts.rs` : un genre `Ring`, avec la somme des arêtes d'un bord égale à celle de l'autre.
- `patches/fill.rs` : le remplissage en rangées.
- L'interface C et `live_patches.py` : un patch peut avoir deux bords, et une région rouge peut en avoir plusieurs.

```
régions(graphe, tours, maillage) :
  coupées ← les arêtes du maillage traversées par une courbe, et combien de fois
  région(sommet) ← réunion des sommets reliés par une arête non coupée
  pour chaque tour t :
    e ← une arête du maillage que t traverse, coupée une seule fois
    région(t) ← région de l'extrémité de e à gauche de t ; sans e, une région neuve
  grouper les tours par région

juger(région de k bords) :
  si elle touche le bord du maillage : ouverte
  courbure ← (2 − k)·2π − somme des tours
  si courbure ≥ π : reste du modèle
  si un bord repasse par un nœud : rouge
  k = 1 : disque si 6 côtés au plus, sinon rouge
  k = 2 : anneau
  sinon : rouge
```

## Difficultés

| Piège | Solution |
|---|---|
| Deux courbes passent entre les deux mêmes sommets | Le bout d'arête entre deux coupures compte comme un sommet de plus ; dans un triangle, ces bouts sont reliés quand aucune courbe ne passe entre eux. |
| Une boucle tient dans un seul triangle | Son tour intérieur forme une région à lui seul ; son tour extérieur prend la région des sommets du triangle. |
| Une région cache une anse (une boucle autour d'un tore) | La courbure calculée dépasse alors la vraie d'au moins 2 tours : la région passe pour le reste du modèle. |
| Les deux bords d'un anneau ont des longueurs très différentes | Les quads s'étirent, 2,7 fois dans l'exemple. Pour l'éviter, on trace une boucle intermédiaire, ou des rayons qui coupent l'anneau en patchs à 4 côtés. |
| Un bord d'anneau a des coins | Un anneau n'a pas de côtés : ses coins tombent où ils tombent. Un rayon tracé jusqu'au coin le fixe. |
| Le calcul des régions parcourt tout le maillage | Il est refait à chaque changement des courbes. Son coût sera mesuré sur un million de faces ; s'il est trop lent pour l'aperçu, on ne remonte que depuis les sommets à gauche des tours, en s'arrêtant au bord du maillage. |

Les figures et leurs nombres sont calculés par `scripts/patches_figures.py`, sauf les 25 et 16 quads de la première figure, mesurés sur le moteur.

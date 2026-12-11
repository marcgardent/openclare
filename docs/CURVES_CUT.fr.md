# Couper une courbe où les faces ont disparu

*[English version](CURVES_CUT.md)*

<p class="subtitle">Comment openclare coupe une courbe dessinée sur le maillage quand des faces disparaissent sous elle (Delete, Dissolve, Knife…) : ce qui était dessiné dessus part avec elles. La règle, sans logiciel, est dans le <a href="DOM.fr.md">DOM</a> (1.4). Lu dans le code au commit <code>21057d7</code>.</p>

## Quand et avec quoi

**Déclencheur.** Un minuteur ([tick()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L734), toutes les 0,25 s) appelle [step()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L671-L731). En Edit Mode, il agit à la fin de chaque action, jamais pendant qu'un opérateur tourne ; en Sculpt Mode, une fois revenu en Object Mode. Une courbe est reprise par [reanchor()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L368-L549) quand la clé de topologie de l'objet ([topology_key()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L90) : nombre de sommets, de faces, somme de contrôle des sommets des coins) n'est plus celle que la courbe a gardée.

**Entrées.**

| Donnée | Dans openclare |
|---|---|
| Surface restante | Le maillage tel qu'il est vu ; en Edit Mode, mis à jour depuis le maillage édité. Un arbre BVH ([surface_tree()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_surface.py#L47)) répond à `find_nearest` (place, normale, face, distance) et `find_nearest_range` (toutes les places dans un rayon). |
| Identité des faces | L'attribut de face caché `.openclare_face`, un entier (0 = inconnu), donné par [number_faces()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L240) en Object Mode. Blender le copie aux faces découpées dans une face (Subdivide, Knife) ; Delete l'emporte ; Dissolve n'en garde qu'un des faces qu'il réunit. |
| Bord | [rim()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L322-L352) : les arêtes qui ne bordent qu'une face. |
| Faces d'avant | [faces_facing()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L229-L237) : les identités triées et la normale de chaque face, gardées pour l'objet après chaque passage. |
| Courbe | Une boucle de `openclare_loops` : ses `controls` (`co`, `left`, `right`, `corner`, `anchor_face`, `id`, `pin_kind`, `pin_target`), `closed`, et ses `points`, la ligne posée sur la surface, chacun avec `co` et `anchor_face`. |

**Sortie.** reanchor() rend le nombre de points partis et si la courbe est partie ; step() retire alors la courbe et écrit le total dans la console.

**Constantes.** Les distances se comptent en pas *h* ([step_of()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/mesh_surface.py#L188)) : un centième de la plus grande distance entre deux coins de la boîte englobante.

| Nom | Valeur | Rôle |
|---|---|---|
| `CLIP` | 0,25 *h* | Un point à moins de cette distance de la surface est dessus. |
| `REACH` | 10 *h* | Rayon où chercher la face qui a remplacé la sienne. |
| `ORPHAN` | 2 *h* | Repli sans identités : un point plus loin pend au-dessus d'un trou. |
| sens | −0,2 | Produit scalaire minimal des normales : 101,5° au plus. |
| bord | 10⁻⁴ *h* | Une place à moins de cette distance d'une arête du bord est sur le bord. |
| `rounds` | 24 | Dichotomies pour trouver le bord : 1/16 777 216 de l'intervalle. |
| bout | 0,001 | Une coupe plus près d'un bout de segment est ignorée. |

## 1. Quels points partent

[gone(p, f)](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L403-L431), fonction interne de reanchor(), est posée à chaque point de contrôle et à chaque point de la ligne, de position *p* et d'identité de face *f*.

```text
gone(p, f):
  (q, face, d) = tree.find_nearest(p)
  if q is none: return true
  if f > 0 and f in identities_after: return false
  if f > 0 and d <= CLIP: return false
  if f == 0:                 # no identities (a remesh)
    return d > ORPHAN and on_rim(q, face)
  way = normal_before(f)
  if way is none:
    return d > ORPHAN or on_rim(q, face)
  hits = tree.find_nearest_range(p, REACH)
  hits = [h in hits if dot(h.normal, way) >= -0.2]
  if hits is empty: return true
  h = nearest of hits
  return on_rim(h.place, h.face)
```

Une identité qui n'existe plus ne veut pas dire que le point part : Dissolve garde une seule identité des faces qu'il réunit et aplatit une région courbe, si bien que la face qui l'a remplacée passe sous le point, un peu à côté. D'où la recherche dans `REACH`, et un point ne part que si la place trouvée est sur le bord d'un trou.

## 2. Couper aux bords

Le statut des points de la ligne dit où la courbe franchit un bord ; la coupe se fait sur la courbe elle-même ([reanchor(), lignes 488–513](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L488-L513)).

```text
for each pair (i, i+1) of the line (wrapping if closed):
  if gone[i] == gone[i+1]: continue
  (k, g) = the point kept, the point gone
  loose(x) = distance(x, surface) > CLIP
  s = clipped_at(chord k→g, loose)   # 24 halvings
  R = k + s·(g − k)            # the rim, seen from the line
  (seg, t) = parameter_on(curve, R, segments near i)
  if 0.001 < t < 0.999:
    way = normal_before(face of k)
    cuts[seg] += (t, way)
```

[parameter_on()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L552-L580) cherche la place de la courbe la plus proche de *R*, seulement dans le segment du point *i* et ses deux voisins : 32 échantillons par segment, puis 24 réductions par tiers autour du meilleur. Sur une surface courbe, chercher dans toute la courbe trouverait un autre passage au même endroit de l'espace.

Les coupes s'insèrent **segment par segment, du dernier au premier**, et dans un segment **du plus grand *t* au plus petit**, chaque *t* divisé par le *t* de la coupe précédente : les indices et les paramètres qui restent à traiter ne bougent pas.

**De Casteljau** ([bezier.added()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/bezier.py#L389-L406)). Un segment (P0, P1, P2, P3) coupé en *t* :

```text
a = lerp(P0, P1, t)   b = lerp(P1, P2, t)
c = lerp(P2, P3, t)   d = lerp(a, b, t)
e = lerp(b, c, t)     M = lerp(d, e, t)
left = (P0, a, d, M)  right = (M, e, c, P3)
```

Les deux moitiés redessinent exactement l'ancien segment. *M* devient un point de contrôle, poignées *d* et *e*. Il est porté à la place la plus proche de la surface **tournée comme la face du point gardé** (produit scalaire ≥ −0,2), et ses poignées sont décalées du même vecteur.

## 3. Poser, retirer

[reanchor(), lignes 515–534](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L515-L534) :

1. Chaque point de contrôle gardé est porté à la place la plus proche de la surface, ses poignées décalées du même vecteur.
2. Les points de contrôle partis sont marqués **retirés**.
3. Un segment est **coupé** si la courbe, en *t* = ¼, ½ ou ¾, est plus proche d'un point parti de la ligne que d'un point gardé : il traversait un trou d'un bord à l'autre, comme entre deux coupes.

## 4. Les morceaux

[bezier.cut_runs()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/bezier.py#L430-L456) :

```text
cut_runs(count, closed, removed, cut):
  if removed and cut are empty: return [all points]
  if closed: start = min(removed) if removed else min(cut)
             order = start+1, start+2, …, start (wrapping)
  else:      order = 0, 1, …, count−1
  walk order:
    a removed point ends the piece, without itself;
    a point before a cut segment ends it, with itself
  keep the pieces of two points or more
```

- **Rien de coupé** : la courbe est posée de nouveau, chaque point gardant son id et son épingle. Si la ligne posée a moins de deux points, la courbe est retirée.
- **Aucun morceau** : la courbe est retirée.
- Sinon ([point_edits.rebuilt()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/point_edits.py#L51-L93)) le **premier morceau** reste la boucle d'origine ; chaque autre devient une boucle ouverte à part, avec ses réglages. Un morceau que la surface ne peut pas porter est abandonné.
- **Épingles** ([loops.set_curve()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/loops.py#L279-L302), [pin_cycles.mend()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/pin_cycles.py#L52)). Un point garde son id et son épingle dans le morceau où il se trouve. Un cycle d'épingle contourne les points partis (A → B → C → A sans B devient A → C → A) ; une épingle réduite à un point disparaît. step() impose ensuite de nouveau toutes les épingles de l'objet.

**Boucle sans points de contrôle** (une simple ligne, [clip_run()](https://github.com/marcgardent/openclare/blob/21057d7dc8826f3daccca5f914ffdfc2a505cbed/blender/openclare/anchor.py#L583-L613)) : les mêmes morceaux, calculés sur les points de la ligne. À chaque bout d'un morceau, les points qui pendent au-dessus du trou (plus loin que `CLIP`) sont ôtés, puis le point du bord trouvé par dichotomie est ajouté.

<figure class="plate">
<!-- figure:open -->
<svg viewBox="0 0 440 526" font-size="13" role="img" aria-label="Une courbe ouverte au-dessus de deux trous: 1 / 3">
<text x="20" y="34" style="font-weight:700">avant : les faces à retirer, en grisé</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="164.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M44.0,196.0C66.7,184.0 144.0,125.3 180.0,124.0C216.0,122.7 224.0,184.0 260.0,188.0C296.0,192.0 373.3,154.7 396.0,148.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="44.0" cy="196.0" r="5" fill="currentColor"/>
<text x="36.0" y="184.0" font-size="13" text-anchor="end">P0</text>
<circle cx="180.0" cy="124.0" r="5" fill="currentColor"/>
<text x="172.0" y="112.0" font-size="13" text-anchor="end">P1</text>
<circle cx="260.0" cy="188.0" r="5" fill="currentColor"/>
<text x="252.0" y="176.0" font-size="13" text-anchor="end">P2</text>
<circle cx="396.0" cy="148.0" r="5" fill="currentColor"/>
<text x="388.0" y="136.0" font-size="13" text-anchor="end">P3</text>
<g transform="translate(0 240)">
<text x="20" y="34" style="font-weight:700">après : les faces retirées, en pointillé</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="164.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M44.0,196.0C60.0,187.5 103.3,155.8 140.0,137.4C155.3,129.7 169.4,124.4 180.0,124.0C198.0,123.3 209.0,138.3 220.0,154.0C231.0,169.7 242.0,186.0 260.0,188.0C270.6,189.2 284.7,186.8 300.0,182.6C313.0,179.1 326.8,174.3 340.0,169.4C364.0,160.5 385.7,151.0 396.0,148.0" fill="none" style="stroke:var(--a)" stroke-width="2" stroke-dasharray="5 4" opacity=".7"/>
<path d="M44.0,196.0C60.0,187.5 103.3,155.8 140.0,137.4" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M220.0,154.0C231.0,169.7 242.0,186.0 260.0,188.0C270.6,189.2 284.7,186.8 300.0,182.6" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M340.0,169.4C364.0,160.5 385.7,151.0 396.0,148.0" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<circle cx="44.0" cy="196.0" r="5" fill="currentColor"/>
<text x="36.0" y="184.0" font-size="13" text-anchor="end">P0</text>
<rect x="134.5" y="131.9" width="11" height="11" style="fill:var(--c)" transform="rotate(45 140.0 137.4)"/>
<path d="M175.0,119.0L185.0,129.0M175.0,129.0L185.0,119.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="172.0" y="112.0" font-size="13" text-anchor="end">P1</text>
<rect x="214.5" y="148.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 220.0 154.0)"/>
<circle cx="260.0" cy="188.0" r="5" fill="currentColor"/>
<text x="252.0" y="176.0" font-size="13" text-anchor="end">P2</text>
<rect x="294.5" y="177.1" width="11" height="11" style="fill:var(--c)" transform="rotate(45 300.0 182.6)"/>
<rect x="334.5" y="163.9" width="11" height="11" style="fill:var(--c)" transform="rotate(45 340.0 169.4)"/>
<circle cx="396.0" cy="148.0" r="5" fill="currentColor"/>
<text x="388.0" y="136.0" font-size="13" text-anchor="end">P3</text>
</g>
<circle cx="20.0" cy="488.0" r="5" fill="currentColor"/>
<text x="32" y="492.5" font-size="13">point gardé</text>
<rect x="132.5" y="482.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 138.0 488.0)"/>
<text x="150" y="492.5" font-size="13">point posé sur le bord</text>
<path d="M339.0,483.0L349.0,493.0M339.0,493.0L349.0,483.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="356" y="492.5" font-size="13">point parti</text>
<path d="M14,510h20" style="stroke:var(--b)" stroke-width="3.5"/>
<text x="40" y="514.5" font-size="13">un morceau, une courbe à part</text>
</svg>
<!-- /figure:open -->
<figcaption>Une courbe ouverte au-dessus de deux trous. P1 est sur une face retirée : il part. La courbe franchit un bord quatre fois : segment P0–P1 en t = 0,706 ; P1–P2 en t = 0,5 ; P2–P3 en t = 0,294 puis 0,544. Entre ces deux dernières coupes, le segment passe au-dessus du second trou : il part. Restent trois courbes.</figcaption>
</figure>

<figure class="plate">
<!-- figure:closed -->
<svg viewBox="0 0 440 526" font-size="13" role="img" aria-label="Une courbe fermée au-dessus d'un trou: 1 / 1">
<text x="20" y="34" style="font-weight:700">avant : les faces à retirer, en grisé</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" style="fill:var(--a)" fill-opacity=".22" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M300.0,144.0C300.0,99.8 264.2,64.0 220.0,64.0C175.8,64.0 140.0,99.8 140.0,144.0C140.0,188.2 175.8,224.0 220.0,224.0C264.2,224.0 300.0,188.2 300.0,144.0" fill="none" stroke="currentColor" stroke-width="2.5"/>
<circle cx="300.0" cy="144.0" r="5" fill="currentColor"/>
<text x="292.0" y="132.0" font-size="13" text-anchor="end">P0</text>
<circle cx="220.0" cy="64.0" r="5" fill="currentColor"/>
<text x="212.0" y="52.0" font-size="13" text-anchor="end">P1</text>
<circle cx="140.0" cy="144.0" r="5" fill="currentColor"/>
<text x="132.0" y="132.0" font-size="13" text-anchor="end">P2</text>
<circle cx="220.0" cy="224.0" r="5" fill="currentColor"/>
<text x="212.0" y="212.0" font-size="13" text-anchor="end">P3</text>
<g transform="translate(0 240)">
<text x="20" y="34" style="font-weight:700">après : les faces retirées, en pointillé</text>
<rect x="20.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="20.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="60.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="100.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="140.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="180.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="220.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="260.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="260.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="124.0" width="40" height="40" fill="none" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/>
<rect x="300.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="300.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="340.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="44.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="84.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="124.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="164.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<rect x="380.0" y="204.0" width="40" height="40" style="fill:var(--b)" fill-opacity=".08" stroke="currentColor" stroke-opacity=".35"/>
<path d="M300.0,144.0C300.0,137.1 299.1,130.4 297.5,124.0C288.6,89.5 257.3,64.0 220.0,64.0C175.8,64.0 140.0,99.8 140.0,144.0C140.0,188.2 175.8,224.0 220.0,224.0C257.3,224.0 288.6,198.5 297.5,164.0C299.1,157.6 300.0,150.9 300.0,144.0" fill="none" style="stroke:var(--a)" stroke-width="2" stroke-dasharray="5 4" opacity=".7"/>
<path d="M297.5,124.0C288.6,89.5 257.3,64.0 220.0,64.0C175.8,64.0 140.0,99.8 140.0,144.0C140.0,188.2 175.8,224.0 220.0,224.0C257.3,224.0 288.6,198.5 297.5,164.0" fill="none" style="stroke:var(--b)" stroke-width="3.5"/>
<path d="M295.0,139.0L305.0,149.0M295.0,149.0L305.0,139.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="292.0" y="132.0" font-size="13" text-anchor="end">P0</text>
<rect x="292.0" y="118.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 297.5 124.0)"/>
<circle cx="220.0" cy="64.0" r="5" fill="currentColor"/>
<text x="212.0" y="52.0" font-size="13" text-anchor="end">P1</text>
<circle cx="140.0" cy="144.0" r="5" fill="currentColor"/>
<text x="132.0" y="132.0" font-size="13" text-anchor="end">P2</text>
<circle cx="220.0" cy="224.0" r="5" fill="currentColor"/>
<text x="212.0" y="212.0" font-size="13" text-anchor="end">P3</text>
<rect x="292.0" y="158.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 297.5 164.0)"/>
</g>
<circle cx="20.0" cy="488.0" r="5" fill="currentColor"/>
<text x="32" y="492.5" font-size="13">point gardé</text>
<rect x="132.5" y="482.5" width="11" height="11" style="fill:var(--c)" transform="rotate(45 138.0 488.0)"/>
<text x="150" y="492.5" font-size="13">point posé sur le bord</text>
<path d="M339.0,483.0L349.0,493.0M339.0,493.0L349.0,483.0" style="stroke:var(--a)" stroke-width="2.5"/>
<text x="356" y="492.5" font-size="13">point parti</text>
<path d="M14,510h20" style="stroke:var(--b)" stroke-width="3.5"/>
<text x="40" y="514.5" font-size="13">un morceau, une courbe à part</text>
</svg>
<!-- /figure:closed -->
<figcaption>Une courbe fermée au-dessus d'un trou. P0 est sur une face retirée : il part. La courbe est coupée en t = 0,156 sur P0–P1 et en t = 0,844 sur P3–P0. Elle s'ouvre là : il reste une seule courbe, ouverte, de cinq points.</figcaption>
</figure>

## Difficultés

| Piège | Solution |
|---|---|
| Le dessus d'une plaque mince tombe sur le dessous quand le dessus est supprimé | On ne cherche que les places tournées comme la face d'avant (produit scalaire ≥ −0,2). |
| Dissolve efface l'identité d'une face sans rien retirer | Le point reste si une face tournée pareil passe sous lui dans `REACH` sans que ce soit le bord. |
| Ramener le point du bord à un *t* de la courbe sur une surface courbe | Recherche locale, sur le segment du point de la ligne et ses deux voisins. |
| Plusieurs coupes dans un segment | Insérées du plus grand *t* au plus petit, *t* renormalisé. |
| Une coupe tombe sur un point de contrôle | Ignorée (bout) : le statut du point décide seul. |
| Un segment traverse un trou sans qu'aucun point de contrôle parte | Test en ¼, ½, ¾ du segment contre les points partis de la ligne. |
| Une courbe fermée | Ouverte au premier point retiré, ou après le premier segment coupé. |
| Pas d'identités (un remesh, un fichier d'avant la numérotation) | Repli : part ce qui est plus loin que `ORPHAN` et dont la place la plus proche est sur le bord. |
| Une face d'avant dont la normale est inconnue | Part si plus loin que `ORPHAN`, ou si sa place la plus proche est sur le bord. |

Les figures et leurs nombres sont calculés par `scripts/curves_cut_figures.py`.

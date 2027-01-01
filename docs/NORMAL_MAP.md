# Normal map: requirements

*[Version française](NORMAL_MAP.fr.md)*

The engine bakes the normal map itself, not Blender: decided by Marc. The computation is here; the panel that asks for it belongs to openclare PRO.

## What is baked

- **NRM-01** From a detailed surface (the *source*) and a plainer one with a UV map (the *target*), the engine makes a normal map in tangent space, of the width and height asked for.
- **NRM-02** Each texel whose centre is under a face of the target is covered: it is read once, at that centre, unless the map is smoothed (NRM-24).
- **NRM-03** The source is read as it is shaded: its normals smooth where it is smooth, those of its faces where it is flat, the two sides of a hard edge each with their own.
- **NRM-04** A bake that cannot be made (no size, a reach that is not positive, arrays that do not match, a face that names no vertex) gives an error that says why.

## Where the source is read

- **NRM-05** From the point of the target the texel stands for, the source is looked for along the normal of the target, both ways, no farther than the *reach*.
- **NRM-06** Only what faces the way the target does is taken, and the nearest of it. The other side of a finger is never read.
- **NRM-07** The direction followed is blended between the normals of the vertices of the target, which do not jump at a hard edge: the source is read without a gap on both sides of it.
- **NRM-08** Where nothing is met, the nearest point of the source within the reach that faces the way the target does is read. Where there is none, the texel has the flat colour. Both are counted (*astray*).
- **NRM-09** A source that goes through the target, as the flat sides of a mechanical part do, is met there.

## The frame

- **NRM-10** The map is written in the frame of MikkTSpace, which Blender, Unreal and Unity read it back in: the normal and the tangent blended between the corners of the triangle, not brought back to length 1, and the bitangent made of the two.
- **NRM-11** The normals of the corners of the target are given, hard edges included.
- **NRM-12** The tangents of the corners are given too, as Blender's `Mesh.calc_tangents` has them, or computed by the engine on the triangles given.
- **NRM-13** The engine's tangents are those of Blender on a mesh of triangles. On quads they are not: Blender takes them whole, the engine by their two triangles. The tangents to give are those of the mesh that will be shown.
- **NRM-14** An island laid mirrored has its bitangent the other way, and never shares a tangent with one that is not.

## The colours

- **NRM-15** Red goes along u, green along v, blue out of the surface, from 0 to 1 with 0.5 for none: (0.5, 0.5, 1) is the normal of the target.
- **NRM-16** Green looks up the image (OpenGL: Blender, Unity) or down (DirectX: Unreal), as asked for. Nothing else changes.
- **NRM-17** Where the source leans back past the plane of the target, blue is under 0.5, and is left so.

## Round the islands

- **NRM-18** The texels within the *padding* of a face go on from it, so that a renderer reading between two texels on a seam finds the same normal on both sides.
- **NRM-19** Where going on over a texel would turn the normal into the target, the normal of the edge is kept.
- **NRM-20** A texel no face covers and no padding reaches holds no number: what makes the image fills it.

## Smoothing

One reading picks one point of what a texel covers: detail finer than a texel then comes out as grain. Smoothing is asked for, and off by default.

- **NRM-24** A texel may be read *n* times a side, evenly over it, *n* from 1 to 8: it holds the mean of the normals read, brought back to length 1. With *n* = 1, the default, it is read at its centre, and the map is as without smoothing.
- **NRM-25** Of the points read, those on a face of the target count, whichever face it is: the mean is that of the surface the texel covers. A covered texel then holds the mean of the covered texels of a map *n* times as wide. Where no point is on a face (a face thinner than the points are apart), the texel is read at its centre.
- **NRM-26** A texel past an island (NRM-18) is read at as many points, each going on as its centre does.
- **NRM-27** Which texels are covered does not change. A texel counts as *astray* when more than half of its readings are.

`bench/smoothing.py` measures what smoothing gains, against a map of 64 readings a texel, and what it costs.

## Beside Cycles

`bench/normal_map.py` bakes the same objects with Cycles (*Selected to Active*, one sample) and with the engine, on the same UV maps, tangents and size, and measures the angle between the two normals in each texel. Blender 5.3.1.

Triangles, texels a side, and the angle between the two maps:

| Case | Source | Target | Size | Mean | Median | 99 % under | Worst | Over 1° | Over 5° |
|---|---|---|---|---|---|---|---|---|---|
| `panel`: box, hard blocks, flat | 2,860 | 12 | 1024 | 0.029° | 0.0016° | 0.002° | 81° | 0.04 % | 0.04 % |
| `part`: mechanical part, rounded edges | 2,238 | 406 | 1024 | 0.002° | 0.0015° | 0.022° | 0.5° | 0.00 % | 0.00 % |
| `ogre`: sculpt, quads | 199,764 | 6,096 | 1024 | 0.605° | 0.0037° | 0.067° | 167° | 0.94 % | 0.93 % |
| `ogre-flat`: same, source shaded flat | 199,764 | 6,096 | 1024 | 0.612° | 0.0024° | 4.597° | 172° | 1.11 % | 0.99 % |
| `ogre-triangles`: same, target in triangles | 199,764 | 6,096 | 1024 | 0.581° | 0.0037° | 0.062° | 169° | 0.92 % | 0.90 % |
| `ogre-mirrored`: same, every other island mirrored | 199,764 | 6,096 | 1024 | 0.596° | 0.0046° | 0.081° | 159° | 0.93 % | 0.92 % |
| `rose`: thin petals | 140,336 | 6,650 | 1024 | 23.183° | 0.0237° | 163.550° | 180° | 28.64 % | 28.46 % |
| `ogre_hp`: the whole sculpt | 4,686,394 | 6,052 | 2048 | 0.719° | 0.0031° | 12.005° | 169° | 1.11 % | 1.09 % |

- **NRM-21** Where both read the same place, the two maps are the same: half the texels are within 0.005 degrees of each other on every shape but *rose* (0.03).
- **NRM-22** They differ where several sheets are within the reach: Cycles takes the first one met from outside, the engine the nearest that faces the way the target does (NRM-06). Read again by Blender's own ray casting, each by its rule, that is 83 to 98 %, by the case, of the texels more than 1 degree apart.
- **NRM-23** The rest is an edge of the source the ray falls on or brushes, or the place where Cycles meets nothing and the engine takes the nearest point. The script counts what no check explains.

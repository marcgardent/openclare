/*
 * openclare.h: the C interface of openclare, automatic quad retopology.
 *
 * Copyright 2026 Marc Gardent. GPL-3.0-or-later.
 *
 * Written by hand from crates/openclare-capi/src/lib.rs, and changed with it:
 * the release workflow compares the two (with cbindgen) and compiles a test
 * against this header on Linux, Windows and macOS.
 *
 * The library is libopenclare_capi.so (Linux), libopenclare_capi.dylib
 * (macOS) or openclare_capi.dll (Windows, linked through openclare_capi.dll.lib).
 *
 * Ownership, in short:
 * - Arrays and texts given to the library belong to the caller; they are
 *   read during the call only, never kept.
 * - The calls that do work (openclare_remesh, openclare_remesh_watched,
 *   openclare_bake_height, openclare_bake_normal,
 *   openclare_analyse, openclare_hard_edges, openclare_hard_edge_finder,
 *   openclare_hard_edge_finder_find, openclare_forms, openclare_forms_until,
 *   openclare_reflection_check,
 *   openclare_reflection_repair, openclare_project_level,
 *   openclare_surface, openclare_surface_lay, openclare_patcher,
 *   openclare_patcher_fill) never return
 *   NULL: they return a handle, which holds either what was made or the
 *   reason it was not. Each handle is freed by its own function, once:
 *   openclare_result_free, openclare_baked_free, openclare_level_free,
 *   openclare_analysis_free,
 *   openclare_hard_edges_free, openclare_hard_edge_finder_free,
 *   openclare_forms_free, openclare_reflection_free, openclare_repair_free,
 *   openclare_surface_free, openclare_laid_free, openclare_patcher_free,
 *   openclare_patches_free, openclare_hurry_free, openclare_stop_free.
 *   Freeing NULL is allowed.
 * - The copy functions write into arrays the caller allocates, of the size
 *   the matching count function gives.
 * - Texts returned by the library (versions, errors, reports) belong to it:
 *   never free them. The version is valid for ever; the others until their
 *   handle is freed.
 * - Every function taking a handle accepts NULL and then does nothing,
 *   returns 0, or returns an empty text (an error text for _error).
 * - Nothing unwinds into the caller: a failure inside the library comes back
 *   as the error of the handle.
 */

#ifndef OPENCLARE_H
#define OPENCLARE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* ------------------------------------------------------------------------ */
/* Version                                                                  */
/* ------------------------------------------------------------------------ */

/*
 * Version of the library, as "major.minor.patch". Static text: never free it.
 */
const char *openclare_version(void);

/* ------------------------------------------------------------------------ */
/* Threads                                                                  */
/* ------------------------------------------------------------------------ */

/*
 * Bounds the threads of every computation begun from now on, by any thread, to
 * `threads` (and no more than the machine has); 0, the default, takes the
 * bound away, and the engine then takes what the environment variable
 * OPENCLARE_THREADS says for the work it shares out itself, or all the threads
 * of the machine. While set, it wins over that variable. With a bound, the
 * parallel work runs on a pool of that many threads while the thread that
 * asked for it waits; no result changes. The bound holds for each computation:
 * two run at the same time each add the work of their own thread.
 */
void openclare_set_threads(size_t threads);

/* ------------------------------------------------------------------------ */
/* Remeshing                                                                */
/* ------------------------------------------------------------------------ */

/* What openclare_remesh gives back. Opaque; free with openclare_result_free. */
typedef struct OpenclareResult OpenclareResult;

/*
 * Called when a stage of the run begins, with its name ("cross field", or
 * "piece 3 of 12: cross field"; valid during the call only) and the `user`
 * pointer given to openclare_remesh. Return 0 to go on, anything else to
 * stop the run: the result then holds the error "stopped on request".
 * On a model in several pieces, which are meshed at the same time, each
 * piece begins "done" once it is meshed ("piece 3 of 12: done").
 * In a run watched (openclare_remesh_watched with an on_shape and stages),
 * called too with a name, " = " and a number ("tris = 30164", "piece 3 of
 * 12: poles = 148"), when a stage has counted what it made: the triangles
 * of the work mesh (tris), the poles of the field (poles), the rectangles of
 * the T-mesh (rects), its arcs given a length (lengths), the quads (quads),
 * the searches of the quantization ended so far (searches) and how many go
 * side by side (searches at once). A count is no stage.
 */
typedef int32_t (*OpenclareOnStage)(const char *stage, void *user);

/* In the flags of a guide curve: its last point joins the first. */
#define OPENCLARE_CURVE_CLOSED 1
/* In the flags of a guide curve: the edges along it are hard edges of the
 * result, marked sharp and creased, and not only a line of edges. */
#define OPENCLARE_CURVE_SHARP 2
/* In the flags of a guide curve: the quads may let go of it where they
 * cannot follow it. Without it a curve is locked: hard edges give way to
 * it, and if it still cannot be followed the remesh fails, naming it. */
#define OPENCLARE_CURVE_FREE 4
/* In the flags of a line given with the guide curves, after them all: it is
 * none of them, but runs along hard edges found on the shape. Where the
 * result has edges along it, the fitter limit-surface creases them in full,
 * whatever their angle; nothing else changes. */
#define OPENCLARE_CURVE_HARD 8

/*
 * Remeshes a triangle mesh into quads.
 *
 * - positions: 3 * vertex_count coordinates, x y z per vertex.
 * - triangles: 3 * triangle_count indices: of vertices if corner_vertices
 *   is NULL, of corners otherwise.
 * - corner_vertices: NULL, or the vertex of each of corner_count corners
 *   (the way Blender stores faces).
 * - density: NULL, or one weight per vertex from 0 (least dense) to 1 (most
 *   dense).
 * - triangle_groups: NULL, or a group for each triangle (its material, say).
 *   openclare_result_copy_face_groups gives the group of each face of the
 *   quad mesh, which has a line of edges where two groups meet, unless the
 *   settings say group_lines = false.
 * - edges, edge_count: NULL and 0, or edge_count edges of the mesh, two
 *   vertices each, for the quad mesh to have lines of edges along and keep
 *   as hard edges, whatever their angle: the edges a modeller marked sharp,
 *   say. They go in as sharp guide curves through their vertices, joined
 *   into chains: hard edges of the result, marked sharp and creased.
 * - curve_points, curve_sizes, curve_flags, curve_count: guide curves, lines
 *   on the surface for the quad mesh to have edges along. curve_count curves,
 *   one after the other in curve_points (x y z per point), with as many
 *   points each as curve_sizes says, and in curve_flags what each is
 *   (OPENCLARE_CURVE_CLOSED, OPENCLARE_CURVE_SHARP, or both; curve_flags may
 *   be NULL for none). All NULL and 0 for no curve. Last may come the hard
 *   edges found on the shape, which are no curves: see OPENCLARE_CURVE_HARD.
 * - pole_points, pole_valences, pole_count: poles placed by the user, x y z
 *   each, and the valence the vertex of the quad mesh there is to have, 3 or
 *   5. The others are placed freely; openclare_result_copy_poles tells which
 *   of the result answers which. Both NULL and 0 for none.
 * - preset: NULL or "" for the default one, or the name of a shipped preset:
 *   "organic", "animation", "hard-surface".
 * - settings: NULL, or "key = value" lines that adjust the preset, such as
 *   "quads = 3000\n".
 * - on_stage: NULL, or a function called as each stage begins, with user,
 *   from the thread that called openclare_remesh.
 *
 * The arrays must hold what their counts say, and the texts end with a NUL;
 * they are read during the call only.
 *
 * Never returns NULL. Ask openclare_result_ok whether the result holds a
 * mesh; free it with openclare_result_free in either case.
 */
OpenclareResult *openclare_remesh(const float *positions,
                                  size_t vertex_count,
                                  const uint32_t *triangles,
                                  size_t triangle_count,
                                  const uint32_t *corner_vertices,
                                  size_t corner_count,
                                  const float *density,
                                  const uint32_t *triangle_groups,
                                  const uint32_t *edges,
                                  size_t edge_count,
                                  const float *curve_points,
                                  const uint32_t *curve_sizes,
                                  const uint8_t *curve_flags,
                                  size_t curve_count,
                                  const float *pole_points,
                                  const uint8_t *pole_valences,
                                  size_t pole_count,
                                  const char *preset,
                                  const char *settings,
                                  OpenclareOnStage on_stage,
                                  void *user);

/*
 * Called with what a stage shows of its work, as it comes, and the `user`
 * pointer given to openclare_remesh_watched, from the thread that called it.
 * `path` is "stage/layer", then "/piece-NNN" on a model in several pieces;
 * the surface each stage draws on ("stage/surface") is not sent: it is the
 * host's mesh, nearly. `kind` is one of the OPENCLARE_SHAPE_ kinds:
 * `positions` holds `position_count` points (x y z each); `indices`
 * (`index_count`) and `counts` (`count_count`) say how they are joined, as
 * each kind says; `values` is NULL or one number per point; `colour` is
 * 0xRRGGBB. Every array, NULL where the kind has none, is valid during the
 * call only.
 */
typedef void (*OpenclareOnShape)(const char *path,
                                 uint32_t kind,
                                 const float *positions,
                                 size_t position_count,
                                 const uint32_t *indices,
                                 size_t index_count,
                                 const uint32_t *counts,
                                 size_t count_count,
                                 const float *values,
                                 uint32_t colour,
                                 void *user);

/* Polylines: `counts` gives how many of the points each has, in order. */
#define OPENCLARE_SHAPE_LINES 0
/* Points alone. */
#define OPENCLARE_SHAPE_POINTS 1
/* Triangles: `indices` gives three points each. */
#define OPENCLARE_SHAPE_TRIANGLES 2
/* Polygons (quads, mostly): `counts` gives how many corners each has,
 * `indices` their points, one polygon after the other. */
#define OPENCLARE_SHAPE_POLYGONS 3

/*
 * A host's wish that a run end soon with the best it has found so far: the
 * search that closes the loops stops, the best grid found is kept and
 * meshed, and nothing is tried again. Opaque; free with openclare_hurry_free
 * once no run uses it.
 */
typedef struct OpenclareHurry OpenclareHurry;

/* A new hurry, not set. Never NULL. */
OpenclareHurry *openclare_hurry_new(void);

/* Sets `hurry`, from any thread: the run that was given it ends as soon as
 * it has a mesh to give. Does nothing with NULL. */
void openclare_hurry_set(const OpenclareHurry *hurry);

/* Frees a hurry no run still uses; NULL is allowed. */
void openclare_hurry_free(OpenclareHurry *hurry);

/*
 * A host's wish that a computation be dropped: it ends soon, and makes
 * nothing. Opaque; free with openclare_stop_free once nothing uses it.
 */
typedef struct OpenclareStop OpenclareStop;

/* A new stop, not set, for openclare_forms_until. Never NULL. */
OpenclareStop *openclare_stop_new(void);

/* Sets `stop`, from any thread: the computation that was given it ends soon,
 * and its handle says it was stopped. Does nothing with NULL. */
void openclare_stop_set(const OpenclareStop *stop);

/* Frees a stop nothing still uses; NULL is allowed. */
void openclare_stop_free(OpenclareStop *stop);

/*
 * openclare_remesh, showing the host what the stages do as they go and
 * letting it hurry the run.
 *
 * - on_shape: NULL, or a function to call with what each stage wanted shows.
 * - stages: NULL, or the stages whose shapes are wanted, by name, separated
 *   by commas: "cross-field", "singularities" (the cross field and its
 *   poles), "tracing" (the traces of the T-mesh as they grew, in
 *   "tracing/grown-01" to "-12"), "layout" (the T-mesh: its cuts, nodes and
 *   rectangles filled, "layout/patches", one value per point: its colour,
 *   from 0 to 5), "quantization" (each better grid the closing of the loops
 *   finds, "quantization/best-grid", meshed and not yet settled on the
 *   surface; and, a few times a second while it searches, the grid of the
 *   lengths a search under way stands at, "quantization/trying", often not
 *   sound, never kept), "meshing", "relaxation", "result".
 * - hurry: NULL, or a hurry the host may set while the run goes on; the
 *   report then says "hurried = 1".
 * - forms_positions, forms_vertex_count, forms_triangles,
 *   forms_triangle_count: NULL and 0, or the forms of the mesh (see
 *   openclare_forms), three floats per vertex and three vertices per
 *   triangle. The remesh is then decided on them, with no angle for hard
 *   edges: the sizes from the shape and the directions of the rows are read
 *   there, the density, the groups, the curves and the poles carried over
 *   from the mesh; the quads are laid on the mesh.
 */
OpenclareResult *openclare_remesh_watched(const float *positions,
                                          size_t vertex_count,
                                          const uint32_t *triangles,
                                          size_t triangle_count,
                                          const uint32_t *corner_vertices,
                                          size_t corner_count,
                                          const float *density,
                                          const uint32_t *triangle_groups,
                                          const uint32_t *edges,
                                          size_t edge_count,
                                          const float *curve_points,
                                          const uint32_t *curve_sizes,
                                          const uint8_t *curve_flags,
                                          size_t curve_count,
                                          const float *pole_points,
                                          const uint8_t *pole_valences,
                                          size_t pole_count,
                                          const char *preset,
                                          const char *settings,
                                          OpenclareOnStage on_stage,
                                          OpenclareOnShape on_shape,
                                          const char *stages,
                                          const OpenclareHurry *hurry,
                                          const float *forms_positions,
                                          size_t forms_vertex_count,
                                          const uint32_t *forms_triangles,
                                          size_t forms_triangle_count,
                                          void *user);

/*
 * The functions below take a result from openclare_remesh not yet freed, or
 * NULL.
 */

/* 1 if the result holds a mesh, 0 if it holds an error (or is NULL). */
int32_t openclare_result_ok(const OpenclareResult *result);

/* Why there is no mesh; "" if there is one. Owned by the result: valid until
 * it is freed, not to be freed. */
const char *openclare_result_error(const OpenclareResult *result);

/* What happened, as "key = value" lines: quads made, pieces, seconds. Owned
 * by the result: valid until it is freed, not to be freed. */
const char *openclare_result_report(const OpenclareResult *result);

/* Vertices of the quad mesh. */
size_t openclare_result_vertex_count(const OpenclareResult *result);

/* Faces of the quad mesh. */
size_t openclare_result_face_count(const OpenclareResult *result);

/* Corners of all the faces together: four per quad. */
size_t openclare_result_corner_count(const OpenclareResult *result);

/* Writes the coordinates of the vertices, x y z each, into positions, which
 * has room for 3 * openclare_result_vertex_count floats. */
void openclare_result_copy_positions(const OpenclareResult *result, float *positions);

/* Writes the faces: into sizes, how many corners each has (room for
 * openclare_result_face_count numbers); into corners, the vertex of each
 * corner, face after face (room for openclare_result_corner_count). Nothing
 * is written if either is NULL. */
void openclare_result_copy_faces(const OpenclareResult *result, uint32_t *sizes, uint32_t *corners);

/* Layers of texture coordinates, for openclare_result_copy_uv.
 * The grid: every quad a unit square, coordinates in whole numbers of quads,
 * parts of the surface on top of each other; for patterns along the edge
 * flow. */
#define OPENCLARE_UV_GRID 0
/* The atlas: islands that cover nothing twice, packed into the unit square;
 * for painting. Its cuts are given by openclare_result_copy_seams. */
#define OPENCLARE_UV_ATLAS 1

/* Writes a layer of texture coordinates, u v for each corner of each face,
 * in the order of openclare_result_copy_faces, into coordinates (room for
 * 2 * openclare_result_corner_count floats). Returns 1 if it did, 0 if layer
 * is not one of the two, coordinates is NULL or the layers could not be worked
 * out. The layers are worked out on the first call that needs them. */
int32_t openclare_result_copy_uv(const OpenclareResult *result, uint32_t layer, float *coordinates);

/* How many edges the atlas is cut along; 0 if the layers could not be worked
 * out, which openclare_result_copy_uv tells. */
size_t openclare_result_seam_count(const OpenclareResult *result);

/* Writes the seams of the atlas, two vertices per edge, into vertices (room
 * for 2 * openclare_result_seam_count numbers). */
void openclare_result_copy_seams(const OpenclareResult *result, uint32_t *vertices);

/* How many edges of the mesh run along a hard edge of the input. */
size_t openclare_result_hard_edge_count(const OpenclareResult *result);

/* Writes the edges along a hard edge of the input, two vertices per edge,
 * into vertices (room for 2 * openclare_result_hard_edge_count numbers). */
void openclare_result_copy_hard_edges(const OpenclareResult *result, uint32_t *vertices);

/* How many edges of the mesh run along a guide curve. */
size_t openclare_result_curve_edge_count(const OpenclareResult *result);

/* Writes the edges along a guide curve, two vertices per edge, into vertices
 * (room for 2 * openclare_result_curve_edge_count numbers), and the index of
 * the curve each runs along, among the curves given to openclare_remesh, into
 * curves (room for openclare_result_curve_edge_count numbers). Either may be
 * NULL. */
void openclare_result_copy_curve_edges(const OpenclareResult *result, uint32_t *vertices, uint32_t *curves);

/* How many irregular vertices the mesh has away from its borders. */
size_t openclare_result_pole_count(const OpenclareResult *result);

/* Writes the irregular vertices of the mesh away from its borders: where each
 * lies on the input, as a triangle of it into triangles, three barycentric
 * coordinates into barycentric and the point, x y z, into points (room for
 * 3 * openclare_result_pole_count numbers each); its valence into valences;
 * and into imposed the index of the pole given to openclare_remesh it
 * answers, or -1 for one placed freely. Any may be NULL. */
void openclare_result_copy_poles(const OpenclareResult *result, uint32_t *triangles, float *barycentric,
                                 float *points, uint8_t *valences, int32_t *imposed);

/* Writes the group of the input each face lies in, one number per face, into
 * groups (room for openclare_result_face_count numbers). Returns 1, or 0 and
 * writes nothing if the input came without groups. */
int32_t openclare_result_copy_face_groups(const OpenclareResult *result, uint32_t *groups);

/* How many edges carry a crease: those to keep sharp, wholly or in part,
 * when the mesh is subdivided. */
size_t openclare_result_crease_count(const OpenclareResult *result);

/* Writes the creased edges, two vertices per edge, into vertices (room for
 * 2 * openclare_result_crease_count numbers), and their weights from 0
 * (smooth) to 1 (sharp) into weights (room for openclare_result_crease_count).
 * Nothing is written if either is NULL. */
void openclare_result_copy_creases(const OpenclareResult *result, uint32_t *vertices, float *weights);

/* Frees a result, and the texts it gave. NULL is fine; twice is not. */
void openclare_result_free(OpenclareResult *result);

/* ------------------------------------------------------------------------ */
/* Baking                                                                   */
/* ------------------------------------------------------------------------ */

/* What openclare_bake_height and openclare_bake_normal give back. Opaque;
 * free with openclare_baked_free. */
typedef struct OpenclareBaked OpenclareBaked;

/*
 * Bakes the height of a detailed surface above a plainer one into a texture:
 * for each texel, how far the source is from the target along the normal of
 * the target, signed, in the unit of the meshes.
 *
 * - positions, normals: 3 * vertex_count floats each, the target.
 * - triangles: 3 * triangle_count indices of its vertices.
 * - uvs: 6 * triangle_count floats, u and v for each corner of each
 *   triangle, (0, 0) at the bottom left of the texture.
 * - source_positions (3 * source_vertex_count floats), source_triangles
 *   (3 * source_triangle_count indices): the detailed surface.
 * - width, height: the size of the texture in texels.
 * - reach: how far from the target the source is looked for.
 * - padding: texels filled round the faces from their neighbours.
 *
 * The arrays are read during the call only. Never returns NULL; free the
 * handle with openclare_baked_free.
 */
OpenclareBaked *openclare_bake_height(const float *positions,
                                      const float *normals,
                                      size_t vertex_count,
                                      const uint32_t *triangles,
                                      const float *uvs,
                                      size_t triangle_count,
                                      const float *source_positions,
                                      size_t source_vertex_count,
                                      const uint32_t *source_triangles,
                                      size_t source_triangle_count,
                                      uint32_t width,
                                      uint32_t height,
                                      float reach,
                                      uint32_t padding);

/*
 * Bakes the normals of a detailed surface into a texture for a plainer one: a
 * normal map in tangent space, in the frame of MikkTSpace, which Blender,
 * Unreal and Unity read it in.
 *
 * - positions, normals: 3 * vertex_count floats each, the target; the source
 *   is looked for along these normals, which have no jump at a hard edge.
 * - triangles: 3 * triangle_count indices of its vertices.
 * - uvs: 6 * triangle_count floats, u and v for each corner of each
 *   triangle, (0, 0) at the bottom left of the texture.
 * - corner_normals: 9 * triangle_count floats, the normal each corner of each
 *   triangle is shaded with, hard edges and flat faces included.
 * - corner_tangents: 12 * triangle_count floats, for each corner its tangent
 *   and the sign of its bitangent, as Blender's Mesh.calc_tangents gives
 *   them; NULL for those of MikkTSpace on the triangles given.
 * - source_positions (3 * source_vertex_count floats), source_triangles
 *   (3 * source_triangle_count indices): the detailed surface.
 * - source_normals: 9 * source_triangle_count floats, the normal of each
 *   corner of each of its triangles: that of the face where it is shaded
 *   flat.
 * - width, height: the size of the texture in texels.
 * - reach: how far from the target the source is looked for.
 * - padding: texels filled round the faces from their neighbours.
 * - green_down: 0 for a green that looks up the texture (OpenGL: Blender,
 *   Unity), anything else for one that looks down (DirectX: Unreal).
 * - samples: readings a side of each texel, of which it holds the mean, 1 to
 *   8; 1 reads it once, at its centre.
 *
 * The arrays are read during the call only. Never returns NULL; free the
 * handle with openclare_baked_free.
 */
OpenclareBaked *openclare_bake_normal(const float *positions,
                                      const float *normals,
                                      size_t vertex_count,
                                      const uint32_t *triangles,
                                      const float *uvs,
                                      const float *corner_normals,
                                      const float *corner_tangents,
                                      size_t triangle_count,
                                      const float *source_positions,
                                      size_t source_vertex_count,
                                      const uint32_t *source_triangles,
                                      const float *source_normals,
                                      size_t source_triangle_count,
                                      uint32_t width,
                                      uint32_t height,
                                      float reach,
                                      uint32_t padding,
                                      int32_t green_down,
                                      uint32_t samples);

/* The functions below take a handle from openclare_bake_height or
 * openclare_bake_normal not yet freed, or NULL. */

/* 1 if there is a texture, 0 if not or if baked is NULL. */
int32_t openclare_baked_ok(const OpenclareBaked *baked);

/* Why there is no texture; "" if there is one. Owned by the handle. */
const char *openclare_baked_error(const OpenclareBaked *baked);

/* What happened, as "key = value" lines: texels covered, texels where the
 * source was not found along the normal, least and greatest height (of a bake
 * of heights), seconds. Owned by the handle. */
const char *openclare_baked_report(const OpenclareBaked *baked);

/* Copies the texture into values (room for it), row after row from the bottom,
 * NaN where no face of the target lies: width * height heights; or, of a bake
 * of normals, 3 * width * height floats, the red, green and blue of each texel
 * from 0 to 1, where (0.5, 0.5, 1) is the normal of the target. */
void openclare_baked_copy(const OpenclareBaked *baked, float *values);

/* Frees a handle of a bake, and its texts. NULL is fine; twice is not. */
void openclare_baked_free(OpenclareBaked *baked);

/* ------------------------------------------------------------------------ */
/* Subdivision levels                                                       */
/* ------------------------------------------------------------------------ */

/* What openclare_project_level gives back. Opaque; free with
 * openclare_level_free. */
typedef struct OpenclareLevel OpenclareLevel;

/*
 * Places a subdivision level on its source: each vertex onto the side of
 * the source that faces its way, no farther than its reach, a vertex inside
 * a creased line onto the source's hard edges, faces that fold taken back
 * (the guarded projection of the Multires, PRO #6).
 *
 * - positions: 3 * vertex_count floats, the level as the subdivision left it.
 * - quads: 4 * quad_count indices of its vertices.
 * - crease_edges: 2 * crease_count indices, the creased edges of the level;
 *   crease_weights: their crease_count weights. Both may be NULL when
 *   crease_count is 0.
 * - cage_face: quad_count indices, for each face of the level the face of
 *   the cage it was subdivided from, of cage_face_count; or NULL. Given,
 *   the missing detail is also measured over each cage face, and each told
 *   what it calls for (openclare_level_copy_missing,
 *   openclare_level_copy_verdict).
 * - previous_missing: cage_face_count floats, what
 *   openclare_level_copy_missing gave for the level below; or NULL, for the
 *   first level.
 * - source_positions (3 * source_vertex_count floats), source_triangles
 *   (3 * source_triangle_count indices): the source.
 * - settings: "key = value" lines (reach, far, stretch, hug, tilt,
 *   crease_angle, samples, seed, target, stall, stuck), or NULL for the
 *   defaults.
 *
 * The arrays are read during the call only. Never returns NULL; free the
 * handle with openclare_level_free.
 */
OpenclareLevel *openclare_project_level(const float *positions,
                                        size_t vertex_count,
                                        const uint32_t *quads,
                                        size_t quad_count,
                                        const uint32_t *crease_edges,
                                        const float *crease_weights,
                                        size_t crease_count,
                                        const uint32_t *cage_face,
                                        size_t cage_face_count,
                                        const float *previous_missing,
                                        const float *source_positions,
                                        size_t source_vertex_count,
                                        const uint32_t *source_triangles,
                                        size_t source_triangle_count,
                                        const char *settings);

/* The functions below take a handle from openclare_project_level not yet
 * freed, or NULL. */

/* 1 if the level was placed, 0 if not or if level is NULL. */
int32_t openclare_level_ok(const OpenclareLevel *level);

/* Why the level was not placed; "" if it was. Owned by the handle. */
const char *openclare_level_error(const OpenclareLevel *level);

/* What happened, as "key = value" lines: the count of vertices in each
 * status, the missing detail and stretched edges of the level once placed
 * and the advice (done; more, some cage faces above the target still
 * gaining; denser, none of them), unless samples = 0; with cage faces,
 * the count of those that want more quads round them (denser_faces) and of
 * those above the target; seconds. Owned by the handle. */
const char *openclare_level_report(const OpenclareLevel *level);

/* Copies where the vertices now are, 3 floats each, into positions. */
void openclare_level_copy_positions(const OpenclareLevel *level, float *positions);

/* Copies what became of each vertex, one byte each, into status: 0 moved,
 * 1 onto a hard edge, 2 stopped by the reach, 3 nothing found, 4 taken
 * back, 5 held. */
void openclare_level_copy_status(const OpenclareLevel *level, uint8_t *status);

/* Copies what the level misses of the source over each cage face,
 * cage_face_count floats, in percent of the diagonal of the source's
 * bounding box: the 99th percentile of the distances from the points spread
 * on the source closest to that face's part of the level, 0 where no point
 * is. Copies nothing without cage faces, or with samples = 0. */
void openclare_level_copy_missing(const OpenclareLevel *level, float *missing);

/* Copies what each cage face calls for, cage_face_count bytes: 0 below the
 * target; 1 above it and still gaining, another level helps; 2 above it and
 * no longer gaining, or its vertices found little of the source: more quads
 * round it in the cage. Copies nothing when openclare_level_copy_missing
 * does not. */
void openclare_level_copy_verdict(const OpenclareLevel *level, uint8_t *verdict);

/* Frees a handle of a level, and its texts. NULL is fine; twice is not. */
void openclare_level_free(OpenclareLevel *level);

/* ------------------------------------------------------------------------ */
/* Analysis                                                                 */
/* ------------------------------------------------------------------------ */

/* What openclare_analyse gives back: a shape measured once, to be asked as
 * often as wanted how many quads a largest and a smallest quad make of it.
 * Opaque; free with openclare_analysis_free. */
typedef struct OpenclareAnalysis OpenclareAnalysis;

/*
 * Measures what a shape calls for, without meshing it.
 *
 * - positions: 3 * vertex_count floats; triangles: 3 * triangle_count
 *   indices of vertices.
 * - preset, settings: as for openclare_remesh, NULL for none. The
 *   adaptivity, the quads round a thin part and the contrast of the paint
 *   count; the target does not.
 * - density: NULL, or one weight per vertex, from 0 to 1.
 *
 * The arrays and texts are read during the call only. Never returns NULL;
 * free the handle with openclare_analysis_free.
 */
OpenclareAnalysis *openclare_analyse(const float *positions,
                                     size_t vertex_count,
                                     const uint32_t *triangles,
                                     size_t triangle_count,
                                     const char *preset,
                                     const char *settings,
                                     const float *density);

/* The functions below take a handle from openclare_analyse not yet freed, or
 * NULL. */

/* 1 if the shape was analysed, 0 if not or if analysis is NULL. */
int32_t openclare_analysis_ok(const OpenclareAnalysis *analysis);

/* Why the shape could not be analysed; "" if it was. Owned by the handle. */
const char *openclare_analysis_error(const OpenclareAnalysis *analysis);

/* The smallest quad edge to go with largest, the largest the user asked for,
 * written to *smallest. Returns 1, or 0 when there is no analysis or largest
 * is not a size. */
int32_t openclare_analysis_smallest(const OpenclareAnalysis *analysis, double largest, double *smallest);

/* A largest and a smallest quad edge that make about quads quads, written to
 * *largest and *smallest. Returns 1, or 0 when there is no analysis or quads
 * is not a number of quads. */
int32_t openclare_analysis_proposal_for(const OpenclareAnalysis *analysis,
                                        double quads,
                                        double *largest,
                                        double *smallest);

/* The share of the surface on thin parts at the scale of largest (parts that
 * ask for quads smaller than it to go round them), to *share, and the share
 * of those that get the quads round them asked for with smallest for the
 * smallest quad, to *served, both from 0 to 1. Returns 1, or 0 when there is
 * no analysis or the sizes are not 0 < smallest <= largest. */
int32_t openclare_analysis_thin(const OpenclareAnalysis *analysis,
                                double largest,
                                double smallest,
                                double *share,
                                double *served);

/* How many quads quads between smallest and largest make, written to *quads,
 * and the share of the surface that calls for smaller ones, from 0 to 1, to
 * *below. Returns 1, or 0 when there is no analysis or the sizes are not
 * 0 < smallest <= largest. */
int32_t openclare_analysis_count(const OpenclareAnalysis *analysis,
                                 double largest,
                                 double smallest,
                                 double *quads,
                                 double *below);

/* For each vertex given to openclare_analyse, the edge its quads would have
 * with quads between smallest and largest, to sizes (NaN for a piece that
 * could not be looked at), and 1 in coarser where its shape calls for smaller
 * quads than the smallest, 0 elsewhere. sizes and coarser have room for one
 * number per vertex. Returns 1, or 0 when there is no analysis. */
int32_t openclare_analysis_vertices(const OpenclareAnalysis *analysis,
                                    double largest,
                                    double smallest,
                                    float *sizes,
                                    uint8_t *coarser);

/* For each vertex given to openclare_analyse, the edge its quads would have
 * with `quads` quads asked for, to sizes (room for one number per vertex;
 * NaN for a piece that could not be looked at). Returns 1, or 0 when there is
 * no analysis or quads is not a positive number. */
int32_t openclare_analysis_vertices_for(const OpenclareAnalysis *analysis, double quads, float *sizes);

/* Frees a handle of an analysis. NULL is fine; twice is not. */
void openclare_analysis_free(OpenclareAnalysis *analysis);

/* ------------------------------------------------------------------------ */
/* Hard edges                                                               */
/* ------------------------------------------------------------------------ */

/* What openclare_hard_edges gives back: the hard edges a remesh would follow,
 * and those it would leave out. Opaque; free with openclare_hard_edges_free. */
typedef struct OpenclareHardEdges OpenclareHardEdges;

/*
 * Finds the hard edges openclare_remesh would follow on a mesh with the same
 * arguments, by the same code and at the size of the quads it would make,
 * without remeshing: what a host shows of the angle of the hard edges before
 * a run.
 *
 * - positions, vertex_count, triangles, triangle_count, corner_vertices,
 *   corner_count, density, preset, settings: as for openclare_remesh. The
 *   target, the angles, the adaptivity, the quads round a thin part and the
 *   paint count, as they set the size of the quads of each piece.
 *
 * The edges are given as two vertices of the mesh each. Kept: those sharper
 * than the angle of the hard edges ("edge_angle") that still are at the size
 * of the quads, and those sharper than "crease_angle"; open borders, which
 * are always followed, are not among them. Left out: those sharper than
 * "edge_angle" between their two triangles that are not at the size of the
 * quads, the grain of a sculpt. Where the mesh had vertices at the same place
 * along a torn border, which the remesh welds, an edge names one of them at
 * each end.
 *
 * The arrays and texts are read during the call only. Never returns NULL;
 * free the handle with openclare_hard_edges_free.
 */
OpenclareHardEdges *openclare_hard_edges(const float *positions,
                                         size_t vertex_count,
                                         const uint32_t *triangles,
                                         size_t triangle_count,
                                         const uint32_t *corner_vertices,
                                         size_t corner_count,
                                         const float *density,
                                         const char *preset,
                                         const char *settings);

/* The functions below take a handle from openclare_hard_edges or
 * openclare_hard_edge_finder_find not yet freed, or NULL. */

/* 1 if the hard edges were found, 0 if not or if found is NULL. */
int32_t openclare_hard_edges_ok(const OpenclareHardEdges *found);

/* Why the hard edges could not be found; "" if they were. Owned by the
 * handle. */
const char *openclare_hard_edges_error(const OpenclareHardEdges *found);

/* How many edges a remesh would follow. */
size_t openclare_hard_edges_kept_count(const OpenclareHardEdges *found);

/* Writes them, two vertices per edge, into vertices (room for twice
 * openclare_hard_edges_kept_count numbers). */
void openclare_hard_edges_copy_kept(const OpenclareHardEdges *found, uint32_t *vertices);

/* How many edges sharper than the angle a remesh would leave out. */
size_t openclare_hard_edges_left_out_count(const OpenclareHardEdges *found);

/* Writes them, two vertices per edge, into vertices (room for twice
 * openclare_hard_edges_left_out_count numbers). */
void openclare_hard_edges_copy_left_out(const OpenclareHardEdges *found, uint32_t *vertices);

/* Frees a handle of hard edges. NULL is fine; twice is not. */
void openclare_hard_edges_free(OpenclareHardEdges *found);

/* One mesh whose hard edges are found again and again under other settings,
 * as a host shows them while they are being set. Opaque; free with
 * openclare_hard_edge_finder_free. */
typedef struct OpenclareHardEdgeFinder OpenclareHardEdgeFinder;

/*
 * Takes in a mesh to find the hard edges of with
 * openclare_hard_edge_finder_find: what depends on the mesh alone is done
 * once, and the size of the quads is not looked for again for settings
 * already met. The arguments are as for openclare_remesh; the arrays are
 * copied, and may be freed on return.
 *
 * Never returns NULL; free the handle with openclare_hard_edge_finder_free.
 * A handle is used by one thread at a time.
 */
OpenclareHardEdgeFinder *openclare_hard_edge_finder(const float *positions,
                                                    size_t vertex_count,
                                                    const uint32_t *triangles,
                                                    size_t triangle_count,
                                                    const uint32_t *corner_vertices,
                                                    size_t corner_count);

/* 1 if the mesh was read, 0 if not or if finder is NULL. */
int32_t openclare_hard_edge_finder_ok(const OpenclareHardEdgeFinder *finder);

/* Why the mesh could not be read; "" if it was. Owned by the handle. */
const char *openclare_hard_edge_finder_error(const OpenclareHardEdgeFinder *finder);

/*
 * The hard edges of the mesh of finder under preset and settings, with
 * density (NULL, or one weight per vertex): what openclare_hard_edges gives
 * with the same mesh and arguments. The texts and density are read during
 * the call only. Never returns NULL; free the handle with
 * openclare_hard_edges_free.
 */
OpenclareHardEdges *openclare_hard_edge_finder_find(OpenclareHardEdgeFinder *finder,
                                                    const float *density,
                                                    const char *preset,
                                                    const char *settings);

/* Frees a finder. NULL is fine; twice is not. */
void openclare_hard_edge_finder_free(OpenclareHardEdgeFinder *finder);

/* ------------------------------------------------------------------------ */
/* Forms                                                                    */
/* ------------------------------------------------------------------------ */

/* What openclare_forms gives back: the forms of a mesh at a size of detail,
 * a triangle mesh of its own. Opaque; free with openclare_forms_free. */
typedef struct OpenclareForms OpenclareForms;

/*
 * The forms of a mesh at detail: where its faces are small, the mesh
 * remeshed evenly on itself to edges of a third of detail, then smoothed by
 * a guided filter of its normals, which keeps the edges larger than detail;
 * its large faces as they are. Each vertex comes with the point of the mesh
 * nearest to it, to lay back there what is found on the forms. A detail of
 * 0 gives the mesh as it is, cleaned. The mesh arguments are as for
 * openclare_remesh; the arrays are read during the call only. held is NULL,
 * or one byte per vertex, not 0 for a vertex of a face whose shortest edge
 * is detail or longer: it stays where it is.
 *
 * Never returns NULL; free the handle with openclare_forms_free.
 */
OpenclareForms *openclare_forms(const float *positions,
                                size_t vertex_count,
                                const uint32_t *triangles,
                                size_t triangle_count,
                                const uint32_t *corner_vertices,
                                size_t corner_count,
                                const uint8_t *held,
                                double detail);

/*
 * openclare_forms, which the host may stop while it goes on: stop is NULL,
 * or a stop to set from another thread. The forms are then not made, and
 * openclare_forms_error says "stopped on request". The stop is not to be
 * freed until this returns; the handle is freed as that of openclare_forms.
 */
OpenclareForms *openclare_forms_until(const float *positions,
                                      size_t vertex_count,
                                      const uint32_t *triangles,
                                      size_t triangle_count,
                                      const uint32_t *corner_vertices,
                                      size_t corner_count,
                                      const uint8_t *held,
                                      double detail,
                                      const OpenclareStop *stop);

/* The functions below take a handle from openclare_forms not yet freed, or
 * NULL. */

/* 1 if the forms were made, 0 if not or if forms is NULL. */
int32_t openclare_forms_ok(const OpenclareForms *forms);

/* Why the forms could not be made; "" if they were. Owned by the handle. */
const char *openclare_forms_error(const OpenclareForms *forms);

/* How many vertices the forms have. */
size_t openclare_forms_vertex_count(const OpenclareForms *forms);

/* How many triangles the forms have. */
size_t openclare_forms_triangle_count(const OpenclareForms *forms);

/* Writes the positions of the forms (three floats a vertex) into
 * positions, the point of the mesh nearest to each (three floats a vertex)
 * into on_source, and the triangles (three vertices each) into triangles;
 * any may be NULL. */
void openclare_forms_copy(const OpenclareForms *forms,
                          float *positions,
                          float *on_source,
                          uint32_t *triangles);

/* Frees the forms. NULL is fine; twice is not. */
void openclare_forms_free(OpenclareForms *forms);

/* ------------------------------------------------------------------------ */
/* Reflection check                                                         */
/* ------------------------------------------------------------------------ */

/* What openclare_reflection_check gives back: the faults of a cage under
 * Catmull-Clark, worst first. Opaque; free with openclare_reflection_free. */
typedef struct OpenclareReflection OpenclareReflection;

/*
 * The edges of a quad mesh on its helices: the loops that lie beside
 * themselves, the same way round, along a whole turn, however many quads
 * apart. Only the connectivity is read.
 *
 * - positions, face_sizes, corner_vertices: the mesh, as
 *   openclare_reflection_check takes it.
 * - edges: room for 2 * capacity vertices, two per edge; NULL when capacity
 *   is 0.
 *
 * Returns how many edges are on helices, of which the first capacity are
 * written; -1 if the arrays are missing or wrong, or the mesh is not a
 * consistently oriented manifold (nothing is written then). The arrays are
 * read during the call only.
 */
int64_t openclare_helix_edges(const float *positions,
                              size_t vertex_count,
                              const uint32_t *face_sizes,
                              size_t face_count,
                              const uint32_t *corner_vertices,
                              size_t corner_count,
                              uint32_t *edges,
                              size_t capacity);

/* The kinds of fault openclare_reflection_copy_faults writes. */
#define OPENCLARE_FAULT_DEGENERATE 0  /* a face of no area */
#define OPENCLARE_FAULT_FOLDED 1      /* corner quads that fold */
#define OPENCLARE_FAULT_NOT_FLAT 2    /* a face of 5 sides or more off its plane */
#define OPENCLARE_FAULT_PINCH 3       /* a triangle or an n-gon on a curved zone */
#define OPENCLARE_FAULT_CURVED_POLE 4 /* a pole on a curved zone */
#define OPENCLARE_FAULT_THIN 5        /* corner quads much thinner than the others */

/*
 * The reflection check of a cage: what of it will make a reflection pinch or
 * wobble once Catmull-Clark subdivides it, fault by fault, worst first.
 * Angles are measured on the cage, not on the subdivided surface.
 *
 * - positions: 3 * vertex_count floats.
 * - face_sizes: the number of corners of each of face_count faces;
 *   corner_vertices: the vertex of each corner, corner_count of them, face
 *   after face, as Blender keeps its polygons.
 * - crease_edges: 2 * crease_count vertices, two per edge, and
 *   crease_weights one weight from 0 to 1 per edge; both NULL and
 *   crease_count 0 for none: only the borders are then sharp.
 * - flat_tolerance (a share of the radius of a face), angle_tolerance
 *   (degrees), thin_ratio: the thresholds of what counts as a fault; a
 *   negative one takes its default (0.002, 1, 0.15).
 *
 * The arrays are read during the call only. Never returns NULL; free the
 * handle with openclare_reflection_free.
 */
OpenclareReflection *openclare_reflection_check(const float *positions,
                                                size_t vertex_count,
                                                const uint32_t *face_sizes,
                                                size_t face_count,
                                                const uint32_t *corner_vertices,
                                                size_t corner_count,
                                                const uint32_t *crease_edges,
                                                const float *crease_weights,
                                                size_t crease_count,
                                                double flat_tolerance,
                                                double angle_tolerance,
                                                double thin_ratio);

/* The functions below take a handle from openclare_reflection_check not yet
 * freed, or NULL. */

/* 1 if the cage was checked, 0 if not or if reflection is NULL. */
int32_t openclare_reflection_ok(const OpenclareReflection *reflection);

/* Why the cage could not be checked; "" if it was. Owned by the handle. */
const char *openclare_reflection_error(const OpenclareReflection *reflection);

/* How many faults were found. */
size_t openclare_reflection_fault_count(const OpenclareReflection *reflection);

/* How many poles were looked at, on a curved zone or not. */
size_t openclare_reflection_pole_count(const OpenclareReflection *reflection);

/* How many parts (corners and edges of faces) the faults name in all. */
size_t openclare_reflection_part_count(const OpenclareReflection *reflection);

/*
 * Writes the faults, worst first, one number per fault into each array that
 * is not NULL: kinds (OPENCLARE_FAULT_*); elements, 0 for a face and 1 for a
 * vertex, and indices, which one; sides, of the face or valence of the
 * vertex; counts, how many of its parts the fault concerns; values, an angle
 * in degrees for NOT_FLAT, PINCH and CURVED_POLE, the smallest triangle
 * (centre, edge) over the mean one for FOLDED and THIN, 0 for DEGENERATE.
 */
void openclare_reflection_copy_faults(const OpenclareReflection *reflection,
                                      uint8_t *kinds,
                                      uint8_t *elements,
                                      uint32_t *indices,
                                      uint32_t *sides,
                                      uint32_t *counts,
                                      double *values);

/*
 * Writes where each fault is to be drawn, into each array that is not NULL:
 * centres and normals, 3 floats per fault (the centre of the face or the
 * vertex; the unit normal of the face or the mean one round the vertex,
 * zero for a degenerate face); inner and radius, one per fault (for a face,
 * the distance from its centre to its nearest edge and to its furthest
 * vertex; for a vertex, the mean length of its edges, twice).
 */
void openclare_reflection_copy_frames(const OpenclareReflection *reflection,
                                      float *centres,
                                      float *normals,
                                      float *inner,
                                      float *radius);

/*
 * Writes the parts of the faces at fault: offsets, fault count + 1 numbers,
 * the parts of fault i being those from offsets[i] to offsets[i + 1]; for
 * each part, its kind in part_kinds (0 a corner, 1 an edge) and its place in
 * the face in part_indices (corner k is the face's vertex k; edge k runs
 * from its vertex k to its vertex k + 1). Any array may be NULL.
 */
void openclare_reflection_copy_parts(const OpenclareReflection *reflection,
                                     uint32_t *offsets,
                                     uint8_t *part_kinds,
                                     uint32_t *part_indices);

/* Frees a handle of a reflection check. NULL is fine; twice is not. */
void openclare_reflection_free(OpenclareReflection *reflection);

/* ------------------------------------------------------------------------ */
/* Reflection repair                                                        */
/* ------------------------------------------------------------------------ */

/* What openclare_reflection_repair gives back: the cage repaired in place,
 * the creases proposed, the scores before and after, the faults left and
 * why. Opaque; free with openclare_repair_free. */
typedef struct OpenclareRepair OpenclareRepair;

/* The scores openclare_repair_copy_score writes. */
#define OPENCLARE_REPAIR_BEFORE 0       /* of the cage given */
#define OPENCLARE_REPAIR_AFTER 1        /* after the moves, with the creases given */
#define OPENCLARE_REPAIR_WITH_CREASES 2 /* after the moves, with the proposed creases set too */

/* Why a fault is left, as openclare_repair_copy_left writes it. */
#define OPENCLARE_REASON_CHANGE_TOPOLOGY 0   /* moving vertices does not mend it */
#define OPENCLARE_REASON_TOO_FAR 1           /* mending it would move a vertex beyond the bound */
#define OPENCLARE_REASON_WOULD_WORSEN 2      /* every move tried makes the score worse */
#define OPENCLARE_REASON_PROPOSED_CREASE 3   /* gone once the proposed creases are set */
#define OPENCLARE_REASON_OUTSIDE_SELECTION 4 /* not on the faces asked for */
#define OPENCLARE_REASON_OUT_OF_PASSES 5     /* appeared in the last pass */

/*
 * The reflection repair of a cage, in place: every vertex, edge and face
 * kept. Vertices are moved to flatten the n-gons off their plane and to make
 * the faces whose corner quads fold or are thin star-shaped again; creases
 * are proposed on edges already sharp where they cure a pinch or a pole on a
 * curved zone, never set. Each repair is kept only if the score of the
 * reflection check gets better. Angles are measured on the cage, not on the
 * subdivided surface.
 *
 * - The cage and its creases as for openclare_reflection_check.
 * - within: within_count faces, the only ones repaired (only their vertices
 *   move, only their edges get a crease); NULL and 0 for the whole cage.
 * - flat_tolerance, angle_tolerance, thin_ratio as for the check; bound, the
 *   largest displacement of a vertex as a share of the shortest of its edges
 *   (default 0.1); crease_fold, the fold in degrees between two faces from
 *   which an edge may get a crease (default 30). A negative one takes its
 *   default.
 *
 * The arrays are read during the call only. Never returns NULL; free the
 * handle with openclare_repair_free.
 */
OpenclareRepair *openclare_reflection_repair(const float *positions,
                                             size_t vertex_count,
                                             const uint32_t *face_sizes,
                                             size_t face_count,
                                             const uint32_t *corner_vertices,
                                             size_t corner_count,
                                             const uint32_t *crease_edges,
                                             const float *crease_weights,
                                             size_t crease_count,
                                             const uint32_t *within,
                                             size_t within_count,
                                             double flat_tolerance,
                                             double angle_tolerance,
                                             double thin_ratio,
                                             double bound,
                                             double crease_fold);

/* The functions below take a handle from openclare_reflection_repair not
 * yet freed, or NULL. */

/* 1 if the cage was repaired (even with nothing to change), 0 if not or if
 * repair is NULL. */
int32_t openclare_repair_ok(const OpenclareRepair *repair);

/* Why the cage could not be repaired; "" if it was. Owned by the handle. */
const char *openclare_repair_error(const OpenclareRepair *repair);

/* How many vertices the cage has, and how many of them moved. */
size_t openclare_repair_vertex_count(const OpenclareRepair *repair);
size_t openclare_repair_moved_count(const OpenclareRepair *repair);

/* How far the furthest vertex moved; with share not NULL, the largest
 * displacement over the shortest edge of its vertex is written there. */
double openclare_repair_largest_displacement(const OpenclareRepair *repair, double *share);

/* How many repairs were kept; with passes not NULL, how many passes ran. */
size_t openclare_repair_repair_count(const OpenclareRepair *repair, size_t *passes);

/* Writes the positions of the repaired cage, 3 floats per vertex, numbered
 * as given; a vertex not moved is written as it was given. */
void openclare_repair_copy_positions(const OpenclareRepair *repair, float *positions);

/*
 * Writes one score, stage OPENCLARE_REPAIR_*: for each of the six kinds of
 * fault, in the order of OPENCLARE_FAULT_*, how many, the worst value and
 * the median one (NaN where there is none), into each array not NULL, of 6
 * numbers. Returns how many poles were looked at; 0 for a stage unknown.
 */
size_t openclare_repair_copy_score(const OpenclareRepair *repair,
                                   uint32_t stage,
                                   uint32_t *counts,
                                   double *worst,
                                   double *median);

/* How many creases are proposed. */
size_t openclare_repair_crease_count(const OpenclareRepair *repair);

/*
 * Writes the creases proposed, into each array not NULL: edges, 2 vertices
 * per crease; folds, the fold between its two faces in degrees; and the
 * fault each is proposed for: kind (OPENCLARE_FAULT_*), element (0 a face,
 * 1 a vertex), index, angle in degrees, and cured, 1 if that fault is gone
 * once every proposed crease is set.
 */
void openclare_repair_copy_creases(const OpenclareRepair *repair,
                                   uint32_t *edges,
                                   double *folds,
                                   uint8_t *kinds,
                                   uint8_t *elements,
                                   uint32_t *indices,
                                   double *values,
                                   uint8_t *cured);

/* How many faults are left after the moves, with the creases given. */
size_t openclare_repair_left_count(const OpenclareRepair *repair);

/*
 * Writes the faults left, worst first, as openclare_reflection_copy_faults
 * does, and in reasons why each is left (OPENCLARE_REASON_*); any array may
 * be NULL.
 */
void openclare_repair_copy_left(const OpenclareRepair *repair,
                                uint8_t *kinds,
                                uint8_t *elements,
                                uint32_t *indices,
                                uint32_t *sides,
                                double *values,
                                uint8_t *reasons);

/* Frees a handle of a reflection repair. NULL is fine; twice is not. */
void openclare_repair_free(OpenclareRepair *repair);

/* ------------------------------------------------------------------------ */
/* Surface Bezier                                                           */
/* ------------------------------------------------------------------------ */

/* A mesh to draw curves on as on a sheet of paper (docs/SURFACE_BEZIER.md):
 * built once, asked at each move of the mouse. Opaque; free with
 * openclare_surface_free. */
typedef struct OpenclareSurface OpenclareSurface;

/*
 * Takes in a mesh to draw on. The arguments are as for openclare_remesh;
 * the arrays are copied, and may be freed on return.
 *
 * Never returns NULL; free the handle with openclare_surface_free. A handle
 * is used by one thread at a time.
 */
OpenclareSurface *openclare_surface(const float *positions,
                                    size_t vertex_count,
                                    const uint32_t *triangles,
                                    size_t triangle_count,
                                    const uint32_t *corner_vertices,
                                    size_t corner_count);

/* 1 if the mesh was read, 0 if not or if surface is NULL. */
int32_t openclare_surface_ok(const OpenclareSurface *surface);

/* Why the mesh could not be read, or why the last call on the surface failed
 * inside the library, which then returned 0 or an empty line; "" if all went
 * well. Owned by the handle, valid until the next call on the surface. */
const char *openclare_surface_error(const OpenclareSurface *surface);

/* Frees a surface. NULL is fine; twice is not. */
void openclare_surface_free(OpenclareSurface *surface);

/*
 * The end on the surface of a handle: the place reached by walking the
 * length of tangent in its direction from the place nearest point (three
 * doubles each). Writes it in end and returns 1; 0, writing nothing, if
 * there is no surface.
 */
int32_t openclare_surface_exp(const OpenclareSurface *surface,
                              const double *point,
                              const double *tangent,
                              double *end);

/*
 * The tangent at the place nearest point whose end on the surface is the
 * place nearest target: what a handle dragged there becomes. Writes it in
 * tangent and returns 1; 0, writing nothing, if there is no surface.
 */
int32_t openclare_surface_log(const OpenclareSurface *surface,
                              const double *point,
                              const double *target,
                              double *tangent);

/* A curve laid on a surface. Opaque; free with openclare_laid_free. */
typedef struct OpenclareLaid OpenclareLaid;

/*
 * The line of a surface Bezier of count control points: each laid on the
 * place nearest points[k], its handles the tangent vectors lefts[k] and
 * rights[k] (three doubles each), corners NULL or a byte each (non-zero: a
 * corner). Each segment is rolled on the surface by steps about step long.
 * A closed curve's points do not repeat the first.
 *
 * Never returns NULL; empty if there is no surface or fewer than two
 * control points. Free the handle with openclare_laid_free.
 */
OpenclareLaid *openclare_surface_lay(const OpenclareSurface *surface,
                                     const double *points,
                                     const double *lefts,
                                     const double *rights,
                                     const uint8_t *corners,
                                     size_t count,
                                     int32_t closed,
                                     double step);

/*
 * The place s of the way (0 to 1, by length along the line laid with step)
 * along segment segment of a curve given as to openclare_surface_lay: where
 * the end of a T pin rests (GP3.1). Writes it in place (three doubles) and
 * returns 1; 0, writing nothing, if the curve has no such segment.
 */
int32_t openclare_surface_at(const OpenclareSurface *surface,
                             const double *points,
                             const double *lefts,
                             const double *rights,
                             const uint8_t *corners,
                             size_t count,
                             int32_t closed,
                             size_t segment,
                             double s,
                             double step,
                             double *place);

/*
 * The segment of a curve given as to openclare_surface_lay whose line passes
 * nearest position, and how far along it (0 to 1, by length) its nearest
 * place is: openclare_surface_at's other way. Writes them in segment and s
 * and returns 1; 0, writing nothing, for fewer than two control points.
 */
int32_t openclare_surface_along(const OpenclareSurface *surface,
                                const double *points,
                                const double *lefts,
                                const double *rights,
                                const uint8_t *corners,
                                size_t count,
                                int32_t closed,
                                const double *position,
                                double step,
                                size_t *segment,
                                double *s);

/* How many points the line has. */
size_t openclare_laid_point_count(const OpenclareLaid *laid);

/* Writes the points of the line, three doubles each; positions may be NULL. */
void openclare_laid_copy_points(const OpenclareLaid *laid, double *positions);

/* How many segments could not be laid (a border met, or the next control
 * point not reached). */
size_t openclare_laid_torn_count(const OpenclareLaid *laid);

/* Writes the indices of those segments (segment k runs from control point k
 * to the next); segments may be NULL. */
void openclare_laid_copy_torn(const OpenclareLaid *laid, uint32_t *segments);

/* Frees a laid line. NULL is fine; twice is not. */
void openclare_laid_free(OpenclareLaid *laid);

/* ------------------------------------------------------------------------ */
/* Patches drawn on a surface                                               */
/* ------------------------------------------------------------------------ */

/* A surface to fill the patches drawn on, again and again as the curves
 * change. Opaque; free with openclare_patcher_free. */
typedef struct OpenclarePatcher OpenclarePatcher;

/* The quads of the patches filled, and every patch found. Opaque; free with
 * openclare_patches_free. */
typedef struct OpenclarePatches OpenclarePatches;

/* What a patch is, as openclare_patches_copy_patches writes it. */
#define OPENCLARE_PATCH_FILLED 0   /* filled with quads */
#define OPENCLARE_PATCH_SIDES 1    /* more than six sides */
#define OPENCLARE_PATCH_OPPOSITE 2 /* four sides whose opposite numbers differ */
#define OPENCLARE_PATCH_UNEVEN 3   /* three, five or six sides no pole joins */
#define OPENCLARE_PATCH_ODD 4      /* an odd number of quads round it */
#define OPENCLARE_PATCH_TWICE 5    /* a border passes a node twice */
#define OPENCLARE_PATCH_BORDERS 6  /* three borders or more: join them */

/*
 * Takes in the surface curves are drawn on. The arguments are as for
 * openclare_remesh, read during the call only. Never returns NULL; free the
 * handle with openclare_patcher_free. A handle is used by one thread at a
 * time.
 */
OpenclarePatcher *openclare_patcher(const float *positions,
                                    size_t vertex_count,
                                    const uint32_t *triangles,
                                    size_t triangle_count,
                                    const uint32_t *corner_vertices,
                                    size_t corner_count);

/* 1 if the mesh was read, 0 if not or if patcher is NULL. */
int32_t openclare_patcher_ok(const OpenclarePatcher *patcher);

/* Why the mesh could not be read; "" if it was. Owned by the handle. */
const char *openclare_patcher_error(const OpenclarePatcher *patcher);

/* Frees a patcher. NULL is fine; twice is not. */
void openclare_patcher_free(OpenclarePatcher *patcher);

/*
 * The patches the curves close on the surface of patcher, filled with quads
 * of about size. The curves, as laid on the surface, are given as for
 * openclare_remesh; only OPENCLARE_CURVE_CLOSED is read of their flags.
 * Refused for a curve with a point that is not finite or far from the
 * surface, and for curves that would take millions of quads.
 * Never returns NULL; free the handle with openclare_patches_free.
 */
OpenclarePatches *openclare_patcher_fill(const OpenclarePatcher *patcher,
                                         const float *curve_points,
                                         const uint32_t *curve_sizes,
                                         const uint8_t *curve_flags,
                                         size_t curve_count,
                                         double size);

/* The functions below take a handle from openclare_patcher_fill not yet
 * freed, or NULL. */

/* 1 if the patches were found, 0 if not or if patches is NULL. */
int32_t openclare_patches_ok(const OpenclarePatches *patches);

/* Why the patches could not be found; "" if they were. Owned by the
 * handle. */
const char *openclare_patches_error(const OpenclarePatches *patches);

/* How many vertices the quads have. */
size_t openclare_patches_vertex_count(const OpenclarePatches *patches);

/* How many quads. */
size_t openclare_patches_quad_count(const OpenclarePatches *patches);

/* How many patches were found, filled or not. */
size_t openclare_patches_patch_count(const OpenclarePatches *patches);

/* How many borders the patches have, all together: one for a disk, two for
 * a ring, as many as it has for a region left red. */
size_t openclare_patches_border_count(const OpenclarePatches *patches);

/* How many points the borders of the patches have, all together. */
size_t openclare_patches_border_point_count(const OpenclarePatches *patches);

/* Writes the vertices (three floats each), the quads (four vertices each)
 * and the patch of each quad; any array may be NULL. */
void openclare_patches_copy_mesh(const OpenclarePatches *patches,
                                 float *positions,
                                 uint32_t *quads,
                                 uint32_t *quad_patches);

/* Writes for each patch what it is (OPENCLARE_PATCH_*), its number of
 * sides (none for a ring) and its number of borders; for each border,
 * patch after patch, its number of points, and those points (three floats
 * each); any array may be NULL. */
void openclare_patches_copy_patches(const OpenclarePatches *patches,
                                    uint8_t *states,
                                    uint32_t *sides,
                                    uint32_t *border_counts,
                                    uint32_t *border_sizes,
                                    float *border_points);

/* Frees the patches. NULL is fine; twice is not. */
void openclare_patches_free(OpenclarePatches *patches);

#ifdef __cplusplus
} /* extern "C" */
#endif

#endif /* OPENCLARE_H */

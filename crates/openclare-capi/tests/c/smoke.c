/*
 * The C interface called from C, through include/openclare.h and the shared
 * library: the version, an analysis, the hard edges and a remesh of a ball,
 * everything read back and freed. `make capi-test` runs it here; the release workflow on
 * Linux, Windows and macOS against the library it packages.
 *
 *     smoke [expected version]
 *
 * Prints what it did, and exits with 1 at the first thing that is wrong.
 */

#include "openclare.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define RINGS 16
#define SEGMENTS 32
#define QUADS 300

static int failures = 0;

static void check(int holds, const char *what) {
    if (!holds) {
        fprintf(stderr, "FAILED: %s\n", what);
        failures++;
    }
}

static int32_t stages_seen = 0;

static int32_t on_stage(const char *stage, void *user) {
    int32_t *count = (int32_t *)user;
    (*count)++;
    check(stage != NULL && stage[0] != '\0', "a stage has a name");
    return 0;
}

int main(int argc, char **argv) {
    const char *version = openclare_version();
    printf("openclare %s\n", version);
    if (argc > 1) {
        check(strcmp(version, argv[1]) == 0, "the version is the one expected");
    }

    /* A ball of radius 1: a pole at each end, RINGS - 1 rings of SEGMENTS
     * vertices between them. */
    const size_t vertex_count = 2 + (size_t)(RINGS - 1) * SEGMENTS;
    const size_t triangle_count = 2 * (size_t)SEGMENTS * (RINGS - 1);
    float *positions = malloc(3 * vertex_count * sizeof(float));
    uint32_t *triangles = malloc(3 * triangle_count * sizeof(uint32_t));
    const double pi = 3.14159265358979323846;
    size_t v = 0;
    positions[3 * v + 0] = 0.0f, positions[3 * v + 1] = 0.0f, positions[3 * v + 2] = 1.0f, v++;
    for (int ring = 1; ring < RINGS; ring++) {
        double polar = pi * ring / RINGS;
        for (int segment = 0; segment < SEGMENTS; segment++) {
            double azimuth = 2.0 * pi * segment / SEGMENTS;
            positions[3 * v + 0] = (float)(sin(polar) * cos(azimuth));
            positions[3 * v + 1] = (float)(sin(polar) * sin(azimuth));
            positions[3 * v + 2] = (float)cos(polar);
            v++;
        }
    }
    positions[3 * v + 0] = 0.0f, positions[3 * v + 1] = 0.0f, positions[3 * v + 2] = -1.0f, v++;
    const uint32_t north = 0, south = (uint32_t)(vertex_count - 1);
    size_t t = 0;
#define AT(ring, segment) ((uint32_t)(1 + ((ring) - 1) * SEGMENTS + ((segment) % SEGMENTS)))
#define TRIANGLE(a, b, c) (triangles[3 * t] = (a), triangles[3 * t + 1] = (b), triangles[3 * t + 2] = (c), t++)
    for (int segment = 0; segment < SEGMENTS; segment++) {
        TRIANGLE(north, AT(1, segment), AT(1, segment + 1));
        TRIANGLE(south, AT(RINGS - 1, segment + 1), AT(RINGS - 1, segment));
        for (int ring = 1; ring < RINGS - 1; ring++) {
            TRIANGLE(AT(ring, segment), AT(ring + 1, segment), AT(ring + 1, segment + 1));
            TRIANGLE(AT(ring, segment), AT(ring + 1, segment + 1), AT(ring, segment + 1));
        }
    }
    check(v == vertex_count && t == triangle_count, "the ball has the vertices and triangles counted");

    /* What the shape calls for, without meshing it. */
    OpenclareAnalysis *analysis =
        openclare_analyse(positions, vertex_count, triangles, triangle_count, "organic", NULL, NULL);
    check(analysis != NULL, "an analysis is never NULL");
    check(openclare_analysis_ok(analysis) == 1, openclare_analysis_error(analysis));
    double largest = 0.0, smallest = 0.0, quads = 0.0, below = 0.0;
    check(openclare_analysis_proposal_for(analysis, 500.0, &largest, &smallest) == 1, "the analysis proposes sizes");
    check(openclare_analysis_count(analysis, largest, smallest, &quads, &below) == 1, "the analysis counts quads");
    printf("analysis: quads from %g to %g, %.0f quads\n", smallest, largest, quads);
    openclare_analysis_free(analysis);

    /* The hard edges a remesh would follow: none on a smooth ball, at the
     * angle of the preset. */
    OpenclareHardEdges *hard = openclare_hard_edges(positions, vertex_count, triangles, triangle_count, NULL, 0, NULL,
                                                    "organic", "quads = 300\n");
    check(hard != NULL, "hard edges are never NULL");
    check(openclare_hard_edges_ok(hard) == 1, openclare_hard_edges_error(hard));
    size_t kept = openclare_hard_edges_kept_count(hard), left_out = openclare_hard_edges_left_out_count(hard);
    uint32_t *edges = malloc(2 * (kept + left_out + 1) * sizeof(uint32_t));
    openclare_hard_edges_copy_kept(hard, edges);
    openclare_hard_edges_copy_left_out(hard, edges);
    printf("hard edges: %zu kept, %zu left out\n", kept, left_out);
    check(kept == 0 && left_out == 0, "a smooth ball has no hard edge");
    free(edges);
    openclare_hard_edges_free(hard);

    /* The same found again and again under other settings, by a finder that
     * keeps what depends on the mesh alone. */
    OpenclareHardEdgeFinder *finder =
        openclare_hard_edge_finder(positions, vertex_count, triangles, triangle_count, NULL, 0);
    check(finder != NULL, "a finder is never NULL");
    check(openclare_hard_edge_finder_ok(finder) == 1, openclare_hard_edge_finder_error(finder));
    const char *each[] = {"quads = 300\n", "quads = 3000\n", "quads = 300\nedge_angle = 5\n"};
    for (size_t i = 0; i < 3; i++) {
        hard = openclare_hard_edge_finder_find(finder, NULL, "organic", each[i]);
        check(openclare_hard_edges_ok(hard) == 1, openclare_hard_edges_error(hard));
        printf("hard edges, settings %zu of a finder: %zu kept, %zu left out\n", i + 1,
               openclare_hard_edges_kept_count(hard), openclare_hard_edges_left_out_count(hard));
        openclare_hard_edges_free(hard);
    }
    openclare_hard_edge_finder_free(finder);

    /* The remesh itself. */
    char settings[64];
    snprintf(settings, sizeof settings, "quads = %d\n", QUADS);
    OpenclareResult *result = openclare_remesh(positions, vertex_count, triangles, triangle_count, NULL, 0, NULL,
                                               NULL, NULL, 0, NULL, NULL, NULL, 0, NULL, NULL, 0, "organic", settings, on_stage,
                                               &stages_seen);
    check(result != NULL, "a result is never NULL");
    check(openclare_result_ok(result) == 1, openclare_result_error(result));
    check(strcmp(openclare_result_error(result), "") == 0, "no error in a mesh that was made");
    check(stages_seen > 0, "the stages were followed");

    size_t vertices = openclare_result_vertex_count(result);
    size_t faces = openclare_result_face_count(result);
    size_t corners = openclare_result_corner_count(result);
    printf("remesh: %zu vertices, %zu faces, %zu corners, %d stages\n", vertices, faces, corners, (int)stages_seen);
    check(faces > (size_t)QUADS / 2 && faces < (size_t)QUADS * 2, "about the quads asked for");
    check(corners == 4 * faces, "quads only");

    float *out_positions = malloc(3 * vertices * sizeof(float));
    uint32_t *sizes = malloc(faces * sizeof(uint32_t));
    uint32_t *out_corners = malloc(corners * sizeof(uint32_t));
    float *uv = malloc(2 * corners * sizeof(float));
    openclare_result_copy_positions(result, out_positions);
    openclare_result_copy_faces(result, sizes, out_corners);
    for (size_t i = 0; i < vertices; i++) {
        float x = out_positions[3 * i], y = out_positions[3 * i + 1], z = out_positions[3 * i + 2];
        if (fabs(sqrt(x * x + y * y + z * z) - 1.0) > 0.05) {
            check(0, "every vertex on the ball");
            break;
        }
    }
    for (size_t i = 0; i < faces; i++) {
        if (sizes[i] != 4) {
            check(0, "every face has four corners");
            break;
        }
    }
    for (size_t i = 0; i < corners; i++) {
        if (out_corners[i] >= vertices) {
            check(0, "every corner names a vertex");
            break;
        }
    }
    check(openclare_result_copy_uv(result, OPENCLARE_UV_ATLAS, uv) == 1, "an atlas of texture coordinates");
    check(openclare_result_copy_uv(result, 7, uv) == 0, "no layer 7");
    check(strstr(openclare_result_report(result), "quads_asked = ") != NULL, "the report says what was asked");
    openclare_result_free(result);

    /* An error comes back as the error of the result, not as a crash. */
    OpenclareResult *refused = openclare_remesh(positions, vertex_count, triangles, triangle_count, NULL, 0, NULL, NULL,
                                                NULL, 0, NULL, NULL, NULL, 0, NULL, NULL, 0, "no such preset", NULL, NULL, NULL);
    check(openclare_result_ok(refused) == 0, "an unknown preset is refused");
    printf("refused: %s\n", openclare_result_error(refused));
    openclare_result_free(refused);

    /* The reflection check of a cube: each corner is a pole of three faces
     * at right angles, acos(1 / sqrt 3) from their mean. */
    {
        float cube[24];
        for (int v = 0; v < 8; v++) {
            cube[3 * v] = (float)(v & 1);
            cube[3 * v + 1] = (float)((v >> 1) & 1);
            cube[3 * v + 2] = (float)(v >> 2);
        }
        const uint32_t cube_sizes[6] = {4, 4, 4, 4, 4, 4};
        const uint32_t cube_corners[24] = {0, 2, 3, 1, 4, 5, 7, 6, 0, 1, 5, 4, 2, 6, 7, 3, 0, 4, 6, 2, 1, 3, 7, 5};
        OpenclareReflection *reflection =
            openclare_reflection_check(cube, 8, cube_sizes, 6, cube_corners, 24, NULL, NULL, 0, -1.0, -1.0, -1.0);
        check(openclare_reflection_ok(reflection) == 1, "a cube is checked");
        check(openclare_reflection_fault_count(reflection) == 8, "eight poles on a curved zone");
        uint8_t kinds[8];
        double values[8];
        openclare_reflection_copy_faults(reflection, kinds, NULL, NULL, NULL, NULL, values);
        check(kinds[0] == OPENCLARE_FAULT_CURVED_POLE && fabs(values[0] - acos(1.0 / sqrt(3.0)) * 180.0 / acos(-1.0)) < 1e-4,
              "a corner of a cube is a pole at acos(1 / sqrt 3)");
        openclare_reflection_free(reflection);
        check(openclare_reflection_ok(NULL) == 0 && openclare_reflection_fault_count(NULL) == 0, "a NULL check is empty");
        openclare_reflection_free(NULL);

        /* Repaired in place: nothing to move; each of its twelve edges is a
         * fold of 90 degrees, proposed as a crease, and with them nothing is
         * left. */
        OpenclareRepair *repair = openclare_reflection_repair(cube, 8, cube_sizes, 6, cube_corners, 24, NULL, NULL, 0,
                                                              NULL, 0, -1.0, -1.0, -1.0, -1.0, -1.0);
        check(openclare_repair_ok(repair) == 1, openclare_repair_error(repair));
        check(openclare_repair_moved_count(repair) == 0 && openclare_repair_vertex_count(repair) == 8, "nothing moves");
        check(openclare_repair_crease_count(repair) == 12, "twelve creases proposed");
        double folds[12];
        openclare_repair_copy_creases(repair, NULL, folds, NULL, NULL, NULL, NULL, NULL);
        check(fabs(folds[0] - 90.0) < 1e-9, "a cube edge folds by 90 degrees");
        uint32_t counts[6];
        check(openclare_repair_copy_score(repair, OPENCLARE_REPAIR_WITH_CREASES, counts, NULL, NULL) == 0
                  && counts[OPENCLARE_FAULT_CURVED_POLE] == 0,
              "with the creases, no pole is left");
        float repaired[24];
        openclare_repair_copy_positions(repair, repaired);
        check(memcmp(repaired, cube, sizeof cube) == 0, "the positions come back as given");
        openclare_repair_free(repair);
        check(openclare_repair_ok(NULL) == 0, "a NULL repair is empty");
        openclare_repair_free(NULL);
    }

    /* The normals of a slope, for a square laid on the whole of a texture. */
    {
        const float square[] = {0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0};
        const float slope[] = {0, 0, 0.1f, 1, 0, 0.4f, 1, 1, 0.4f, 0, 1, 0.1f};
        const uint32_t halves[] = {0, 1, 2, 0, 2, 3};
        const float square_uvs[] = {0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1};
        const float length = sqrtf(1.09f);
        float upright[18], leaning[18];
        for (int corner = 0; corner < 6; corner++) {
            upright[3 * corner] = upright[3 * corner + 1] = 0.0f, upright[3 * corner + 2] = 1.0f;
            leaning[3 * corner] = -0.3f / length, leaning[3 * corner + 1] = 0.0f;
            leaning[3 * corner + 2] = 1.0f / length;
        }
        OpenclareBaked *baked = openclare_bake_normal(square, upright, 4, halves, square_uvs, upright, NULL, 2, slope, 4,
                                                      halves, leaning, 2, 4, 4, 0.5f, 0, 0, 2);
        check(openclare_baked_ok(baked) == 1, openclare_baked_error(baked));
        check(strstr(openclare_baked_report(baked), "covered = 16") != NULL, "every texel is covered");
        float colours[3 * 4 * 4];
        openclare_baked_copy(baked, colours);
        check(fabsf(colours[0] - (0.5f - 0.15f / length)) < 1e-5f && fabsf(colours[1] - 0.5f) < 1e-5f
                  && fabsf(colours[2] - (0.5f + 0.5f / length)) < 1e-5f,
              "the slope leans against red");
        openclare_baked_free(baked);
        check(openclare_baked_ok(NULL) == 0, "a NULL bake is empty");
    }

    /* NULL handles are allowed everywhere. */
    check(openclare_result_ok(NULL) == 0 && openclare_result_vertex_count(NULL) == 0, "a NULL result is empty");
    openclare_result_free(NULL);
    openclare_baked_free(NULL);
    check(openclare_level_ok(NULL) == 0, "a NULL level is not placed");
    openclare_level_free(NULL);
    openclare_analysis_free(NULL);
    check(openclare_hard_edges_ok(NULL) == 0 && openclare_hard_edges_kept_count(NULL) == 0, "NULL hard edges are empty");
    openclare_hard_edges_free(NULL);
    check(openclare_hard_edge_finder_ok(NULL) == 0, "a NULL finder has read nothing");
    openclare_hard_edge_finder_free(NULL);

    free(uv);
    free(out_corners);
    free(sizes);
    free(out_positions);
    free(triangles);
    free(positions);
    if (failures) {
        fprintf(stderr, "%d failures\n", failures);
        return 1;
    }
    printf("all good\n");
    return 0;
}

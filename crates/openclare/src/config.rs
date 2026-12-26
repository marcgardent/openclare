//! One configuration for a whole remeshing run, and the presets that ship
//! with the project.
//!
//! A preset is nothing more than a named configuration: every field stays
//! open to adjustment, and a configuration can be written to a small text
//! file and read back, which is all "saving a preset" takes.

use std::fmt::Write;

use crate::error::{Error, Result};
use crate::fitting;
use crate::pipeline::Target;
use crate::quantization::Selector;
use crate::remesher::{Chain, Guides, Method};
use crate::symmetry::{self, Axis};

#[derive(Clone, Debug, PartialEq)]
pub struct RemeshConfig {
    /// Which chain does the work.
    pub method: Method,
    /// How dense the output should be.
    pub target: Target,
    /// How strongly edges are pulled towards the principal curvature
    /// directions, relative to the smoothness of their flow. 0 ignores
    /// curvature; higher follows the shape more closely, at the cost of more
    /// irregular vertices.
    pub alignment: f64,
    /// Opposite singularities closer than this many quad edges are
    /// cancelled. 0 keeps them all; higher gives fewer irregular vertices
    /// and edges that follow the shape a little less.
    pub singularity_reach: f64,
    /// What one such cancellation may cost the field around it, as a
    /// fraction of its energy. A safeguard more than a control.
    pub singularity_tolerance: f64,
    /// Dihedral angle in degrees above which an input edge is a hard edge the
    /// output must follow. `None` keeps no hard edge.
    pub crease_angle: Option<f64>,
    /// Edges of the input sharper than this dihedral angle, in degrees, keep
    /// the shape of the work mesh crisp, and the quads follow them where
    /// they can, without it being imposed as it is for [`Self::crease_angle`]:
    /// one the map cannot keep is let go. `None` for none.
    pub edge_angle: Option<f64>,
    /// When a number of quads is asked for, how much their size follows the
    /// shape: 0 keeps them all the same size; towards 1 they get smaller
    /// where the surface bends more, larger where it is flat, for the same
    /// number in total. Not read when sizes are asked for (see
    /// [`Self::quads_a_turn`]).
    pub adaptivity: f64,
    /// Quads that go round a cylinder, whatever its radius: when sizes are
    /// asked for ([`Target::SizeRange`]), where the surface bends the quads
    /// are as small as it takes for that many to go round the circle it
    /// bends along, no larger than the largest and no smaller than the
    /// smallest; 0 does not look at how the surface bends. A number of
    /// quads asked for sets the scale itself, and this is then not read.
    pub quads_a_turn: f64,
    /// Fewest quads that go round a thin part of the shape, a finger or
    /// the tip of an ear: where the quads asked for are too large for that,
    /// they are made smaller there and larger elsewhere, so that the part
    /// keeps its volume instead of coming out flat. 0 does not look at
    /// thickness.
    pub quads_around: f64,
    /// Most quads made when the size of the quads is asked for and not
    /// their number (see [`Target::SizeRange`]): where the shape calls for
    /// more, every quad is made larger, by as much as it takes.
    pub most_quads: usize,
    /// How far the vertices are moved off the surface, at the very end, for
    /// the mesh to keep the volume of the shape: with every vertex on the
    /// surface the faces run under it wherever it bulges. 0 leaves the
    /// vertices on the surface; 1 puts as much of the mesh above the surface
    /// as below.
    pub volume_fit: f64,
    /// What the vertices are moved off the surface for: the faces of the
    /// mesh to keep the volume, or the limit surface of its Catmull-Clark
    /// subdivision, what an artist sees once it is subdivided (#39).
    pub fitter: fitting::Kind,
    /// With a painted density: how many times more quads per unit of area
    /// the places painted at 1 get than those left at 0. At 4, their edges
    /// are half as long.
    pub density_contrast: f64,
    /// On a model made of several separate pieces: a piece whose fair share
    /// of the quads is below this is left out, instead of getting the few
    /// quads no shape can do without. 0 keeps every piece.
    pub skip_pieces_under: f64,
    /// Lines of quads that go round a part are closed into rings where the
    /// whole lengths would wind them into helices (DT-062).
    pub close_loops: bool,
    /// A run that ends soon, for a draft. Where the map lets go of a line,
    /// folds over or turns quads over, the layout is not done again (on
    /// other work meshes, without its lines, with no singularities cancelled
    /// across them): the first is kept, or the integer-grid chain takes over
    /// at once, and rounds its map in a few large batches. On a shape whose
    /// map folds whatever is tried, the tries took ten times the first run.
    pub draft: bool,
    /// Most states the closing of the loops of a piece may scan, its other
    /// draws included (`quantization::Request::closing_work`); past it, the
    /// lengths closed within it, or the plain ones. 0 for the engine's own
    /// bounds. For a run that must end soon: in a browser, on one thread.
    pub closing_work: u64,
    /// Singularities whose indices add up to a valence of 3, 4 or 5 (a 3
    /// and a 5 giving a regular vertex) may merge across arcs of length
    /// zero, instead of holding open a strip of quads between them (#171).
    /// Off by default: an experiment.
    pub merge_singularities: bool,
    /// Whether the quad mesh has a line of edges where two groups of
    /// triangles meet ([`crate::Guides::groups`]). Without them, a face
    /// across a border is of the group under its middle.
    pub group_lines: bool,
    /// How hard the loops are closed: by the engine alone, or, slowly, by
    /// an exact solver as well (see [`Quality`]).
    pub quality: Quality,
    /// What the faces of the output are (see [`Faces`]).
    pub faces: Faces,
    /// In the slow quality mode, the time each solve may take, in seconds:
    /// a bound for safety, which depends on the load of the machine.
    pub slow_time_limit: f64,
    /// In the slow quality mode, the work each solve may do, in millions of
    /// simplex iterations times arcs: the bound that holds first in
    /// general, which does not depend on the load, so that a slow run gives
    /// the same mesh each time. 0 for the time limit alone.
    pub slow_work_limit: f64,
    /// The solver of the slow quality mode, injected by the caller: the
    /// core has none of its own. Not a setting written to text.
    pub ring_selector: Selector,
    /// A chain injected by the caller, from a crate of its own, used in
    /// place of the one [`Self::method`] names. Not a setting written to
    /// text.
    pub chain: Option<Chain>,
    /// Which draw is made where the engine has a choice to make at random:
    /// the slight preference given to each arc of a layout, and the field
    /// of `instant-meshes`. 1 by default; two seeds may give one mesh.
    pub seed: u64,
    /// The plane through the origin of the model across this axis is a
    /// plane of symmetry: the quad mesh is made the same on both sides of
    /// it (see [`crate::symmetry`]).
    pub symmetry: Option<Axis>,
    /// Set by the host while the run goes on, to have it end soon with the
    /// best it has found (see [`crate::hurry`]): from then on the run is
    /// finished as a draft is. Not a setting: never written nor read.
    pub hurry: crate::hurry::Hurry,
}

/// Vertices of the input closer to the plane of symmetry than this share of
/// its diagonal are taken to be on it.
const SYMMETRY_SNAP: f64 = 1e-6;
/// A model whose mirror image is farther from its surface than this share
/// of its diagonal, somewhere, is not taken to be symmetric: its negative
/// side would be replaced by something else. Models of the bench meant to
/// be symmetric measure up to 1.5 % (the ogre, a sculpt); a wrong axis, or
/// an origin off the plane, 8 % and more.
const SYMMETRY_TOLERANCE: f64 = 0.02;
/// A vertex of the half put on the plane from farther than this share of
/// the edge of the quads was not held there by the line of edges drawn on
/// it: the line was let go, and the half is cut across its quads. Where the
/// line is kept, the relaxation leaves its vertices up to half an edge off
/// the plane (the ogre, blub); where it is let go, from 0.55 edges on (the
/// venturi across y).
const OFF_THE_PLANE: f64 = 0.6;

/// Default of [`RemeshConfig::slow_time_limit`], in seconds: a bound for
/// safety, well above what the work limit takes.
pub const SLOW_TIME_LIMIT: f64 = 300.0;
/// Default of [`RemeshConfig::slow_work_limit`]. On an Intel Core i7-7700K
/// (2017) under a load of 5 to 9, HiGHS does 0.6 to 6 million iterations
/// times arcs a second, and stops some way past the limit: a solve takes
/// from a fraction of a second to about 100 seconds, and the whole mode
/// less processor time than 20 seconds per solve took.
pub const SLOW_WORK_LIMIT: f64 = 15.0;

/// How hard the loops round the parts are closed.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Quality {
    /// The engine's own search.
    #[default]
    Standard,
    /// The engine's search, then rounds of rings chosen by an exact solver
    /// ([`RemeshConfig::ring_selector`]), whose lengths are kept where they
    /// make fewer spirals. Seconds to minutes more per piece; without a
    /// solver injected, the same as the standard quality.
    Slow,
}

impl Quality {
    pub fn name(self) -> &'static str {
        match self {
            Quality::Standard => "standard",
            Quality::Slow => "slow",
        }
    }
}

impl std::fmt::Display for Quality {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(self.name())
    }
}

impl std::str::FromStr for Quality {
    type Err = Error;

    fn from_str(name: &str) -> Result<Self> {
        [Quality::Standard, Quality::Slow]
            .into_iter()
            .find(|quality| quality.name() == name)
            .ok_or_else(|| Error::InvalidParams(format!("unknown quality '{name}' (known: standard, slow)")))
    }
}

/// What the faces of the output are.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Faces {
    /// Quads only.
    #[default]
    Quads,
    /// Quads, and the flat parts cut off by full creases as convex faces
    /// of many sides, which subdivide as the quads they stand for (see
    /// [`crate::ngons`]). The creases of the report are then part of the
    /// result: without them the subdivision rounds those faces off.
    Ngons,
}

impl Faces {
    pub fn name(self) -> &'static str {
        match self {
            Faces::Quads => "quads",
            Faces::Ngons => "ngons",
        }
    }
}

impl std::fmt::Display for Faces {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(self.name())
    }
}

impl std::str::FromStr for Faces {
    type Err = Error;

    fn from_str(name: &str) -> Result<Self> {
        [Faces::Quads, Faces::Ngons]
            .into_iter()
            .find(|faces| faces.name() == name)
            .ok_or_else(|| Error::InvalidParams(format!("unknown faces '{name}' (known: quads, ngons)")))
    }
}

impl Default for RemeshConfig {
    /// The `organic` preset at 2000 quads.
    fn default() -> Self {
        Self::for_organic(Target::QuadCount(2000))
    }
}

/// A configuration the project ships and documents.
pub struct Preset {
    pub name: &'static str,
    pub summary: &'static str,
    build: fn(Target) -> RemeshConfig,
}

impl Preset {
    pub fn config(&self, target: Target) -> RemeshConfig {
        (self.build)(target)
    }
}

pub const PRESETS: &[Preset] = &[
    Preset {
        name: "organic",
        summary: "sculpts and characters: edges follow the shape closely, quads are smaller where it bends",
        build: RemeshConfig::for_organic,
    },
    Preset {
        name: "animation",
        summary: "meshes meant to deform: fewer irregular vertices, at some cost in fidelity",
        build: RemeshConfig::for_animation,
    },
    Preset {
        name: "hard-surface",
        summary: "mechanical parts: edges sharper than 30 degrees are kept, exactly, wherever the mesh can",
        build: RemeshConfig::for_hard_surface,
    },
];

impl RemeshConfig {
    pub fn for_organic(target: Target) -> Self {
        Self {
            method: Method::QuadLayout,
            target,
            alignment: 0.05,
            singularity_reach: 2.0,
            singularity_tolerance: 1.0,
            crease_angle: None,
            edge_angle: Some(30.0),
            adaptivity: 0.5,
            quads_a_turn: 12.0,
            quads_around: 6.0,
            most_quads: 200_000,
            volume_fit: 1.0,
            fitter: fitting::Kind::LeastSquares,
            density_contrast: 4.0,
            skip_pieces_under: 0.0,
            close_loops: true,
            draft: false,
            closing_work: 0,
            merge_singularities: false,
            group_lines: true,
            quality: Quality::Standard,
            faces: Faces::Quads,
            slow_time_limit: SLOW_TIME_LIMIT,
            slow_work_limit: SLOW_WORK_LIMIT,
            ring_selector: Selector::default(),
            chain: None,
            seed: 1,
            symmetry: None,
            hurry: Default::default(),
        }
    }

    pub fn for_animation(target: Target) -> Self {
        Self { singularity_reach: 3.0, ..Self::for_organic(target) }
    }

    pub fn for_hard_surface(target: Target) -> Self {
        // Hard edges lead; curvature only settles what they leave open. And
        // a part is cut to one size: its edges, sharp as they are, call for
        // no smaller quads. Those edges are lines to follow wherever the map
        // can, and hard edges of the mesh where it does; not creases that
        // must be kept, which cost the whole piece where one cannot be: an
        // assembled model has bevels and facets closer than its quads.
        Self {
            alignment: 0.02,
            crease_angle: None,
            edge_angle: Some(30.0),
            adaptivity: 0.0,
            quads_a_turn: 0.0,
            quads_around: 0.0,
            ..Self::for_organic(target)
        }
    }

    /// The shipped preset of that name.
    pub fn preset(name: &str, target: Target) -> Result<Self> {
        PRESETS.iter().find(|preset| preset.name == name).map(|preset| preset.config(target)).ok_or_else(|| {
            let known: Vec<&str> = PRESETS.iter().map(|preset| preset.name).collect();
            Error::InvalidParams(format!("unknown preset '{name}' (known: {})", known.join(", ")))
        })
    }

    /// The run ends as soon as it can: a draft, or a run the host asked to
    /// hurry. Neither is done again where its map folds or lets go of a
    /// line.
    pub fn drafting(&self) -> bool {
        self.draft || self.hurry.is_set()
    }

    /// Runs the configured chain on `input`.
    pub fn remesh(&self, input: &crate::TriMesh) -> Result<(crate::PolyMesh, crate::pipeline::Report)> {
        self.remesh_guided(input, &Guides::default())
    }

    /// Runs the configured chain on `input`, with what the user drew on it.
    pub fn remesh_guided(
        &self,
        input: &crate::TriMesh,
        guides: &Guides,
    ) -> Result<(crate::PolyMesh, crate::pipeline::Report)> {
        self.remesh_recorded(input, guides, &mut crate::recorder::Silent)
    }

    /// The same, showing `recorder` the input, what each stage makes of it
    /// and the result.
    pub fn remesh_recorded(
        &self,
        input: &crate::TriMesh,
        guides: &Guides,
        recorder: &mut dyn crate::recorder::Recorder,
    ) -> Result<(crate::PolyMesh, crate::pipeline::Report)> {
        use crate::recorder::Shape;
        if !guides.curves.is_empty() {
            let curves = guides.curves.iter().map(|curve| curve.points.as_slice());
            crate::drawn::check(curves, crate::drawn::box_of(&input.positions))?;
        }
        if self.faces == Faces::Ngons {
            // The quads first, mirrored if they are to be, then their flat
            // parts merged.
            let quads = Self { faces: Faces::Quads, ..self.clone() };
            // The flat parts one face can stand for are not meshed at all,
            // where nothing drawn on the input could lie on one.
            let flat = crate::ngons::FlatNgons::default();
            let angle = self.crease_angle.into_iter().chain(self.edge_angle).fold(f64::INFINITY, f64::min);
            let free = guides.curves.is_empty() && guides.lines.is_empty() && guides.poles.is_empty();
            if free
                && self.symmetry.is_none()
                && angle.is_finite()
                && let Some(opened) = flat.open(input, angle, guides.groups)
            {
                let density: Option<Vec<f64>> =
                    guides.density.map(|density| opened.vertices.iter().map(|&v| density[v as usize]).collect());
                let groups: Option<Vec<u32>> =
                    guides.groups.map(|groups| opened.triangles.iter().map(|&t| groups[t as usize]).collect());
                let left = Guides { density: density.as_deref(), groups: groups.as_deref(), ..*guides };
                // A shape made of such parts only leaves the chain nothing.
                let made = if opened.mesh.triangles.is_empty() {
                    Ok(Default::default())
                } else {
                    quads.remesh_recorded(&opened.mesh, &left, recorder)
                };
                if matches!(made, Err(Error::Cancelled)) {
                    return made;
                }
                if let Ok((mesh, mut report)) = made
                    && let Some(mesh) = opened.close(mesh, &mut report)
                {
                    let mesh = crate::ngons::flat_parts(&mesh, &mut report);
                    recorder.record("result/ngons", Shape::Polygons(&mesh));
                    return Ok((mesh, report));
                }
            }
            let (mesh, mut report) = quads.remesh_recorded(input, guides, recorder)?;
            let mesh = crate::ngons::flat_parts(&mesh, &mut report);
            recorder.record("result/ngons", Shape::Polygons(&mesh));
            return Ok((mesh, report));
        }
        if let Some(axis) = self.symmetry {
            return self.remesh_symmetric(input, guides, axis, recorder);
        }
        recorder.record("input/surface", Shape::Surface { mesh: input, values: guides.density });
        let (mesh, report) = crate::remesher::chosen(self).remesh_recorded(input, guides, self, recorder)?;
        recorder.record("result/quads", Shape::Polygons(&mesh));
        Ok((mesh, report))
    }

    /// `input` remeshed with the plane across `axis` drawn into it as a line
    /// of edges, the half on its positive side kept and mirrored. What the
    /// guides say of the input is said of it with the plane drawn in: the
    /// weights painted on the vertices made there are shared out from the
    /// two ends of the edge each cuts, and each triangle cut keeps its
    /// group. The groups of the faces mirrored are those of their own side.
    fn remesh_symmetric(
        &self,
        input: &crate::TriMesh,
        guides: &Guides,
        axis: Axis,
        recorder: &mut dyn crate::recorder::Recorder,
    ) -> Result<(crate::PolyMesh, crate::pipeline::Report)> {
        symmetry::check(input, axis, SYMMETRY_TOLERANCE)?;
        let (low, high) = input
            .positions
            .iter()
            .fold((crate::math::Vec3::INFINITY, crate::math::Vec3::NEG_INFINITY), |(lo, hi), &p| {
                (lo.min(p), hi.max(p))
            });
        let snap = SYMMETRY_SNAP * (high - low).length();
        let split = symmetry::split(input, axis, snap);
        let density = guides.density.map(|density| split.weights(density));
        let groups = guides.groups.map(|groups| split.per_triangle(groups));
        let mut lines = guides.lines.to_vec();
        lines.extend(split.lines.iter().copied());
        let drawn = Guides {
            density: density.as_deref(),
            groups: groups.as_deref(),
            lines: &lines,
            held: &split.lines,
            ..*guides
        };
        let config = Self { symmetry: None, ..self.clone() };
        let (mesh, mut report) = config.remesh_recorded(&split.mesh, &drawn, recorder)?;
        let (mesh, carried) = symmetry::symmetric(&mesh, axis, snap);
        // What the report says of edges, by their vertices, said of the
        // result: those of the half kept, and their images.
        report.hard_edges = carried.edges(&report.hard_edges);
        report.guide_edges = carried.edges(&report.guide_edges);
        report.sharp_curve_edges = carried.edges(&report.sharp_curve_edges);
        report.curve_edges = carried.carry(report.curve_edges.iter().copied());
        report.creases = carried.carry(report.creases.iter().copied());
        if let Some(groups) = guides.groups {
            report.face_groups = crate::remesher::groups_under(&mesh, &crate::spatial::Bvh::build(input), groups);
        }
        // The poles of the chains that tell them: which vertices are irregular
        // changed along the plane, and so did where they are on the input.
        if self.chain.is_some() || self.method == Method::QuadLayout {
            let placed = if self.chain.is_some() { &[] } else { guides.poles };
            report.poles = crate::remesher::poles_of(&mesh, input, placed, 2.0 * report.edge_length);
        }
        let edge = (high - low).length() / (mesh.faces.len().max(1) as f64).sqrt();
        report.off_the_plane = carried.moved.iter().filter(|&&d| d > OFF_THE_PLANE * edge).count();
        report.stats = mesh.stats();
        Ok((mesh, report))
    }

    /// The hard edges of `input` the configured chain would follow, and
    /// those it would leave out, found without remeshing (see
    /// [`crate::Remesher::hard_edges`]). To find them again under other
    /// settings, a [`crate::HardEdgeFinder`] keeps what depends on the shape
    /// alone.
    pub fn hard_edges(&self, input: &crate::TriMesh, guides: &Guides) -> Result<crate::preprocess::HardEdges> {
        crate::HardEdgeFinder::new(input.clone()).find(guides, self)
    }

    pub fn validate(&self) -> Result<()> {
        let non_negative = [
            ("skip_pieces_under", self.skip_pieces_under),
            ("slow_work_limit", self.slow_work_limit),
            ("quads_around", self.quads_around),
            ("quads_a_turn", self.quads_a_turn),
            ("alignment", self.alignment),
            ("singularity_reach", self.singularity_reach),
            ("singularity_tolerance", self.singularity_tolerance),
        ];
        if !(self.slow_time_limit.is_finite() && self.slow_time_limit > 0.0) {
            return Err(Error::InvalidParams(format!(
                "slow_time_limit must be a positive number of seconds, not {}",
                self.slow_time_limit
            )));
        }
        for (name, value) in non_negative {
            if !(value.is_finite() && value >= 0.0) {
                return Err(Error::InvalidParams(format!("{name} must be a non-negative number, not {value}")));
            }
        }
        if !(0.0..=1.0).contains(&self.volume_fit) {
            return Err(Error::InvalidParams(format!("volume_fit must be between 0 and 1, not {}", self.volume_fit)));
        }
        if !(0.0..=1.0).contains(&self.adaptivity) {
            return Err(Error::InvalidParams(format!("adaptivity must be between 0 and 1, not {}", self.adaptivity)));
        }
        if !(self.density_contrast.is_finite() && self.density_contrast >= 1.0) {
            return Err(Error::InvalidParams(format!(
                "density_contrast must be 1 or more, not {}",
                self.density_contrast
            )));
        }
        match self.target {
            Target::QuadCount(0) => return Err(Error::InvalidParams("target quad count is zero".into())),
            Target::EdgeLength(length) if !(length.is_finite() && length > 0.0) => {
                return Err(Error::InvalidParams(format!("edge length {length} is not positive")));
            }
            Target::SizeRange { largest, smallest }
                if !(largest.is_finite() && smallest > 0.0 && smallest <= largest) =>
            {
                return Err(Error::InvalidParams(format!(
                    "quads from {smallest} to {largest}: not a smallest and a largest size"
                )));
            }
            _ => {}
        }
        // From every edge to none: a host may offer the whole range.
        if let Some(angle) = self.edge_angle.filter(|angle| !(0.0..=180.0).contains(angle)) {
            return Err(Error::InvalidParams(format!("edge_angle must be from 0 to 180 degrees, not {angle}")));
        }
        match self.crease_angle {
            Some(angle) if !(angle.is_finite() && angle > 0.0 && angle < 180.0) => {
                Err(Error::InvalidParams(format!("crease_angle must be between 0 and 180 degrees, not {angle}")))
            }
            _ => Ok(()),
        }
    }

    /// The configuration as `key = value` lines, one per field.
    pub fn to_text(&self) -> String {
        let mut text = String::new();
        writeln!(text, "method = {}", self.method).unwrap();
        match self.target {
            Target::QuadCount(count) => writeln!(text, "quads = {count}"),
            Target::EdgeLength(length) => writeln!(text, "edge_length = {length}"),
            Target::SizeRange { largest, smallest } => {
                writeln!(text, "largest_quad = {largest}\nsmallest_quad = {smallest}")
            }
        }
        .unwrap();
        writeln!(text, "alignment = {}", self.alignment).unwrap();
        writeln!(text, "singularity_reach = {}", self.singularity_reach).unwrap();
        writeln!(text, "singularity_tolerance = {}", self.singularity_tolerance).unwrap();
        match self.edge_angle {
            Some(angle) => writeln!(text, "edge_angle = {angle}"),
            None => writeln!(text, "edge_angle = none"),
        }
        .unwrap();
        match self.crease_angle {
            Some(angle) => writeln!(text, "crease_angle = {angle}"),
            None => writeln!(text, "crease_angle = none"),
        }
        .unwrap();
        writeln!(text, "adaptivity = {}", self.adaptivity).unwrap();
        writeln!(text, "quads_a_turn = {}", self.quads_a_turn).unwrap();
        writeln!(text, "quads_around = {}", self.quads_around).unwrap();
        writeln!(text, "most_quads = {}", self.most_quads).unwrap();
        writeln!(text, "volume_fit = {}", self.volume_fit).unwrap();
        writeln!(text, "fitter = {}", self.fitter).unwrap();
        writeln!(text, "density_contrast = {}", self.density_contrast).unwrap();
        writeln!(text, "skip_pieces_under = {}", self.skip_pieces_under).unwrap();
        writeln!(text, "close_loops = {}", self.close_loops).unwrap();
        writeln!(text, "draft = {}", self.draft).unwrap();
        writeln!(text, "closing_work = {}", self.closing_work).unwrap();
        writeln!(text, "merge_singularities = {}", self.merge_singularities).unwrap();
        writeln!(text, "group_lines = {}", self.group_lines).unwrap();
        writeln!(text, "quality = {}", self.quality).unwrap();
        writeln!(text, "faces = {}", self.faces).unwrap();
        writeln!(text, "slow_time_limit = {}", self.slow_time_limit).unwrap();
        writeln!(text, "slow_work_limit = {}", self.slow_work_limit).unwrap();
        writeln!(text, "seed = {}", self.seed).unwrap();
        writeln!(text, "symmetry = {}", self.symmetry.map_or("none", Axis::name)).unwrap();
        text
    }

    /// Reads what [`Self::to_text`] writes. Fields left out keep their
    /// default; blank lines and lines starting with `#` are ignored.
    pub fn from_text(text: &str) -> Result<Self> {
        let mut config = Self::default();
        config.apply_text(text)?;
        Ok(config)
    }

    /// Sets the fields that `text` mentions, in the format of
    /// [`Self::to_text`], and leaves the others as they are: settings on top
    /// of a preset. Nothing is changed if a line is wrong or if the result
    /// is not a valid configuration.
    pub fn apply_text(&mut self, text: &str) -> Result<()> {
        let mut config = self.clone();
        for (number, line) in text.lines().enumerate() {
            let line = line.trim();
            if line.is_empty() || line.starts_with('#') {
                continue;
            }
            config.apply_line(line).map_err(|message| Error::Parse { line: number + 1, message })?;
        }
        config.validate()?;
        *self = config;
        Ok(())
    }

    /// Sets the field a `key = value` line names.
    fn apply_line(&mut self, line: &str) -> std::result::Result<(), String> {
        let (key, value) = line.split_once('=').ok_or("expected 'key = value'")?;
        let (key, value) = (key.trim(), value.trim());
        let (_, set) = SETTINGS.iter().find(|(name, _)| *name == key).ok_or(format!("unknown setting '{key}'"))?;
        set(self, value)
    }
}

/// How the value of a line of settings is read into the field it names;
/// the error says why it cannot be.
type Setter = fn(&mut RemeshConfig, &str) -> std::result::Result<(), String>;

/// Every setting [`RemeshConfig::apply_text`] reads, by its name.
const SETTINGS: &[(&str, Setter)] = &[
    ("method", |config, value| {
        config.method = named(value)?;
        Ok(())
    }),
    ("quads", |config, value| {
        config.target = Target::QuadCount(parsed(value, "a quad count")?);
        Ok(())
    }),
    ("edge_length", |config, value| {
        config.target = Target::EdgeLength(parsed(value, "a length")?);
        Ok(())
    }),
    // The largest first; the smallest is an eighth of it until it is said.
    ("largest_quad", |config, value| {
        let largest = parsed(value, "a length")?;
        config.target = Target::SizeRange { largest, smallest: largest / 8.0 };
        Ok(())
    }),
    ("smallest_quad", |config, value| match config.target {
        Target::SizeRange { largest, .. } => {
            config.target = Target::SizeRange { largest, smallest: parsed(value, "a length")? };
            Ok(())
        }
        _ => Err("smallest_quad comes after largest_quad".to_string()),
    }),
    ("most_quads", |config, value| {
        config.most_quads = parsed(value, "a quad count")?;
        Ok(())
    }),
    ("alignment", |config, value| {
        config.alignment = parsed(value, "a number")?;
        Ok(())
    }),
    ("singularity_reach", |config, value| {
        config.singularity_reach = parsed(value, "a number")?;
        Ok(())
    }),
    ("singularity_tolerance", |config, value| {
        config.singularity_tolerance = parsed(value, "a number")?;
        Ok(())
    }),
    ("edge_angle", |config, value| {
        config.edge_angle = degrees_or_none(value)?;
        Ok(())
    }),
    ("crease_angle", |config, value| {
        config.crease_angle = degrees_or_none(value)?;
        Ok(())
    }),
    ("adaptivity", |config, value| {
        config.adaptivity = parsed(value, "a number")?;
        Ok(())
    }),
    ("quads_a_turn", |config, value| {
        config.quads_a_turn = parsed(value, "a number")?;
        Ok(())
    }),
    ("quads_around", |config, value| {
        config.quads_around = parsed(value, "a number")?;
        Ok(())
    }),
    // A setting there was until sizes could be asked for: read, for the
    // files that have it, and no longer used.
    ("preserve_volumes", |_, _| Ok(())),
    ("volume_fit", |config, value| {
        config.volume_fit = parsed(value, "a number")?;
        Ok(())
    }),
    ("fitter", |config, value| {
        config.fitter = named(value)?;
        Ok(())
    }),
    ("density_contrast", |config, value| {
        config.density_contrast = parsed(value, "a number")?;
        Ok(())
    }),
    ("skip_pieces_under", |config, value| {
        config.skip_pieces_under = parsed(value, "a number")?;
        Ok(())
    }),
    ("close_loops", |config, value| {
        config.close_loops = parsed(value, "true or false")?;
        Ok(())
    }),
    ("draft", |config, value| {
        config.draft = parsed(value, "true or false")?;
        Ok(())
    }),
    ("closing_work", |config, value| {
        config.closing_work = parsed(value, "a whole number")?;
        Ok(())
    }),
    ("merge_singularities", |config, value| {
        config.merge_singularities = parsed(value, "true or false")?;
        Ok(())
    }),
    ("group_lines", |config, value| {
        config.group_lines = parsed(value, "true or false")?;
        Ok(())
    }),
    ("quality", |config, value| {
        config.quality = named(value)?;
        Ok(())
    }),
    ("faces", |config, value| {
        config.faces = named(value)?;
        Ok(())
    }),
    ("slow_time_limit", |config, value| {
        config.slow_time_limit = parsed(value, "a number of seconds")?;
        Ok(())
    }),
    ("slow_work_limit", |config, value| {
        config.slow_work_limit = parsed(value, "a number")?;
        Ok(())
    }),
    ("seed", |config, value| {
        config.seed = parsed(value, "a seed")?;
        Ok(())
    }),
    ("symmetry", |config, value| {
        config.symmetry = if value == "none" { None } else { Some(named(value)?) };
        Ok(())
    }),
];

/// `value` read as a `T`, or why it is not `what`.
fn parsed<T: std::str::FromStr>(value: &str, what: &str) -> std::result::Result<T, String> {
    value.parse().map_err(|_| format!("'{value}' is not {what}"))
}

/// `value` read as the name of a `T`, or the error that says why it is not
/// one.
fn named<T: std::str::FromStr<Err = Error>>(value: &str) -> std::result::Result<T, String> {
    value.parse().map_err(|e: Error| e.to_string())
}

fn degrees_or_none(value: &str) -> std::result::Result<Option<f64>, String> {
    if value == "none" { Ok(None) } else { parsed(value, "a number of degrees, nor 'none'").map(Some) }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_angle_or_a_target_that_means_nothing_is_refused() {
        let good = RemeshConfig::default();
        for angle in [None, Some(0.0), Some(30.0), Some(180.0)] {
            RemeshConfig { edge_angle: angle, ..good.clone() }.validate().unwrap();
        }
        for angle in [-1.0, 181.0, f64::NAN, f64::INFINITY] {
            let refused = RemeshConfig { edge_angle: Some(angle), ..good.clone() }.validate();
            assert!(refused.unwrap_err().to_string().contains("edge_angle"), "{angle}");
        }
        RemeshConfig { target: Target::SizeRange { largest: 0.1, smallest: 0.1 }, ..good.clone() }.validate().unwrap();
        for target in [
            Target::QuadCount(0),
            Target::EdgeLength(0.0),
            Target::EdgeLength(f64::NAN),
            Target::EdgeLength(f64::INFINITY),
            Target::SizeRange { largest: 0.1, smallest: 0.2 },
            Target::SizeRange { largest: 0.1, smallest: 0.0 },
            Target::SizeRange { largest: f64::NAN, smallest: 0.1 },
        ] {
            assert!(RemeshConfig { target, ..good.clone() }.validate().is_err(), "{target:?}");
        }
    }

    #[test]
    fn every_preset_is_valid_and_survives_a_round_trip_through_text() {
        for preset in PRESETS {
            for target in [Target::QuadCount(3000), Target::EdgeLength(0.125)] {
                let config = preset.config(target);
                config.validate().unwrap();
                assert_eq!(RemeshConfig::from_text(&config.to_text()).unwrap(), config);
                assert_eq!(RemeshConfig::preset(preset.name, target).unwrap(), config);
            }
        }
        assert!(RemeshConfig::preset("nope", Target::QuadCount(1)).is_err());
    }

    #[test]
    fn a_saved_configuration_can_be_edited_by_hand() {
        let text = "# my own preset\n\nmethod = instant-meshes\nquads = 500\ncrease_angle = 45\n";
        let config = RemeshConfig::from_text(text).unwrap();
        assert_eq!(config.method, Method::InstantMeshes);
        assert_eq!(config.target, Target::QuadCount(500));
        assert_eq!(config.crease_angle, Some(45.0));
        // What the file does not mention keeps its default.
        assert_eq!(config.alignment, RemeshConfig::default().alignment);
        let slow = RemeshConfig::from_text("quality = slow\nslow_time_limit = 20\nslow_work_limit = 10\n").unwrap();
        assert_eq!((slow.quality, slow.slow_time_limit, slow.slow_work_limit), (Quality::Slow, 20.0, 10.0));
    }

    #[test]
    fn settings_can_be_laid_over_a_preset() {
        let mut config = RemeshConfig::for_hard_surface(Target::QuadCount(1000));
        config.apply_text("quads = 4000\nvolume_fit = 0.5\nfitter = limit-surface\n").unwrap();
        assert_eq!(config.target, Target::QuadCount(4000));
        assert_eq!((config.volume_fit, config.fitter), (0.5, fitting::Kind::LimitSurface));
        // What the text does not mention is still the preset's.
        assert_eq!((config.crease_angle, config.edge_angle), (None, Some(30.0)));
        // A text that is wrong changes nothing at all.
        let before = config.clone();
        assert!(config.apply_text("quads = 10\nadaptivity = 7\n").is_err());
        assert_eq!(config, before);
    }

    #[test]
    fn mistakes_in_a_file_are_reported_with_their_line() {
        for (text, line) in [("quads = many", 1), ("alignment = 0.1\nsharpness = 3", 2), ("just words", 1)] {
            match RemeshConfig::from_text(text) {
                Err(Error::Parse { line: reported, .. }) => assert_eq!(reported, line, "{text:?}"),
                other => panic!("{text:?} should not parse: {other:?}"),
            }
        }
        assert!(RemeshConfig::from_text("alignment = -1").is_err());
        assert!(RemeshConfig::from_text("crease_angle = 200").is_err());
        assert!(RemeshConfig::from_text("adaptivity = 1.5").is_err());
        assert!(RemeshConfig::from_text("density_contrast = 0.5").is_err());
        assert!(RemeshConfig::from_text("quality = fast").is_err());
        assert!(RemeshConfig::from_text("slow_time_limit = 0").is_err());
        assert!(RemeshConfig::from_text("slow_work_limit = -1").is_err());
    }
}

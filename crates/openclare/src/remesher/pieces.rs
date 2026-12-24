use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Mutex, mpsc};

use crate::config::RemeshConfig;
use crate::error::{Error, Result};
use crate::math::Vec3;
use crate::mesh::{PolyMesh, TriMesh};
use crate::pipeline::{Report, Target};
use crate::preprocess::GuideCurve;
use crate::recorder::{self, OwnedShape, PIECE_DONE, Recorder, STAGES, Shape};
use crate::spatial::Bvh;
use crate::thickness;

use super::poles::NEGLIGIBLE_AREA;
use super::quad_layout::QuadLayout;
use super::sizes::check_sizes;
use super::{Guides, threads};

/// What each piece of a surface in several is asked for, by
/// [`QuadLayout::ask_pieces`].
pub(super) struct PiecesAsked {
    /// Sizes asked for rather than a number: each piece is given them as
    /// they are.
    sized: bool,
    /// The area of the whole surface, and the edge of the quads asked for
    /// over the whole of it.
    pub(super) area: f64,
    edge_length: f64,
    /// The quads of each piece; `None` for a piece left out.
    pub(super) shares: Vec<Option<usize>>,
    /// The pieces thin all along, given more quads for their thickness:
    /// each with the share it had before and the one it has.
    thin: Vec<(usize, usize, usize)>,
}

impl PiecesAsked {
    /// The configuration of a piece of `share` quads.
    pub(super) fn config_of(&self, config: &RemeshConfig, share: usize) -> RemeshConfig {
        let target = if self.sized { config.target } else { Target::QuadCount(share) };
        RemeshConfig { target, ..config.clone() }
    }
}

impl QuadLayout {
    /// The quads each of the `pieces` of `input` is asked for: its share of
    /// the target, and more for a piece thin all along.
    pub(super) fn ask_pieces(
        &self,
        input: &TriMesh,
        pieces: &[(TriMesh, Vec<u32>)],
        guides: &Guides,
        config: &RemeshConfig,
    ) -> Result<PiecesAsked> {
        let area = input.surface_area();
        // With sizes asked for, each piece is given them as they are and
        // makes the quads its shape calls for: the shares only tell which
        // pieces are too small to be meshed at all.
        let sized = matches!(config.target, Target::SizeRange { .. });
        let (quads, edge_length) = match config.target {
            Target::QuadCount(0) => return Err(Error::InvalidParams("target quad count is zero".into())),
            Target::QuadCount(count) => (count as f64, (area / count as f64).sqrt()),
            Target::EdgeLength(length) if length.is_finite() && length > 0.0 => (area / (length * length), length),
            Target::EdgeLength(length) => {
                return Err(Error::InvalidParams(format!("edge length {length} is not positive")));
            }
            Target::SizeRange { largest, smallest } => {
                check_sizes(largest, smallest)?;
                (area / (largest * smallest), (largest * smallest).sqrt())
            }
        };
        if let Some(density) = guides.density
            && density.len() != input.positions.len()
        {
            return Err(Error::InvalidParams(format!(
                "{} weights painted for {} vertices",
                density.len(),
                input.positions.len()
            )));
        }
        let mut shares = shares_of(pieces, guides, config, quads);
        // A piece thin all along is given the quads its thickness calls
        // for, out of the number asked for: the others have that many fewer,
        // and keep half of the number between them whatever is called for.
        let mut thin = Vec::new();
        if !sized {
            let needs: Vec<(usize, usize, usize)> = pieces
                .iter()
                .zip(&shares)
                .enumerate()
                .filter_map(|(index, ((piece, _), share))| {
                    let share = (*share)?;
                    quads_for_thickness(piece, share, edge_length, config).map(|needed| (index, share, needed))
                })
                .collect();
            let called_for: usize = needs.iter().map(|&(_, share, needed)| needed - share).sum();
            let others: usize =
                shares.iter().flatten().sum::<usize>() - needs.iter().map(|&(_, share, _)| share).sum::<usize>();
            let given = called_for.min(others).min((quads / 2.0) as usize);
            if given > 0 {
                let part = given as f64 / called_for as f64;
                let left = 1.0 - given as f64 / others as f64;
                for (index, share) in shares.iter_mut().enumerate() {
                    let Some(share) = share else { continue };
                    match needs.iter().find(|&&(thin, ..)| thin == index) {
                        Some(&(_, had, needed)) => {
                            *share = had + ((needed - had) as f64 * part).round() as usize;
                            thin.push((index, had, *share));
                        }
                        None => *share = ((*share as f64 * left).round() as usize).max(1),
                    }
                }
            }
        }
        Ok(PiecesAsked { sized, area, edge_length, shares, thin })
    }

    /// The fewest triangles the work mesh of `piece` is given, out of a
    /// surface of `area`: a work mesh in proportion, since a button does
    /// not need the triangles a body does.
    pub(super) fn least_for(&self, piece: &TriMesh, area: f64) -> usize {
        ((self.min_triangles as f64 * piece.surface_area() / area) as usize).max(MIN_PIECE_TRIANGLES)
    }

    /// The chain on a surface whose torn borders are stitched.
    pub(super) fn remesh_stitched(
        &self,
        input: &TriMesh,
        guides: &Guides,
        config: &RemeshConfig,
        recorder: &mut dyn Recorder,
    ) -> Result<(PolyMesh, Report)> {
        let pieces = input.pieces();
        if pieces.len() <= 1 {
            let (mesh, mut report) = self.remesh_piece(input, guides, config, self.min_triangles, recorder)?;
            report.pieces = 1;
            report.pieces_fell_back = report.fell_back as usize;
            return Ok((mesh, report));
        }

        // Each piece is meshed on its own, with its share of the quads, so
        // that one piece the layout cannot handle does not drag the others
        // to the other chain with it.
        let asked = self.ask_pieces(input, &pieces, guides, config)?;
        for &(index, had, share) in &asked.thin {
            let note = format!("thin all along: {share} quads for its thickness, not {had}");
            recorder::Piece::new(recorder, index, pieces.len()).record("notes/thin", Shape::Note(&note));
        }
        let curves = curves_by_piece(&pieces, guides.curves);
        let stitching = Stitching { chain: self, pieces: &pieces, guides, config, asked: &asked, curves: &curves };
        let shares: Vec<(usize, usize)> =
            asked.shares.iter().enumerate().filter_map(|(index, share)| share.map(|share| (index, share))).collect();
        let meshed = each_piece(&shares, recorder, |index, share, recorder| stitching.mesh(index, share, recorder))?;

        let mut merged = Merged::new(Report {
            edge_length: asked.edge_length,
            pieces: pieces.len(),
            pieces_skipped: pieces.len() - shares.len(),
            thin_pieces: asked.thin.len(),
            quads_for_thin_pieces: asked.thin.iter().map(|&(_, had, share)| share - had).sum(),
            ..Default::default()
        });
        for (&(index, _), done) in shares.iter().zip(meshed) {
            let mut recorder = recorder::Piece::new(recorder, index, pieces.len());
            // A locked curve that could not be held: nothing is made, the
            // other pieces no more than this one, and the user is told which.
            if let Err(error @ Error::CurveLetGo { .. }) = done {
                return Err(error);
            }
            // A piece no chain made anything of, and smaller than a quad of
            // the mesh asked for: a screw, a rivet. Its box stands for it,
            // where it would otherwise be missing.
            if let Some(why) = failure(&done)
                && let Some(stand_in) = box_of(&pieces[index].0, asked.edge_length)
            {
                merged.append(stand_in);
                merged.report.pieces_boxed += 1;
                recorder.record("notes/boxed", Shape::Note(&format!("its box stands for it: {why}")));
                continue;
            }
            merged.take(done, &curves[index].1, &mut recorder);
        }
        merged.finished()
    }
}

/// The pieces of a surface in several, each meshed on its own, and what
/// each is asked for.
struct Stitching<'a> {
    chain: &'a QuadLayout,
    pieces: &'a [(TriMesh, Vec<u32>)],
    guides: &'a Guides<'a>,
    config: &'a RemeshConfig,
    asked: &'a PiecesAsked,
    /// The curves of each piece, and the index of each among those given.
    curves: &'a [(Vec<GuideCurve>, Vec<usize>)],
}

impl Stitching<'_> {
    /// Piece `index` through the chain, with `share` quads, told to
    /// `recorder` under its name.
    ///
    /// The first work mesh may be too coarse for a small piece full of
    /// detail, the rim of a wheel: its sizes then change by several times
    /// within a few triangles, the field follows them with singularities that
    /// cannot be cancelled, and the layout has more patches than the piece
    /// has quads to give. Many times its share comes out. It is done again on
    /// finer work meshes, up to the one a piece alone is given, and what
    /// comes nearest its share is kept.
    fn mesh(&self, index: usize, share: usize, recorder: &mut dyn Recorder) -> Meshed {
        let (piece, origin) = &self.pieces[index];
        let density: Option<Vec<f64>> =
            self.guides.density.map(|density| origin.iter().map(|&v| density[v as usize]).collect());
        let guides = Guides { density: density.as_deref(), curves: &self.curves[index].0, ..*self.guides };
        let config = self.asked.config_of(self.config, share);
        let chain = self.chain;
        let mut least = chain.least_for(piece, self.asked.area);
        let mut recorder = recorder::Piece::new(recorder, index, self.pieces.len());
        let given = &self.curves[index].1;
        let mut done = among_given(chain.remesh_piece(piece, &guides, &config, least, &mut recorder), given);
        let mut made = match &done {
            Ok((mesh, _)) if !self.asked.sized => mesh.faces.len(),
            _ => 0,
        };
        while !self.config.drafting() && made as f64 > OVERSHOOT * share.max(4) as f64 && least < chain.min_triangles {
            least = (least * 4).min(chain.min_triangles);
            let note = format!("{made} quads for {share}: done again on a work mesh of {least} triangles");
            super::piece::again_under(&mut recorder, "notes/work mesh", &note)?;
            let again = among_given(chain.remesh_piece(piece, &guides, &config, least, &mut recorder), given);
            if matches!(again, Err(Error::Cancelled)) {
                return again;
            }
            let Ok((mesh, _)) = &again else { break };
            let off = |quads: usize| quads.abs_diff(share);
            let nearest = done.as_ref().map_or(usize::MAX, |(mesh, _)| off(mesh.faces.len()));
            made = mesh.faces.len();
            if off(made) < nearest {
                done = again;
            }
        }
        // Told, for those who follow the run: the pieces are meshed at the
        // same time, and a small one is done while a large one is still
        // being prepared. This piece is done, but not the run: a stop asked
        // for now ends it.
        recorder.begin(PIECE_DONE)?;
        done
    }
}

/// `done` on a piece, with the locked curves it let go of told by their
/// index among those `given` to the whole surface.
fn among_given(done: Meshed, given: &[usize]) -> Meshed {
    match done {
        Err(Error::CurveLetGo { curves: let_go, cause }) => {
            let mut curves: Vec<usize> = let_go.into_iter().map(|k| given[k]).collect();
            curves.sort_unstable();
            curves.dedup();
            Err(Error::CurveLetGo { curves, cause })
        }
        done => done,
    }
}

/// Why nothing came of a piece, if nothing did.
fn failure(done: &Meshed) -> Option<String> {
    match done {
        Ok((mesh, _)) if mesh.faces.is_empty() => Some("came out with no face".to_string()),
        Err(error) => Some(error.to_string()),
        Ok(_) => None,
    }
}

/// The meshes of the pieces of a surface put together, with what their
/// reports tell, and the first error a piece came out with.
struct Merged {
    mesh: PolyMesh,
    report: Report,
    first_error: Option<Error>,
}

impl Merged {
    fn new(report: Report) -> Self {
        Self { mesh: PolyMesh::default(), report, first_error: None }
    }

    /// `mesh` added: returns where its vertices begin.
    fn append(&mut self, mesh: PolyMesh) -> u32 {
        let offset = self.mesh.positions.len() as u32;
        self.mesh.positions.extend(mesh.positions);
        self.mesh.faces.extend(mesh.faces.into_iter().map(|face| face.into_iter().map(|v| v + offset).collect()));
        offset
    }

    /// What became of a piece whose curves are those `given` to the whole
    /// surface at those indices. A piece that comes out with no face at all
    /// is as good as not meshed.
    fn take(&mut self, done: Meshed, given: &[usize], recorder: &mut dyn Recorder) {
        match done {
            Ok((mesh, _)) if mesh.faces.is_empty() => {
                self.report.pieces_failed += 1;
                recorder.record("notes/not meshed", Shape::Note("came out with no face"));
            }
            Ok((mesh, mut done)) => {
                let offset = self.append(mesh);
                let listed = done.hard_edges.iter_mut().chain(done.guide_edges.iter_mut());
                let listed = listed.chain(done.sharp_curve_edges.iter_mut());
                let listed = listed.chain(done.curve_edges.iter_mut().map(|(edge, _)| edge));
                for edge in listed.chain(done.creases.iter_mut().map(|(edge, _)| edge)) {
                    *edge = edge.map(|v| v + offset);
                }
                // The piece numbers its curves among its own.
                for (_, curve) in &mut done.curve_edges {
                    *curve = given[*curve as usize] as u32;
                }
                self.report.absorb(done);
            }
            Err(error) => {
                self.report.pieces_failed += 1;
                recorder.record("notes/not meshed", Shape::Note(&error.to_string()));
                self.first_error.get_or_insert(error);
            }
        }
    }

    /// The mesh of the whole surface, or the first error if no piece came
    /// out with a face.
    fn finished(mut self) -> Result<(PolyMesh, Report)> {
        if let (true, Some(error)) = (self.mesh.faces.is_empty(), self.first_error) {
            return Err(error);
        }
        self.report.fell_back = self.report.pieces_fell_back == self.report.pieces;
        self.report.stats = self.mesh.stats();
        Ok((self.mesh, self.report))
    }
}

/// Fewest triangles the work mesh of one piece among several is given.
pub(super) const MIN_PIECE_TRIANGLES: usize = 1500;

/// How many times its share of the quads a piece among several may come out
/// with before it is done again on a finer work mesh.
const OVERSHOOT: f64 = 1.5;

/// Fewest quads a piece is asked for: one for an open sheet; for a closed
/// shape, what it cannot do without, a cube for a ball and four rings of
/// four for anything with a hole through it.
fn least_quads(piece: &TriMesh) -> usize {
    let topology = crate::mesh::Topology::build(piece);
    if !topology.is_closed() {
        return 1;
    }
    let euler = piece.positions.len() as i64 - topology.edge_count() as i64 + piece.triangles.len() as i64;
    if euler >= 2 { 6 } else { 16 }
}

/// The bounding box of a piece as a mesh of six quads, facing out, if the
/// piece is smaller than `edge` from corner to corner: what stands for a
/// piece that small when nothing else could be made of it. A flat piece
/// gives the one quad it lies in, facing the way the piece does.
fn box_of(piece: &TriMesh, edge: f64) -> Option<PolyMesh> {
    let (low, high) =
        piece.positions.iter().fold((Vec3::INFINITY, Vec3::NEG_INFINITY), |(low, high), &p| (low.min(p), high.max(p)));
    let size = high - low;
    if piece.positions.is_empty() || size.length() >= edge || size.length() <= 0.0 {
        return None;
    }
    let corner = |k: usize| {
        Vec3::new(
            if k & 1 == 0 { low.x } else { high.x },
            if k & 2 == 0 { low.y } else { high.y },
            if k & 4 == 0 { low.z } else { high.z },
        )
    };
    // Each face with its normal pointing out: the corners are numbered by
    // which side they are on along x (1), y (2) and z (4).
    const FACES: [[u32; 4]; 6] = [[0, 4, 6, 2], [1, 3, 7, 5], [0, 1, 5, 4], [2, 6, 7, 3], [0, 2, 3, 1], [4, 5, 7, 6]];
    let flat = (0..3).find(|&axis| size.to_array()[axis] <= 1e-9 * size.length());
    let faces: Vec<Vec<u32>> = match flat {
        None => FACES.iter().map(|face| face.to_vec()).collect(),
        Some(axis) => {
            // Its two faces across that axis are one and the same: the one
            // that faces as the piece does is kept.
            let facing: Vec3 = (0..piece.triangles.len()).map(|f| piece.area_vector(f)).fold(Vec3::ZERO, |a, b| a + b);
            let side = if facing.to_array()[axis] < 0.0 { 2 * axis } else { 2 * axis + 1 };
            vec![FACES[side].to_vec()]
        }
    };
    let mut made = PolyMesh::default();
    let mut number = [u32::MAX; 8];
    for face in faces {
        let face = face
            .into_iter()
            .map(|k| {
                // On a flat piece the two sides are at the same place.
                let k = flat.map_or(k, |axis| k & !(1 << axis)) as usize;
                if number[k] == u32::MAX {
                    number[k] = made.positions.len() as u32;
                    made.positions.push(corner(k));
                }
                number[k]
            })
            .collect();
        made.faces.push(face);
    }
    Some(made)
}

/// What a piece meshed on another thread tells: the stage it begins, or
/// what it shows, copied.
enum Told {
    Stage(String),
    Shape(String, OwnedShape),
    Count(String, usize),
}

/// What a piece meshed on another thread tells of its stages and shows of
/// them: passed on to the thread that was asked for the mesh, which alone
/// speaks to whoever follows the run, and which says back when the run is
/// to stop. It wants what that one's recorder wants, asked before.
struct Relay<'a> {
    told: mpsc::Sender<Told>,
    stopped: &'a AtomicBool,
    listening: bool,
    wanted: &'a [&'static str],
}

impl Recorder for Relay<'_> {
    fn is_listening(&self) -> bool {
        self.listening
    }

    fn wants(&self, stage: &str) -> bool {
        self.wanted.contains(&stage)
    }

    fn record(&mut self, path: &str, shape: Shape<'_>) {
        if self.listening {
            // Nobody to show it to any more: the run is ending.
            let _ = self.told.send(Told::Shape(path.to_string(), OwnedShape::of(shape)));
        }
    }

    fn begin(&mut self, stage: &str) -> Result<()> {
        if self.stopped.load(Ordering::Relaxed) {
            return Err(Error::Cancelled);
        }
        let _ = self.told.send(Told::Stage(stage.to_string()));
        Ok(())
    }

    fn count(&mut self, what: &str, value: usize) {
        let _ = self.told.send(Told::Count(what.to_string(), value));
    }
}

/// What the chain makes of one piece.
type Meshed = Result<(PolyMesh, Report)>;

/// Runs `one` on each of the pieces `asked` for (its index and its share of
/// the quads) and gives what each made, in their order. The pieces do not
/// depend on one another: they are meshed several at a time, on as many
/// threads as [`threads`] says, and the result is the same as one after the
/// other. They are taken one after the other when there is one thread or
/// one piece.
///
/// The stages of every piece, and what they show (copied), are told to
/// `recorder` from this thread, as they come: the shapes of pieces meshed
/// at the same time come mixed, each under the name of its piece. An error from it stops the run: the pieces under way end at
/// their next stage, and the error is what is given back.
fn each_piece<F>(asked: &[(usize, usize)], recorder: &mut dyn Recorder, one: F) -> Result<Vec<Meshed>>
where
    F: Fn(usize, usize, &mut dyn Recorder) -> Meshed + Sync,
{
    let threads = threads().min(asked.len());
    if threads <= 1 {
        let mut meshed = Vec::with_capacity(asked.len());
        for &(index, share) in asked {
            let done = one(index, share, recorder);
            if matches!(done, Err(Error::Cancelled)) {
                return Err(Error::Cancelled);
            }
            meshed.push(done);
        }
        return Ok(meshed);
    }

    let slots: Vec<Mutex<Option<Meshed>>> = asked.iter().map(|_| Mutex::new(None)).collect();
    let (next, stopped) = (AtomicUsize::new(0), AtomicBool::new(false));
    let (sender, told) = mpsc::channel();
    let listening = recorder.is_listening();
    let wanted: Vec<&'static str> = STAGES.iter().copied().filter(|&stage| recorder.wants(stage)).collect();
    let mut refused = None;
    std::thread::scope(|scope| {
        for _ in 0..threads {
            let mut relay = Relay { told: sender.clone(), stopped: &stopped, listening, wanted: &wanted };
            let (slots, next, one) = (&slots, &next, &one);
            scope.spawn(move || {
                loop {
                    // The largest pieces first: `asked` is in that order.
                    let turn = next.fetch_add(1, Ordering::Relaxed);
                    let Some(&(index, share)) = asked.get(turn) else { break };
                    let done = one(index, share, &mut relay);
                    *slots[turn].lock().unwrap_or_else(|poisoned| poisoned.into_inner()) = Some(done);
                }
            });
        }
        // Only the threads at work hold the channel now: it ends with them.
        drop(sender);
        for message in told {
            match message {
                Told::Shape(path, shape) => recorder.record(&path, shape.shape()),
                Told::Count(what, value) => recorder.count(&what, value),
                Told::Stage(stage) => {
                    if refused.is_none()
                        && let Err(error) = recorder.begin(&stage)
                    {
                        stopped.store(true, Ordering::Relaxed);
                        refused = Some(error);
                    }
                }
            }
        }
    });
    if let Some(error) = refused {
        return Err(error);
    }
    Ok(slots
        .into_iter()
        .map(|slot| slot.into_inner().unwrap_or_else(|poisoned| poisoned.into_inner()).unwrap_or(Err(Error::Cancelled)))
        .collect())
}

/// Fewest quads that go round a piece thin all along, whatever the preset
/// says of thin parts: with fewer than four a wire has no section.
const LEAST_AROUND: f64 = 4.0;

/// How many times smaller than the size asked for the quads of a thin piece
/// may get. Thinner than that, a piece keeps quads longer than it is thick:
/// a guard on what a model of hairs would otherwise ask for.
const THIN_PIECE_RANGE: f64 = 16.0;

/// The quads a piece needs for an edge no longer than it is thick, when that
/// is more than the `share` it has: `None` for a piece thick enough for its
/// quads, which is every piece but a ring, a strap, a wire. `nominal` is the
/// edge of the quads asked for over the whole model.
fn quads_for_thickness(piece: &TriMesh, share: usize, nominal: f64, config: &RemeshConfig) -> Option<usize> {
    if share == 0 {
        return None;
    }
    let area = piece.surface_area();
    let around = config.quads_around.max(LEAST_AROUND);
    let edge = (area / share as f64).sqrt();
    let girth = thickness::typical_girth(piece, around * edge);
    let wanted = (girth / around).max(nominal / THIN_PIECE_RANGE);
    // Not thin, or thick beyond the reach (an infinite girth).
    if wanted.is_nan() || wanted >= edge {
        return None;
    }
    let needed = (area / (wanted * wanted)).ceil() as usize;
    (needed > share).then_some(needed)
}

/// How many quads each piece is asked for, out of `quads` in all: in
/// proportion to its area, weighted by the painted density if there is one,
/// and never less than a piece can be meshed with. `None` for a piece that
/// the configuration says to leave out as too small.
fn shares_of(pieces: &[(TriMesh, Vec<u32>)], guides: &Guides, config: &RemeshConfig, quads: f64) -> Vec<Option<usize>> {
    let contrast = config.density_contrast;
    let weights: Vec<f64> = pieces
        .iter()
        .map(|(piece, origin)| match guides.density {
            None => piece.surface_area(),
            // A weight of 1 calls for `contrast` times the quads of a
            // weight of 0, between pieces as within one.
            Some(density) => (0..piece.triangles.len())
                .map(|f| {
                    let painted: f64 = piece.triangles[f].iter().map(|&v| density[origin[v as usize] as usize]).sum();
                    piece.area_vector(f).length() * contrast.powf(painted / 3.0)
                })
                .sum(),
        })
        .collect();
    let total: f64 = weights.iter().sum();
    let fair: Vec<f64> = weights.iter().map(|weight| quads * weight / total.max(f64::MIN_POSITIVE)).collect();
    // A piece with next to no area is no surface to mesh: the sliver two
    // parts leave between them, say. It is left out whatever the setting.
    let area: f64 = pieces.iter().map(|(piece, _)| piece.surface_area()).sum();
    let kept: Vec<bool> = fair
        .iter()
        .zip(pieces)
        .map(|(&share, (piece, _))| share >= config.skip_pieces_under && piece.surface_area() > NEGLIGIBLE_AREA * area)
        .collect();
    // A piece left out has no floor and takes nothing.
    let floors: Vec<usize> =
        pieces.iter().zip(&kept).map(|((piece, _), &kept)| if kept { least_quads(piece) } else { 0 }).collect();
    let mut shares: Vec<usize> = fair
        .iter()
        .zip(&floors)
        .zip(&kept)
        .map(|((&share, &floor), &kept)| if kept { (share.round() as usize).max(floor) } else { 0 })
        .collect();
    // What the small pieces took beyond their due comes off the others, as
    // far as their own floors allow.
    let asked = quads.round() as usize;
    let mut excess = shares.iter().sum::<usize>().saturating_sub(asked);
    let spare: usize = shares.iter().zip(&floors).map(|(share, floor)| share - floor).sum();
    if excess > 0 && spare > 0 {
        let cut = (excess as f64 / spare as f64).min(1.0);
        for (share, &floor) in shares.iter_mut().zip(&floors) {
            let less = (((*share - floor) as f64) * cut).floor() as usize;
            let less = less.min(excess);
            *share -= less;
            excess -= less;
        }
    }
    shares.into_iter().zip(kept).map(|(share, kept)| kept.then_some(share)).collect()
}

/// The share of `curves` that lies on each of `pieces`: each point goes to
/// the piece whose surface is nearest it, and a piece is given the runs of
/// points in a row that went to it. A curve wholly on one piece is given to
/// it as drawn; one that crosses from piece to piece (a loop round a head
/// that passes over the eyes) is cut where it does. Without this, every
/// piece was given every curve, laid on it wherever it projected: a loop
/// round the head squashed onto each eye, which then let it go, at the
/// cost of every try that letting go takes (#389).
///
/// Each piece's curves come with the index of the curve each was cut from,
/// among those given.
pub(super) fn curves_by_piece(
    pieces: &[(TriMesh, Vec<u32>)],
    curves: &[GuideCurve],
) -> Vec<(Vec<GuideCurve>, Vec<usize>)> {
    let mut by_piece: Vec<(Vec<GuideCurve>, Vec<usize>)> = vec![(Vec::new(), Vec::new()); pieces.len()];
    if curves.is_empty() {
        return by_piece;
    }
    let surfaces: Vec<Bvh> = pieces.iter().map(|(piece, _)| Bvh::build(piece)).collect();
    let nearest = |p: Vec3| -> usize {
        let mut best = (f64::INFINITY, 0);
        for (index, surface) in surfaces.iter().enumerate() {
            if let Some(hit) = surface.closest_point_where(p, best.0.sqrt(), |_| true)
                && hit.distance_squared < best.0
            {
                best = (hit.distance_squared, index);
            }
        }
        best.1
    };
    for (index, curve) in curves.iter().enumerate() {
        let owner: Vec<usize> = curve.points.iter().map(|&p| nearest(p)).collect();
        let Some(&first) = owner.first() else { continue };
        if owner.iter().all(|&o| o == first) {
            by_piece[first].0.push(curve.clone());
            by_piece[first].1.push(index);
            continue;
        }
        // Runs of points in a row on one piece; on a closed curve, the run
        // the start falls in goes on from the end.
        let count = owner.len();
        let start = if curve.closed {
            (0..count).find(|&k| owner[k] != owner[(k + count - 1) % count]).unwrap_or(0)
        } else {
            0
        };
        let mut run: Vec<Vec3> = Vec::new();
        for step in 0..count {
            let k = (start + step) % count;
            run.push(curve.points[k]);
            let ends = step + 1 == count || owner[(k + 1) % count] != owner[k];
            if ends {
                if run.len() >= 2 {
                    let points = std::mem::take(&mut run);
                    by_piece[owner[k]].0.push(GuideCurve { points, closed: false, ..curve.clone() });
                    by_piece[owner[k]].1.push(index);
                }
                run.clear();
            }
        }
    }
    by_piece
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_box_of_a_small_piece_faces_out_and_a_flat_one_gives_one_quad() {
        use crate::mesh::primitives;
        // A cube two across, squashed to 2 by 1 by 0.5.
        let mut piece = primitives::cube(2);
        for p in &mut piece.positions {
            *p = Vec3::new(p.x, 0.5 * p.y, 0.25 * p.z);
        }
        assert!(box_of(&piece, 2.0).is_none(), "larger than a quad: no box stands for it");
        let stand_in = box_of(&piece, 3.0).unwrap();
        assert_eq!((stand_in.positions.len(), stand_in.faces.len()), (8, 6));
        // Facing out: the volume its faces enclose is that of the box.
        let volume: f64 = (stand_in.faces.iter())
            .map(|face| {
                let [a, b, c, d] = [0, 1, 2, 3].map(|k| stand_in.positions[face[k] as usize]);
                (a.dot(b.cross(c)) + a.dot(c.cross(d))) / 6.0
            })
            .sum();
        assert!((volume - 2.0 * 1.0 * 0.5).abs() < 1e-9, "volume {volume}");

        // A flat sheet facing up: the one quad it lies in, facing up.
        let sheet = primitives::plane(2);
        let stand_in = box_of(&sheet, 10.0).unwrap();
        assert_eq!((stand_in.positions.len(), stand_in.faces.len()), (4, 1));
        let [a, b, c] = [0, 1, 2].map(|k| stand_in.positions[stand_in.faces[0][k] as usize]);
        let up = sheet.area_vector(0).normalize();
        assert!((b - a).cross(c - a).normalize().dot(up) > 0.99);
    }
}

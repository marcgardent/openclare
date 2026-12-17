//! Reads the largest mesh object of a .blend, writes it to another, reads it back and compares.
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().collect();
    let blend = blendfile::Blend::open(std::fs::read(&args[1])?)?;
    let object = blend.objects().iter().max_by_key(|o| o.vertices).ok_or("no mesh")?;
    let mesh = blend.mesh(object)?;
    let t = std::time::Instant::now();
    let bytes = blendfile::write_mesh(&object.name, &mesh)?;
    let took = t.elapsed();
    std::fs::write(&args[2], &bytes)?;
    let back = blendfile::Blend::open(bytes)?;
    let again = back.mesh(&back.objects()[0])?;
    let same_faces = again.faces == mesh.faces;
    let drift = mesh.positions.iter().zip(&again.positions).flat_map(|(a, b)| (0..3).map(move |k| (a[k] - b[k]).abs())).fold(0.0, f64::max);
    println!("{}: {} vertices, {} faces, written in {:?} ({} bytes); read back: same faces {same_faces}, largest drift {drift:e}",
        object.name, mesh.positions.len(), mesh.faces.len(), took, std::fs::metadata(&args[2])?.len());
    Ok(())
}

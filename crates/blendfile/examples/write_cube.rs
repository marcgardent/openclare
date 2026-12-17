//! Writes a cube to the file given.
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args().nth(1).ok_or("a path")?;
    let mut mesh = blendfile::Mesh::default();
    mesh.positions = (0..8).map(|k| [(k & 1) as f64, ((k >> 1) & 1) as f64, ((k >> 2) & 1) as f64]).collect();
    mesh.faces = vec![
        vec![0, 2, 3, 1], vec![4, 5, 7, 6], vec![0, 1, 5, 4], vec![2, 6, 7, 3], vec![0, 4, 6, 2], vec![1, 3, 7, 5],
    ];
    std::fs::write(&path, blendfile::write_mesh("Cube", &mesh)?)?;
    let back = blendfile::Blend::open(std::fs::read(&path)?)?;
    for object in back.objects() {
        let mesh = back.mesh(object)?;
        println!("read back {}: {} vertices, {} faces", object.name, mesh.positions.len(), mesh.faces.len());
    }
    Ok(())
}

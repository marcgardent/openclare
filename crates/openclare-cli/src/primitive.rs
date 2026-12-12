//! `openclare primitive`: shapes to test the chain on.

use openclare::TriMesh;
use openclare::mesh::{obj, primitives};

use crate::arguments::parse;

pub(crate) fn primitive(args: &[String]) -> Result<(), String> {
    let (shape, output, detail) = match args {
        [shape, output] => (shape, output, None),
        [shape, output, detail] => (shape, output, Some(parse::<u32>("detail", detail)?)),
        _ => return Err("primitive takes a shape, an output path and optionally a level of detail".into()),
    };
    let mesh: TriMesh = match shape.as_str() {
        "torus" => primitives::torus(1.0, 0.4, 2 * detail.unwrap_or(48), detail.unwrap_or(48)),
        "sphere" => primitives::icosphere(detail.unwrap_or(4)),
        "cube" => primitives::cube(detail.unwrap_or(16)),
        "plane" => primitives::plane(detail.unwrap_or(24)),
        "lblock" => primitives::l_block(detail.unwrap_or(12)),
        "cylinder" => primitives::cylinder(detail.unwrap_or(16)),
        other => return Err(format!("unknown primitive '{other}'")),
    };
    obj::write_obj_tri(output, &mesh).map_err(|e| e.to_string())
}

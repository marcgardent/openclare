//! `openclare level`: a subdivision level placed on its source.

use openclare::mesh::obj;

use crate::read_creases;

pub(crate) fn level_command(args: &[String]) -> Result<(), String> {
    let (mut creases, mut settings, mut status, mut json, mut paths) = (None, String::new(), None, false, Vec::new());
    let mut args = args.iter();
    while let Some(arg) = args.next() {
        let mut value = || args.next().ok_or(format!("{arg} expects a value"));
        match arg.as_str() {
            "--creases" => creases = Some(value()?.clone()),
            "--settings" => settings = value()?.clone(),
            "--status" => status = Some(value()?.clone()),
            "--json" => json = true,
            flag if flag.starts_with("--") => return Err(format!("unknown option '{flag}'")),
            path => paths.push(path),
        }
    }
    let [source, level, output] = paths[..] else {
        return Err("level takes the source mesh, the level to place and the output".into());
    };
    let settings: openclare::level::Settings = settings.parse().map_err(|e: openclare::Error| e.to_string())?;
    let source = obj::read_obj(source).map_err(|e| format!("{source}: {e}"))?;
    let mut mesh = obj::read_obj_poly(level).map_err(|e| format!("{level}: {e}"))?;
    let creases = match &creases {
        Some(path) => read_creases(path, mesh.positions.len()).map_err(|e| format!("{path}: {e}"))?,
        None => Vec::new(),
    };
    let placed = openclare::level::place(&mesh, &creases, &source, &settings).map_err(|e| e.to_string())?;
    if let Some(path) = &status {
        let lines: String = placed.status.iter().map(|&s| format!("{}\n", s as u8)).collect();
        std::fs::write(path, lines).map_err(|e| format!("{path}: {e}"))?;
    }
    if json {
        println!("{}", placed.to_json());
    } else {
        print!("{}", placed.report());
    }
    mesh.positions = placed.positions;
    obj::write_obj_poly(output, &mesh).map_err(|e| e.to_string())
}

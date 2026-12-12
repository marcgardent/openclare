//! `openclare level`: a subdivision level placed on its source.

use openclare::mesh::obj;

use crate::arguments::{Arguments, CommandLine, unknown};
use crate::read_creases;

/// What the command line asks of `level`.
#[derive(Default)]
struct LevelOptions<'a> {
    creases: Option<&'a str>,
    settings: &'a str,
    status: Option<&'a str>,
    json: bool,
    paths: Vec<&'a str>,
}

impl<'a> CommandLine<'a> for LevelOptions<'a> {
    fn take(&mut self, arg: &'a str, rest: &mut Arguments<'a>) -> Result<(), String> {
        match arg {
            "--creases" => rest.value(arg).map(|path| self.creases = Some(path)),
            "--settings" => rest.value(arg).map(|text| self.settings = text),
            "--status" => rest.value(arg).map(|path| self.status = Some(path)),
            "--json" => {
                self.json = true;
                Ok(())
            }
            flag if flag.starts_with("--") => unknown(flag),
            path => {
                self.paths.push(path);
                Ok(())
            }
        }
    }
}

pub(crate) fn level_command(args: &[String]) -> Result<(), String> {
    let options = LevelOptions::read(args)?;
    let [source, level, output] = options.paths[..] else {
        return Err("level takes the source mesh, the level to place and the output".into());
    };
    let settings: openclare::level::Settings = options.settings.parse().map_err(|e: openclare::Error| e.to_string())?;
    let source = obj::read_obj(source).map_err(|e| format!("{source}: {e}"))?;
    let mut mesh = obj::read_obj_poly(level).map_err(|e| format!("{level}: {e}"))?;
    let creases = match options.creases {
        Some(path) => read_creases(path, mesh.positions.len()).map_err(|e| format!("{path}: {e}"))?,
        None => Vec::new(),
    };
    let placed = openclare::level::place(&mesh, &creases, &source, &settings).map_err(|e| e.to_string())?;
    if let Some(path) = options.status {
        let lines: String = placed.status.iter().map(|&s| format!("{}\n", s as u8)).collect();
        std::fs::write(path, lines).map_err(|e| format!("{path}: {e}"))?;
    }
    if options.json {
        println!("{}", placed.to_json());
    } else {
        print!("{}", placed.report());
    }
    mesh.positions = placed.positions;
    obj::write_obj_poly(output, &mesh).map_err(|e| e.to_string())
}

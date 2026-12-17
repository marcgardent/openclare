//! Writing: a file of Blender 4.5's layout, whose DNA tells only the fields
//! written. Blender reads the fields of its own structures by name, and gives
//! zero to those a file lacks, as it does with any older file.

use std::collections::HashMap;

use crate::{Error, Mesh, Result};

/// The sizes of the types that are not structures.
const PRIMITIVES: &[(&str, usize)] = &[
    ("char", 1),
    ("uchar", 1),
    ("short", 2),
    ("ushort", 2),
    ("int", 4),
    ("float", 4),
    ("void", 0),
];

/// The structures written, each with the fields written, by the names Blender
/// 4.5 gives them in its files. The first is the one of raw data.
const STRUCTURES: &[(&str, &[&str])] = &[
    ("raw_data", &[]),
    ("ID", &["void *next", "void *prev", "char name[66]", "short flag", "int tag", "int us"]),
    // Blender will not read a file whose DNA has no `Library`.
    ("Library", &["ID id"]),
    ("ListBase", &["void *first", "void *last"]),
    ("vec3f", &["float x", "float y", "float z"]),
    ("vec2i", &["int x", "int y"]),
    ("MIntProperty", &["int i"]),
    (
        "CustomDataLayer",
        &[
            "int type",
            "int offset",
            "int flag",
            "int active",
            "int active_rnd",
            "int active_clone",
            "int active_mask",
            "int uid",
            "char name[68]",
            "void *data",
        ],
    ),
    ("CustomData", &["CustomDataLayer *layers", "int typemap[53]", "int totlayer", "int maxlayer", "int totsize", "int _pad0"]),
    (
        "Mesh",
        &[
            "ID id",
            "int totvert",
            "int totedge",
            "int totpoly",
            "int totloop",
            "int *poly_offset_indices",
            "CustomData vdata",
            "CustomData edata",
            "CustomData pdata",
            "CustomData ldata",
            "float loc[3]",
            "float size[3]",
            "char texflag",
            "char editflag",
            "ushort flag",
            "float remesh_voxel_size",
            "int face_sets_color_seed",
            "int face_sets_color_default",
        ],
    ),
    (
        "Object",
        &[
            "ID id",
            "short type",
            "short rotmode",
            "void *data",
            "Object *parent",
            "ListBase modifiers",
            "float loc[3]",
            "float dloc[3]",
            "float size[3]",
            "float dscale[3]",
            "float rot[3]",
            "float drot[3]",
            "float quat[4]",
            "float dquat[4]",
            "float rotAxis[3]",
            "float drotAxis[3]",
            "float rotAngle",
            "float drotAngle",
            "float parentinv[4][4]",
            "float constinv[4][4]",
            "float col[4]",
            "float empty_drawsize",
            "float dupfacesca",
            "short flag",
            "short trackflag",
            "short upflag",
            "char dt",
            "char empty_drawtype",
            "char duplicator_visibility_flag",
            "char _pad1[7]",
        ],
    ),
    ("CollectionObject", &["CollectionObject *next", "CollectionObject *prev", "Object *ob"]),
    ("Collection", &["ID id", "ID *owner_id", "ListBase gobject", "ListBase children"]),
    (
        "RenderData",
        &[
            "int cfra", "int sfra", "int efra", "int images", "int framapto", "float framelen", "int xsch", "int ysch",
            "short size", "short frs_sec", "float xasp", "float yasp", "float frs_sec_base",
        ],
    ),
    ("UnitSettings", &["float scale_length", "char system", "char system_rotation", "short flag"]),
    (
        "ToolSettings",
        &[
            "float vgroup_weight", "float doublimit", "float proportional_size", "float select_thresh",
            "char object_flag", "char selectmode", "char transform_pivot_point", "char plane_axis",
            "short snap_mode", "short snap_flag", "short autokey_mode", "short _pad3",
        ],
    ),
    ("ViewLayer", &["ViewLayer *next", "ViewLayer *prev", "char name[64]", "short flag", "char _pad[6]", "ListBase layer_collections", "int layflag", "int passflag", "float pass_alpha_threshold", "int _pad4"]),
    ("Scene", &["ID id", "Collection *master_collection", "ToolSettings *toolsettings", "ListBase view_layers", "RenderData r", "UnitSettings unit"]),
    ("FileGlobal", &["char subvstr[4]", "short subversion", "short minversion", "short minsubversion", "short _pad2[3]", "Scene *curscene", "ViewLayer *cur_view_layer", "int fileflags", "int globalf"]),
];

const POINTER: usize = 8;
/// The layout written: 4.5, subversion 92, readable from 3.6.
const VERSION: &[u8; 3] = b"405";
const SUBVERSION: i16 = 92;
const MIN_VERSION: i16 = 306;
const MIN_SUBVERSION: i16 = 13;

/// The kinds of `CustomDataLayer` written.
const CD_PROP_INT32: i32 = 11;
const CD_PROP_INT32_2D: i32 = 46;
const CD_PROP_FLOAT3: i32 = 48;
const CD_NUMTYPES: usize = 53;

struct Field {
    kind: String,
    name: String,
    /// Its name bare, without stars nor brackets.
    plain: String,
    from: usize,
    size: usize,
}

struct Structure {
    name: String,
    size: usize,
    fields: Vec<Field>,
}

struct Layout {
    structures: Vec<Structure>,
    index: HashMap<String, usize>,
}

impl Layout {
    fn new() -> Self {
        let mut structures: Vec<Structure> = Vec::new();
        let mut index: HashMap<String, usize> = HashMap::new();
        for &(name, fields) in STRUCTURES {
            let mut from = 0;
            let mut made = Vec::new();
            for field in fields {
                let (kind, full) = field.split_once(' ').expect("a field is a type and a name");
                let pointer = full.starts_with('*');
                let mut size = if pointer {
                    POINTER
                } else if let Some(&(_, size)) = PRIMITIVES.iter().find(|(k, _)| *k == kind) {
                    size
                } else {
                    structures[index[kind]].size
                };
                let mut parts = full.split('[');
                let plain = parts.next().unwrap().trim_start_matches('*').to_string();
                for part in parts {
                    size *= part.trim_end_matches(']').parse::<usize>().unwrap();
                }
                made.push(Field { kind: kind.to_string(), name: full.to_string(), plain, from, size });
                from += size;
            }
            index.insert(name.to_string(), structures.len());
            structures.push(Structure { name: name.to_string(), size: from, fields: made });
        }
        Self { structures, index }
    }

    fn record(&self, name: &str) -> Record<'_> {
        let structure = &self.structures[self.index[name]];
        Record { layout: self, structure, bytes: vec![0; structure.size] }
    }

    /// The block `DNA1`.
    fn dna(&self) -> Vec<u8> {
        let mut types: Vec<String> = PRIMITIVES.iter().map(|(name, _)| name.to_string()).collect();
        let mut names: Vec<String> = Vec::new();
        let at = |list: &mut Vec<String>, text: &str| match list.iter().position(|t| t == text) {
            Some(k) => k,
            None => {
                list.push(text.to_string());
                list.len() - 1
            }
        };
        let mut members = Vec::new();
        for structure in &self.structures {
            let kind = at(&mut types, &structure.name);
            let fields: Vec<(usize, usize)> =
                structure.fields.iter().map(|f| (at(&mut types, &f.kind), at(&mut names, &f.name))).collect();
            members.push((kind, fields));
        }
        let size_of = |name: &str| {
            PRIMITIVES.iter().find(|(k, _)| *k == name).map(|&(_, size)| size).unwrap_or_else(|| self.structures[self.index[name]].size)
        };
        let mut out = b"SDNA".to_vec();
        let texts = |out: &mut Vec<u8>, part: &[u8; 4], list: &[String]| {
            out.extend(part);
            out.extend((list.len() as i32).to_le_bytes());
            for text in list {
                out.extend(text.as_bytes());
                out.push(0);
            }
            out.resize(out.len().next_multiple_of(4), 0);
        };
        texts(&mut out, b"NAME", &names);
        texts(&mut out, b"TYPE", &types);
        out.extend(b"TLEN");
        for kind in &types {
            out.extend((size_of(kind) as i16).to_le_bytes());
        }
        out.resize(out.len().next_multiple_of(4), 0);
        out.extend(b"STRC");
        out.extend((members.len() as i32).to_le_bytes());
        for (kind, fields) in members {
            out.extend((kind as i16).to_le_bytes());
            out.extend((fields.len() as i16).to_le_bytes());
            for (kind, name) in fields {
                out.extend((kind as i16).to_le_bytes());
                out.extend((name as i16).to_le_bytes());
            }
        }
        out
    }
}

/// One structure being filled, by the names of its fields; "id.name" reaches
/// into a structure within.
struct Record<'a> {
    layout: &'a Layout,
    structure: &'a Structure,
    bytes: Vec<u8>,
}

impl Record<'_> {
    fn slot(&mut self, path: &str) -> &mut [u8] {
        let mut structure = self.structure;
        let mut from = 0;
        let mut parts = path.split('.').peekable();
        loop {
            let part = parts.next().unwrap();
            let field = structure.fields.iter().find(|f| f.plain == part);
            let field = field.unwrap_or_else(|| panic!("{} has no {part}", structure.name));
            from += field.from;
            if parts.peek().is_none() {
                return &mut self.bytes[from..from + field.size];
            }
            structure = &self.layout.structures[self.layout.index[&field.kind]];
        }
    }

    fn put(&mut self, path: &str, bytes: &[u8]) -> &mut Self {
        self.slot(path)[..bytes.len()].copy_from_slice(bytes);
        self
    }

    fn int(&mut self, path: &str, value: i32) -> &mut Self {
        self.put(path, &value.to_le_bytes())
    }

    fn short(&mut self, path: &str, value: i16) -> &mut Self {
        self.put(path, &value.to_le_bytes())
    }

    fn byte(&mut self, path: &str, value: u8) -> &mut Self {
        self.put(path, &[value])
    }

    fn floats(&mut self, path: &str, values: &[f32]) -> &mut Self {
        let bytes: Vec<u8> = values.iter().flat_map(|v| v.to_le_bytes()).collect();
        self.put(path, &bytes)
    }

    fn pointer(&mut self, path: &str, address: u64) -> &mut Self {
        self.put(path, &address.to_le_bytes())
    }

    /// A text, cut to its room, ended by a zero.
    fn text(&mut self, path: &str, text: &str) -> &mut Self {
        let slot = self.slot(path);
        let room = slot.len() - 1;
        let mut length = text.len().min(room);
        while !text.is_char_boundary(length) {
            length -= 1;
        }
        slot[..length].copy_from_slice(&text.as_bytes()[..length]);
        slot[length..].fill(0);
        self
    }
}

struct Block {
    code: [u8; 4],
    structure: usize,
    address: u64,
    count: usize,
    bytes: Vec<u8>,
}

struct Writer<'a> {
    layout: &'a Layout,
    blocks: Vec<Block>,
    next: u64,
}

impl<'a> Writer<'a> {
    fn new(layout: &'a Layout) -> Self {
        Self { layout, blocks: Vec::new(), next: 0x1000 }
    }

    fn address(&mut self) -> u64 {
        self.next += 0x100;
        self.next
    }

    fn push(&mut self, code: &[u8; 4], structure: &str, address: u64, count: usize, bytes: Vec<u8>) {
        let structure = self.layout.index[structure];
        self.blocks.push(Block { code: *code, structure, address, count, bytes });
    }

    fn raw(&mut self, address: u64, bytes: Vec<u8>) {
        self.push(b"DATA", "raw_data", address, 1, bytes);
    }

    fn bytes(self) -> Vec<u8> {
        let mut out = b"BLENDER-v".to_vec();
        out.extend(VERSION);
        let dna = self.layout.dna();
        let block = |out: &mut Vec<u8>, code: &[u8; 4], structure: usize, address: u64, count: usize, bytes: &[u8]| {
            out.extend(code);
            out.extend((bytes.len() as i32).to_le_bytes());
            out.extend(address.to_le_bytes());
            out.extend((structure as i32).to_le_bytes());
            out.extend((count as i32).to_le_bytes());
            out.extend(bytes);
        };
        for b in &self.blocks {
            block(&mut out, &b.code, b.structure, b.address, b.count, &b.bytes);
        }
        block(&mut out, b"DNA1", 0, 1, 1, &dna);
        block(&mut out, b"ENDB", 0, 0, 0, &[]);
        out
    }
}

fn ints(values: impl IntoIterator<Item = u32>) -> Vec<u8> {
    values.into_iter().flat_map(|v| v.to_le_bytes()).collect()
}

/// A file of one object, `name`, of that mesh, at the origin of the scene.
pub fn write_mesh(name: &str, mesh: &Mesh) -> Result<Vec<u8>> {
    let vertices = mesh.positions.len();
    if mesh.faces.iter().flatten().any(|&v| v as usize >= vertices) {
        return Err(Error::new("a face with a vertex the mesh has not"));
    }
    if mesh.faces.iter().any(|face| face.len() < 3) {
        return Err(Error::new("a face of less than three corners"));
    }
    // The edges, in the order the faces meet them.
    let mut edges: Vec<[u32; 2]> = Vec::new();
    let mut edge_of: HashMap<(u32, u32), u32> = HashMap::new();
    let mut corner_verts = Vec::new();
    let mut corner_edges = Vec::new();
    let mut offsets = vec![0u32];
    for face in &mesh.faces {
        for (k, &a) in face.iter().enumerate() {
            let b = face[(k + 1) % face.len()];
            let key = (a.min(b), a.max(b));
            let edge = *edge_of.entry(key).or_insert_with(|| {
                edges.push([a, b]);
                edges.len() as u32 - 1
            });
            corner_verts.push(a);
            corner_edges.push(edge);
        }
        offsets.push(corner_verts.len() as u32);
    }
    let corners = corner_verts.len();
    let layout = Layout::new();
    let mut w = Writer::new(&layout);

    let (object_at, mesh_at) = (w.address(), w.address());
    let with_scene = std::env::var_os("BLENDFILE_SCENE").is_some();
    let scene_at = if with_scene { w.address() } else { 0 };
    let mut global = layout.record("FileGlobal");
    global.put("subvstr", format!("{SUBVERSION:4}").as_bytes()).short("subversion", SUBVERSION);
    global.short("minversion", MIN_VERSION).short("minsubversion", MIN_SUBVERSION);
    let layer_at = if with_scene { w.address() } else { 0 };
    global.pointer("curscene", scene_at).pointer("cur_view_layer", layer_at);
    let global = global.bytes;
    w.push(b"GLOB", "FileGlobal", 0x10, 1, global);

    let mut object = layout.record("Object");
    object.text("id.name", &format!("OB{name}")).short("type", 1).short("rotmode", 1).pointer("data", mesh_at);
    object.floats("size", &[1.0; 3]).floats("dscale", &[1.0; 3]);
    object.floats("quat", &[1.0, 0.0, 0.0, 0.0]).floats("dquat", &[1.0, 0.0, 0.0, 0.0]);
    object.floats("drotAxis", &[0.0, 1.0, 0.0]).floats("rotAxis", &[0.0, 1.0, 0.0]);
    let identity = [1.0, 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.];
    object.floats("parentinv", &identity).floats("constinv", &identity).floats("col", &[1.0; 4]);
    object.floats("empty_drawsize", &[1.0]).floats("dupfacesca", &[1.0]);
    object.short("flag", 2048).short("trackflag", 1).short("upflag", 2);
    object.byte("dt", 5).byte("empty_drawtype", 2).byte("duplicator_visibility_flag", 3);
    let object = object.bytes;
    w.push(b"OB\0\0", "Object", object_at, 1, object);
    if with_scene {
        let (master_at, link_at, tools_at) = (w.address(), w.address(), w.address());
        let mut scene = layout.record("Scene");
        scene.text("id.name", "SCScene").pointer("master_collection", master_at).pointer("toolsettings", tools_at);
        scene.pointer("view_layers.first", layer_at).pointer("view_layers.last", layer_at);
        scene.int("r.cfra", 1).int("r.sfra", 1).int("r.efra", 250).int("r.images", 100).int("r.framapto", 100);
        scene.floats("r.framelen", &[1.0]).int("r.xsch", 1920).int("r.ysch", 1080).short("r.size", 100);
        scene.short("r.frs_sec", 24).floats("r.xasp", &[1.0]).floats("r.yasp", &[1.0]).floats("r.frs_sec_base", &[1.0]);
        scene.floats("unit.scale_length", &[1.0]).byte("unit.system", 1);
        let scene = scene.bytes;
        w.push(b"SC\0\0", "Scene", scene_at, 1, scene);
        let mut master = layout.record("Collection");
        master.text("id.name", "GRScene Collection").pointer("owner_id", scene_at).short("id.flag", 1024);
        master.pointer("gobject.first", link_at).pointer("gobject.last", link_at);
        let master = master.bytes;
        w.push(b"DATA", "Collection", master_at, 1, master);
        let mut link = layout.record("CollectionObject");
        link.pointer("ob", object_at);
        let link = link.bytes;
        w.push(b"DATA", "CollectionObject", link_at, 1, link);
        let mut tools = layout.record("ToolSettings");
        tools.floats("vgroup_weight", &[1.0]).floats("doublimit", &[0.001]).floats("proportional_size", &[1.0]);
        tools.floats("select_thresh", &[0.01]).byte("object_flag", 1).byte("selectmode", 1);
        tools.byte("transform_pivot_point", 3).byte("plane_axis", 2).short("snap_mode", 256).short("snap_flag", 768);
        tools.short("autokey_mode", 2);
        let tools = tools.bytes;
        w.push(b"DATA", "ToolSettings", tools_at, 1, tools);
        let mut view = layout.record("ViewLayer");
        view.text("name", "ViewLayer").short("flag", 5).int("layflag", 32767).int("passflag", 1);
        view.floats("pass_alpha_threshold", &[0.5]);
        let view = view.bytes;
        w.push(b"DATA", "ViewLayer", layer_at, 1, view);
    }

    // The layers: positions; edges; corners' vertices and edges.
    let layers: [(&str, Vec<(i32, &str, &str, usize, Vec<u8>)>); 4] = [
        (
            "vdata",
            vec![(
                CD_PROP_FLOAT3,
                "position",
                "vec3f",
                vertices,
                mesh.positions.iter().flatten().flat_map(|&v| (v as f32).to_le_bytes()).collect(),
            )],
        ),
        ("edata", vec![(CD_PROP_INT32_2D, ".edge_verts", "vec2i", edges.len(), ints(edges.iter().flatten().copied()))]),
        ("pdata", vec![]),
        (
            "ldata",
            vec![
                (CD_PROP_INT32, ".corner_vert", "MIntProperty", corners, ints(corner_verts)),
                (CD_PROP_INT32, ".corner_edge", "MIntProperty", corners, ints(corner_edges)),
            ],
        ),
    ];
    let mut me = layout.record("Mesh");
    me.text("id.name", &format!("ME{name}"));
    me.int("totvert", vertices as i32).int("totedge", edges.len() as i32);
    me.int("totpoly", mesh.faces.len() as i32).int("totloop", corners as i32);
    me.byte("texflag", 3).byte("editflag", 1).put("flag", &16640u16.to_le_bytes());
    me.floats("remesh_voxel_size", &[0.1]).int("face_sets_color_default", 1);
    me.floats("size", &[1.0; 3]);
    let offsets_at = if mesh.faces.is_empty() { 0 } else { w.address() };
    me.pointer("poly_offset_indices", offsets_at);
    let mut after = Vec::new();
    for (data, list) in layers {
        let mut typemap = [-1i32; CD_NUMTYPES];
        let mut records = Vec::new();
        let mut size = 0;
        for (k, (kind, name, structure, count, bytes)) in list.into_iter().enumerate() {
            let at = w.address();
            if typemap[kind as usize] < 0 {
                typemap[kind as usize] = k as i32;
            }
            let mut layer = layout.record("CustomDataLayer");
            layer.int("type", kind).int("offset", size).text("name", name).pointer("data", at);
            size += (bytes.len() / count.max(1)) as i32;
            records.extend(layer.bytes);
            after.push((structure, at, count, bytes));
        }
        let count = records.len() / layout.structures[layout.index["CustomDataLayer"]].size;
        let layers_at = if count == 0 { 0 } else { w.address() };
        let typemap: Vec<u8> = typemap.iter().flat_map(|v| v.to_le_bytes()).collect();
        me.pointer(&format!("{data}.layers"), layers_at).put(&format!("{data}.typemap"), &typemap);
        me.int(&format!("{data}.totlayer"), count as i32).int(&format!("{data}.maxlayer"), count as i32);
        me.int(&format!("{data}.totsize"), size);
        if count > 0 {
            after.insert(after.len() - count, ("CustomDataLayer", layers_at, count, records));
        }
    }
    let me = me.bytes;
    w.push(b"ME\0\0", "Mesh", mesh_at, 1, me);
    for (structure, at, count, bytes) in after {
        if count > 0 {
            w.push(b"DATA", structure, at, count, bytes);
        }
    }
    if offsets_at != 0 {
        w.raw(offsets_at, ints(offsets));
    }
    Ok(w.bytes())
}

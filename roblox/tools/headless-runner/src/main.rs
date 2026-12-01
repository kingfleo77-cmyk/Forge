// Minimal Luau runner used only for headless tests of the camera math.
use mlua::{Lua, Result};
use std::{env, fs, path::PathBuf};
fn main() -> Result<()> {
    let path = PathBuf::from(env::args().nth(1).expect("usage: luaurun <file.luau>"));
    let lua = Lua::new();
    let src = fs::read_to_string(&path).expect("cannot read file");
    let g = lua.globals();
    g.set("__readfile", lua.create_function(|_, p: String| fs::read_to_string(&p).map_err(mlua::Error::external))?)?;
    g.set("__isfile", lua.create_function(|_, p: String| Ok(fs::metadata(&p).map(|m| m.is_file()).unwrap_or(false)))?)?;
    g.set("__isdir", lua.create_function(|_, p: String| Ok(fs::metadata(&p).map(|m| m.is_dir()).unwrap_or(false)))?)?;
    g.set("__listdir", lua.create_function(|_, p: String| {
        let mut v: Vec<String> = fs::read_dir(&p).map_err(mlua::Error::external)?
            .filter_map(|e| e.ok().map(|e| e.file_name().to_string_lossy().into_owned())).collect();
        v.sort(); Ok(v)
    })?)?;
    g.set("__compile", lua.create_function(|lua, (code, name): (String, String)| {
        match lua.load(code).set_name(name).into_function() { Ok(f) => Ok((Some(f), None)), Err(e) => Ok((None, Some(e.to_string()))) }
    })?)?;
    lua.load(src).set_name(path.to_string_lossy()).exec()
}

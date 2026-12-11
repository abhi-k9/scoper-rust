//! Order namespace changes around acknowledged state and cache publications.
use std::{fs, io, path::Path};

pub(crate) fn sync_parent(path: &Path) -> io::Result<()> {
    #[cfg(unix)]
    fs::File::open(path.parent().unwrap())?.sync_all()?;
    // Windows uses the native replacement API. Its power-loss behavior has
    // separate validation requirements from POSIX directory fsync.
    #[cfg(not(unix))]
    let _ = path;
    Ok(())
}

pub(crate) fn create_private_dir(path: &Path) -> io::Result<()> {
    if path.is_dir() {
        return Ok(());
    }
    if let Some(parent) = path.parent() {
        create_private_dir(parent)?;
    }
    let mut builder = fs::DirBuilder::new();
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        builder.mode(0o700);
    }
    match builder.create(path) {
        Err(e) if e.kind() == io::ErrorKind::AlreadyExists && path.is_dir() => (),
        result => result?,
    }
    sync_parent(path)
}

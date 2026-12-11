use super::*;
use crate::publication::{create_private_dir, sync_parent};
use std::fs::{self, OpenOptions};
use std::io::{ErrorKind, Read, Write};

pub(super) fn io(e: std::io::Error) -> Error {
    ("io_error", e.to_string())
}
pub(super) fn read(path: &Path, limit: u64) -> Result<Option<Vec<u8>>> {
    match read_once(path, limit) {
        // Opening a CIFS file can revalidate attributes cached by the initial stat.
        // A retry must pass the complete set of consistency checks independently.
        Err(("state_conflict", _)) => read_once(path, limit),
        result => result,
    }
}

fn read_once(path: &Path, limit: u64) -> Result<Option<Vec<u8>>> {
    let meta = match fs::symlink_metadata(path) {
        Ok(m) => m,
        Err(e) if e.kind() == ErrorKind::NotFound => return Ok(None),
        Err(e) => return Err(io(e)),
    };
    if !meta.is_file() || meta.len() > limit {
        return Err(invalid("expected a regular file within size limit"));
    }
    let mut open = OpenOptions::new();
    open.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        open.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK);
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        open.custom_flags(windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT);
    }
    let file = open.open(path).map_err(io)?;
    let before = file.metadata().map_err(io)?;
    if !before.is_file() {
        return Err(invalid("expected regular file"));
    }
    let mut bytes = Vec::new();
    (&file)
        .take(limit + 1)
        .read_to_end(&mut bytes)
        .map_err(io)?;
    let after = fs::symlink_metadata(path).map_err(io)?;
    if !after.is_file()
        || bytes.len() as u64 > limit
        || [meta, before]
            .iter()
            .any(|m| m.len() != bytes.len() as u64 || m.modified().ok() != after.modified().ok())
    {
        return Err(("state_conflict", "file changed during read".into()));
    }
    Ok(Some(bytes))
}
// The transaction syncs the containing directory once after removing the
// lock. Intermediate publications must be synced before publishing a marker.
pub(super) fn replace_under_lock(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut tmp = tempfile::NamedTempFile::new_in(path.parent().unwrap()).map_err(io)?;
    tmp.write_all(bytes).map_err(io)?;
    tmp.as_file().sync_all().map_err(io)?;
    tmp.persist(path).map_err(|e| io(e.error))?;
    Ok(())
}

pub(super) struct Lock {
    path: PathBuf,
    owner: String,
}
impl Lock {
    pub(super) fn acquire(file: &Path) -> Result<Self> {
        let parent = file.parent().unwrap();
        create_private_dir(parent).map_err(io)?;
        let path = file.with_added_extension("lock");
        let staging = tempfile::Builder::new()
            .prefix(".scoper-lock-")
            .tempdir_in(parent)
            .map_err(io)?;
        let host = hostname::get().map_err(io)?;
        let host = hash(host.as_encoded_bytes());
        let unique = hash(staging.path().as_os_str().as_encoded_bytes());
        let sequence = u64::from_str_radix(&unique[..16], 16).unwrap();
        let owner = format!("owner-{}-{}-{sequence}", &host[..16], std::process::id());
        std::fs::File::create_new(staging.path().join(&owner)).map_err(io)?;
        let mut retries = 3;
        loop {
            match fs::rename(staging.path(), &path) {
                Ok(()) => {
                    // The directory now lives at the lock path. Disarm cleanup
                    // so it cannot remove a new occupant of the staging name.
                    let _ = staging.keep();
                    return Ok(Self { path, owner });
                }
                Err(e)
                    if matches!(
                        e.kind(),
                        ErrorKind::AlreadyExists | ErrorKind::DirectoryNotEmpty
                    ) || path.exists() =>
                {
                    return Err((
                        "state_busy",
                        format!("inspect lock or retry: {}", path.display()),
                    ));
                }
                // NTFS can deny replacement of a directory that a competing
                // writer removes before our existence check. Retry the atomic
                // rename, preserving persistent ACL and sharing errors.
                Err(e)
                    if cfg!(windows) && retries > 0 && matches!(e.raw_os_error(), Some(5 | 32)) =>
                {
                    retries -= 1;
                    std::thread::sleep(std::time::Duration::from_millis(2));
                }
                Err(e) => return Err(("io_error", format!("acquire {}: {e}", path.display()))),
            }
        }
    }

    pub(super) fn release(mut self) -> Result<()> {
        self.remove()
            .map_err(|e| ("io_error", format!("release {}: {e}", self.path.display())))?;
        sync_parent(&self.path).map_err(io)
    }

    fn remove(&mut self) -> std::io::Result<()> {
        if !self.owner.is_empty() {
            let marker = self.path.join(&self.owner);
            retry_lock_removal(|| fs::remove_file(&marker))?;
            self.owner.clear();
            // A waiting writer can atomically replace the now-empty directory.
            match retry_lock_removal(|| fs::remove_dir(&self.path)) {
                Err(e)
                    if matches!(e.kind(), ErrorKind::DirectoryNotEmpty | ErrorKind::NotFound) =>
                {
                    ()
                }
                result => result?,
            }
        }
        Ok(())
    }
}

fn retry_lock_removal(mut remove: impl FnMut() -> std::io::Result<()>) -> std::io::Result<()> {
    // Other Windows writers may still have the directory open from a failed
    // rename. Both unlink operations are safe to retry: the marker is unique
    // and rmdir can never unlink a new owner's populated directory.
    #[cfg(windows)]
    for delay in [1, 2, 4, 8, 16] {
        match remove() {
            Err(e) if matches!(e.raw_os_error(), Some(5 | 32)) => {
                std::thread::sleep(std::time::Duration::from_millis(delay));
            }
            result => return result,
        }
    }
    remove()
}
impl Drop for Lock {
    fn drop(&mut self) {
        let _ = self.remove();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::process::Command;
    use std::time::{Duration, Instant};

    #[test]
    fn killed_writer_requires_offline_lock_recovery() {
        const CHILD_PATH: &str = "SCOPER_TEST_LOCK_CHILD_PATH";
        if let Some(path) = std::env::var_os(CHILD_PATH) {
            let _lock = Lock::acquire(Path::new(&path)).unwrap();
            // Bound the child's lifetime if the test runner itself is killed.
            std::thread::sleep(Duration::from_secs(30));
            return;
        }
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("state.json");
        fs::write(&path, b"original").unwrap();
        let lock = path.with_added_extension("lock");
        let mut child = Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "state::storage::tests::killed_writer_requires_offline_lock_recovery",
            ])
            .env(CHILD_PATH, &path)
            .spawn()
            .unwrap();
        let deadline = Instant::now() + Duration::from_secs(15);
        while !lock.exists() {
            assert!(
                child.try_wait().unwrap().is_none(),
                "writer exited before taking lock"
            );
            assert!(Instant::now() < deadline, "writer did not acquire lock");
            std::thread::sleep(Duration::from_millis(10));
        }
        let owner = fs::read_dir(&lock)
            .unwrap()
            .next()
            .unwrap()
            .unwrap()
            .file_name();
        assert!(
            owner
                .to_string_lossy()
                .contains(&format!("-{}-", child.id()))
        );
        assert!(matches!(Lock::acquire(&path), Err(("state_busy", _))));
        child.kill().unwrap();
        child.wait().unwrap();
        assert!(matches!(Lock::acquire(&path), Err(("state_busy", _))));
        assert!(lock.join(owner).is_file());
        assert_eq!(fs::read(&path).unwrap(), b"original");

        fs::rename(&lock, dir.path().join("confirmed-abandoned.lock")).unwrap();
        let recovered = Lock::acquire(&path).unwrap();
        replace_under_lock(&path, b"resumed").unwrap();
        recovered.release().unwrap();
        assert!(!lock.exists());
        assert_eq!(fs::read(&path).unwrap(), b"resumed");
    }
}

use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::io;
use std::path::Path;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Outcome {
    Present,
    Absent,
    Unknown,
}

pub type Results = BTreeMap<String, Outcome>;

pub fn collect(root: &Path) -> Results {
    if !root.is_dir() {
        return Results::new();
    }

    [
        ("wifi_adapter", probe(&root.join("net"), wifi_adapter)),
        ("audio_card", probe(&root.join("sound"), |path| numbered(path, "card"))),
        ("video_interface", probe(&root.join("video4linux"), |path| numbered(path, "video"))),
    ]
    .into_iter()
    .map(|(id, result)| (id.to_owned(), result))
    .collect()
}

fn probe(directory: &Path, matches: impl Fn(&Path) -> io::Result<bool>) -> Outcome {
    let entries = match directory.read_dir() {
        Ok(entries) => entries,
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Outcome::Absent,
        Err(_) => return Outcome::Unknown,
    };

    let mut result = Outcome::Absent;
    for entry in entries {
        match entry.and_then(|entry| matches(&entry.path())) {
            Ok(true) => return Outcome::Present,
            Ok(false) => {}
            Err(_) => result = Outcome::Unknown,
        }
    }
    result
}

fn wifi_adapter(path: &Path) -> io::Result<bool> {
    for marker in ["wireless", "phy80211"] {
        match path.join(marker).metadata() {
            Ok(_) => return Ok(true),
            Err(error) if error.kind() == io::ErrorKind::NotFound => {}
            Err(error) => return Err(error),
        }
    }
    Ok(false)
}

fn numbered(path: &Path, prefix: &str) -> io::Result<bool> {
    Ok(path.file_name()
        .and_then(|name| name.to_str())
        .and_then(|name| name.strip_prefix(prefix))
        .is_some_and(|suffix| !suffix.is_empty() && suffix.bytes().all(|byte| byte.is_ascii_digit())))
}

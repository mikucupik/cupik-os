use crate::model::Deployment;
use serde_json::Value;
use std::process::Command;

pub fn booted() -> Option<Deployment> {
    status("rpm-ostree")
        .and_then(|value| rpm_ostree_booted(&value))
        .or_else(|| status("bootc").and_then(|value| bootc_booted(&value)))
}

fn status(program: &str) -> Option<Value> {
    if !cfg!(target_os = "linux") {
        return None;
    }

    let output = Command::new(program).args(["status", "--json"]).output().ok()?;
    if !output.status.success() {
        return None;
    }
    serde_json::from_slice(&output.stdout).ok()
}

fn rpm_ostree_booted(status: &Value) -> Option<Deployment> {
    let booted = status["deployments"]
        .as_array()?
        .iter()
        .find(|deployment| deployment["booted"].as_bool() == Some(true))?;
    Some(Deployment {
        source: "rpm-ostree".into(),
        identifier: booted["checksum"].as_str()?.into(),
    })
}

fn bootc_booted(status: &Value) -> Option<Deployment> {
    let image = &status["status"]["booted"]["image"];
    Some(Deployment {
        source: "bootc".into(),
        identifier: image["imageDigest"].as_str()?.into(),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn rpm_ostree_selects_the_booted_deployment() {
        let status = json!({"deployments": [
            {"booted": false, "checksum": "staged"},
            {"booted": true, "checksum": "running"}
        ]});
        assert_eq!(rpm_ostree_booted(&status).unwrap().identifier, "running");
    }

    #[test]
    fn bootc_selects_the_running_image_digest() {
        let status = json!({"status": {
            "booted": {"image": {"imageDigest": "sha256:running"}},
            "staged": {"image": {"imageDigest": "sha256:staged"}}
        }});
        assert_eq!(bootc_booted(&status).unwrap().identifier, "sha256:running");
        assert!(bootc_booted(&json!({"status": {"booted": null}})).is_none());
    }
}

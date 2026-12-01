use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct Snapshot {
    pub captured_at: DateTime<Utc>,
    pub hostname: Option<String>,
    pub kernel_release: Option<String>,
    #[serde(default)]
    pub boot_id: Option<String>,
    pub architecture: Option<String>,
    pub cpu_model: Option<String>,
    pub memory_total_kib: Option<u64>,
    pub devices: Vec<Device>,
    #[serde(default)]
    pub deployment: Option<Deployment>,
    #[serde(default)]
    pub diagnostics: crate::diagnostics::Results,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct Device {
    /// Stable-ish key within a host, e.g. `pci:0000:00:02.0` or `block:nvme0n1`.
    pub id: String,
    pub kind: String,
    pub name: Option<String>,
    pub vendor_id: Option<String>,
    pub device_id: Option<String>,
    pub driver: Option<String>,
    pub revision: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct Deployment {
    pub source: String,
    pub identifier: String,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn loads_legacy_snapshot_without_deployment() {
        let snapshot: Snapshot = serde_json::from_str(r#"{
            "captured_at": "2026-01-01T00:00:00Z",
            "hostname": null,
            "kernel_release": "6.14",
            "architecture": "x86_64",
            "cpu_model": null,
            "memory_total_kib": null,
            "devices": []
        }"#).unwrap();
        assert!(snapshot.deployment.is_none());
        assert!(snapshot.boot_id.is_none());
    }

    #[test]
    fn snapshot_round_trips_as_json() {
        let value = Snapshot {
            captured_at: Utc::now(),
            hostname: Some("test-host".into()),
            kernel_release: None,
            boot_id: Some("example-boot-id".into()),
            architecture: Some("x86_64".into()),
            cpu_model: None,
            memory_total_kib: None,
            devices: vec![],
            deployment: None,
            diagnostics: Default::default(),
        };
        let encoded = serde_json::to_string(&value).unwrap();
        let decoded: Snapshot = serde_json::from_str(&encoded).unwrap();
        assert_eq!(decoded, value);
    }
}

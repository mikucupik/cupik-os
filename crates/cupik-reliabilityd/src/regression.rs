use crate::confidence::{self, Confidence, Evidence};
use crate::diagnostics::Outcome;
use crate::model::{Deployment, Device, Snapshot};
use serde::Serialize;
use std::collections::BTreeMap;

#[derive(Debug, Serialize)]
pub struct RegressionReport {
    pub previous_captured_at: String,
    pub current_captured_at: String,
    pub reboot: RebootStatus,
    pub added_devices: Vec<Device>,
    pub removed_devices: Vec<Device>,
    pub changed_devices: Vec<DeviceChange>,
    pub kernel_release_change: Option<Change<String>>,
    pub deployment_change: Option<Change<Deployment>>,
    pub regression_confidence: Confidence,
    pub diagnostics: BTreeMap<String, DiagnosticComparison>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum RebootStatus {
    SameBoot,
    DifferentBoot,
    Unknown,
}

#[derive(Debug, Serialize)]
pub struct DiagnosticComparison {
    pub previous: Option<Outcome>,
    pub current: Option<Outcome>,
    pub confidence: Confidence,
}

#[derive(Debug, Serialize)]
pub struct DeviceChange {
    pub id: String,
    pub previous: Device,
    pub current: Device,
}

#[derive(Debug, Serialize)]
pub struct Change<T> {
    pub previous: T,
    pub current: T,
}

fn observed_change<T: Clone + PartialEq>(
    previous: Option<&T>,
    current: Option<&T>,
) -> Option<Change<T>> {
    let (previous, current) = (previous?, current?);
    (previous != current).then(|| Change {
        previous: previous.clone(),
        current: current.clone(),
    })
}

impl RegressionReport {
    pub fn summary_pl(&self) -> String {
        use std::fmt::Write as _;
        let mut summary = match self.reboot {
            RebootStatus::SameBoot => String::from(
                "Oba pomiary wykonano podczas tego samego uruchomienia. Po restarcie powtórz kontrolę.\n\n",
            ),
            RebootStatus::DifferentBoot => String::from(
                "Pomiary pochodzą z dwóch uruchomień systemu.\n\n",
            ),
            RebootStatus::Unknown => String::from(
                "Nie udało się ustalić, czy pomiary rozdzielał restart.\n\n",
            ),
        };
        for (id, label) in [
            ("wifi_adapter", "Adapter Wi-Fi"),
            ("audio_card", "Karta dźwiękowa"),
            ("video_interface", "Interfejs wideo"),
        ] {
            let status = match self.diagnostics.get(id).map(|check| (check.previous, check.current)) {
                Some((Some(Outcome::Present), Some(Outcome::Present))) => "widoczny w obu pomiarach",
                Some((Some(Outcome::Present), Some(Outcome::Absent))) => "widoczny wcześniej, teraz niewidoczny",
                _ => "brak potwierdzonego pomiaru porównawczego",
            };
            let _ = writeln!(summary, "{label} — {status}");
        }
        if let Some(change) = &self.kernel_release_change {
            let _ = writeln!(summary, "\nWersja kernela: {} → {}", change.previous, change.current);
        }
        if self.deployment_change.is_some() {
            summary.push_str("\nWykryto zmianę uruchomionego wdrożenia.\n");
        }
        if self.hardware_loss() {
            summary.push_str("\nSprawdź połączenie urządzenia i ponów pomiar. Sam wynik nie ustala przyczyny.\n");
        }
        summary
    }

    fn hardware_loss(&self) -> bool {
        self.diagnostics.values().any(|check| {
            check.previous == Some(Outcome::Present) && check.current == Some(Outcome::Absent)
        })
    }

    pub fn has_changes(&self) -> bool {
        !self.added_devices.is_empty()
            || !self.removed_devices.is_empty()
            || !self.changed_devices.is_empty()
            || self.kernel_release_change.is_some()
            || self.deployment_change.is_some()
            || self.hardware_loss()
    }
}

pub fn compare(previous: &Snapshot, current: &Snapshot) -> RegressionReport {
    let old: BTreeMap<_, _> = previous.devices.iter().map(|d| (d.id.clone(), d)).collect();
    let new: BTreeMap<_, _> = current.devices.iter().map(|d| (d.id.clone(), d)).collect();

    let added_devices = new.iter()
        .filter(|(id, _)| !old.contains_key(*id))
        .map(|(_, d)| (*d).clone())
        .collect();

    let removed_devices = old.iter()
        .filter(|(id, _)| !new.contains_key(*id))
        .map(|(_, d)| (*d).clone())
        .collect();

    let changed_devices = old.iter()
        .filter_map(|(id, before)| {
            let after = new.get(id)?;
            (before != after).then(|| DeviceChange {
                id: id.clone(),
                previous: (*before).clone(),
                current: (*after).clone(),
            })
        })
        .collect();

    let reboot = match (previous.boot_id.as_deref(), current.boot_id.as_deref()) {
        (Some(before), Some(after)) if before == after => RebootStatus::SameBoot,
        (Some(_), Some(_)) => RebootStatus::DifferentBoot,
        _ => RebootStatus::Unknown,
    };
    let kernel_release_change = observed_change(
        previous.kernel_release.as_ref(),
        current.kernel_release.as_ref(),
    );
    let deployment_change = previous.deployment.as_ref().and_then(|before| {
        let after = current.deployment.as_ref()?;
        if before.source != after.source {
            return None;
        }
        observed_change(Some(before), Some(after))
    });
    let diagnostic_ids: std::collections::BTreeSet<_> = previous.diagnostics.keys()
        .chain(current.diagnostics.keys())
        .collect();
    let diagnostics: BTreeMap<_, _> = diagnostic_ids.into_iter().map(|id| {
        let before = previous.diagnostics.get(id).copied();
        let after = current.diagnostics.get(id).copied();
        let confidence = confidence::assess(&Evidence {
            baseline_passed: reboot == RebootStatus::DifferentBoot
                && before == Some(Outcome::Present),
            current_test_failed: after == Some(Outcome::Absent),
            kernel_changed: kernel_release_change.is_some(),
            deployment_changed: deployment_change.is_some(),
            ..Evidence::default()
        });
        (id.as_str().to_owned(), DiagnosticComparison { previous: before, current: after, confidence })
    }).collect();
    let regression_confidence = diagnostics.values()
        .map(|check| check.confidence)
        .max()
        .unwrap_or(Confidence::Unknown);

    RegressionReport {
        previous_captured_at: previous.captured_at.to_rfc3339(),
        current_captured_at: current.captured_at.to_rfc3339(),
        reboot,
        added_devices,
        removed_devices,
        changed_devices,
        kernel_release_change,
        deployment_change,
        regression_confidence,
        diagnostics,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use chrono::Utc;

    fn snapshot(devices: Vec<Device>) -> Snapshot {
        Snapshot {
            captured_at: Utc::now(),
            hostname: None,
            kernel_release: None,
            boot_id: None,
            architecture: None,
            cpu_model: None,
            memory_total_kib: None,
            devices,
            deployment: None,
            diagnostics: Default::default(),
        }
    }

    fn device(id: &str) -> Device {
        Device {
            id: id.into(), kind: "pci".into(), name: None, vendor_id: None,
            device_id: None, driver: None, revision: None,
        }
    }

    #[test]
    fn compares_known_kernel_releases_only() {
        let mut before = snapshot(vec![]);
        let mut after = snapshot(vec![]);
        after.kernel_release = Some("6.14".into());
        assert!(!compare(&before, &after).has_changes());
        before.kernel_release = Some("6.13".into());
        let report = compare(&before, &after);
        assert!(report.has_changes());
        assert_eq!(report.regression_confidence, Confidence::Unknown);
    }

    #[test]
    fn only_observed_hardware_loss_counts_as_a_signal() {
        let mut before = snapshot(vec![]);
        let mut after = snapshot(vec![]);
        before.boot_id = Some("before".into());
        after.boot_id = Some("after".into());
        before.diagnostics.insert("wifi_adapter".into(), Outcome::Present);
        after.diagnostics.insert("wifi_adapter".into(), Outcome::Unknown);
        assert_eq!(compare(&before, &after).regression_confidence, Confidence::Unknown);
        after.diagnostics.insert("wifi_adapter".into(), Outcome::Absent);
        let report = compare(&before, &after);
        assert_eq!(report.reboot, RebootStatus::DifferentBoot);
        assert_eq!(report.diagnostics["wifi_adapter"].confidence, Confidence::Low);
        assert!(report.has_changes());
    }

    #[test]
    fn same_boot_hardware_loss_is_visible_without_regression_confidence() {
        let mut before = snapshot(vec![]);
        before.boot_id = Some("same".into());
        let mut after = before.clone();
        before.diagnostics.insert("wifi_adapter".into(), Outcome::Present);
        after.diagnostics.insert("wifi_adapter".into(), Outcome::Absent);
        let report = compare(&before, &after);
        assert_eq!(report.reboot, RebootStatus::SameBoot);
        assert_eq!(report.regression_confidence, Confidence::Unknown);
        assert!(report.has_changes());
    }

    #[test]
    fn detects_added_and_removed_devices() {
        let before = snapshot(vec![device("pci:a")]);
        let after = snapshot(vec![device("pci:b")]);
        let report = compare(&before, &after);
        assert_eq!(report.added_devices.len(), 1);
        assert_eq!(report.removed_devices.len(), 1);
        assert!(report.has_changes());
    }

    #[test]
    fn unchanged_inventory_is_not_a_regression() {
        let before = snapshot(vec![device("pci:a")]);
        let after = snapshot(vec![device("pci:a")]);
        assert!(!compare(&before, &after).has_changes());
    }
}

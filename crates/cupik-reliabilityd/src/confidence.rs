use serde::Serialize;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Confidence {
    Unknown,
    Low,
    Medium,
    High,
}

/// One comparable diagnostic across a baseline, the new system and recovery.
#[derive(Debug, Default)]
pub struct Evidence {
    pub baseline_passed: bool,
    pub current_test_failed: bool,
    pub kernel_changed: bool,
    pub driver_changed: bool,
    pub deployment_changed: bool,
    pub failure_reproduced: bool,
    pub recovery_verified: bool,
}

pub fn assess(evidence: &Evidence) -> Confidence {
    if !evidence.baseline_passed || !evidence.current_test_failed {
        return Confidence::Unknown;
    }

    let system_changed =
        evidence.kernel_changed || evidence.driver_changed || evidence.deployment_changed;
    if system_changed && evidence.failure_reproduced {
        if evidence.recovery_verified {
            return Confidence::High;
        }
        return Confidence::Medium;
    }
    Confidence::Low
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn confidence_rises_with_reproduction_and_verified_recovery() {
        let mut evidence = Evidence {
            kernel_changed: true,
            ..Default::default()
        };
        assert_eq!(assess(&evidence), Confidence::Unknown);
        evidence.baseline_passed = true;
        evidence.current_test_failed = true;
        assert_eq!(assess(&evidence), Confidence::Low);
        evidence.failure_reproduced = true;
        assert_eq!(assess(&evidence), Confidence::Medium);
        evidence.recovery_verified = true;
        assert_eq!(assess(&evidence), Confidence::High);
    }
}

use crate::model::{Device, Snapshot};
use anyhow::Result;
use chrono::Utc;
use std::{fs, path::Path};

fn read_trimmed(path: impl AsRef<Path>) -> Option<String> {
    fs::read_to_string(path).ok().map(|s| s.trim().to_string()).filter(|s| !s.is_empty())
}

fn read_link_name(path: impl AsRef<Path>) -> Option<String> {
    fs::read_link(path).ok().and_then(|p| p.file_name().map(|s| s.to_string_lossy().into_owned()))
}

pub fn collect() -> Result<Snapshot> {
    let mut snapshot = Snapshot {
        captured_at: Utc::now(),
        hostname: read_trimmed("/etc/hostname"),
        kernel_release: read_trimmed("/proc/sys/kernel/osrelease"),
        boot_id: read_trimmed("/proc/sys/kernel/random/boot_id"),
        architecture: read_trimmed("/proc/sys/kernel/ostype")
            .and_then(|_| std::env::consts::ARCH.to_string().into()),
        cpu_model: cpu_model(),
        memory_total_kib: memory_total(),
        devices: Vec::new(),
        deployment: crate::deployment::booted(),
        diagnostics: crate::diagnostics::collect(Path::new("/sys/class")),
    };

    collect_pci(&mut snapshot.devices);
    collect_usb(&mut snapshot.devices);
    collect_block(&mut snapshot.devices);

    snapshot.devices.sort_by(|a, b| a.id.cmp(&b.id));
    Ok(snapshot)
}

fn cpu_model() -> Option<String> {
    let content = fs::read_to_string("/proc/cpuinfo").ok()?;
    content.lines()
        .find_map(|line| {
            let (key, value) = line.split_once(':')?;
            if key.trim() == "model name" || key.trim() == "Hardware" {
                Some(value.trim().to_string())
            } else {
                None
            }
        })
}

fn memory_total() -> Option<u64> {
    let content = fs::read_to_string("/proc/meminfo").ok()?;
    content.lines().find_map(|line| {
        let (key, rest) = line.split_once(':')?;
        if key == "MemTotal" {
            rest.split_whitespace().next()?.parse().ok()
        } else {
            None
        }
    })
}

fn collect_pci(out: &mut Vec<Device>) {
    let root = Path::new("/sys/bus/pci/devices");
    let Ok(entries) = fs::read_dir(root) else { return };
    for entry in entries.flatten() {
        let path = entry.path();
        let id = entry.file_name().to_string_lossy().into_owned();
        let class = read_trimmed(path.join("class"));
        let kind = match class.as_deref() {
            Some(c) if c.starts_with("0x03") => "gpu",
            Some(c) if c.starts_with("0x02") => "network",
            Some(c) if c.starts_with("0x01") => "storage-controller",
            _ => "pci",
        };
        out.push(Device {
            id: format!("pci:{id}"),
            kind: kind.into(),
            name: None,
            vendor_id: read_trimmed(path.join("vendor")),
            device_id: read_trimmed(path.join("device")),
            driver: read_link_name(path.join("driver")),
            revision: read_trimmed(path.join("revision")),
        });
    }
}

fn collect_usb(out: &mut Vec<Device>) {
    let root = Path::new("/sys/bus/usb/devices");
    let Ok(entries) = fs::read_dir(root) else { return };
    for entry in entries.flatten() {
        let path = entry.path();
        let Some(name) = entry.file_name().to_str().map(str::to_string) else { continue };
        let vendor = read_trimmed(path.join("idVendor"));
        let product = read_trimmed(path.join("idProduct"));
        if vendor.is_none() && product.is_none() { continue; }
        out.push(Device {
            id: format!("usb:{name}"),
            kind: "usb".into(),
            name: read_trimmed(path.join("product")),
            vendor_id: vendor,
            device_id: product,
            driver: read_link_name(path.join("driver")),
            revision: read_trimmed(path.join("bcdDevice")),
        });
    }
}

fn collect_block(out: &mut Vec<Device>) {
    let root = Path::new("/sys/class/block");
    let Ok(entries) = fs::read_dir(root) else { return };
    for entry in entries.flatten() {
        let path = entry.path();
        let Some(name) = entry.file_name().to_str().map(str::to_string) else { continue };
        // Ignore partitions; retain whole block devices.
        if path.join("partition").exists() { continue; }
        out.push(Device {
            id: format!("block:{name}"),
            kind: "block".into(),
            name: read_trimmed(path.join("device/model")).or_else(|| Some(name)),
            vendor_id: read_trimmed(path.join("device/vendor")),
            device_id: None,
            driver: read_link_name(path.join("device/driver")),
            revision: read_trimmed(path.join("device/rev")),
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn memory_parser_reads_memtotal() {
        let sample = "MemTotal:       16384256 kB\nMemFree:          123456 kB\n";
        let value = sample.lines().find_map(|line| {
            let (key, rest) = line.split_once(':')?;
            (key == "MemTotal").then(|| rest.split_whitespace().next()?.parse::<u64>().ok()).flatten()
        });
        assert_eq!(value, Some(16384256));
    }
}

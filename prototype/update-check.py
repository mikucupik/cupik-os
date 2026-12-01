#!/usr/bin/env python3
"""Compare selected desktop capabilities across boots without changing the OS."""
import argparse
import json
import os
import re
from pathlib import Path

LABELS = {
    "wifi": "Adapter Wi-Fi",
    "audio": "Urządzenie audio",
    "video": "Interfejs wideo",
}

VERDICTS = {
    "issue_detected": "Po zmianie systemu wykryto brak wcześniej widocznego sprzętu.",
    "needs_attention": "Wykryto brak wcześniej widocznego sprzętu. Sprawdź połączenie urządzenia.",
    "no_change_detected": "Podstawowa kontrola wykrywalności sprzętu nie wykazała utraty funkcji.",
    "inconclusive": "Za mało danych, żeby ocenić wszystkie wybrane funkcje.",
}


def probe(directory, matches):
    try:
        return any(matches(entry) for entry in directory.iterdir())
    except FileNotFoundError:
        return False
    except OSError:
        return None


def read_value(path):
    try:
        return path.read_text().strip() or None
    except OSError:
        return None


def wifi_adapter(entry):
    for marker in ("wireless", "phy80211"):
        try:
            (entry / marker).stat()
            return True
        except FileNotFoundError:
            continue
    return False


def measure(root, selected):
    if not (root / "sys/class").is_dir():
        raise ValueError("Brak dostępnego Linux sysfs. Na tym komputerze użyj polecenia demo.")
    probes = {
        "wifi": ("net", wifi_adapter),
        "audio": ("sound", lambda entry: bool(re.fullmatch(r"card\d+", entry.name))),
        "video": (
            "video4linux",
            lambda entry: bool(re.fullmatch(r"video\d+", entry.name)),
        ),
    }
    return {
        "schema": 1,
        "boot_id": read_value(root / "proc/sys/kernel/random/boot_id"),
        "kernel": read_value(root / "proc/sys/kernel/osrelease"),
        "checks": {
            name: probe(root / "sys/class" / directory, matcher)
            for name in selected
            for directory, matcher in (probes[name],)
        },
    }


def compare(before, after):
    different_boot = (
        bool(before["boot_id"] and after["boot_id"])
        and before["boot_id"] != after["boot_id"]
    )
    kernel_changed = (
        bool(before["kernel"] and after["kernel"])
        and before["kernel"] != after["kernel"]
    )
    evidence = {}
    for name, old_value in before["checks"].items():
        new_value = after["checks"][name]
        status = "inconclusive"
        if old_value is True:
            if new_value is True:
                status = "available"
            elif new_value is False:
                status = "missing"
        evidence[name] = {"before": old_value, "after": new_value, "status": status}
    statuses = {check["status"] for check in evidence.values()}
    if "missing" in statuses:
        verdict = "issue_detected" if different_boot and kernel_changed else "needs_attention"
    elif statuses == {"available"} and different_boot:
        verdict = "no_change_detected"
    else:
        verdict = "inconclusive"
    return {
        "schema": 1,
        "verdict": verdict,
        "different_boot": different_boot,
        "kernel_before": before["kernel"],
        "kernel_after": after["kernel"],
        "checks": evidence,
    }


def load_snapshot(path):
    snapshot = json.loads(path.read_text())
    if not isinstance(snapshot, dict) or snapshot.get("schema") != 1:
        raise ValueError("Nieobsługiwany format pomiaru.")
    checks = snapshot.get("checks")
    if not isinstance(checks, dict) or not checks or any(
        name not in LABELS or (value is not None and type(value) is not bool)
        for name, value in checks.items()
    ):
        raise ValueError("Nieprawidłowe wyniki pomiaru.")
    for key in ("boot_id", "kernel"):
        if key not in snapshot or not isinstance(snapshot[key], (str, type(None))):
            raise ValueError(f"Nieprawidłowe pole pomiaru — {key}.")
    return snapshot


def demo():
    before = {
        "schema": 1, "boot_id": "demo-1", "kernel": "6.14.1",
        "checks": {"wifi": True, "audio": True, "video": None},
    }
    after = {
        "schema": 1, "boot_id": "demo-2", "kernel": "6.14.2",
        "checks": {"wifi": False, "audio": True, "video": True},
    }
    return compare(before, after)


def print_report(report, as_json):
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(VERDICTS[report["verdict"]])
    status_labels = {
        "available": "widoczne w obu pomiarach",
        "missing": "widoczne wcześniej, teraz niewidoczne",
        "inconclusive": "brak porównywalnego pomiaru",
    }
    for name, check in report["checks"].items():
        print(f"  {LABELS[name]} — {status_labels[check['status']]}")
    if not report["different_boot"]:
        print("Nie potwierdzono ponownego uruchomienia systemu.")
    if any(check["status"] == "missing" for check in report["checks"].values()):
        print("Sprawdź połączenie urządzenia i ponów pomiar.")
    if report["verdict"] == "issue_detected":
        print("Jeśli problem się powtarza, porównaj działanie z poprzednim wdrożeniem.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("capture", help="Zapisz punkt odniesienia przed aktualizacją")
    capture.add_argument("snapshot", type=Path)
    capture.add_argument("checks", nargs="+", choices=tuple(LABELS))
    check = commands.add_parser("check", help="Porównaj obecny stan z punktem odniesienia")
    check.add_argument("snapshot", type=Path)
    example = commands.add_parser("demo", help="Uruchom przykład na danych demonstracyjnych")
    for command in (check, example):
        command.add_argument("--json", action="store_true", help="Pełne dane do analizy lub skryptu")
    args = parser.parse_args()
    try:
        if args.command == "capture":
            snapshot = measure(Path("/"), args.checks)
            descriptor = os.open(args.snapshot, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                json.dump(snapshot, file, indent=2)
                file.write("\n")
            print(f"Zapisano punkt odniesienia w {args.snapshot}.")
        elif args.command == "check":
            baseline = load_snapshot(args.snapshot)
            print_report(compare(baseline, measure(Path("/"), baseline["checks"])), args.json)
        else:
            if not args.json:
                print("Przykład na danych demonstracyjnych")
            print_report(demo(), args.json)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()

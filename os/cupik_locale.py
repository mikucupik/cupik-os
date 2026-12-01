"""Small shared message catalog for CUPIK desktop utilities."""
import json
import os
from pathlib import Path
import sys

CATALOG = json.loads(Path(__file__).with_name("cupik-locales.json").read_text(encoding="utf-8"))


def language():
    locale = next((os.environ[key] for key in ("LC_ALL", "LC_MESSAGES", "LANG")
                   if os.environ.get(key)), "C")
    if locale.split(".")[0] in ("C", "POSIX"):
        return "en"
    return locale.replace("-", "_").split("_")[0].split(".")[0].split("@")[0].lower()


def tr(message):
    if language() == "pl":
        return message
    entry = CATALOG[message]
    return entry.get(language(), entry["en"])


def report(data):
    lines = [tr({
        "same_boot": "Oba pomiary wykonano podczas tego samego uruchomienia. Po restarcie powtórz kontrolę.",
        "different_boot": "Pomiary pochodzą z dwóch uruchomień systemu.",
        "unknown": "Nie udało się ustalić, czy pomiary rozdzielał restart.",
    }[data.get("reboot", "unknown")]), ""]
    missing = False
    for key, label in (("wifi_adapter", "Adapter Wi-Fi"), ("audio_card", "Karta dźwiękowa"),
                       ("video_interface", "Interfejs wideo")):
        result = data["diagnostics"].get(key, {})
        pair = result.get("previous"), result.get("current")
        status = {
            ("present", "present"): "widoczny w obu pomiarach",
            ("present", "absent"): "widoczny wcześniej, teraz niewidoczny",
        }.get(pair, "brak potwierdzonego pomiaru porównawczego")
        missing |= pair == ("present", "absent")
        lines.append(f"{tr(label)} — {tr(status)}")
    if change := data.get("kernel_release_change"):
        lines.append(tr("Wersja kernela: {before} → {after}").format(
            before=change["previous"], after=change["current"]))
    if data.get("deployment_change"):
        lines.append(tr("Wykryto zmianę uruchomionego wdrożenia."))
    if missing:
        lines.append(tr("Sprawdź połączenie urządzenia i ponów pomiar. Sam wynik nie ustala przyczyny."))
    return "\n".join(lines)


if __name__ == "__main__":
    if sys.argv[1:] == ["--report"]:
        print(report(json.load(sys.stdin)))
    else:
        print(tr(sys.argv[1]))

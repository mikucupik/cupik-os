# CUPIK Reliability

Prototype of `cupik-reliabilityd` — an offline-first, read-only Linux hardware inventory and baseline recorder.


## CUPIK OS 0.4.0-dev

**PL.** Obraz `cupik-os-0.4.0-dev-live-x86_64.iso` jest przeznaczony
dla laptopów Intel i AMD. Nagraj go przez Fedora Media Writer
(**Custom Image**), Rufus (**DD Image mode**) lub `dd` na Macu. Uruchom
laptop z USB i wybierz **Wypróbuj bez instalacji (Polski)**. Zapis usuwa
dane z pendrive’a. Instrukcja zawiera polecenia macOS i weryfikację ISO.
[Instrukcja po polsku](docs/cupik-os.md#wypróbuj-cupik-os-z-pendrivea)

**EN.** Use `cupik-os-0.4.0-dev-live-x86_64.iso` for Intel and AMD PCs.
Write it with Fedora Media Writer (**Custom Image**), Rufus
(**DD Image mode**), or `dd` on macOS. Boot from USB and choose **Try
without installing (English)**. Writing the image erases the USB drive.
[English instructions](docs/cupik-os.md#try-cupik-os-from-usb)

## Development scope

- Reads basic host, CPU, memory, block-device, PCI and USB information from Linux pseudo-filesystems.
- Stores snapshots in a local SQLite database.
- Compares the current state with the latest saved baseline. The report lists device differences and changes in kernel release and the booted deployment.
- Reads the booted deployment from `rpm-ostree status --json`, with `bootc status --json` as a fallback. Deployment comparisons require observations from the same backend.
- Older SQLite snapshots remain readable. Missing kernel or deployment observations do not count as changes.
- A difference is an observation. The report scores each comparable hardware presence check independently.
- Does not modify system configuration, install firmware, update packages, or perform recovery.
- No network access or telemetry.

## Requirements

- Linux
- Rust stable (edition 2021)
- SQLite development library if required by the host's `rusqlite` build configuration

## Build and run

```bash
cargo test
cargo build --release
sudo install -Dm755 target/release/cupik-reliabilityd /usr/local/bin/cupik-reliabilityd

# Read-only inventory and save a snapshot:
cupik-reliabilityd --db ./cupik-reliability.sqlite snapshot

# Compare current hardware and software with the latest saved snapshot:
cupik-reliabilityd --db ./cupik-reliability.sqlite check

# Print inventory without saving:
cupik-reliabilityd inventory
```

The program can usually read most inventory data without root. Run unprivileged unless a specific host restricts access.

## Database

Use a private working directory or a restrictive umask when creating the SQLite file. It contains timestamped JSON snapshots. Treat it as potentially sensitive: hardware identifiers and host names can identify a machine.

## Architecture

- `deployment`: read-only detection of the currently booted deployment.
- `inventory`: Linux read-only hardware discovery.
- `model`: serializable snapshot structures.
- `store`: SQLite persistence.
- `regression`: deterministic snapshot comparison.
- `main`: CLI orchestration.

The first version deliberately avoids a daemon, D-Bus API, automatic recovery and privileged actions. Those should be added only after the data model and comparison semantics have been validated.

## Limitations

This is an initial prototype, not a hardware certification tool. Device presence changes are detected; performance regressions, driver health, thermal behavior and causal attribution are not yet measured. A missing sysfs field is represented as unavailable rather than treated as a failure.

## CUPIK OS · Kontrola po aktualizacji

Kierunek z pierwotnego projektu to Fedora Atomic Desktops, rdzeń
`cupik-reliabilityd` w Rust i lokalne dane w SQLite. Adaptery rpm-ostree
i bootc dostarczają dane o wdrożeniu. Rdzeń porównuje dowody niezależnie
od dystrybucji. Integracja z systemd i D-Bus przypada na etap demona.
Komponent działa lokalnie i offline, z telemetrią domyślnie wyłączoną.
Działania naprawcze wymagają wyraźnej zgody użytkownika.

Pierwszy scenariusz produktowy to porównanie funkcji wybranych przez
użytkownika przed aktualizacją i po restarcie. Prosty raport pokazuje,
co zniknęło i co można sprawdzić. Szczegóły w JSON pokazują oba pomiary,
wersje kernela i informację o zmianie uruchomienia. Skala pewności w
rdzeniu Rust opiera się na porównywalnym wyniku diagnostyki, powtórzeniu
problemu i sprawdzeniu odzyskania funkcji. Sam odczyt inwentarza daje
`unknown`.

Prototyp przebiegu jest uruchamialny w Pythonie 3 bez dodatkowych bibliotek.
Kod produkcyjny pozostaje w Rust. Demo można uruchomić też poza Linuksem.

```sh
python3 prototype/update-check.py demo
python3 prototype/update-check.py demo --json
```

Na Linuksie zapisz pomiar, wykonaj zwykłą aktualizację i restart, a potem
uruchom kontrolę z tym samym plikiem pomiarowym.

```sh
python3 prototype/update-check.py capture przed.json wifi audio video
python3 prototype/update-check.py check przed.json
python3 prototype/update-check.py check przed.json --json
```

Prototyp sprawdza widoczność adaptera Wi-Fi, karty audio i interfejsu
Video4Linux w sysfs. Połączenie Wi-Fi, odtwarzanie dźwięku oraz obraz z
kamery wymagają odrębnych prób funkcjonalnych. Nieznany wynik pozostaje
widoczny w raporcie. Prototyp zapisuje wyłącznie lokalny plik pomiarowy.

Kolejność z pierwotnego projektu obejmuje silnik regresji (v0.3),
diagnostykę sprzętu (v0.4), odzyskiwanie (v0.5), usługę systemową (v0.6),
Control Center (v0.7), testy dystrybucyjne (v0.8), pierwszy obraz
instalacyjny (v0.9) i stabilne wydanie po testach (v1.0).

### Historia kontroli w Rust

```sh
cupik-reliabilityd snapshot
cupik-reliabilityd check
cupik-reliabilityd history
```

`snapshot` zapamiętuje widoczność sprzętu. `check` porównuje ją
z ostatnim zapisanym punktem odniesienia i zapisuje osobny raport
z odnośnikiem do tego punktu. `history` zwraca oba rodzaje zdarzeń
w JSON. Wcześniejsze bazy otrzymują tabelę raportów przy otwarciu.
Starszy pomiar bez testów pozostaje czytelny i daje nieznaną pewność.

Utrata obserwowanego urządzenia między dwoma udokumentowanymi
uruchomieniami daje niską pewność regresji. Automatyczna
ocena średnia i wysoka wymaga powtórzenia tej samej próby i dowodów
odtworzenia działania. Zapisy historii jeszcze nie są używane jako
potwierdzenie powtarzalności.

## Obraz deweloperski CUPIK OS

[`docs/cupik-os.md`](docs/cupik-os.md) opisuje budowę obrazu Silverblue
z aplikacją Kontrola aktualizacji oraz sposób sprawdzania go w VM.

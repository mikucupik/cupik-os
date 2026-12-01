# CUPIK OS · obraz deweloperski

Bazą pierwszego obrazu jest Fedora Silverblue 44 z GNOME, wybrana z rodziny
Fedora Atomic Desktops. Manifest obrazu instaluje rdzeń w Rust i aplikację
**CUPIK Kontrola aktualizacji**. Na tym etapie pomiary wykonuje się z menu
aplikacji: przed aktualizacją zapisuje się punkt odniesienia, a po restarcie
odczytuje porównanie. Raport pokazuje, czy pomiary pochodzą z tego samego uruchomienia,
z dwóch uruchomień, czy brakuje informacji. Zmiany wykrywalności są
widoczne w każdym przypadku. Ocena pewności regresji wymaga dwóch
udokumentowanych uruchomień. Nie uruchamia
napraw ani aktualizacji. Pomiary są lokalne i nie wymagają roota.

## Budowanie

W Linuksie z Podmanem zbuduj obraz z katalogu głównego projektu.

```sh
podman build -t localhost/cupik-os:dev .
podman run --rm --entrypoint /usr/bin/cupik-reliabilityd localhost/cupik-os:dev --help
```

Etap budowania sam instaluje kompilator w kontenerze, uruchamia testy Rust
i sprawdza obraz przez `bootc container lint`. Kompilator nie trafia do
obrazu końcowego. Workflow GitHub Actions buduje ten sam obraz i sprawdza
zapis oraz odczyt raportów na Linuksie. Workflow nie publikuje obrazu.

## Weryfikacja w maszynie wirtualnej

Przed wydaniem potrzebne są artefakt rozruchowy wygenerowany z obrazu OCI
(np. QCOW2 z bootc-image-builder na Linuksie) i próba uruchomienia do GNOME.
Scenariusz odbioru to zapis pomiaru, start innego wdrożenia w tej samej VM,
kontrola w aplikacji i porównanie z historią CLI. Próba odzyskiwania ma
sprawdzić również, czy aplikacja pozostawia decyzję o cofnięciu
użytkownikowi.

Power user odczytuje tę samą bazę, z której korzysta aplikacja.

```sh
db="${XDG_STATE_HOME:-$HOME/.local/state}/cupik/reliability.sqlite"
cupik-reliabilityd --db "$db" history
cupik-reliabilityd --db "$db" check
```

Dalsze komponenty według pierwotnego planu to próby funkcjonalne sprzętu,
zarządzanie odzyskiwaniem, systemd i D-Bus, Control Center, testy na innych
dystrybucjach i obraz instalacyjny. Manifest powstał wcześniej, aby
sprawdzać każdy następny komponent w docelowym środowisku.

## Sprawdź i napraw

Aplikacja w menu GNOME pokazuje historię zmian domyślnego wyjścia audio i
mikrofonu, pozwala cofnąć zmianę i zapisać zestawy typu „Dom” lub „Biuro”.
Przywrócenie wymaga potwierdzenia. Przed zmianą CUPIK sprawdza dostępność
urządzenia, a po niej odczytuje ponownie domyślne ustawienia. Próbkę
dźwięku można odtworzyć po zmianie wyjścia. Po zmianie mikrofonu próba
pozostaje dostępna w ustawieniach dźwięku GNOME. Zestawy obsługują audio.

Timer sesji GNOME odczytuje ustawienia co około 30 sekund. Historia
odzwierciedla zaobserwowane stany i może pominąć krótkotrwałe zmiany.
Dane są lokalne w `$XDG_STATE_HOME/cupik/support.sqlite`. Jeśli
`XDG_STATE_HOME` jest puste, aplikacja używa `~/.local/state`.

`cupik-support history` zwraca techniczną historię w JSON.
Opcja „Sprawdź, czy słychać dźwięk” odtwarza próbkę na domyślnym
wyjściu. Jeśli jej nie słychać, CUPIK podpowiada, co sprawdzić w GNOME.

## Eksperymentalny instalator ISO

GitHub Actions buduje natywnie OCI dla x86-64 i ARM64. Wydanie x86-64
korzysta z Universal Blue Silverblue 44 i sprawdza obecność dekodera
H.264 w FFmpeg. Universal Blue publikuje tę bazę dla AMD64, więc wariant
ARM64 pozostaje na Fedora Silverblue 44. Na ARM64 odtwarzanie filmów
zapewnia m.in. VLC z Flathub przez instalator podstawowych aplikacji.

Po wypchnięciu `main` workflow publikuje obie architektury do GHCR
i buduje ISO x86-64 z przetestowanego digestu OCI. W **Actions → CUPIK OS
builds → Artifacts** znajduje się archiwum `cupik-os-0.2.0-dev-x86_64`
z obrazem `.iso` i plikiem `.sha256`. ISO zawiera graficzny instalator
Anaconda bez automatycznego wyboru ani czyszczenia dysku.

## Programy Windows

Pozycja „CUPIK Programy Windows” w GNOME na x86-64 za zgodą użytkownika
doinstaluje Bottles z Flathub i otworzy jego graficzny interfejs.
To pierwszy krok integracji. Konfiguracja programów odbywa się w Bottles.
Nie potwierdzono jeszcze zgodności konkretnych programów, skojarzeń plików
ani uruchamiania programów Windows na ARM64.

## Kolejne wydanie i różne komputery

Wersję obrazu określa `CUPIK_VERSION`. ISO z CI wskazuje na
`ghcr.io/<właściciel>/<repozytorium>:0.2.0-dev`. Po pierwszej publikacji
ustaw widoczność pakietu GHCR na **Public**, aby zainstalowany system mógł
pobierać obraz bez logowania. Workflow używa wbudowanego tokenu GitHuba.
Tag jest kanałem deweloperskim i kolejne udane publikacje OCI go
aktualizują. Obrazy CUPIK nie mają jeszcze własnego podpisu.

W sekcji informacji o systemie używana jest nazwa CUPIK OS. Obraz
zachowuje identyfikator bazowej Fedory dla narzędzi wymagających rozpoznania
dystrybucji. Anaconda i menu instalatora nadal korzystają z oznaczeń
Fedory. Instalator pozwala wybrać język i układ klawiatury.

Aplikacja „CUPIK Podstawowe aplikacje” daje jeden graficzny krok instalacji
LibreOffice, VLC i KeePassXC z Flathub na koncie użytkownika. Pobrany
zestaw działa lokalnie tam, gdzie same aplikacje na to pozwalają.
Instalacja zestawu wymaga internetu. Przeglądarka, czytnik PDF i
przeglądarka zdjęć pozostają częścią bazowego pulpitu GNOME.

### Kryteria zgodności przed wydaniem

| Konfiguracja | Weryfikacja |
| --- | --- |
| ARM64 w UTM na Apple Silicon | Start z ISO, instalacja, ponowny rozruch z dysku, wejście do GNOME i uruchomienie aplikacji CUPIK. Karta `virtio-ramfb-gl` dotarła do ekranu pierwszej konfiguracji w poprzednim obrazie. |
| x86-64 w VM, UEFI | Ten sam cykl instalacji oraz aktualizacja i powrót do poprzedniego wydania. |
| Fizyczne laptopy x86-64 z Intelem i AMD, 8 GB RAM i SSD | Wi-Fi, dźwięk, mikrofon, kamera, Bluetooth, wybudzenie po zamknięciu klapy, ekran zewnętrzny i praca na baterii. Otworzyć własny dokument i film. |
| Laptopy z dodatkową grafiką lub nietypowym wyposażeniem | Osobno sprawdzić sterownik, przełączanie GPU, Secure Boot i stację dokującą dla testowanej konfiguracji. |

Workflow buduje OCI i sprawdza CLI osobno na ARM64 i x86-64. Build w CI
nie potwierdza jeszcze rozruchu ISO ani zgodności fizycznego sprzętu.
Zapisywać model, wersję obrazu i wynik każdej próby. Przypadek bez próby
pozostaje „niezweryfikowany”.

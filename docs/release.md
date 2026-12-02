# CUPIK 0.4.0-dev

## Obraz live dla Intel/AMD

[Jak nagrać ISO i uruchomić tryb próbny (PL/EN)](cupik-os.md#wypróbuj-cupik-os-z-pendrivea).
Instrukcja obejmuje Fedora Media Writer, Rufus w trybie DD i polecenia
`dd` dla macOS.

Budujemy według podejścia Bluefin z rewizją Titanoboa
[`840217d97bd0bc9a52466508c54d8dda5c5ba2fd`](https://github.com/ublue-os/titanoboa/tree/840217d97bd0bc9a52466508c54d8dda5c5ba2fd).
Używamy jej receptur do eksportu pulpitu, initramfs live i hybrydowego ISO
dla BIOS/UEFI. Repozytorium CUPIK przechowuje konfigurację GRUB i zmiany w
recepturze. Uruchamiamy konkretne receptury zamiast kompozytowej akcji,
ponieważ domyślna sekwencja osadza dodatkową kopię OCI. Titanoboa wybrano
ze względu na dostępny przepływ Bluefin, który uruchamia pełny pulpit
i pozwala przekazać Anacondzie odrębne źródło instalacji.

`Containerfile.live` rozszerza przetestowany obraz AMD64 tylko w czasie
budowy ISO. Skompresowany XZ system próbny nie zawiera dodatkowej kopii OCI.
Instalator pobiera ten sam digest AMD64 z GHCR w trybie weryfikacji podpisu,
a zainstalowany system śledzi podpisany kanał wersji. Brak klucza publicznego
blokuje instalację z sesji live. Secure Boot używa Fedora shim i GRUB.
SELinux w sesji próbnej działa w trybie permissive zgodnie z wymaganiami tej
rewizji Titanoboa. Ustawienie dotyczy parametrów rozruchowych ISO live.

| Obraz | Rozmiar |
| --- | --- |
| Dotychczasowy instalator 0.3 x86-64 | 5 042 208 768 B (5,04 GB, 4,70 GiB) |
| Live 0.4 x86-64 | 3 032 815 616 B (3,03 GB, 2,82 GiB) |

Pierwszy obraz live jest mniejszy o 39,85%. To pomiar gotowego ISO z
[przebiegu 46914459142](https://github.com/mikucupik/cupik-os/actions/runs/46914459142/job/143586345426).

Build sprawdza sumę SHA-256 i oba wpisy El Torito. Zadania QEMU uruchamiają
obraz w BIOS i OVMF z kluczami Microsoft, z odłączoną siecią i z dyskiem
testowym w trybie snapshot. Artefakty `cupik-live-qemu-*` zawierają zrzuty
z maszyny wirtualnej. Otwarcie Anacondy w tym teście nie wykonuje instalacji.
Wyniki sprzętu fizycznego są odrębne.

Po zielonym buildzie na `main` i udanych próbach QEMU zadanie **Publish
tested Live ISO to Cloudflare R2** używa ustawień opisanych niżej i wysyła
`live/cupik-os-0.4.0-dev-live-x86_64.iso` oraz `live/SHA256SUMS`.
Pod publiczną domeną bucketa ścieżki zaczynają się od `/live/`.
Instalacyjne ISO bez sesji próbnej zachowuje oddzielne pliki i publikację.

## Kanał podpisany

Build na `main` publikuje manifest `candidate-<commit>` oraz
ISO i `SHA256SUMS` w GitHub Actions. Kandydat ma własny odnośnik, więc
kompilacja nie zmienia kanału śledzonego przez instalacje 0.2.0-dev.

1. Na zaufanym komputerze z Cosign uruchom w nowym katalogu
   `cosign generate-key-pair`. Wybierz hasło szyfrujące klucz. Trzymaj
   kopię zapasową klucza prywatnego poza repozytorium i poza synchronizacją.
2. Przekaż do repozytorium wyłącznie publiczny plik
   `build_files/trust/cosign.pub`. Sprawdź jego fingerprint i uruchom
   nowy build z tego commita.
3. Na GitHubie otwórz **Settings → Secrets and variables → Actions**.
   Dodaj sekrety repozytorium **COSIGN_PRIVATE_KEY** z pełną treścią
   `cosign.key` i **COSIGN_PASSWORD** z hasłem do niego.
4. Uruchom **Publish signed CUPIK release** z ID zielonego buildu tego
   samego commita. Przy pierwszym przebiegu pozostaw wszystkie przełączniki
   wyłączone. Workflow podpisze indeks i oba obrazy według digestów.
5. Przetestuj aktualizację w odizolowanej maszynie zgodnie z checklistą.
   Gdy test przejdzie, uruchom ten sam workflow z `promote=true`.
   `promote_legacy=true` dopiero po teście ścieżki z 0.2 i potwierdzeniu
   starego odnośnika. Zmiana tagu 0.2 dotyczy istniejących instalacji.

0.2 nie zawierała klucza CUPIK. Podpis kandydata i wymuszenie
weryfikacji to odrębne rzeczy. W teście zwykłej aktualizacji z 0.2
najpierw wprowadź klucz i politykę z zaufanego źródła, następnie włącz
weryfikację na odnośniku używanym przez testowe wdrożenie 0.2.
Zapisz osobno wynik dla istniejących instalacji bez założonego zaufania.
Po pierwszym uruchomieniu przejściowej 0.3 z kanału 0.2 sprawdź stan
przez `bootc status --json`. Jeśli źródło nie wymusza podpisu, przejdź na
właściwy kanał przez
`sudo bootc switch --enforce-container-sigpolicy ghcr.io/mikucupik/cupik-os:0.3.0-dev`
i uruchom ponownie. Instalator z osadzonym kluczem zapisuje tę politykę
dla nowych instalacji. Reguła CUPIK obowiązuje dla
`ghcr.io/mikucupik/cupik-os`. Jeśli bazowa polityka akceptowała
wszystkie obrazy domyślnie, instalator polityki przenosi tę regułę do
obsługiwanych transportów i ustawia globalne odrzucanie wymagane przez
bootc. Istniejące reguły konkretnych rejestrów pozostają w pliku.

### Test aktualizacji w maszynie wirtualnej

- Zainstaluj 0.2.0-dev z zachowanego ISO. Zapisz wynik `bootc status --json`.
- W trybie testowym użyj odrębnego tagu z dokładnym indeksem 0.2.
  Sprawdź, czy wdrożenie 0.2 śledzi ten tag.
- Podpisz kandydata, sprawdź wymuszoną weryfikację i skieruj testowy
  tag na jego digest. Wykonaj `sudo bootc upgrade`, uruchom ponownie
  i zapisz wersję, digest oraz `cupik-boot-health json`.
- Sprawdź odmowę dla obrazu bez podpisu i dla obrazu podpisanego obcym
  kluczem. Sprawdź ręczny powrót do 0.2 i stan danych użytkownika.
- W oddzielnym teście sprawdź zwykły upgrade instalacji ze starym
  odnośnikiem i zachowanie weryfikacji po restarcie.
- Przy każdym z dwóch wydań zapisz zrzuty sześciu ekranów.
  Lista obejmuje menu startowe ISO, Plymouth po instalacji, GDM,
  Anacondę, GNOME „O systemie” i domyślny pulpit na nowym koncie.
  Nigdy nie oznaczaj grafiki poglądowej jako zrzutu z uruchomionego systemu.

## Cloudflare R2

1. W Cloudflare otwórz **R2 Object Storage** i utwórz bucket,
   np. `cupik-os-downloads`. Jeśli serwer strony ma podawać pliki
   przez własną domenę, podepnij bucket pod istniejącą trasę lub
   wybrany publiczny adres i wskaż go w konfiguracji cupik.me/os.
2. W **Manage R2 API Tokens** utwórz token **Object Read & Write** ograniczony
   do tego bucketa. Skopiuj S3 Endpoint, Access Key ID i Secret Access Key.
3. W repozytorium w **Settings → Secrets and variables → Actions** dodaj
   zmienne `R2_ENDPOINT` i `R2_BUCKET` oraz sekrety
   `R2_ACCESS_KEY_ID` i `R2_SECRET_ACCESS_KEY`.
4. Po udanych testach uruchom workflow wydania z `promote=true` i
   `upload_r2=true`. Eksport to `cupik-os-0.4.0-dev-x86_64.iso` oraz
   `SHA256SUMS`, publikowany po udanym przesłaniu ISO.
5. Sprawdź adresy wskazywane przez stronę projektu i pobierz oba pliki.
   Wynik `sha256sum -c SHA256SUMS` powinien potwierdzić całe ISO.

## Kontrola po starcie

Greenboot uruchamia test Wi-Fi w `wanted.d`. Jego wyniki nie uruchamiają
cofania. Wi-Fi korzysta z testu łączności NetworkManager, bez tworzenia
profili, zapisywania nazw sieci w raporcie ani dodatkowego serwera CUPIK.
Przy braku zapisanego profilu lub wiarygodnych danych otrzymasz „Nie sprawdzono”.

Próbka audio gra raz po pierwszym graficznym logowaniu danego użytkownika
w nowym rozruchu. PipeWire ma wtedy dostęp do domyślnego wyjścia.
Raport pokazuje odtworzenie próbki przez system. W narzędziu „Sprawdź i
napraw” użytkownik może potwierdzić, czy było ją słychać. Dane są lokalne.
Polecenie `cupik-boot-health json` wyświetla kody obu wyników.

Kandydat na test krytyczny to potwierdzone, powtarzalne niepowodzenie
startu podstawowej usługi systemowej na nowym wdrożeniu, gdy poprzednie
wdrożenie jest dostępne i wiadomo, że działało. Wdrożenie takiej reguły
wymaga odrębnej próby za pomocą kontrolowanej awarii i rollbacku.
Problemy z Wi-Fi, portalem logowania i urządzeniami audio są informacyjne.
CUPIK 0.3 nie dodaje skryptów do `required.d`.

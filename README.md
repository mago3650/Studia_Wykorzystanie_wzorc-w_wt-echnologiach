# LAB01 – Witryna i nawigacja (Klub Praktycznych Umiejętności)

**Autor:** Marcin Gospodarczyk, nr albumu 124781 · Studia zaoczne

Realizacja zadania **LAB01** (prowadzący: Krzysztof Wołk, 15 punktów) w technologii
**Flask + SQLite** zamiast WordPress Playground. Witryna ma cztery opublikowane strony,
ręczne menu, dwa kompletne warsztaty z rozwijanymi sekcjami `details / summary / p`,
szkic planu projektu oraz konto redaktora z właściwą rolą.

Projekt jest rozwijany na kolejnych zajęciach (LAB02, LAB03), dlatego treść trzymana
jest w bazie, a nie na sztywno w szablonach.

---

## Uruchomienie

**Windows (PowerShell)** — pliki wykonywalne środowiska są w `.venv\Scripts\`:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py
```

**Windows (cmd):**

```bat
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
.venv\Scripts\python.exe run.py
```

**Linux / macOS:**

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run.py
```

> Jeżeli na Windows samo `python` otwiera sklep Microsoft Store albo zgłasza, że
> nie znaleziono polecenia, użyj launchera `py`, który instaluje się razem
> z Pythonem: `py -3 -m venv .venv` — dalsze kroki bez zmian.

Można też najpierw aktywować środowisko, a potem wołać samo `python`:

| System | Aktywacja |
| --- | --- |
| Windows PowerShell | `.venv\Scripts\Activate.ps1` |
| Windows cmd | `.venv\Scripts\activate.bat` |
| Linux / macOS | `source .venv/bin/activate` |

> Gdy PowerShell odmówi aktywacji (`...Activate.ps1 cannot be loaded because
> running scripts is disabled`), to blokada polityki wykonywania skryptów, nie
> błąd projektu. Najprościej ją obejść wołając interpreter pełną ścieżką, czyli
> `.venv\Scripts\python.exe run.py` — aktywacja nie jest wtedy potrzebna.
> Alternatywnie: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

Witryna: <http://127.0.0.1:5000/> · Panel: <http://127.0.0.1:5000/panel>

Baza `instance/lab01.sqlite3` tworzy się i wypełnia **automatycznie** przy pierwszym
uruchomieniu – odpowiednik tego, jak Playground sam przygotowuje PHP i bazę SQLite.

> Dane autora są już wpisane w `config.py`: `NAZWISKA = ("Gospodarczyk",)` nadaje
> nazwy plików ZIP i PNG, a `AUTORZY_PLANU` – podpis w szkicu planu, razem
> z imieniem i numerem albumu. Przy pracy w parze dopisz drugie nazwisko do
> `NAZWISKA` i drugą osobę do `AUTORZY_PLANU`.

### Konta ćwiczeniowe

| Rola          | Login               | Hasło              |
| ------------- | ------------------- | ------------------ |
| Administrator | `administrator_kpu` | `Kpu#Admin2026!`   |
| Redaktor      | `redaktor_kpu`      | `Kpu#Redaktor2026!`|

Hasła są wyłącznie ćwiczeniowe, dla fikcyjnych kont. Zapisz je we własnej notatce
i **nie używaj w innych usługach**. Wysyłanie e-mail jest w witrynie wyłączone.

---

## Co jest w środku

```
app.py                  trasy witryny i panelu, role, kontrola wymagań, eksport ZIP
config.py               NAZWISKA i AUTORZY_PLANU, nazwy plików ZIP/PNG, konta
sanitizer.py            biała lista znaczników – odpowiednik bloku „Własny HTML”
run.py                  punkt startowy
data/db.py              schemat i odczyty SQLite
data/seed.py            dane początkowe przepisane z tabeli w instrukcji
templates/              strona publiczna + panel
static/style.css        wygląd witryny
tests/test_lab01.py     86 testów regresyjnych (stdlib unittest)
instance/               baza SQLite (poza Git)
dist/                   pobrane kopie ZIP (poza Git)
```

## Adresy

| Adres                    | Treść                                        |
| ------------------------ | -------------------------------------------- |
| `/`                      | Strona główna (statyczna)                    |
| `/warsztaty`             | Dwa warsztaty z sekcjami rozwijanymi         |
| `/warsztaty?rozwiniety=1`| To samo z rozwiniętymi odpowiedziami – **do zrzutu PNG nr 2** |
| `/strona/o-klubie`       | O klubie                                     |
| `/strona/kontakt`        | Kontakt                                      |
| `/panel`                 | Pulpit z automatyczną kontrolą wymagań       |
| `/panel/kontrola`        | Rubryka „Co jest oceniane” – stan na żywo    |
| `/panel/zrzuty`          | Instrukcja PNG + przycisk pobrania ZIP       |
| `/panel/eksport`         | Pełna kopia `LAB01_Gospodarczyk.zip`         |

Szkic **„Plan projektu LAB01”** jest zapisany, ale nieopublikowany: nie ma go w menu,
a jego adres zwraca 404 – dokładnie jak w instrukcji (pkt 1.4).

---

## Przełożenie pojęć WordPress → Flask

| WordPress (Playground)      | W tym projekcie                                  |
| --------------------------- | ------------------------------------------------ |
| Motyw blokowy Twenty Twenty-Five | `templates/base.html` + `static/style.css` |
| Strony / Dodaj stronę       | `/panel/strony`, tabela `pages`                  |
| Zapisz szkic / Opublikuj    | kolumna `pages.status` = `draft` / `publish`     |
| Blok „Własny HTML”          | pole treści + `sanitizer.py` (biała lista)       |
| Wygląd → Nawigacja          | `/panel/nawigacja`, tabela `menu_items`          |
| Automatyczna Lista stron    | przycisk „Utwórz ręczne menu z opublikowanych stron” |
| Trzy kropki (przenieś / usuń) | przyciski ↑ ↓ i „⋮ Usuń” przy każdej pozycji   |
| Poprawa adresu docelowego   | „Edytuj” przy pozycji menu – bez usuwania jej    |
| Ustawienia → Ogólne         | `/panel/ustawienia/ogolne` (nazwa, język, strefa)|
| Ustawienia → Czytanie       | `/panel/ustawienia/czytanie` (statyczna strona główna, „Strona z wpisami” puste) |
| Użytkownicy i role          | `/panel/uzytkownicy`, tabela `users`             |
| Export → Download as .zip   | `/panel/eksport` → ZIP z kodem, bazą i `manifest.json` |
| Import zip                  | rozpakuj i uruchom `run.py` (albo `data/seed.py --force`) |

### Menu nawigacyjne

Panel → Nawigacja pokazuje przy każdej pozycji kolumnę **„Prowadzi do”** – jest to
tytuł strony, którą adres faktycznie otwiera (nie napis z menu). Dzięki temu od razu
widać przypadek z instrukcji 3.5: „gdy napis jest dobry, ale otwiera Kontakt”.
Przycisk **Edytuj** poprawia napis i adres docelowy bez usuwania pozycji, a strzałki
↑ ↓ zmieniają kolejność. Usunięcie pozycji menu nie usuwa strony.

Jeżeli adres nie prowadzi do żadnej opublikowanej strony, pozycja dostaje ostrzeżenie
„nie prowadzi do opublikowanej strony”, a kontrola wymagań przestaje zaliczać punkt
za menu.

### Role

**Redaktor** publikuje i poprawia treść: Strony, Warsztaty, Nawigacja, eksport.
**Administrator** dodatkowo: Ustawienia witryny i Użytkownicy. Panel redaktora nie
pokazuje nawet odnośników do tych sekcji, a wejście adresem kończy się komunikatem
i przekierowaniem – na LAB03 konta zostaną użyte w krótkim obiegu publikacji.

---

## Oddanie pracy (sekcja 5 instrukcji)

1. **Zrzuty ekranu** – skrót `Windows`+`Shift`+`S`:
   - `LAB01_Gospodarczyk_01.png` – Strona główna (`/`) z widocznym menu i tekstem
     „Zobacz warsztaty”,
   - `LAB01_Gospodarczyk_02.png` – `/warsztaty?rozwiniety=1`, czyli dwa warsztaty
     z datą, godziną, miejscem, opisem i **rozwiniętymi** odpowiedziami,
   - opcjonalnie `LAB01_Gospodarczyk_03.png`, gdy drugi widok nie mieści się czytelnie.
2. **Pełna kopia** – Panel → Zrzuty i ZIP → pobierz `LAB01_Gospodarczyk.zip`.
   Eksport treści (XML) nie zastępuje tej kopii.
3. **Sprawdzenie** – Panel → Kontrola wymagań: wszystkie pozycje na zielono.
4. **Teams** – Zadania → LAB01 → dołącz ZIP i PNG → sprawdź podgląd → **Oddaj**.
   Kopię zachowaj na LAB02. W parze nazwy plików mogą zawierać oba nazwiska
   (`LAB01_Kowalska-Nowak.zip`) – ustaw to w `config.py` albo w Panel → Ustawienia.

## Rubryka oceniania – stan automatyczny

`/panel/kontrola` sprawdza na żywo wszystkie 15 punktów:

| Kryterium | Pkt |
| --- | --- |
| Krótki plan z własnym odbiorcą i sprawdzalnym kryterium | 2 |
| Cztery opublikowane strony i poprawna strona początkowa | 3 |
| Menu i działający odnośnik do warsztatów | 3 |
| Dwa kompletne warsztaty oraz dopasowane sekcje HTML | 4 |
| Konto redaktora z właściwą rolą | 1 |
| Pełny ZIP i czytelne obrazy PNG | 2 |
| **Razem** | **15** |

Punkty za PNG zależą od tego, czy obrazy faktycznie wykonasz – aplikacja podpowiada
nazwy i gotowe widoki, ale zrzutów za Ciebie nie zrobi.

---

## Testy

86 testów regresyjnych na `unittest` z biblioteki standardowej – bez dodatkowych
zależności (`requirements.txt` nadal zawiera tylko Flask).

Windows (PowerShell i cmd):

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

Linux / macOS:

```bash
.venv/bin/python -m unittest discover -s tests -t .
```

Testy pracują na **własnej, izolowanej bazie** w katalogu tymczasowym, więc nie
nadpisują `instance/lab01.sqlite3` ani bieżącej treści witryny. Pokrywają:

| Obszar | Przykładowe sprawdzenia |
| --- | --- |
| Witryna publiczna | 4 strony po 200, szkic planu = 404, każdy link z menu działa, treść zgodna z tabelą instrukcji, nazwa witryny z polskimi znakami |
| Rubryka oceniania | wszystkie kryteria zaliczone; zepsuty adres menu od razu przestaje być zaliczany |
| Role | redaktor ma treść, nie ma ustawień i użytkowników; panel redaktora ukrywa sekcje admina; anonim → logowanie; złe hasło odrzucone |
| Ustawienia | statyczna strona główna, jej zmiana, nazwa/język/strefa |
| Strony | duplikat sluga odrzucony, sanityzacja treści, ochrona strony głównej, usunięcie strony razem z pozycją menu |
| Warsztaty | dodawanie, walidacja braków (data/godzina/miejsce), blok HTML bez `details` odrzucony, wieczorny termin własnego warsztatu |
| Menu | poprawa adresu bez usuwania, ostrzeżenie gdy adres prowadzi donikąd, normalizacja adresu, przenoszenie, formularz edycji poza tabelą |
| Sanityzator | `script`/`style`/`svg` usuwane z treścią, hrefy `javascript:`, atrybuty `on*`, komentarze, struktura `details` zachowana |
| Eksport ZIP | nazwa, zawartość, `manifest.json`, brak haszy haseł, brak `.venv`/`.git`/`dist`/`__pycache__` |
| Pliki oddania | nazwy ZIP i PNG dla wariantu jedno i dwa nazwiska |
| Spójność nazw | ZIP, `manifest.json`, `/panel/kontrola` i `/panel/zrzuty` podają **te same** nazwy plików; ostrzeżenie, gdy nazwisko to wciąż wypełniacz |

Warto je uruchomić przed oddaniem pracy i po każdej zmianie na LAB02/LAB03.

---

## Treść stron (z tabeli w instrukcji)

Witryna jest projektem edukacyjnym, **wszystkie wydarzenia i dane kontaktowe są
fikcyjne**. Adres `klub@example.com` nie przyjmuje wiadomości. Tytuł warsztatu
„Pierwszy plakat w edytorze graficznym” opisuje ofertę witryny i nie oznacza zadania
wykonania plakatu na tych zajęciach.

Drugi warsztat (**„Plan tygodnia w kalendarzu internetowym”**, 25 listopada 2026,
godzina 18.30, sala 7) jest własny i wynika z planu: odbiorca dojeżdża na uczelnię
i może przyjść dopiero wieczorem, więc termin nie przypada rano.

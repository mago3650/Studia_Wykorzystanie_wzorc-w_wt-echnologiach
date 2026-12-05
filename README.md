# Witryna Klubu Praktycznych Umiejętności — LAB01 + LAB02

**Autor:** Marcin Gospodarczyk, nr albumu 124781 · Studia zaoczne

Realizacja zadań **LAB01 „Witryna i nawigacja”** i **LAB02 „Wzorce CSS i własna
wtyczka”** (prowadzący: Krzysztof Wołk) w technologii **Flask + SQLite** zamiast
WordPress Playground.

Z LAB01 witryna ma cztery opublikowane strony, ręczne menu, dwa kompletne warsztaty
z rozwijanymi sekcjami `details / summary / p`, szkic planu projektu oraz konto
redaktora z właściwą rolą. Z LAB02 dochodzą wzorce bloków (karta warsztatu
niesynchronizowana i komunikat klubu synchronizowany), klasa CSS `kartawarsztatu`
oraz własna wtyczka generująca katalog warsztatów ze skrótu `[kpu_warsztaty]`.

Treść jest trzymana w bazie, a nie na sztywno w szablonach, bo projekt jest
rozwijany na kolejnych zajęciach (LAB03).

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
Istniejąca baza z LAB01 jest aktualizowana w miejscu: kolumna `poziom` w tabeli
warsztatów oraz tabele wzorców są dodawane przy starcie, bez utraty treści.

> Dane autora są już wpisane w `config.py`: `NAZWISKA = ("Gospodarczyk",)` nadaje
> nazwy plików ZIP, a `AUTORZY_PLANU` – podpis w szkicu planu, razem z imieniem
> i numerem albumu. Przy pracy w parze dopisz drugie nazwisko do `NAZWISKA`
> i drugą osobę do `AUTORZY_PLANU`. Nazwy PNG z LAB02 (`01_wzorce.png`,
> `02_katalog.png`) są stałe i nie zawierają nazwiska.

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
app.py                  trasy witryny i panelu, role, kontrola wymagań
config.py               NAZWISKA i AUTORZY_PLANU, nazwy plików ZIP/PNG, konta
sanitizer.py            biała lista znaczników – odpowiednik bloku „Własny HTML”
run.py                  punkt startowy
data/db.py              schemat i odczyty SQLite (w tym wzorce i poziom warsztatów)
data/seed.py            dane początkowe przepisane z tabel w instrukcjach
wtyczki/__init__.py     silnik wtyczek: rejestr skrótów, parsowanie atrybutów
wtyczki/kpuwarsztaty.py wtyczka KPU Warsztaty v1.1.0 – katalog warsztatów
templates/              strona publiczna + panel, w tym wzorce bloków
static/style.css        wygląd witryny, reguła .kartawarsztatu
tests/test_lab01.py     61 testów LAB01 (stdlib unittest)
tests/test_lab02.py     53 testy LAB02 (stdlib unittest)
instance/               baza SQLite (poza Git)
```

## Adresy

| Adres                     | Treść                                        |
| ------------------------- | -------------------------------------------- |
| `/`                       | Strona główna (statyczna)                    |
| `/warsztaty`              | Dwie karty warsztatów z wzorca + sekcje rozwijane |
| `/warsztaty?rozwiniety=1` | To samo z rozwiniętymi odpowiedziami         |
| `/strona/o-klubie`        | O klubie                                     |
| `/strona/kontakt`         | Kontakt                                      |
| `/strona/katalog-warsztatow` | Katalog generowany przez wtyczkę          |
| `/panel`                  | Pulpit z automatyczną kontrolą wymagań       |
| `/panel/kontrola`         | Rubryka „Co jest oceniane” – stan na żywo    |
| `/panel/wzorce`           | Lista wzorców bloków (synchronizowane i nie) |
| `/panel/wtyczki`          | Lista wtyczek, skróty i rekordy katalogu     |
| `/panel/podglad/<slug>`   | Podgląd szkicu (m.in. „Testy katalogu”)      |

Dwa szkice są zapisane, ale nieopublikowane: **„Plan projektu LAB01”** i
**„Testy katalogu”**. Nie ma ich w menu, a ich adresy publiczne zwracają 404 —
zgodnie z instrukcjami (LAB01 pkt 1.4 i LAB02 sekcja 5, krok 3). Szkice ogląda się
przez Panel → Strony → **Podgląd**.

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
| Import zip                  | rozpakuj i uruchom `run.py` – baza odtworzy się sama |
| **Wzorzec niesynchronizowany** | `{% include %}` + tabela `blocks.synced = 0`; każde wstawienie to niezależna kopia |
| **Wzorzec synchronizowany** | `blocks.synced = 1` + `block_placements`; jedna treść na wielu stronach |
| **Przełącznik „Zsynchronizowano”** | kolumna `synced`, edycja oryginału w `/panel/wzorce/<id>` |
| **Blok Shortcode**          | zapis `[kpu_warsztaty]` w treści strony, rozwijany przy renderowaniu |
| **Wtyczki / Zainstaluj i włącz** | `wtyczki.zainstaluj(slug, moduł)`, stan w `wtyczki.WTYCZKI` |
| **Dezaktywuj i edytuj plik wtyczki** | `wtyczki.wylacz(slug)`, rekordy w `wtyczki/kpuwarsztaty.py` |
| **Nagłówek wtyczki (Version)** | stałe `NAZWA`, `OPIS`, `WERSJA`, `AUTOR` w module wtyczki |
| **shortcode_atts / usort / esc_html** | funkcje o tych samych nazwach i zachowaniu w `wtyczki/` |

### Menu nawigacyjne

Panel → Nawigacja pokazuje przy każdej pozycji kolumnę **„Prowadzi do”** – jest to
tytuł strony, którą adres faktycznie otwiera (nie napis z menu). Dzięki temu od razu
widać przypadek z instrukcji 3.5: „gdy napis jest dobry, ale otwiera Kontakt”.
Przycisk **Edytuj** poprawia napis i adres docelowy bez usuwania pozycji, a strzałki
↑ ↓ zmieniają kolejność. Usunięcie pozycji menu nie usuwa strony.

Menu pozostaje **czteroelementowe**: katalog warsztatów jest osiągalny odnośnikiem
ze Strony głównej, nie z menu.

Jeżeli adres nie prowadzi do żadnej opublikowanej strony, pozycja dostaje ostrzeżenie
„nie prowadzi do opublikowanej strony”, a kontrola wymagań przestaje zaliczać punkt
za menu.

### Role

**Redaktor** publikuje i poprawia treść: Strony, Warsztaty, Nawigacja, Wzorce,
Wtyczki. **Administrator** dodatkowo: Ustawienia witryny i Użytkownicy. Panel
redaktora nie pokazuje nawet odnośników do tych sekcji, a wejście adresem kończy się
komunikatem i przekierowaniem – na LAB03 konta zostaną użyte w krótkim obiegu
publikacji.

---

## Wzorce bloków (LAB02)

| Wzorzec | Synchronizacja | Wystąpienia |
| --- | --- | --- |
| **Karta warsztatu LAB02** | nie | dwa niezależne warsztaty na `/warsztaty` |
| **Komunikat klubu LAB02** | tak | Strona główna i Warsztaty |

Wzorzec karty to jeden szablon `templates/_karta_warsztatu.html` wstawiany dwa razy.
Każda kopia wypełnia układ własnymi danymi, więc poprawienie jednej nie zmienia
drugiej — to przypadek, który instrukcja każe sprawdzić przed oddaniem pracy.
Karty zachowują znaczniki `details / summary / p` i klasę `kartawarsztatu`.

Komunikat klubu jest **jeden** i wstawiony na dwóch stronach przez tabele
`blocks` + `block_placements`. Edycja oryginału w Panel → Wzorce zmienia oba
wystąpienia naraz, a komunikat informuje, które strony zostały zaktualizowane.
Na Warsztatach siedzi **po ostatniej karcie**, nie w jej wnętrzu.

Reguła CSS wymagana instrukcją jest w `static/style.css` bez zmian:

```css
.kartawarsztatu {
  border: 2px solid #000000;
  padding: 24px;
  background: #f5f5f5;
  margin-bottom: 24px;
}
```

Korzystają z niej zarówno karty wzorca na `/warsztaty`, jak i karty katalogu
z wtyczki — wygląd jest wspólny, treść niezależna.

## Wtyczka KPU Warsztaty (LAB02)

`wtyczki/kpuwarsztaty.py` — nazwa **KPU Warsztaty**, wersja **1.1.0**, skrót
`[kpu_warsztaty]`. Odpowiada plikowi `wp-content/plugins/kpuwarsztaty/kpuwarsztaty.php`
z `LAB02_Wtyczka_KPU.zip` i zachowuje jego logikę:

* `dane()` — rekordy warsztatów (trzy bazowe plus dopisany własny),
* `posortuj()` — sortowanie po `data godzina`, przy remisie po tytule,
* `katalog()` — `shortcode_atts` z domyślnym `poziom="wszystkie"`, dozwolone wartości
  `wszystkie / podstawowy / rozszerzony` porównywane ściśle, inaczej
  `<p>Nieprawidłowy poziom warsztatów.</p>`,
* `karta()` — `<article class="kartawarsztatu">` z `h2` i akapitami Termin / Miejsce /
  Poziom / Czas trwania / Opis, wszystko przez `esc_html()`.

| Zapis skrótu | Wynik |
| --- | --- |
| `[kpu_warsztaty]` | cztery karty, własna pierwsza (wcześniejszy termin) |
| `[kpu_warsztaty poziom="podstawowy"]` | trzy karty bazowe |
| `[kpu_warsztaty poziom="rozszerzony"]` | jedna własna karta |
| `[kpu_warsztaty poziom="inny"]` | komunikat o nieprawidłowym poziomie |

Czwarty rekord jest na poziomie **rozszerzony**, ma termin **2026-11-04** i dzięki
temu sortuje się przed pozostałymi — dopisany na końcu danych, a pierwszy w katalogu.

Szkic **„Testy katalogu”** zawiera trzy nagłówki `Podstawowy`, `Rozszerzony` i
`Nieprawidłowy poziom`, każdy z własnym skrótem, i służy do sprawdzenia filtrów bez
publikowania czegokolwiek.

---

## Oddanie pracy

### LAB01 (sekcja 5 instrukcji)

1. **Zrzuty ekranu** – skrót `Windows`+`Shift`+`S`:
   - `LAB01_Gospodarczyk_01.png` – Strona główna (`/`) z widocznym menu i tekstem
     „Zobacz warsztaty”,
   - `LAB01_Gospodarczyk_02.png` – `/warsztaty?rozwiniety=1`, czyli dwa warsztaty
     z datą, godziną, miejscem, opisem i **rozwiniętymi** odpowiedziami.
2. **Pełna kopia** – spakuj folder projektu do `LAB01_Gospodarczyk.zip`,
   **pomijając `.venv` i `instance`**: `.venv` to kilkaset MB bibliotek, które
   odbiorca i tak zainstaluje z `requirements.txt`, a w `instance` leży klucz
   sesji, którego nie wolno nikomu przekazywać. Baza odtworzy się sama przy
   pierwszym uruchomieniu rozpakowanego projektu.
   W Eksploratorze Windows: zaznacz pliki projektu (bez `.venv` i `instance`) →
   prawy przycisk → „Wyślij do” → „Folder skompresowany (zip)” → zmień nazwę.

### LAB02 (sekcja 6 instrukcji)

1. `01_wzorce.png` – dwie karty na `/warsztaty`: różna treść, wspólny wygląd
   (ramka, tło, odstępy).
2. `02_katalog.png` – początek katalogu `/strona/katalog-warsztatow`, cała własna
   karta i początek następnej. Nie zdjęcie pliku wtyczki.
3. `LAB02_Gospodarczyk.zip` – aktualna pełna kopia projektu, bez `.venv` i `instance`.

Kopia jest zachowywana na LAB03. W parze nazwy plików ZIP mogą zawierać oba
nazwiska (`LAB02_Kowalska-Nowak.zip`) – ustaw to w `config.py` → `NAZWISKA`.

**Sprawdzenie** – Panel → Kontrola wymagań: wszystkie pozycje na zielono.
**Teams** – Zadania → LAB01 / LAB02 → dołącz ZIP i PNG → sprawdź podgląd → **Oddaj**.

## Rubryka oceniania – stan automatyczny

`/panel/kontrola` sprawdza na żywo wszystkie punkty obu laboratoriów i podaje wynik
osobno dla każdego z nich.

### LAB01 (15 pkt)

| Kryterium | Pkt |
| --- | --- |
| Krótki plan z własnym odbiorcą i sprawdzalnym kryterium | 2 |
| Cztery opublikowane strony i poprawna strona początkowa | 3 |
| Menu i działający odnośnik do warsztatów | 3 |
| Dwa kompletne warsztaty oraz dopasowane sekcje HTML | 4 |
| Konto redaktora z właściwą rolą | 1 |
| Pełny ZIP i czytelne obrazy PNG | 2 |
| **Razem** | **15** |

### LAB02 (15 pkt)

| Kryterium | Pkt |
| --- | --- |
| Wzorzec niesynchronizowany i dwie karty o niezależnej treści | 3 |
| Klasa `kartawarsztatu` z działającą ramką, tłem i odstępami | 2 |
| Jeden wzorzec synchronizowany na dwóch stronach | 2 |
| Aktywna wtyczka i katalog dostępny ze Strony głównej | 2 |
| Własny czwarty rekord (poziom rozszerzony) i poprawne sortowanie | 2 |
| Szkic „Testy katalogu” z trzema filtrami | 2 |
| Pełny ZIP i dwa czytelne PNG | 2 |
| **Razem** | **15** |

Kryterium za wtyczkę sprawdza nie tylko rejestrację, ale i to, czy skrót w treści
katalogu faktycznie zamienia się w cztery karty — po wyłączeniu wtyczki punkt
przestaje być zaliczany. Punkty za PNG zależą od tego, czy obrazy faktycznie
wykonasz; aplikacja podaje nazwy i gotowe widoki, ale zrzutów za Ciebie nie zrobi.

---

## Testy

114 testów regresyjnych na `unittest` z biblioteki standardowej – bez dodatkowych
zależności (`requirements.txt` nadal zawiera tylko Flask). 61 dotyczy LAB01,
53 — LAB02.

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
| Rubryka oceniania | 17 kryteriów zaliczonych, osobno LAB01 i LAB02; zepsuty adres menu, wyłączona wtyczka albo brak reguły CSS od razu przestają być zaliczane |
| Role | redaktor ma treść, nie ma ustawień i użytkowników; panel redaktora ukrywa sekcje admina; anonim → logowanie; złe hasło odrzucone |
| Ustawienia | statyczna strona główna, jej zmiana, nazwa/język/strefa |
| Strony | duplikat sluga odrzucony, sanityzacja treści, ochrona strony głównej, usunięcie strony razem z pozycją menu |
| Warsztaty | dodawanie, walidacja braków (data/godzina/miejsce), blok HTML bez `details` odrzucony, wieczorny termin własnego warsztatu |
| Menu | poprawa adresu bez usuwania, ostrzeżenie gdy adres prowadzi donikąd, normalizacja adresu, przenoszenie, formularz edycji poza tabelą |
| Sanityzator | `script`/`style`/`svg` usuwane z treścią, hrefy `javascript:`, atrybuty `on*`, komentarze, struktura `details` zachowana |
| Pliki oddania | nazwy ZIP dla wariantu jedno i dwa nazwiska, stałe nazwy PNG z LAB02 |
| Wzorce | jedna karta z dwóch niezależnych kopii, zmiana jednej nie zmienia drugiej, zachowane `details/summary/p`, poziom w obu kartach, cztery deklaracje reguły CSS |
| Wzorzec synchronizowany | jeden blok na dwóch stronach, poprawka oryginału widoczna w obu wystąpieniach, komunikat poza kartami |
| Wtyczka | wersja 1.1.0, cztery rekordy, własny rozszerzony pierwszy, sortowanie po terminie, format daty i godziny, filtry `podstawowy`/`rozszerzony`, błędny poziom, `esc_html` |
| Silnik skrótów | skrót bez atrybutu, atrybuty w podwójnych, pojedynczych i bez cudzysłowów, skrót w akapicie, nieznany skrót dosłownie, kilka skrótów w jednej treści |
| Katalog | strona opublikowana, wstęp i cztery karty, brak surowego zapisu skrótu, kolejność kart, odnośnik ze Strony głównej, dawny odnośnik zachowany, katalog poza menu |
| Szkic „Testy katalogu” | status `draft`, publicznie 404, poza menu, podgląd pokazuje trzy filtry, anonim nie zobaczy podglądu |
| Czystość kompilacji | wszystkie pliki źródłowe kompilują się z `-W error`, bez ostrzeżeń składni |

Warto je uruchomić przed oddaniem pracy i po każdej zmianie na LAB03.

---

## Treść stron (z tabel w instrukcjach)

Witryna jest projektem edukacyjnym, **wszystkie wydarzenia i dane kontaktowe są
fikcyjne**. Adres `klub@example.com` nie przyjmuje wiadomości. Tytuł warsztatu
„Pierwszy plakat w edytorze graficznym” opisuje ofertę witryny i nie oznacza zadania
wykonania plakatu na tych zajęciach.

Drugi warsztat (**„Plan tygodnia w kalendarzu internetowym”**, 25 listopada 2026,
godzina 18.30, sala 7) jest własny i wynika z planu: odbiorca dojeżdża na uczelnię
i może przyjść dopiero wieczorem, więc termin nie przypada rano.

Czwarty rekord katalogu (**„Kopia zapasowa projektu na dwóch komputerach”**,
4 listopada 2026, godzina 16.00, sala 14, poziom rozszerzony) jest własny i ma
termin wcześniejszy od bazowych, żeby sprawdzenie sortowania było widoczne
w katalogu bez przewijania.

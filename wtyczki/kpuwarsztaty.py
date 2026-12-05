"""Wtyczka KPU Warsztaty - katalog generowany z danych, nie z recznych blokow.

Odpowiednik `wp-content/plugins/kpuwarsztaty/kpuwarsztaty.php` z pliku
LAB02_Wtyczka_KPU.zip. Rekordy sa danymi pokazowymi trzymanymi w module, a nie
w bazie witryny - zgodnie z sekcja 4 instrukcji zmiana tych danych dotyczy
katalogu i nie przenosi sie do recznych kart na stronie Warsztaty.

Wersja podniesiona z 1.0.0 do 1.1.0 po dopisaniu czwartego rekordu
(sekcja 5, krok 2 instrukcji).
"""

from html import escape

from . import rejestruj_shortcode, shortcode_atts

NAZWA = "KPU Warsztaty"
OPIS = "Katalog warsztatów klubu z filtrowaniem poziomu i sortowaniem terminu."
WERSJA = "1.1.0"
AUTOR = "Zespół KPU"

SKROT = "kpu_warsztaty"
DOZWOLONE_POZIOMY = ("wszystkie", "podstawowy", "rozszerzony")
CZAS_TRWANIA_MINUT = 60


def esc_html(tekst):
    """Odpowiednik esc_html() - wyswietla dane jako tekst, nie jako HTML."""
    return escape(str(tekst), quote=True)


def dane():
    """Rekordy katalogu. Kazdy to wiersz: tytul, data, godzina, miejsce, opis, poziom."""
    return [
        {
            "tytul": "Plan tygodnia w kalendarzu internetowym",
            "data": "2026-11-25",
            "godzina": "16:00",
            "miejsce": "sala 12",
            "opis": "Przygotowanie prostego planu tygodnia uwzględniającego "
                    "zajęcia na uczelni, samodzielną naukę i dojazdy.",
            "poziom": "podstawowy",
        },
        {
            "tytul": "Porządek w plikach projektu",
            "data": "2026-12-02",
            "godzina": "16:00",
            "miejsce": "sala 14",
            "opis": "Uporządkowanie folderów, nazw plików i kopii projektu tak, "
                    "aby łatwo znaleźć aktualną wersję.",
            "poziom": "podstawowy",
        },
        {
            "tytul": "Pierwszy plakat w edytorze graficznym",
            "data": "2026-11-18",
            "godzina": "16:00",
            "miejsce": "sala 12",
            "opis": "Przygotowanie prostego plakatu wydarzenia przez osobę "
                    "bez wcześniejszego doświadczenia.",
            "poziom": "podstawowy",
        },
        # Dopisz następny warsztat poniżej tego komentarza.
        {
            "tytul": "Kopia zapasowa projektu na dwóch komputerach",
            "data": "2026-11-04",
            "godzina": "16:00",
            "miejsce": "sala 14",
            "opis": "Przenoszenie pracy między komputerem w domu a uczelnią "
                    "tak, żeby żadna wersja projektu się nie zgubiła.",
            "poziom": "rozszerzony",
        },
    ]


def posortuj(warsztaty):
    """Sortuje po terminie (data i godzina), a przy remisie po tytule."""
    return sorted(
        warsztaty,
        key=lambda w: (f"{w['data']} {w['godzina']}", w["tytul"]),
    )


def karta(warsztat):
    """Jedna karta katalogu - ta sama klasa CSS co karty reczne."""
    czesci = [
        '<article class="kartawarsztatu">',
        f"<h2>{esc_html(warsztat['tytul'])}</h2>",
        f"<p>Termin: {esc_html(warsztat['data'])}, godzina "
        f"{esc_html(warsztat['godzina'])}.</p>",
        f"<p>Miejsce: {esc_html(warsztat['miejsce'])}.</p>",
        f"<p>Poziom: {esc_html(warsztat['poziom'])}.</p>",
        f"<p>Czas trwania: {CZAS_TRWANIA_MINUT} minut.</p>",
        f"<p>Opis: {esc_html(warsztat['opis'])}</p>",
        "</article>",
    ]
    return "".join(czesci)


def katalog(atrybuty=None):
    """Wynik skrotu [kpu_warsztaty] albo [kpu_warsztaty poziom="..."]."""
    atrybuty = shortcode_atts({"poziom": "wszystkie"}, atrybuty)
    # Bez strip(): dokladnie jak w PHP, gdzie in_array(..., true) porownuje
    # doslownie, wiec "podstawowy " z odstepem jest poziomem nieprawidlowym.
    poziom = atrybuty.get("poziom") or ""

    if poziom not in DOZWOLONE_POZIOMY:
        return f"<p>{esc_html('Nieprawidłowy poziom warsztatów.')}</p>"

    html = "".join(
        karta(w) for w in posortuj(dane())
        if poziom == "wszystkie" or w["poziom"] == poziom
    )
    if not html:
        return f"<p>{esc_html('Brak warsztatów dla wybranego poziomu.')}</p>"
    return html


def rejestruj():
    """Odpowiednik add_action('init', ...) -> add_shortcode(...)."""
    rejestruj_shortcode(SKROT, katalog)

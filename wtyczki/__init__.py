"""Mechanizm wtyczek - odpowiednik hooka `init` i funkcji `add_shortcode()`.

Wtyczka to osobny modul, ktory dolacza funkcje do istniejacego systemu, nie
zmieniajac jego plikow. Dane trzyma u siebie, a wyglad karty buduje sam - to
rozdzial danych od prezentacji, o ktorym mowa w sekcji 1 instrukcji LAB02.

Rejestracja przebiega tak jak w WordPressie:
  * `add_action('init', ...)`  -> `rejestruj_wtyczki()` wywolane przy starcie,
  * `add_shortcode(nazwa, fn)` -> `rejestruj_shortcode(nazwa, fn)`,
  * `do_shortcode(tresc)`      -> `do_shortcode(tresc)` jako filtr tresci strony.
"""

import re

# Zarejestrowane skroty: nazwa -> funkcja(atrybuty) -> html
SKROTY = {}

# Zainstalowane wtyczki: slug -> {"nazwa", "opis", "wersja", "autor", "modul"}
WTYCZKI = {}

# [nazwa atrybut1="wartosc" atrybut2='wartosc'] albo samo [nazwa]
_WZORZEC_SKROTU = re.compile(r"\[\s*([a-zA-Z_][\w-]*)((?:\s+[^\[\]]*?)?)\s*\]")
_WZORZEC_ATRYBUTU = re.compile(
    r"""([\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"']+))"""
)


def rejestruj_shortcode(nazwa, funkcja):
    """Odpowiednik add_shortcode() - podpina funkcje pod zapis [nazwa]."""
    SKROTY[nazwa] = funkcja


def zainstaluj(slug, modul):
    """Odpowiednik wlaczenia wtyczki z panelu (Wtyczki -> Wlacz)."""
    WTYCZKI[slug] = {
        "nazwa": getattr(modul, "NAZWA", slug),
        "opis": getattr(modul, "OPIS", ""),
        "wersja": getattr(modul, "WERSJA", "1.0.0"),
        "autor": getattr(modul, "AUTOR", ""),
        "modul": modul,
    }
    modul.rejestruj()
    return WTYCZKI[slug]


def wylacz(slug):
    """Odpowiednik Wtyczki -> Wylacz: skroty wtyczki przestaja dzialac."""
    modul = WTYCZKI.pop(slug, {}).get("modul")
    if modul is not None:
        for nazwa in list(SKROTY):
            if SKROTY[nazwa] in (
                getattr(modul, "katalog", None),
                getattr(modul, "handler", None),
            ):
                del SKROTY[nazwa]


def shortcode_atts(domyslne, atrybuty):
    """Odpowiednik shortcode_atts() - braki uzupelnia wartosciami domyslnymi."""
    wynik = dict(domyslne)
    for klucz, wartosc in (atrybuty or {}).items():
        wynik[klucz] = wartosc
    return wynik


def parsuj_atrybuty(surowe):
    """Zamienia tekst atrybutow skrotu na slownik."""
    wynik = {}
    for m in _WZORZEC_ATRYBUTU.finditer(surowe or ""):
        nazwa = m.group(1)
        wartosc = m.group(2)
        if wartosc is None:
            wartosc = m.group(3)
        if wartosc is None:
            wartosc = m.group(4)
        wynik[nazwa] = wartosc or ""
    return wynik


def do_shortcode(tresc):
    """Zastepuje zapisy [skrot] wynikiem funkcji wtyczki.

    Nieznany skrot zostaje w tresci doslownie - dokladnie tak jak w WordPressie,
    gdzie po wylaczeniu wtyczki jej zapis przestaje byc zamieniany.
    """
    if not tresc or "[" not in tresc:
        return tresc or ""

    def zamiana(m):
        nazwa = m.group(1)
        funkcja = SKROTY.get(nazwa)
        if funkcja is None:
            return m.group(0)
        return funkcja(parsuj_atrybuty(m.group(2)))

    return _WZORZEC_SKROTU.sub(zamiana, tresc)

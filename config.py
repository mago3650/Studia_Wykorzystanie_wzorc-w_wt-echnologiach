"""Konfiguracja projektu LAB01.

NAZWISKA i AUTORZY_PLANU to jedyne miejsca, ktore trzeba uzupelnic wlasnymi
danymi przed oddaniem pracy.

NAZWISKA (same nazwiska, bez imion) wplywa na:
  * nazwe pliku ZIP (LAB01_<Nazwisko>.zip),
  * nazwy obrazow PNG (LAB01_<Nazwisko>_01.png i _02.png).
W pracy w parze wpisz oba nazwiska, np. ("Kowalska", "Nowak").

AUTORZY_PLANU to pelny podpis pod szkicem "Plan projektu LAB01" - tu jest
miejsce na imie i numer albumu, ktore nie powinny trafic do nazwy pliku.
"""

# --- UZUPELNIJ WLASNYMI DANYMI ------------------------------------------------
NAZWISKA = ("Gospodarczyk",)

# Pelny podpis w szkicu planu projektu (pkt 1.1 instrukcji: plan zawiera autorow).
AUTORZY_PLANU = ("Marcin Gospodarczyk, nr albumu 124781",)

# Jedna wlasna potrzeba odbiorcy dopisana do planu (pkt 1.4 instrukcji).
WLASNA_POTRZEBA_ODBIORCY = (
    "potrzebuje potwierdzenia, że warsztat odbywa się po godzinach jego pracy, "
    "bo dojeżdża z innego miasta i wraca ostatnim pociągiem"
)
# -------------------------------------------------------------------------------

import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
DB_PATH = os.path.join(INSTANCE_DIR, "lab01.sqlite3")

NAZWA_WITRYNY = "Klub Praktycznych Umiejętności"
JEZYK = "pl_PL"
STREFA_CZASOWA = "Europe/Warsaw"

# Hasla cwiczeniowe - tylko na zajecia, wylacznie dla fikcyjnych kont.
# Zapisz je we wlasnej notatce (instrukcja 4.4) i nie uzywaj nigdzie indziej.
ADMIN_USER = "administrator_kpu"
ADMIN_EMAIL = "administrator@example.com"
ADMIN_PASSWORD = "Kpu#Admin2026!"

EDITOR_USER = "redaktor_kpu"
EDITOR_EMAIL = "redaktor@example.com"
EDITOR_PASSWORD = "Kpu#Redaktor2026!"

# Nie wysylamy zadnej poczty z witryny cwiczeniowej (odpowiednik wylaczonego
# "wysylania wiadomosci email" z instrukcji 4.4).
WYSYLANIE_EMAIL = False


def nazwa_pliku_zip(nazwiska=NAZWISKA, laboratorium="LAB01"):
    """LAB01_Nazwisko.zip albo LAB01_Nazwisko1-Nazwisko2.zip w parze."""
    czlon = "-".join(n for n in nazwiska if n) or "Nazwisko"
    return f"{laboratorium}_{czlon}.zip"


def nazwy_plikow_png(nazwiska=NAZWISKA):
    czlon = "-".join(n for n in nazwiska if n) or "Nazwisko"
    return (
        f"LAB01_{czlon}_01.png",
        f"LAB01_{czlon}_02.png",
        f"LAB01_{czlon}_03.png",
    )


# LAB02, sekcja 6 instrukcji: ZIP nosi nazwisko, ale oba zrzuty mają nazwy
# stałe (01_wzorce.png i 02_katalog.png) i nie zawierają nazwiska.
PLIKI_PNG_LAB02 = ("01_wzorce.png", "02_katalog.png")


def secret_key():
    """Staly klucz sesji zapisany w instance/, zeby nie wylogowywac po restarcie."""
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    path = os.path.join(INSTANCE_DIR, "secret_key")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            key = fh.read().strip()
            if key:
                return key
    key = secrets.token_hex(32)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(key)
    return key

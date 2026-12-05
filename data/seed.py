"""Dane poczatkowe witryny Klubu Praktycznych Umiejetnosci (LAB01).

Tresc stron jest przepisana 1:1 z tabeli w instrukcji zajec, a szkic planu
uzupelniony o autorow z config.NAZWISKA i jedna wlasna potrzebe odbiorcy.

Uruchomienie:  python -m data.seed [--force]
"""

import sys
from datetime import datetime, timezone

from werkzeug.security import generate_password_hash

import config
from data import db

NOW = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

AUTORZY = ", ".join(
    getattr(config, "AUTORZY_PLANU", ()) or config.NAZWISKA
) or "Nazwisko"

# --- 1. Cztery publikowane strony (tabela z sekcji 2 instrukcji) ---------------

STRONA_GLOWNA = """<p>Klub Praktycznych Umiejętności organizuje krótkie warsztaty
dla studentów. Tutaj można sprawdzić temat, termin i miejsce spotkania.</p>
<p><a href="/warsztaty">Zobacz warsztaty</a></p>
<p><a href="/strona/katalog-warsztatow">Katalog warsztatów</a></p>
<p>Witryna jest projektem edukacyjnym. Wszystkie wydarzenia i dane kontaktowe
są fikcyjne.</p>"""

O_KLUBIE = """<p>Klub Praktycznych Umiejętności pomaga studentom rozwijać
umiejętności przydatne w nauce i codziennej pracy. Spotkania są przeznaczone
także dla osób początkujących.</p>"""

KONTAKT = """<p>Adres kontaktowy: <a href="mailto:klub@example.com">klub@example.com</a></p>
<p>Można przesyłać pytania o temat i miejsce spotkania. Adres jest fikcyjny
i nie należy wysyłać na niego wiadomości.</p>"""

WARSZTATY_WSTEP = """<p>Poniżej znajdują się warsztaty Klubu Praktycznych
Umiejętności. Wydarzenia są fikcyjne i służą realizacji projektu na zajęciach.</p>"""

# --- 2. Szkic planu projektu (niepublikowany, poza menu) ----------------------

PLAN_PROJEKTU = f"""<p><strong>Autorzy:</strong> {AUTORZY}.</p>
<p><strong>Cel:</strong> celem jest znalezienie warsztatu i jego terminu.</p>
<p><strong>Odbiorca i potrzeba:</strong> odbiorca dojeżdża na uczelnię
i potrzebuje godziny spotkania; dodatkowo {config.WLASNA_POTRZEBA_ODBIORCY}.</p>
<p><strong>Droga użytkownika:</strong> droga prowadzi ze Strony głównej przez
Warsztaty do daty i sali.</p>
<p><strong>Kryterium sprawdzalne:</strong> przy każdym warsztacie są data,
godzina i miejsce.</p>
<p><em>Szkic planu nie jest publikowany i nie występuje w menu.</em></p>"""

# --- 2b. LAB02: katalog z wtyczki i szkic testow filtrowania ------------------

KATALOG_WARSZTATOW = """<p>Katalog generowany przez wtyczkę. Spotkania są
uporządkowane według terminu.</p>
<p>[kpu_warsztaty]</p>"""

# Trzy naglowki i trzy zapisy skrotu z tabeli w sekcji 5 (krok 3) instrukcji.
TESTY_KATALOGU = """<h2>Podstawowy</h2>
<p>[kpu_warsztaty poziom="podstawowy"]</p>
<h2>Rozszerzony</h2>
<p>[kpu_warsztaty poziom="rozszerzony"]</p>
<h2>Nieprawidłowy poziom</h2>
<p>[kpu_warsztaty poziom="inny"]</p>"""

# Wzorzec zsynchronizowany (sekcja 3): jeden oryginal wstawiony na dwoch
# stronach, wiec dopisanie zdania zmienia oba wystapienia naraz.
KOMUNIKAT_KLUBU = """<h2>Informacja organizacyjna</h2>
<p>Poziom każdego warsztatu podano w jego opisie. Każde spotkanie trwa
60 minut.</p>"""

BLOCKS = [
    {"slug": "komunikat-klubu-lab02", "title": "Komunikat klubu LAB02",
     "content": KOMUNIKAT_KLUBU, "synced": 1},
]

BLOCK_PLACEMENTS = [
    {"page_slug": "strona-glowna", "block_slug": "komunikat-klubu-lab02",
     "sort_order": 1},
    {"page_slug": "warsztaty", "block_slug": "komunikat-klubu-lab02",
     "sort_order": 1},
]

# --- 3. Warsztaty (pierwszy z tabeli, drugi wlasny - sekcja 4 instrukcji) -----

WARSZTATY = [
    {
        "title": "Pierwszy plakat w edytorze graficznym",
        "date_text": "18 listopada 2026",
        "time_text": "godzina 16.00",
        "place": "sala 12",
        "description": "Przygotowanie prostego plakatu wydarzenia przez osobę bez wcześniejszego doświadczenia.",
        "faq_html": """<details>
  <summary>Co przygotować przed warsztatem</summary>
  <p>Wystarczy pomysł na plakat wydarzenia.</p>
</details>""",
        "poziom": "podstawowy",
        "sort_order": 1,
    },
    {
        # Wlasny warsztat (pkt 4.1 i 4.2): termin wieczorny, bo odbiorca z planu
        # dojezdza i moze przyjsc dopiero po pracy.
        "title": "Plan tygodnia w kalendarzu internetowym",
        "date_text": "25 listopada 2026",
        "time_text": "godzina 18.30",
        "place": "sala 7",
        "description": "Układanie planu zajęć i rozkładu dojazdów w darmowym kalendarzu internetowym, krok po kroku dla osoby początkującej.",
        "faq_html": """<details>
  <summary>Co przygotować przed warsztatem</summary>
  <p>Przygotuj plan swoich zajęć i rozkład dojazdów, czyli godziny, w których jeździsz na uczelnię.</p>
</details>""",
        "poziom": "podstawowy",
        "sort_order": 2,
    },
]

MENU = [
    {"label": "Strona główna", "url": "/", "sort_order": 1},
    {"label": "Warsztaty", "url": "/warsztaty", "sort_order": 2},
    {"label": "O klubie", "url": "/strona/o-klubie", "sort_order": 3},
    {"label": "Kontakt", "url": "/strona/kontakt", "sort_order": 4},
]


def seed(conn, force=False):
    db.init_schema(conn)

    tables = ("block_placements", "blocks", "menu_items", "workshops", "pages", "users")
    counts = {t: conn.execute(f"SELECT COUNT(*) c FROM {t}").fetchone()["c"] for t in tables}
    if any(counts.values()) and not force:
        print("Baza juz zawiera dane - pomijam seed (uzyj --force, aby nadpisac).")
        return False

    if force:
        for table in tables:
            conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('pages','workshops',"
                     "'menu_items','users','blocks','block_placements')")

    pages = [
        {"slug": "strona-glowna", "title": "Strona główna", "content": STRONA_GLOWNA,
         "status": "publish", "is_front": 1, "sort_order": 1},
        {"slug": "warsztaty", "title": "Warsztaty", "content": WARSZTATY_WSTEP,
         "status": "publish", "is_front": 0, "sort_order": 2},
        {"slug": "o-klubie", "title": "O klubie", "content": O_KLUBIE,
         "status": "publish", "is_front": 0, "sort_order": 3},
        {"slug": "kontakt", "title": "Kontakt", "content": KONTAKT,
         "status": "publish", "is_front": 0, "sort_order": 4},
        # LAB02: strona z katalogiem generowanym przez wtyczke (sekcja 4).
        # Publikowana, ale celowo poza menu - menu ma zostac czteroelementowe
        # z LAB01, a do katalogu prowadzi odnośnik w treści Strony głównej.
        {"slug": "katalog-warsztatow", "title": "Katalog warsztatów",
         "content": KATALOG_WARSZTATOW, "status": "publish", "is_front": 0,
         "sort_order": 5},
        {"slug": "plan-projektu-lab01", "title": "Plan projektu LAB01",
         "content": PLAN_PROJEKTU, "status": "draft", "is_front": 0, "sort_order": 9},
        # LAB02: szkic z trzema filtrami (sekcja 5, krok 3) - niepublikowany.
        {"slug": "testy-katalogu", "title": "Testy katalogu",
         "content": TESTY_KATALOGU, "status": "draft", "is_front": 0,
         "sort_order": 10},
    ]
    front_id = None
    for page in pages:
        cur = conn.execute(
            """INSERT INTO pages (slug, title, content, status, is_front, sort_order, updated_at)
               VALUES (:slug, :title, :content, :status, :is_front, :sort_order, :updated_at)""",
            {**page, "updated_at": NOW},
        )
        if page["is_front"]:
            front_id = cur.lastrowid
    if front_id:
        conn.execute("UPDATE settings SET value = ? WHERE key = 'front_page_id'", (str(front_id),))

    conn.executemany(
        "INSERT INTO workshops (title, date_text, time_text, place, description,"
        " faq_html, poziom, sort_order)"
        " VALUES (:title, :date_text, :time_text, :place, :description,"
        " :faq_html, :poziom, :sort_order)",
        WARSZTATY,
    )
    conn.executemany(
        "INSERT INTO menu_items (label, url, sort_order) VALUES (:label, :url, :sort_order)",
        MENU,
    )
    conn.executemany(
        "INSERT INTO blocks (slug, title, content, synced, updated_at)"
        " VALUES (:slug, :title, :content, :synced, :updated_at)",
        [{**b, "updated_at": NOW} for b in BLOCKS],
    )
    conn.executemany(
        "INSERT INTO block_placements (page_slug, block_slug, sort_order)"
        " VALUES (:page_slug, :block_slug, :sort_order)",
        BLOCK_PLACEMENTS,
    )

    users = [
        {
            "username": config.ADMIN_USER,
            "email": config.ADMIN_EMAIL,
            "password_hash": generate_password_hash(config.ADMIN_PASSWORD),
            "role": "administrator",
            "email_enabled": int(config.WYSYLANIE_EMAIL),
            "created_at": NOW,
        },
        {
            "username": config.EDITOR_USER,
            "email": config.EDITOR_EMAIL,
            "password_hash": generate_password_hash(config.EDITOR_PASSWORD),
            "role": "editor",
            "email_enabled": int(config.WYSYLANIE_EMAIL),
            "created_at": NOW,
        },
    ]
    conn.executemany(
        """INSERT INTO users (username, email, password_hash, role, email_enabled, created_at)
           VALUES (:username, :email, :password_hash, :role, :email_enabled, :created_at)""",
        users,
    )
    conn.commit()
    print(f"Seed wykonany: {len(pages)} stron, {len(WARSZTATY)} warsztaty, "
          f"{len(MENU)} pozycje menu, {len(BLOCKS)} wzorce synchronizowane, "
          f"{len(users)} konta.")
    print(f"  administrator: {config.ADMIN_USER} / {config.ADMIN_PASSWORD}")
    print(f"  redaktor:      {config.EDITOR_USER} / {config.EDITOR_PASSWORD}")
    return True


def main():
    force = "--force" in sys.argv
    conn = db.connect_direct()
    try:
        seed(conn, force=force)
    finally:
        conn.close()


if __name__ == "__main__":
    main()

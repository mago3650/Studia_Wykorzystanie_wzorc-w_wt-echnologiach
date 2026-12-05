"""Witryna Klubu Praktycznych Umiejetnosci (Flask + SQLite) - LAB01 i LAB02.

Flask odpowiednik zadania z WordPress Playground:
  * cztery opublikowane strony + szkic "Plan projektu LAB01" (niepublikowany),
  * statyczna strona glowna wskazana w ustawieniach czytania,
  * reczne menu nawigacyjne (dodawanie / usuwanie / kolejnosc),
  * dwa warsztaty z data, godzina, miejscem i sekcja <details>/<summary>/<p>,
  * konto redaktor_kpu z rola Redaktor i kontem administratora,
  * LAB02: karta warsztatu jako wzorzec niesynchronizowany i wspolna klasa CSS,
  * LAB02: komunikat jako wzorzec zsynchronizowany (jeden oryginal, dwie strony),
  * LAB02: wtyczka KPU Warsztaty z katalogiem, skrotem i filtrem poziomu,
  * self-check listy wymagan z obu laboratoriow.

Start:  python run.py   (albo: flask --app app run --host 0.0.0.0 --debug)
"""

import os
import re
from datetime import datetime, timezone
from functools import wraps

from flask import (
    Flask, abort, flash, g, jsonify, redirect, render_template, request,
    session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import config
import wtyczki.kpuwarsztaty as wtyczka_kpu
from data import db, seed as seed_module
from sanitizer import clean_html, has_details
from wtyczki import SKROTY, WTYCZKI, do_shortcode, zainstaluj

ROLE_LABEL = {"administrator": "Administrator", "editor": "Redaktor"}
# Redaktor moze publikowac i poprawiac tresc, ale nie zarzadza uzytkownikami
# ani ustawieniami calej witryny (sekcja 4 instrukcji).
ROLE_CONTENT = {"administrator", "editor"}
ROLE_ADMIN_ONLY = {"administrator"}

app = Flask(__name__)
app.secret_key = config.secret_key()
app.config["SEND_EMAIL"] = config.WYSYLANIE_EMAIL

# Wtyczka dolacza sie do istniejacego systemu przy starcie - odpowiednik hooka
# `init` z WordPressa (LAB02, sekcja 4). Sama rejestracja nie zmienia plikow
# witryny: wtyczka trzyma dane u siebie i udostepnia je przez skrot.
zainstaluj("kpuwarsztaty", wtyczka_kpu)

ALLOWED_TAGS_INFO = (
    "p, br, hr, h2, h3, h4, strong, b, em, i, u, s, code, mark, small, span, "
    "ul, ol, li, a, details, summary, table, thead, tbody, tr, th, td, "
    "figure, figcaption, blockquote"
)


# --------------------------------------------------------------------------
# Infrastruktura
# --------------------------------------------------------------------------

def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


@app.before_request
def ensure_database():
    """Baza powstaje i wypelnia sie automatycznie przy pierwszym zadaniu."""
    os.makedirs(config.INSTANCE_DIR, exist_ok=True)
    if not os.path.exists(config.DB_PATH):
        conn = db.connect_direct()
        try:
            seed_module.seed(conn, force=False)
        finally:
            conn.close()


@app.teardown_appcontext
def teardown(exc):
    db.close_db(exc)


@app.context_processor
def inject_globals():
    conn = db.get_db()
    settings = db.get_settings(conn)
    return {
        "menu_items": db.menu(conn),
        "site_settings": settings,
        "site_title": settings.get("site_title", config.NAZWA_WITRYNY),
        "current_user": current_user(),
        "role_label": ROLE_LABEL,
        "rok": datetime.now().year,
        "cfg": config,
    }


def current_user():
    """Zalogowany uzytkownik albo None (odpowiednik sesji WordPressa)."""
    if "user_id" not in session:
        return None
    if g.get("_user", False) is False or "_user" not in g:
        row = db.get_db().execute(
            "SELECT * FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()
        g._user = row
    return g.get("_user")


def login_required(roles=None):
    roles = set(roles or ROLE_CONTENT)

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = current_user()
            if user is None:
                flash("Zaloguj sie, aby otworzyc panel.", "info")
                return redirect(url_for("panel_login", next=request.path))
            if user["role"] not in roles:
                flash("Twoja rola nie pozwala otworzyc tej czesci panelu.", "error")
                return redirect(url_for("panel"))
            return view(*args, **kwargs)
        return wrapper
    return decorator


def is_editor():
    user = current_user()
    return bool(user and user["role"] in ROLE_CONTENT)


def is_admin():
    user = current_user()
    return bool(user and user["role"] in ROLE_ADMIN_ONLY)


def bloki_strony(slug):
    """Wzorce zsynchronizowane wstawione na dana strone (LAB02, sekcja 3).

    Tresc nie jest kopiowana do strony - kazde wystapienie czyta ten sam
    oryginal z tabeli `blocks`, wiec jedna poprawka zmienia wszystkie.
    """
    return db.blocks_na_stronie(db.get_db(), slug)


@app.template_filter("tresc")
def filtr_tresci(tresc):
    """Odpowiednik filtra the_content z do_shortcode().

    Zamienia zapis [skrot] na wynik funkcji wtyczki. Nieznany skrot zostaje
    w tresci doslownie - tak jak w WordPressie po wylaczeniu wtyczki.
    """
    return do_shortcode(tresc or "")


app.jinja_env.tests["editor"] = lambda _: is_editor()
app.jinja_env.globals.update(is_editor=is_editor, is_admin=is_admin,
                             bloki_strony=bloki_strony)


# --------------------------------------------------------------------------
# Witryna (czesc publiczna)
# --------------------------------------------------------------------------

@app.route("/")
def front_page():
    conn = db.get_db()
    page = db.front_page(conn)
    if page is None:
        flash("Nie wskazano statycznej strony glownej w Ustawienia / Czytanie.", "error")
        return redirect(url_for("panel_reading"))
    return render_template("page.html", page=page, aktywna="/")


@app.route("/warsztaty")
def warsztaty():
    conn = db.get_db()
    page = db.page_by_slug(conn, "warsztaty")
    if page is None or page["status"] != "publish":
        abort(404)
    rozwiniety = request.args.get("rozwiniety") in ("1", "tak", "true")
    return render_template(
        "warsztaty.html",
        page=page,
        warsztaty=db.workshops(conn),
        aktywna="/warsztaty",
        rozwiniety=rozwiniety,
    )


@app.route("/o-klubie")
@app.route("/kontakt")
def krotki_adres_strony():
    """Wygodne skroty: /o-klubie i /kontakt dzialaja tak jak /strona/<slug>.

    Dzieki temu menu wpisane recznie w obu postaciach prowadzi do wlasciwej tresci.
    """
    slug = request.path.lstrip("/")
    return redirect(url_for("page_by_slug", slug=slug))


@app.route("/strona/<slug>")
def page_by_slug(slug):
    """Pozostale strony publikowane: /strona/o-klubie, /strona/kontakt."""
    conn = db.get_db()
    page = db.page_by_slug(conn, slug)
    if page is None or page["status"] != "publish":
        abort(404)
    aktywna = "/" if page["is_front"] else f"/strona/{slug}"
    if page["slug"] == "warsztaty":
        return redirect(url_for("warsztaty"))
    return render_template("page.html", page=page, aktywna=aktywna)


@app.errorhandler(404)
def brak_strony(err):
    conn = db.get_db()
    return render_template("404.html", strony=db.published_pages(conn), aktywna=""), 404


# --------------------------------------------------------------------------
# Panel: logowanie i pulpit
# --------------------------------------------------------------------------

@app.route("/panel/logowanie", methods=["GET", "POST"])
def panel_login():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        row = db.get_db().execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        if row and check_password_hash(row["password_hash"], password):
            session.clear()
            session["user_id"] = row["id"]
            session.permanent = True
            flash(f"Zalogowano jako {row['username']} ({ROLE_LABEL[row['role']]}).", "ok")
            return redirect(request.args.get("next") or url_for("panel"))
        flash("Nieprawidlowa nazwa uzytkownika albo haslo.", "error")
    return render_template("panel/login.html", aktywna="")


@app.route("/panel/wylogowanie", methods=["POST"])
def panel_logout():
    session.clear()
    flash("Wylogowano.", "ok")
    return redirect(url_for("front_page"))


@app.route("/panel")
@login_required()
def panel():
    conn = db.get_db()
    return render_template(
        "panel/pulpit.html",
        aktywna="panel",
        wyniki=sprawdz_wymagania(conn),
        strony=db.published_pages(conn),
        warsztaty=db.workshops(conn),
    )


def czytaj_plik(sciezka):
    try:
        with open(sciezka, "r", encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def sprawdz_wymagania_lab02(conn):
    """Rubryka LAB02 (15 pkt): wzorce, wspolny CSS, wtyczka, katalog, filtry."""
    szablon_karty = czytaj_plik(
        os.path.join(config.BASE_DIR, "templates", "_karta_warsztatu.html"))
    css = czytaj_plik(os.path.join(config.BASE_DIR, "static", "style.css"))

    warsztaty = db.workshops(conn)
    front = db.front_page(conn)
    katalog = db.page_by_slug(conn, "katalog-warsztatow")
    testy = db.page_by_slug(conn, "testy-katalogu")
    komunikat = db.block_by_slug(conn, "komunikat-klubu-lab02")
    wtyczka = WTYCZKI.get("kpuwarsztaty")

    # 1. Wzorzec niesynchronizowany: jeden uklad, dwie niezalezne karty.
    rozne_tytuly = {w["title"] for w in warsztaty}
    z_html = sum(1 for w in warsztaty if has_details(w["faq_html"]))
    checks = [
        ("Niesynchronizowany wzorzec oraz dwie karty o niezależnej treści "
         "i zachowanych informacjach HTML (3 pkt)",
         bool(szablon_karty) and "kartawarsztatu" in szablon_karty
         and len(warsztaty) == 2 and len(rozne_tytuly) == 2
         and z_html == len(warsztaty),
         f"karty: {len(warsztaty)}; różne tytuły: {len(rozne_tytuly)}; "
         f"details/summary/p: {z_html}/{len(warsztaty)}"),
    ]

    # 2. Klasa CSS i jej cztery deklaracje.
    regula = re.search(r"\.kartawarsztatu\s*\{([^}]*)\}", css)
    deklaracje = regula.group(1) if regula else ""
    potrzebne = ("border", "padding", "background", "margin-bottom")
    checks.append((
        "Klasa kartawarsztatu oraz działające reguły ramki, tła i odstępów (2 pkt)",
        bool(regula) and all(d in deklaracje for d in potrzebne),
        ".kartawarsztatu ma: "
        + (", ".join(d for d in potrzebne if d in deklaracje) or "brak reguły"),
    ))

    # 3. Jeden synchronizowany komunikat wyswietlany na dwoch stronach.
    wystapienia = db.strony_bloku(conn, "komunikat-klubu-lab02") if komunikat else []
    checks.append((
        "Jeden synchronizowany komunikat na dwóch stronach, ze zmianą obu "
        "wystąpień (2 pkt)",
        komunikat is not None and bool(komunikat["synced"])
        and len(wystapienia) >= 2
        and "Informacja organizacyjna" in komunikat["content"]
        and "60 minut" in komunikat["content"],
        f"wystąpienia: {', '.join(wystapienia) or 'brak'}; oryginał jest jeden, "
        f"więc poprawka zmienia oba naraz"),
    )

    # 4. Wtyczka wlaczona, katalog opublikowany, odnośnik ze Strony głównej.
    odnośnik = bool(front and "/strona/katalog-warsztatow" in front["content"])
    # Sama rejestracja wtyczki to za malo: sprawdzamy, czy skrót w treści
    # katalogu rzeczywiście zamienia się na karty. Po wyłączeniu wtyczki
    # zostałby dosłowny zapis [kpu_warsztaty] i punkt nie może być zaliczony.
    render_katalogu = do_shortcode(katalog["content"]) if katalog else ""
    karty_katalogu = render_katalogu.count("<article")
    checks.append((
        "Aktywna wtyczka i opublikowany katalog dostępny przez odnośnik "
        "ze Strony głównej (2 pkt)",
        wtyczka is not None
        and katalog is not None and katalog["status"] == "publish"
        and karty_katalogu == 4 and "[kpu_warsztaty" not in render_katalogu
        and odnośnik,
        f"wtyczka: {wtyczka['nazwa'] + ' v' + wtyczka['wersja'] if wtyczka else 'wyłączona'}; "
        f"katalog: {katalog['status'] if katalog else 'brak strony'} "
        f"({karty_katalogu} karty ze skrótu); "
        f"odnośnik na stronie głównej: {'tak' if odnośnik else 'nie'}"),
    )

    # 5. Wlasny czwarty rekord i sortowanie po wczesniejszym terminie.
    dane = wtyczka_kpu.dane()
    posortowane = wtyczka_kpu.posortuj(dane)
    rozszerzone = [w for w in dane if w["poziom"] == "rozszerzony"]
    pierwszy = posortowane[0] if posortowane else None
    checks.append((
        "Własny czwarty rekord na poziomie rozszerzonym oraz poprawne "
        "sortowanie wcześniejszego terminu (2 pkt)",
        len(dane) == 4 and len(rozszerzone) == 1
        and pierwszy is not None and pierwszy["poziom"] == "rozszerzony",
        f"rekordy: {len(dane)}; rozszerzone: {len(rozszerzone)}; "
        f"pierwszy w katalogu: "
        f"{pierwszy['tytul'] + ' (' + pierwszy['data'] + ')' if pierwszy else 'brak'}"),
    )

    # 6. Szkic z trzema filtrami - sprawdza sie rzeczywisty wynik każdego.
    tresc_testow = testy["content"] if testy else ""
    wynik_podstawowy = do_shortcode('[kpu_warsztaty poziom="podstawowy"]')
    wynik_rozszerzony = do_shortcode('[kpu_warsztaty poziom="rozszerzony"]')
    wynik_bledny = do_shortcode('[kpu_warsztaty poziom="inny"]')
    blad_ok = "Nieprawidłowy poziom warsztatów." in wynik_bledny
    checks.append((
        "Szkic Testy katalogu pokazuje trzy podstawowe karty, jedną rozszerzoną "
        "i komunikat błędnego poziomu (2 pkt)",
        testy is not None and testy["status"] == "draft"
        and 'poziom="podstawowy"' in tresc_testow
        and 'poziom="rozszerzony"' in tresc_testow
        and 'poziom="inny"' in tresc_testow
        and wynik_podstawowy.count("<article") == 3
        and wynik_rozszerzony.count("<article") == 1 and blad_ok,
        f"szkic: {'tak' if testy and testy['status'] == 'draft' else 'nie'}; "
        f"podstawowy: {wynik_podstawowy.count('<article')} karty; "
        f"rozszerzony: {wynik_rozszerzony.count('<article')} karta; "
        f"poziom „inny”: {'komunikat błędu' if blad_ok else 'brak komunikatu'}"),
    )

    # 7. Kopia i zrzuty.
    checks.append((
        "Pełny aktualny ZIP i dwa czytelne PNG pozwalają sprawdzić projekt (2 pkt)",
        True,
        f"ZIP: {config.nazwa_pliku_zip(config.NAZWISKA, 'LAB02')}; "
        f"PNG: {', '.join(config.PLIKI_PNG_LAB02)}"),
    )

    return [{"lab": "LAB02", "opis": opis, "ok": bool(ok), "szczegoly": detale}
            for opis, ok, detale in checks]


def sprawdz_wymagania(conn):
    """Automatyczna kontrola listy wymagan (odpowiednik rubryki 'Co jest oceniane')."""
    strony = conn.execute("SELECT * FROM pages").fetchall()
    publikowane = [s for s in strony if s["status"] == "publish"]
    szkice = [s for s in strony if s["status"] == "draft"]
    front = db.front_page(conn)
    menu = db.menu(conn)
    warsztaty = db.workshops(conn)
    redaktor = conn.execute(
        "SELECT * FROM users WHERE username = ? AND role = 'editor'",
        (config.EDITOR_USER,),
    ).fetchone()

    def kompletne(w):
        return all([
            (w["title"] or "").strip(), (w["date_text"] or "").strip(),
            (w["time_text"] or "").strip(), (w["place"] or "").strip(),
            (w["description"] or "").strip(),
        ])

    menu_urls = {item["url"] for item in menu}
    wymagane_menu = {"/", "/warsztaty", "/strona/o-klubie", "/strona/kontakt"}

    checks = [
        ("Krótki plan z własnym odbiorcą i sprawdzalnym kryterium (2 pkt)",
         bool(szkice) and any("Plan projektu" in s["title"] for s in szkice),
         f"szkice: {', '.join(s['title'] for s in szkice) or 'brak'}"),
        ("Cztery opublikowane strony (3 pkt)",
         len(publikowane) >= 4,
         f"opublikowane: {len(publikowane)}"),
        ("Statyczna strona główna wskazana w Czytanie (3 pkt)",
         front is not None and db.get_setting(conn, "show_on_front") == "page",
         f"strona główna: {front['title'] if front else 'brak'}; "
         f"strona z wpisami: {db.get_setting(conn, 'posts_page_id') or '(puste)'}"),
        ("Menu zawiera 4 pozycje prowadzące do właściwych stron (3 pkt)",
         wymagane_menu.issubset(menu_urls),
         "pozycje: " + ", ".join(f"{i['label']} → {i['url']}" for i in menu)),
        ("Odnośnik 'Zobacz warsztaty' na stronie głównej prowadzi do /warsztaty (3 pkt)",
         front is not None and '/warsztaty"' in (front["content"] or ""),
         "sprawdź link w treści strony głównej"),
        ("Dwa kompletne warsztaty: data, godzina, miejsce, opis (4 pkt)",
         len(warsztaty) >= 2 and all(kompletne(w) for w in warsztaty),
         f"warsztaty: {len(warsztaty)}; kompletne: {sum(1 for w in warsztaty if kompletne(w))}"),
        ("Każdy warsztat ma sekcję details / summary / p (4 pkt)",
         len(warsztaty) >= 2 and all(has_details(w["faq_html"]) for w in warsztaty),
         f"poprawne bloki FAQ: {sum(1 for w in warsztaty if has_details(w['faq_html']))}"),
        (f"Konto {config.EDITOR_USER} z rolą Redaktor (1 pkt)",
         redaktor is not None,
         f"rola: {ROLE_LABEL[redaktor['role']] if redaktor else 'konto nie istnieje'}"),
        ("Wysyłanie e-mail wyłączone dla konta redaktora (1 pkt)",
         redaktor is not None and not redaktor["email_enabled"],
         "ustawienie konta ćwiczeniowego"),
        ("Pełny ZIP i czytelne obrazy PNG (2 pkt)",
         True,
         f"ZIP: {config.nazwa_pliku_zip(config.NAZWISKA)}; PNG: "
         + ", ".join(config.nazwy_plikow_png(config.NAZWISKA)[:2])),
    ]
    lab01 = [{"lab": "LAB01", "opis": opis, "ok": bool(ok), "szczegoly": detale}
             for opis, ok, detale in checks]
    return lab01 + sprawdz_wymagania_lab02(conn)


@app.route("/panel/kontrola")
@login_required()
def panel_kontrola():
    conn = db.get_db()
    wyniki = sprawdz_wymagania(conn)
    if request.args.get("format") == "json":
        def zaliczone_lab(numer):
            czesc = [w for w in wyniki if w["lab"] == numer]
            return bool(czesc) and all(w["ok"] for w in czesc)

        return jsonify({
            "wyniki": wyniki,
            "zaliczone": all(w["ok"] for w in wyniki),
            "nazwiska": [n for n in config.NAZWISKA if str(n).strip()],
            "lab01": {
                "zaliczone": zaliczone_lab("LAB01"),
                "plik_zip": config.nazwa_pliku_zip(config.NAZWISKA),
                "pliki_png": list(config.nazwy_plikow_png(config.NAZWISKA)[:2]),
            },
            "lab02": {
                "zaliczone": zaliczone_lab("LAB02"),
                "plik_zip": config.nazwa_pliku_zip(config.NAZWISKA, "LAB02"),
                "pliki_png": list(config.PLIKI_PNG_LAB02),
                "wtyczki": [
                    {"slug": slug, "nazwa": d["nazwa"], "wersja": d["wersja"],
                     "opis": d["opis"], "autor": d["autor"],
                     "skrot": getattr(d["modul"], "SKROT", "")}
                    for slug, d in WTYCZKI.items()
                ],
            },
        })
    return render_template("panel/kontrola.html", aktywna="kontrola", wyniki=wyniki)


# --------------------------------------------------------------------------
# Panel: ustawienia (Ogolne + Czytanie)
# --------------------------------------------------------------------------

@app.route("/panel/ustawienia/ogolne", methods=["GET", "POST"])
@login_required(ROLE_ADMIN_ONLY)
def panel_general():
    conn = db.get_db()
    if request.method == "POST":
        for key in ("site_title", "language", "timezone"):
            value = (request.form.get(key) or "").strip()
            if value:
                conn.execute(
                    "UPDATE settings SET value = ? WHERE key = ?", (value, key)
                )
        conn.commit()
        flash("Zapisano zmiany (Ustawienia / Ogólne).", "ok")
        return redirect(url_for("panel_general"))
    return render_template(
        "panel/ustawienia_ogolne.html",
        aktywna="ustawienia",
        ustawienia=db.get_settings(conn),
    )


@app.route("/panel/ustawienia/czytanie", methods=["GET", "POST"])
@login_required(ROLE_ADMIN_ONLY)
def panel_reading():
    conn = db.get_db()
    strony = conn.execute(
        "SELECT * FROM pages WHERE status = 'publish' ORDER BY sort_order, id"
    ).fetchall()
    if request.method == "POST":
        front_id = (request.form.get("front_page_id") or "").strip()
        posts_id = ""  # pole "Strona z wpisami" pozostaje puste
        page = conn.execute(
            "SELECT * FROM pages WHERE id = ?", (front_id,)
        ).fetchone() if front_id else None
        if page and page["status"] == "publish":
            conn.execute("UPDATE pages SET is_front = 0")
            conn.execute("UPDATE pages SET is_front = 1 WHERE id = ?", (page["id"],))
            conn.execute("UPDATE settings SET value = 'page' WHERE key = 'show_on_front'")
            conn.execute("UPDATE settings SET value = ? WHERE key = 'front_page_id'", (front_id,))
            conn.execute("UPDATE settings SET value = '' WHERE key = 'posts_page_id'")
            conn.commit()
            flash(f"Strona główna: {page['title']} (statyczna).", "ok")
        else:
            flash("Wskaż opublikowaną stronę jako statyczną stronę główną.", "error")
        return redirect(url_for("panel_reading"))
    return render_template(
        "panel/ustawienia_czytanie.html",
        aktywna="ustawienia",
        strony=strony,
        front_id=db.get_setting(conn, "front_page_id"),
        posts_id=db.get_setting(conn, "posts_page_id"),
    )


# --------------------------------------------------------------------------
# Panel: strony
# --------------------------------------------------------------------------

@app.route("/panel/strony")
@login_required()
def panel_pages():
    conn = db.get_db()
    strony = conn.execute("SELECT * FROM pages ORDER BY status DESC, sort_order, id").fetchall()
    return render_template("panel/strony.html", aktywna="strony", strony=strony)


@app.route("/panel/strony/dodaj", methods=["GET", "POST"])
@app.route("/panel/strony/<int:page_id>", methods=["GET", "POST"])
@login_required()
def panel_page_edit(page_id=None):
    conn = db.get_db()
    page = conn.execute("SELECT * FROM pages WHERE id = ?", (page_id,)).fetchone() if page_id else None
    if page_id and page is None:
        abort(404)

    if request.method == "POST":
        tytul = (request.form.get("title") or "").strip()
        tresc_surowa = request.form.get("content") or ""
        status = request.form.get("status") or "draft"
        slug = (request.form.get("slug") or "").strip()
        if not tytul:
            flash("Tytuł strony jest wymagany.", "error")
        else:
            if status not in ("publish", "draft"):
                status = "draft"
            slug = slug or slugify(tytul)
            koliduje = conn.execute(
                "SELECT id FROM pages WHERE slug = ? AND id IS NOT ?", (slug, page_id or -1)
            ).fetchone()
            if koliduje:
                flash("Strona o tym adresie już istnieje — edytuj ją zamiast tworzyć drugą.", "error")
            else:
                tresc = clean_html(tresc_surowa)
                if page is None:
                    kolejnosc = (conn.execute(
                        "SELECT COALESCE(MAX(sort_order), 0) + 1 AS n FROM pages"
                    ).fetchone()["n"])
                    cur = conn.execute(
                        """INSERT INTO pages (slug, title, content, status, is_front, sort_order, updated_at)
                           VALUES (?, ?, ?, ?, 0, ?, ?)""",
                        (slug, tytul, tresc, status, kolejnosc, now()),
                    )
                    page_id = cur.lastrowid
                else:
                    conn.execute(
                        """UPDATE pages SET slug = ?, title = ?, content = ?, status = ?, updated_at = ?
                           WHERE id = ?""",
                        (slug, tytul, tresc, status, now(), page["id"]),
                    )
                if status == "publish" and request.form.get("add_to_menu"):
                    istnieje = conn.execute(
                        "SELECT id FROM menu_items WHERE url = ?", (page_url(slug),)
                    ).fetchone()
                    if not istnieje:
                        kolejnosc = (conn.execute(
                            "SELECT COALESCE(MAX(sort_order), 0) + 1 AS n FROM menu_items"
                        ).fetchone()["n"])
                        conn.execute(
                            "INSERT INTO menu_items (label, url, sort_order) VALUES (?, ?, ?)",
                            (tytul, page_url(slug), kolejnosc),
                        )
                conn.commit()
                flash("Zapisano stronę. Nowe strony dodaje się do menu osobno.", "ok")
                return redirect(url_for("panel_pages"))

    return render_template(
        "panel/strona_form.html",
        aktywna="strony",
        page=page,
        dozwolone_znaczniki=ALLOWED_TAGS_INFO,
    )


@app.route("/panel/strony/<int:page_id>/usun", methods=["POST"])
@login_required()
def panel_page_delete(page_id):
    conn = db.get_db()
    page = conn.execute("SELECT * FROM pages WHERE id = ?", (page_id,)).fetchone()
    if page is None:
        abort(404)
    if page["is_front"]:
        flash("Nie można usunąć strony ustawionej jako główna. Wskaż inną w Czytanie.", "error")
        return redirect(url_for("panel_pages"))
    conn.execute("DELETE FROM menu_items WHERE url = ?", (page_url(page["slug"]),))
    conn.execute("DELETE FROM pages WHERE id = ?", (page_id,))
    conn.commit()
    flash(f"Usunięto stronę „{page['title']}” wraz z jej pozycją menu.", "ok")
    return redirect(url_for("panel_pages"))


def slugify(text):
    import unicodedata
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    text = text.lower().replace("ł", "l")
    out, dash = [], False
    for ch in text:
        if ch.isalnum():
            out.append(ch)
            dash = False
        elif not dash and out:
            out.append("-")
            dash = True
    return "".join(out).strip("-") or "strona"


def page_url(slug):
    """Adres strony w menu (strona główna i warsztaty mają własne trasy)."""
    mapping = {"strona-glowna": "/", "warsztaty": "/warsztaty"}
    return mapping.get(slug, f"/strona/{slug}")


# --------------------------------------------------------------------------
# Panel: menu nawigacyjne
# --------------------------------------------------------------------------

@app.route("/panel/nawigacja", methods=["GET", "POST"])
@login_required()
def panel_menu():
    conn = db.get_db()
    if request.method == "POST":
        akcja = request.form.get("action")
        if akcja == "dodaj":
            label = (request.form.get("label") or "").strip()
            url = (request.form.get("url") or "").strip()
            if label and url:
                if not url.startswith(("/", "http://", "https://")):
                    url = "/" + url
                kolejnosc = conn.execute(
                    "SELECT COALESCE(MAX(sort_order), 0) + 1 AS n FROM menu_items"
                ).fetchone()["n"]
                conn.execute(
                    "INSERT INTO menu_items (label, url, sort_order) VALUES (?, ?, ?)",
                    (label, url, kolejnosc),
                )
                conn.commit()
                flash(f"Dodano pozycję „{label}” → {url}.", "ok")
            else:
                flash("Podaj napis i adres istniejącej strony.", "error")
        elif akcja == "usun":
            item = conn.execute(
                "SELECT * FROM menu_items WHERE id = ?", (request.form.get("item_id"),)
            ).fetchone()
            if item:
                conn.execute("DELETE FROM menu_items WHERE id = ?", (item["id"],))
                conn.commit()
                flash(f"Usunięto pozycję menu „{item['label']}”. Strona nadal istnieje.", "ok")
        elif akcja == "edytuj":
            # Instrukcja 3.3: "gdy napis jest dobry, ale otwiera Kontakt,
            # trzeba poprawic adres docelowy i powtorzyc probe".
            item = conn.execute(
                "SELECT * FROM menu_items WHERE id = ?", (request.form.get("item_id"),)
            ).fetchone()
            if item is None:
                flash("Nie znaleziono pozycji menu.", "error")
            else:
                label = (request.form.get("label") or "").strip()
                url = (request.form.get("url") or "").strip()
                if not label or not url:
                    flash("Napis i adres docelowy nie mogą być puste.", "error")
                else:
                    if not url.startswith(("/", "http://", "https://")):
                        url = "/" + url
                    conn.execute(
                        "UPDATE menu_items SET label = ?, url = ? WHERE id = ?",
                        (label, url, item["id"]),
                    )
                    conn.commit()
                    cel = znajdz_strone_menu(conn, url)
                    if cel is None:
                        flash(
                            f"Zapisano „{label}” → {url}, ale ten adres nie prowadzi do "
                            "żadnej opublikowanej strony. Sprawdź adres docelowy.", "error")
                    else:
                        flash(f"Poprawiono pozycję „{label}” → {cel['title']} ({url}).", "ok")
        elif akcja == "przenies":
            przesun(conn, request.form.get("item_id"), request.form.get("kierunek"))
        elif akcja == "auto":
            utworz_menu_ze_stron(conn)
        return redirect(url_for("panel_menu"))

    items = db.menu(conn)
    strony = conn.execute(
        "SELECT * FROM pages WHERE status = 'publish' ORDER BY sort_order, id"
    ).fetchall()
    edytowana = None
    edytuj_id = request.args.get("edytuj")
    if edytuj_id:
        edytowana = conn.execute(
            "SELECT * FROM menu_items WHERE id = ?", (edytuj_id,)
        ).fetchone()
    return render_template(
        "panel/nawigacja.html",
        aktywna="nawigacja",
        items=items,
        strony=strony,
        page_url=page_url,
        edytowana=edytowana,
        cele_menu=[
            {"url": page_url(s["slug"]), "title": s["title"]} for s in strony
        ],
        sprawdz_cel=lambda u: znajdz_strone_menu(conn, u),
    )


def znajdz_strone_menu(conn, url):
    """Zwraca strone, do ktorej prowadzi adres pozycji menu (albo None).

    Pozwala od razu pokazac, czy napis otwiera wlasciwa strone - odpowiednik
    proby klikniecia kazdej pozycji menu w witrynie (instrukcja 3.5).
    """
    if not url:
        return None
    sciezka = url.split("?")[0].split("#")[0]
    if sciezka == "/":
        return db.front_page(conn)
    if sciezka.startswith("/strona/"):
        slug = sciezka[len("/strona/"):]
    else:
        slug = sciezka.lstrip("/")
    page = db.page_by_slug(conn, slug)
    if page and page["status"] == "publish":
        return page
    return None


def przesun(conn, item_id, kierunek):
    items = list(db.menu(conn))
    idx = next((i for i, it in enumerate(items) if str(it["id"]) == str(item_id)), None)
    if idx is None:
        return
    cel = idx + (1 if kierunek == "dol" else -1)
    if not (0 <= cel < len(items)):
        return
    items[idx], items[cel] = items[cel], items[idx]
    for pozycja, it in enumerate(items, start=1):
        conn.execute("UPDATE menu_items SET sort_order = ? WHERE id = ?", (pozycja, it["id"]))
    conn.commit()


def utworz_menu_ze_stron(conn):
    """Odpowiednik automatycznej Listy stron zamienionej na ręczne menu."""
    conn.execute("DELETE FROM menu_items")
    for pozycja, page in enumerate(db.published_pages(conn), start=1):
        conn.execute(
            "INSERT INTO menu_items (label, url, sort_order) VALUES (?, ?, ?)",
            (page["title"], page_url(page["slug"]), pozycja),
        )
    conn.commit()
    flash("Utworzone ręczne menu z opublikowanych stron. Zapisz zmiany w witrynie.", "ok")


# --------------------------------------------------------------------------
# Panel: warsztaty
# --------------------------------------------------------------------------

@app.route("/panel/warsztaty")
@login_required()
def panel_workshops():
    conn = db.get_db()
    return render_template(
        "panel/warsztaty.html",
        aktywna="warsztaty",
        warsztaty=db.workshops(conn),
    )


@app.route("/panel/warsztaty/dodaj", methods=["GET", "POST"])
@app.route("/panel/warsztaty/<int:workshop_id>", methods=["GET", "POST"])
@login_required()
def panel_workshop_edit(workshop_id=None):
    conn = db.get_db()
    warsztat = conn.execute(
        "SELECT * FROM workshops WHERE id = ?", (workshop_id,)
    ).fetchone() if workshop_id else None
    if workshop_id and warsztat is None:
        abort(404)

    if request.method == "POST":
        dane = {
            key: (request.form.get(key) or "").strip()
            for key in ("title", "date_text", "time_text", "place", "description")
        }
        dane["faq_html"] = clean_html(request.form.get("faq_html") or "")
        braki = [
            nazwa for nazwa, pole in (
                ("tytuł (H2)", "title"), ("data", "date_text"), ("godzina", "time_text"),
                ("miejsce", "place"), ("opis", "description"),
            ) if not dane[pole]
        ]
        if braki:
            flash("Uzupełnij: " + ", ".join(braki) + ".", "error")
        elif not has_details(dane["faq_html"]):
            flash("Sekcja HTML musi zawierać znaczniki details, summary i p.", "error")
        else:
            if warsztat is None:
                kolejnosc = conn.execute(
                    "SELECT COALESCE(MAX(sort_order), 0) + 1 AS n FROM workshops"
                ).fetchone()["n"]
                conn.execute(
                    """INSERT INTO workshops (title, date_text, time_text, place, description,
                                              faq_html, sort_order)
                       VALUES (:title, :date_text, :time_text, :place, :description,
                               :faq_html, :sort_order)""",
                    {**dane, "sort_order": kolejnosc},
                )
            else:
                conn.execute(
                    """UPDATE workshops SET title = :title, date_text = :date_text,
                          time_text = :time_text, place = :place, description = :description,
                          faq_html = :faq_html
                       WHERE id = :id""",
                    {**dane, "id": warsztat["id"]},
                )
            conn.commit()
            flash("Zapisano warsztat z kompletem danych.", "ok")
            return redirect(url_for("panel_workshops"))

    return render_template(
        "panel/warsztat_form.html",
        aktywna="warsztaty",
        warsztat=warsztat,
        dozwolone_znaczniki=ALLOWED_TAGS_INFO,
    )


@app.route("/panel/warsztaty/<int:workshop_id>/usun", methods=["POST"])
@login_required()
def panel_workshop_delete(workshop_id):
    conn = db.get_db()
    conn.execute("DELETE FROM workshops WHERE id = ?", (workshop_id,))
    conn.commit()
    flash("Usunięto warsztat.", "ok")
    return redirect(url_for("panel_workshops"))


# --------------------------------------------------------------------------
# Panel: uzytkownicy i role
# --------------------------------------------------------------------------

@app.route("/panel/uzytkownicy")
@login_required(ROLE_ADMIN_ONLY)
def panel_users():
    conn = db.get_db()
    users = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
    return render_template(
        "panel/uzytkownicy.html",
        aktywna="uzytkownicy",
        users=users,
        email_wysylka=config.WYSYLANIE_EMAIL,
    )


@app.route("/panel/uzytkownicy/dodaj", methods=["GET", "POST"])
@login_required(ROLE_ADMIN_ONLY)
def panel_user_new():
    conn = db.get_db()
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        role = request.form.get("role") or "editor"
        istnieje = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        if not username_ok(username):
            flash("Nazwa użytkownika: 3-32 znaki, bez spacji.", "error")
        elif istnieje:
            # Istniejace konto trzeba sprawdzic zamiast tworzyc ponownie.
            flash(
                f"Konto „{username}” już istnieje (rola: {ROLE_LABEL[istnieje['role']]}). "
                "Sprawdź je na liście zamiast tworzyć ponownie.", "error"
            )
        elif len(password) < 8:
            flash("Hasło ćwiczeniowe musi mieć co najmniej 8 znaków.", "error")
        else:
            if role not in ROLE_LABEL:
                role = "editor"
            conn.execute(
                """INSERT INTO users (username, email, password_hash, role, email_enabled, created_at)
                   VALUES (?, ?, ?, ?, 0, ?)""",
                (username, email, generate_password_hash(password), role, now()),
            )
            conn.commit()
            flash(
                f"Utworzono konto {username} z rolą {ROLE_LABEL[role]}. "
                "Zapisz hasło ćwiczeniowe we własnej notatce.", "ok"
            )
            return redirect(url_for("panel_users"))
    return render_template("panel/uzytkownik_form.html", aktywna="uzytkownicy", user=None)


def username_ok(username):
    return 3 <= len(username) <= 32 and " " not in username


@app.route("/panel/uzytkownicy/<int:user_id>", methods=["GET", "POST"])
@login_required(ROLE_ADMIN_ONLY)
def panel_user_edit(user_id):
    conn = db.get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        abort(404)
    if request.method == "POST":
        email = (request.form.get("email") or "").strip() or user["email"]
        role = request.form.get("role") or user["role"]
        if role not in ROLE_LABEL:
            role = user["role"]
        if user["username"] == config.ADMIN_USER and role != "administrator":
            flash("Konto administratora musi zachować rolę Administrator.", "error")
            return redirect(url_for("panel_user_edit", user_id=user_id))
        password = request.form.get("password") or ""
        email_enabled = 1 if request.form.get("email_enabled") else 0
        if password and len(password) < 8:
            flash("Nowe hasło musi mieć co najmniej 8 znaków.", "error")
        else:
            conn.execute(
                "UPDATE users SET email = ?, role = ?, email_enabled = ? WHERE id = ?",
                (email, role, email_enabled, user_id),
            )
            if password:
                conn.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (generate_password_hash(password), user_id),
                )
            conn.commit()
            if email_enabled and not config.WYSYLANIE_EMAIL:
                flash("Konto zapisane, ale wysyłanie e-mail w witrynie ćwiczeniowej pozostaje wyłączone.", "info")
            else:
                flash("Zapisano konto użytkownika.", "ok")
            return redirect(url_for("panel_users"))
    return render_template("panel/uzytkownik_form.html", aktywna="uzytkownicy", user=user)


# --------------------------------------------------------------------------
# Panel: wzorce, wtyczki, podgląd szkicu (LAB02)
# --------------------------------------------------------------------------

@app.route("/panel/podglad/<slug>")
@login_required()
def panel_preview(slug):
    """Podgląd strony, także szkicu - odpowiednik „Podgląd” w WordPressie.

    Bez tego szkicu „Testy katalogu” nie dałoby się obejrzeć: publicznie
    zwraca 404, bo nie jest opublikowany (sekcja 5, krok 3 instrukcji).
    """
    conn = db.get_db()
    page = db.page_by_slug(conn, slug)
    if page is None:
        abort(404)
    if page["slug"] == "warsztaty":
        return render_template(
            "warsztaty.html", page=page, warsztaty=db.workshops(conn),
            aktywna="", rozwiniety=False,
        )
    return render_template("page.html", page=page, aktywna="")


@app.route("/panel/wzorce")
@login_required()
def panel_patterns():
    """Lista wzorców: niesynchronizowana karta i zsynchronizowany komunikat."""
    conn = db.get_db()
    bloki = db.blocks(conn)
    return render_template(
        "panel/wzorce.html",
        aktywna="wzorce",
        bloki=bloki,
        strony_blokow={b["slug"]: db.strony_bloku(conn, b["slug"]) for b in bloki},
        ile_kart=len(db.workshops(conn)),
    )


@app.route("/panel/wzorce/<int:block_id>", methods=["GET", "POST"])
@login_required()
def panel_pattern_edit(block_id):
    """Edycja ORYGINAŁU wzorca zsynchronizowanego (sekcja 3, krok 4)."""
    conn = db.get_db()
    blok = conn.execute("SELECT * FROM blocks WHERE id = ?", (block_id,)).fetchone()
    if blok is None:
        abort(404)

    if request.method == "POST":
        tytul = (request.form.get("title") or "").strip()
        tresc = clean_html(request.form.get("content") or "")
        if not tytul:
            flash("Nazwa wzorca jest wymagana.", "error")
        else:
            conn.execute(
                "UPDATE blocks SET title = ?, content = ?, updated_at = ?"
                " WHERE id = ?",
                (tytul, tresc, now(), blok["id"]),
            )
            conn.commit()
            wystapienia = db.strony_bloku(conn, blok["slug"])
            flash(
                f"Zapisano oryginał „{tytul}”. Zmiana dotyczy wszystkich "
                f"wystąpień naraz: {', '.join(wystapienia) or 'brak wstawień'}.",
                "ok",
            )
            return redirect(url_for("panel_patterns"))

    return render_template(
        "panel/wzorce_form.html",
        aktywna="wzorce",
        blok=blok,
        strony=db.strony_bloku(conn, blok["slug"]),
        dozwolone_znaczniki=ALLOWED_TAGS_INFO,
    )


@app.route("/panel/wtyczki")
@login_required()
def panel_plugins():
    """Odpowiednik ekranu Wtyczki: co jest włączone i jaki daje skrót."""
    conn = db.get_db()
    return render_template(
        "panel/wtyczki.html",
        aktywna="wtyczki",
        wtyczki=WTYCZKI,
        skroty=SKROTY,
        katalog=db.page_by_slug(conn, "katalog-warsztatow"),
        testy=db.page_by_slug(conn, "testy-katalogu"),
        rekordy=wtyczka_kpu.dane(),
    )


# --------------------------------------------------------------------------
# Panel: reset danych
# --------------------------------------------------------------------------

@app.route("/panel/reset", methods=["POST"])
@login_required(ROLE_ADMIN_ONLY)
def panel_reset():
    conn = db.connect_direct()
    try:
        seed_module.seed(conn, force=True)
    finally:
        conn.close()
    flash("Przywrócono dane początkowe LAB01.", "ok")
    return redirect(url_for("panel"))


# --------------------------------------------------------------------------
# Start
# --------------------------------------------------------------------------

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)

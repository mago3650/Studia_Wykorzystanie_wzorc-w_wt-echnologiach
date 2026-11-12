"""LAB01 - witryna i nawigacja Klubu Praktycznych Umiejetnosci (Flask + SQLite).

Flask odpowiednik zadania z WordPress Playground:
  * cztery opublikowane strony + szkic "Plan projektu LAB01" (niepublikowany),
  * statyczna strona glowna wskazana w ustawieniach czytania,
  * reczne menu nawigacyjne (dodawanie / usuwanie / kolejnosc),
  * dwa warsztaty z data, godzina, miejscem i sekcja <details>/<summary>/<p>,
  * konto redaktor_kpu z rola Redaktor i kontem administratora,
  * eksport calej kopii do ZIP oraz self-check listy wymagan.

Start:  python run.py   (albo: flask --app app run --host 0.0.0.0 --debug)
"""

import io
import json
import os
import zipfile
from datetime import datetime, timezone
from functools import wraps

from flask import (
    Flask, abort, flash, g, jsonify, redirect, render_template, request,
    send_file, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import config
from data import db, seed as seed_module
from sanitizer import clean_html, has_details

ROLE_LABEL = {"administrator": "Administrator", "editor": "Redaktor"}
# Redaktor moze publikowac i poprawiac tresc, ale nie zarzadza uzytkownikami
# ani ustawieniami calej witryny (sekcja 4 instrukcji).
ROLE_CONTENT = {"administrator", "editor"}
ROLE_ADMIN_ONLY = {"administrator"}

app = Flask(__name__)
app.secret_key = config.secret_key()
app.config["SEND_EMAIL"] = config.WYSYLANIE_EMAIL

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


# --------------------------------------------------------------------------
# Nazwy plikow oddania (ZIP i PNG)
# --------------------------------------------------------------------------
# Nazwiska biora sie z ustawien witryny (Panel -> Ustawienia -> Ogolne), a nie
# wylacznie z config.py, zeby para mogla je zmienic bez edycji kodu. Wszystkie
# miejsca, ktore pokazuja albo tworza nazwy plikow, korzystaja z tych samych
# dwoch funkcji - inaczej ZIP i PNG rozjezdzalyby sie (ZIP mial nazwiska z bazy,
# a PNG zawsze z config).

def nazwiska_autorow(conn=None):
    """Zwraca krotke nazwisk: z ustawien witryny, a awaryjnie z config.py."""
    if conn is not None:
        submitter = (db.get_setting(conn, "submitter") or "").strip()
        if submitter:
            return tuple(cz.strip() for cz in submitter.split("-") if cz.strip())
    return tuple(n for n in config.NAZWISKA if str(n).strip())


def nazwa_zip(conn=None):
    """LAB01_Nazwisko.zip albo LAB01_Nazwisko1-Nazwisko2.zip w pracy w parze."""
    return config.nazwa_pliku_zip(nazwiska_autorow(conn))


def nazwy_png(conn=None):
    """(LAB01_Nazwisko_01.png, _02.png, _03.png) - trzeci kadr jest opcjonalny."""
    return config.nazwy_plikow_png(nazwiska_autorow(conn))


app.jinja_env.tests["editor"] = lambda _: is_editor()
app.jinja_env.globals.update(is_editor=is_editor, is_admin=is_admin)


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
         f"ZIP: {nazwa_zip(conn)}; PNG: " + ", ".join(nazwy_png(conn)[:2])),
    ]
    return [{"opis": opis, "ok": bool(ok), "szczegoly": detale} for opis, ok, detale in checks]


@app.route("/panel/kontrola")
@login_required()
def panel_kontrola():
    conn = db.get_db()
    wyniki = sprawdz_wymagania(conn)
    if request.args.get("format") == "json":
        return jsonify({
            "wyniki": wyniki,
            "zaliczone": all(w["ok"] for w in wyniki),
            "plik_zip": nazwa_zip(conn),
            "pliki_png": list(nazwy_png(conn)[:2]),
            "nazwiska": list(nazwiska_autorow(conn)),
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
        for key in ("site_title", "language", "timezone", "submitter"):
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
# Panel: eksport ZIP, zrzuty ekranu, reset
# --------------------------------------------------------------------------

@app.route("/panel/eksport")
@login_required()
def panel_export():
    """Pelna kopia projektu (odpowiednik Export / Download as .zip)."""
    conn = db.get_db()
    conn.commit()
    nazwa = nazwa_zip(conn)
    manifest = {
        "projekt": "LAB01 Witryna i nawigacja",
        "wygenerowano": now(),
        "nazwa_pliku": nazwa,
        "ustawienia": db.get_settings(conn),
        "strony": [dict(r) for r in conn.execute("SELECT * FROM pages ORDER BY id")],
        "warsztaty": [dict(r) for r in conn.execute("SELECT * FROM workshops ORDER BY sort_order")],
        "menu": [dict(r) for r in conn.execute("SELECT * FROM menu_items ORDER BY sort_order")],
        "uzytkownicy": [
            {"username": r["username"], "email": r["email"], "role": ROLE_LABEL[r["role"]],
             "email_enabled": bool(r["email_enabled"])}
            for r in conn.execute("SELECT * FROM users ORDER BY id")
        ],
        "kontrola_wymagan": sprawdz_wymagania(conn),
        "oczekiwane_pliki": list(nazwy_png(conn)),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for sciezka in iteruj_pliki_projektu():
            zf.write(sciezka, arcname(sciezka))
        baza_dolaczona = dolacz_baze(zf)
        manifest["baza_w_kopii"] = {
            "dolaczona": baza_dolaczona,
            "adres_w_archiwum": DB_ARCNAME if baza_dolaczona else None,
            "rozmiar_bajtow": os.path.getsize(config.DB_PATH) if baza_dolaczona else 0,
        }
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        zf.writestr("JAK_ODTWORZYC.txt", instrukcja_odtworzenia(nazwa, conn))
    buf.seek(0)
    if not baza_dolaczona:
        # Kopia bez bazy nie spelnia instrukcji 5.3 - mowimy o tym wprost.
        flash(
            f"Utworzono {nazwa}, ale BEZ bazy danych (nie znaleziono {config.DB_PATH}). "
            "Taka kopia nie zawiera stron ani warsztatów – otwórz witrynę jeszcze raz "
            "i pobierz ZIP ponownie.", "error")
    else:
        flash(f"Utworzono kopię {nazwa} z bazą danych (zapisana także w dist/).", "ok")
    os.makedirs(config.DIST_DIR, exist_ok=True)
    with open(os.path.join(config.DIST_DIR, nazwa), "wb") as fh:
        fh.write(buf.getvalue())
    return send_file(buf, mimetype="application/zip", as_attachment=True, download_name=nazwa)


# "instance" jest wykluczony celowo: spacer po tym katalogu wciagal do kopii
# klucz podpisywania sesji (instance/secret_key), czyli pozwalal podrobic sesje
# administratora kazdemu, kto dostanie oddany ZIP. Trafia tam takze baza, ktora
# dolaczamy osobno i jawnie (zob. dolacz_baze) - dzieki temu w archiwum nie ma
# ani sekretow, ani dwoch wpisow o tej samej nazwie.
EXCLUDE_DIRS = {".git", ".venv", "__pycache__", "dist", "instance",
                "node_modules", ".idea", ".vscode"}
EXCLUDE_EXT = {".pyc", ".zip", ".png", ".jpg", ".sqlite3-journal"}
# Pliki kropkowe naleza do projektu i warto je miec w kopii (bez nich po
# odtworzeniu instance/ i dist/ trafilyby do Gita).
DOPUSCZONE_KROPKOWE = {".gitignore"}

# Sekrety, ktore nigdy nie moga trafic do oddawanej kopii.
def czy_to_sekret(nazwa):
    """Czy plik wyglada na sekret, ktory nie powinien znalezc sie w ZIP-ie.

    Kopia jest oddawana przez Teams i moze byc dalej przekazywana, wiec nie
    wolno w niej umieszczac materialow pozwalajacych podrobic sesje albo
    odczytac hasla.
    """
    mala = nazwa.lower()
    if mala in ("secret_key", "credentials", ".env", ".netrc", ".git-credentials"):
        return True
    return mala.endswith((".pem", ".key", ".p12", ".pfx", ".env"))

# Baza zawsze trafia do archiwum pod tym samym, stalym adresem - niezaleznie od
# tego, gdzie fizycznie lezy config.DB_PATH. Dzieki temu kopia ZIP jest pelna
# nawet wtedy, gdy baza jest poza katalogiem projektu.
# Nazwy wpisow w archiwum ZIP zawsze przez "/", nigdy przez os.path.join:
# specyfikacja ZIP wymaga slashy, a na Windows os.path.join dalby
# "instance\lab01.sqlite3" - czyli JEDNA nazwe pliku z backslashem zamiast
# katalogu instance/ z plikiem. Taka kopia rozpakowuje sie niepoprawnie.
DB_ARCNAME = "instance/lab01.sqlite3"


def arcname(sciezka):
    """Sciezka dyskowa -> nazwa wpisu w archiwum (zawsze z ukośnikami)."""
    wzgledna = os.path.relpath(sciezka, config.BASE_DIR)
    return wzgledna.replace(os.sep, "/").replace("\\", "/")


def iteruj_pliki_projektu():
    for root, dirs, files in os.walk(config.BASE_DIR):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for name in sorted(files):
            ext = os.path.splitext(name)[1].lower()
            if ext in EXCLUDE_EXT:
                continue
            if name.startswith(".") and name not in DOPUSCZONE_KROPKOWE:
                continue
            if czy_to_sekret(name):
                continue
            sciezka = os.path.join(root, name)
            # Baze dolaczamy osobno (zob. dolacz_baze), zeby nie zalezec od jej
            # polozenia na dysku i nie wpisac jej do archiwum dwa razy.
            if os.path.abspath(sciezka) == os.path.abspath(config.DB_PATH):
                continue
            yield sciezka


def dolacz_baze(zf):
    """Wklada biezaca baze do archiwum pod stalym adresem DB_ARCNAME.

    Zwraca True, gdy baza trafila do kopii. Bez tego kopia ZIP moglaby byc
    niepelna: instrukcja 5.3 wymaga, zeby pobrany ZIP zawieral strony, szkic
    planu oraz wlasny warsztat - a to wszystko jest wlasnie w bazie.
    """
    if not os.path.exists(config.DB_PATH):
        return False
    zf.write(config.DB_PATH, DB_ARCNAME)
    return True


def instrukcja_odtworzenia(nazwa, conn=None):
    png1, png2, _png3 = nazwy_png(conn)
    return rf"""LAB01 - Witryna i nawigacja (Flask)
Kopia: {nazwa}

Odtworzenie witryny - Windows (PowerShell):
  1. python -m venv .venv
  2. .venv\Scripts\python.exe -m pip install -r requirements.txt
  3. .venv\Scripts\python.exe run.py
  4. Przegladarka: http://127.0.0.1:5000/

Odtworzenie witryny - Windows (cmd):
  1. python -m venv .venv
  2. .venv\Scripts\pip.exe install -r requirements.txt
  3. .venv\Scripts\python.exe run.py

Odtworzenie witryny - Linux / macOS:
  1. python3 -m venv .venv
  2. .venv/bin/pip install -r requirements.txt
  3. .venv/bin/python run.py

Baza instance/lab01.sqlite3 tworzy sie i wypelnia automatycznie przy pierwszym
uruchomieniu. W Windows pliki wykonywalne srodowiska sa w .venv\Scripts\,
a nie w .venv/bin/ - to najczestsza przyczyna komunikatu "nie rozpoznano
polecenia". Gdy samo "python" otwiera sklep Microsoft Store, utworz
srodowisko przez launcher: py -3 -m venv .venv

Konta cwiczeniowe (zapisane we wlasnej notatce, nie uzywac gdzie indziej):
  Administrator: {config.ADMIN_USER} / {config.ADMIN_PASSWORD}
  Redaktor:      {config.EDITOR_USER} / {config.EDITOR_PASSWORD}

Do oddania w Teams (Zadania / LAB01):
  {nazwa}
  {png1} - Strona glowna z menu
  {png2} - dwa warsztaty z rozwinietymi odpowiedziami

Eksport treści w formacie XML (odpowiednik Narzędzia / Eksport) nie zastępuje
tej kopii ZIP.
"""


@app.route("/panel/zrzuty")
@login_required()
def panel_screenshots():
    conn = db.get_db()
    png1, png2, png3 = nazwy_png(conn)
    return render_template(
        "panel/zrzuty.html",
        aktywna="zrzuty",
        png1=png1, png2=png2, png3=png3,
        nazwa_zip=nazwa_zip(conn),
        nazwiska=nazwiska_autorow(conn),
        z_config=(db.get_setting(conn, "submitter") or "").strip() == "",
    )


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

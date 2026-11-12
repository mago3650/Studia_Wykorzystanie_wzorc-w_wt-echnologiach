"""Testy regresyjne LAB01 - uruchamiane bez dodatkowych zaleznosci.

    .venv/bin/python -m unittest discover -s tests -v
    .venv/bin/python tests/test_lab01.py

Testy pracuja na wlasnej, izolowanej bazie w katalogu tymczasowym, wiec nie
nadpisuja instance/lab01.sqlite3 ani biezacej tresci witryny.
"""

import io
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import unittest
import zipfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import config  # noqa: E402

# Izolacja bazy MUSI nastapic przed importem aplikacji.
_TMP = tempfile.mkdtemp(prefix="lab01-testy-")
config.INSTANCE_DIR = _TMP
config.DB_PATH = os.path.join(_TMP, "test.sqlite3")

import app as application  # noqa: E402
from data import db, seed as seed_module  # noqa: E402
from sanitizer import clean_html, has_details  # noqa: E402

WYMAGANE_MENU = {"/", "/warsztaty", "/strona/o-klubie", "/strona/kontakt"}


class BazaTestu(unittest.TestCase):
    """Wspolne przygotowanie: swieza baza + zalogowany administrator."""

    def setUp(self):
        if os.path.exists(config.DB_PATH):
            os.remove(config.DB_PATH)
        conn = db.connect_direct()
        try:
            seed_module.seed(conn, force=True)
        finally:
            conn.close()
        self.app = application.app
        self.app.testing = True
        self.client = self.app.test_client()
        self.zaloguj(config.ADMIN_USER, config.ADMIN_PASSWORD)

    def tearDown(self):
        pass

    def zaloguj(self, login, haslo):
        r = self.client.post(
            "/panel/logowanie", data={"username": login, "password": haslo}
        )
        self.assertIn(r.status_code, (302, 200), "logowanie nie powiodlo sie")
        return self.client

    # --- pomocnicze ---------------------------------------------------------

    @staticmethod
    def normuj(tekst):
        """Zwija biale znaki do pojedynczej spacji.

        Tresc w data/seed.py jest lamana w kodzie dla czytelnosci, a HTML renderuje
        nowe linie jako spacje - porownujemy wiec tresc, nie uklad zrodel.
        """
        return re.sub(r"\s+", " ", tekst or "")

    def kontrola(self):
        return self.client.get("/panel/kontrola?format=json").get_json()

    def menu_state(self):
        conn = db.connect_direct()
        try:
            return [(r["label"], r["url"]) for r in db.menu(conn)]
        finally:
            conn.close()

    def menu_id(self, label):
        conn = db.connect_direct()
        try:
            row = conn.execute(
                "SELECT id FROM menu_items WHERE label = ?", (label,)
            ).fetchone()
            return row["id"] if row else None
        finally:
            conn.close()

    def page_id(self, slug):
        conn = db.connect_direct()
        try:
            row = conn.execute("SELECT id FROM pages WHERE slug = ?", (slug,)).fetchone()
            return row["id"] if row else None
        finally:
            conn.close()


class TestWitrynaPubliczna(BazaTestu):
    def test_cztery_strony_dostepne(self):
        for url in ("/", "/warsztaty", "/strona/o-klubie", "/strona/kontakt"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_szkic_planu_nieopublikowany(self):
        """Instrukcja 1.4: planu nie publikuje sie ani nie dodaje do menu."""
        self.assertEqual(self.client.get("/strona/plan-projektu-lab01").status_code, 404)
        self.assertNotIn("/strona/plan-projektu-lab01", [u for _, u in self.menu_state()])

    def test_kazdy_link_z_menu_dziala(self):
        """Instrukcja 3.5: klikniecie kazdej pozycji menu ma prowadzic do tresci."""
        html = self.client.get("/").get_data(as_text=True)
        linki = [
            href for href, _ in re.findall(r'<a href="([^"]+)"[^>]*>([^<]+)</a>', html)
            if not href.startswith("/static")
        ]
        self.assertTrue(linki, "menu nie wyrenderowalo zadnego linku")
        for href in linki:
            with self.subTest(href=href):
                self.assertEqual(self.client.get(href).status_code, 200)

    def test_menu_zawiera_cztery_wymagane_pozycje(self):
        self.assertTrue(WYMAGANE_MENU.issubset({u for _, u in self.menu_state()}))

    def test_zobacz_warsztaty_prowadzi_do_warsztatow(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('<a href="/warsztaty">Zobacz warsztaty</a>', html)

    def test_dwa_warsztaty_z_danymi_i_details(self):
        """Instrukcja 4.3: dwa opisy z kompletem danych i rozwijane odpowiedzi."""
        html = self.client.get("/warsztaty").get_data(as_text=True)
        self.assertEqual(html.count("<h2>"), 2, "oczekiwano dwoch warsztatow (H2)")
        self.assertEqual(html.count("<details>"), 2)
        self.assertEqual(html.count("<summary>"), 2)
        for slowo in ("Termin:", "Miejsce:", "Opis:"):
            self.assertIn(slowo, html)

    def test_rozwiniety_widok_do_zrzutu(self):
        r = self.client.get("/warsztaty?rozwiniety=1")
        self.assertEqual(r.status_code, 200)
        self.assertIn("el.open = true", r.get_data(as_text=True))

    def test_tresc_zgodna_z_tabela_instrukcji(self):
        """Tresc 1:1 z tabeli w instrukcji.

        Porownanie po normalizacji bialych znakow (zob. BazaTestu.normuj).
        """
        normuj = self.normuj
        glowna = normuj(self.client.get("/").get_data(as_text=True))
        self.assertIn("organizuje krótkie warsztaty dla studentów", glowna)
        self.assertIn("Tutaj można sprawdzić temat, termin i miejsce spotkania.", glowna)
        self.assertIn("Witryna jest projektem edukacyjnym.", glowna)

        kontakt = normuj(self.client.get("/strona/kontakt").get_data(as_text=True))
        self.assertIn("Adres kontaktowy:", kontakt)
        self.assertIn("klub@example.com", kontakt)
        self.assertIn("Adres jest fikcyjny i nie należy wysyłać na niego wiadomości.", kontakt)

        o_klubie = normuj(self.client.get("/strona/o-klubie").get_data(as_text=True))
        self.assertIn("pomaga studentom rozwijać umiejętności", o_klubie)
        self.assertIn("Spotkania są przeznaczone także dla osób początkujących.", o_klubie)

        warsztaty = normuj(self.client.get("/warsztaty").get_data(as_text=True))
        self.assertIn("Poniżej znajdują się warsztaty Klubu Praktycznych Umiejętności.", warsztaty)
        self.assertIn("Wydarzenia są fikcyjne i służą realizacji projektu na zajęciach.", warsztaty)

    def test_nazwa_witryny_z_polskimi_znakami(self):
        """Instrukcja 1.2: nazwa ma brzmieć dokładnie „Klub Praktycznych Umiejętności”.

        Regresja: config.NAZWA_WITRYNY miala kiedys forme bez znakow
        diakrytycznych, przez co tytul i naglowek roznily sie od tresci stron.
        """
        oczekiwana = "Klub Praktycznych Umiejętności"
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn(f"<title>Strona główna · {oczekiwana}</title>", html)
        self.assertIn(f'class="brand" href="/">{oczekiwana}</a>', html)
        self.assertNotIn("Umiejetnosci", html, "nazwa bez polskich znakow w witrynie")

        conn = db.connect_direct()
        try:
            nazwa = db.get_setting(conn, "site_title")
        finally:
            conn.close()
        self.assertEqual(nazwa, oczekiwana)

    def test_plan_zawiera_autorow_i_wlasna_potrzebe(self):
        """Instrukcja 1.4: autorow i jedna wlasna potrzebe odbiorcy dopisac samodzielnie."""
        conn = db.connect_direct()
        try:
            plan = db.page_by_slug(conn, "plan-projektu-lab01")
        finally:
            conn.close()
        self.assertIsNotNone(plan)
        self.assertEqual(plan["status"], "draft")
        tresc = self.normuj(plan["content"])
        for element in ("Autorzy:", "Cel:", "Odbiorca i potrzeba:",
                        "Droga użytkownika:", "Kryterium sprawdzalne:"):
            self.assertIn(element, tresc)
        self.assertIn("przy każdym warsztacie są data, godzina i miejsce", tresc)
        self.assertIn(config.WLASNA_POTRZEBA_ODBIORCY, tresc)
        self.assertNotIn("ze warsztat odbywa sie", tresc, "potrzeba odbiorcy bez polskich znakow")

    def test_nieznana_strona_404_z_menu(self):
        r = self.client.get("/strona/nie-ma-takiej")
        self.assertEqual(r.status_code, 404)


class TestRubrykaOceniania(BazaTestu):
    def test_wszystkie_kryteria_zaliczone(self):
        d = self.kontrola()
        self.assertTrue(d["zaliczone"], [w["opis"] for w in d["wyniki"] if not w["ok"]])
        self.assertEqual(len(d["wyniki"]), 10)

    def test_zepsuty_adres_menu_odrazu_widoczny(self):
        """Kontrola ma przestac zaliczac punkt, gdy adres prowadzi donikad."""
        self.client.post("/panel/nawigacja", data={
            "action": "edytuj", "item_id": str(self.menu_id("Kontakt")),
            "label": "Kontakt", "url": "/strona/nie-ma-takiej",
        })
        self.assertFalse(self.kontrola()["zaliczone"])


class TestRole(BazaTestu):
    def test_redaktor_ma_dostep_do_tresci(self):
        c = self.app.test_client()
        c.post("/panel/logowanie", data={
            "username": config.EDITOR_USER, "password": config.EDITOR_PASSWORD})
        for url in ("/panel", "/panel/strony", "/panel/warsztaty",
                    "/panel/nawigacja", "/panel/kontrola", "/panel/zrzuty",
                    "/panel/strony/dodaj", "/panel/warsztaty/dodaj"):
            with self.subTest(url=url):
                self.assertEqual(c.get(url).status_code, 200)

    def test_redaktor_bez_ustawien_i_uzytkownikow(self):
        """Instrukcja 4.4: redaktor nie zarzadza ustawieniami calej witryny."""
        c = self.app.test_client()
        c.post("/panel/logowanie", data={
            "username": config.EDITOR_USER, "password": config.EDITOR_PASSWORD})
        for url in ("/panel/ustawienia/ogolne", "/panel/ustawienia/czytanie",
                    "/panel/uzytkownicy", "/panel/uzytkownicy/dodaj"):
            with self.subTest(url=url):
                self.assertEqual(c.get(url, follow_redirects=False).status_code, 302)

    def test_panel_redaktora_ukrywa_sekcje_admina(self):
        c = self.app.test_client()
        c.post("/panel/logowanie", data={
            "username": config.EDITOR_USER, "password": config.EDITOR_PASSWORD})
        html = c.get("/panel").get_data(as_text=True)
        self.assertNotIn('href="/panel/ustawienia/ogolne"', html)
        self.assertNotIn('href="/panel/uzytkownicy"', html)
        self.assertIn("Redaktor może publikować", html)

    def test_admin_widzi_sekcje_admina(self):
        html = self.client.get("/panel").get_data(as_text=True)
        self.assertIn('href="/panel/ustawienia/ogolne"', html)
        self.assertIn('href="/panel/uzytkownicy"', html)

    def test_anonim_przekierowany_do_logowania(self):
        c = self.app.test_client()
        r = c.get("/panel", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertIn("/panel/logowanie", r.headers["Location"])
        self.assertEqual(c.get("/panel/eksport", follow_redirects=False).status_code, 302)

    def test_zle_haslo_odrzucone(self):
        c = self.app.test_client()
        r = c.post("/panel/logowanie", data={
            "username": config.EDITOR_USER, "password": "zle-haslo"},
            follow_redirects=True)
        self.assertIn("Nieprawidlowa nazwa", r.get_data(as_text=True))

    def test_konto_redaktora_istnieje_z_wlasciwa_rola(self):
        conn = db.connect_direct()
        try:
            u = conn.execute("SELECT * FROM users WHERE username = ?",
                             (config.EDITOR_USER,)).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(u)
        self.assertEqual(u["role"], "editor")
        self.assertEqual(u["email"], "redaktor@example.com")
        self.assertFalse(u["email_enabled"], "wysylanie e-mail ma byc wylaczone")


class TestUstawienia(BazaTestu):
    def test_statyczna_strona_glowna(self):
        r = self.client.get("/panel/ustawienia/czytanie")
        html = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("statyczną stronę", html)
        self.assertIn("pozostaje puste", html)

    def test_zmiana_strony_glownej(self):
        kontakt_id = self.page_id("kontakt")
        self.client.post("/panel/ustawienia/czytanie",
                         data={"front_page_id": str(kontakt_id)})
        conn = db.connect_direct()
        try:
            fp = db.front_page(conn)
        finally:
            conn.close()
        self.assertEqual(fp["title"], "Kontakt")

    def test_ogolne_nazwa_jezyk_strefa(self):
        """Instrukcja 1.2: nazwa, jezyk Polski, strefa Warszawa."""
        html = self.client.get("/panel/ustawienia/ogolne").get_data(as_text=True)
        self.assertIn(config.NAZWA_WITRYNY, html)
        self.assertIn("Polski", html)
        self.assertIn("Europe/Warsaw", html)

    def test_zapis_ustawien_ogolnych(self):
        self.client.post("/panel/ustawienia/ogolne", data={
            "site_title": "Klub Testowy", "language": "pl_PL",
            "timezone": "Europe/Warsaw", "submitter": "Kowalska-Nowak"})
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("Klub Testowy", html)


class TestStrony(BazaTestu):
    def test_duplikat_sluga_odrzucony(self):
        """Instrukcja 2.4: bez tworzenia drugiego egzemplarza strony."""
        r = self.client.post("/panel/strony/dodaj", data={
            "title": "Drugi kontakt", "slug": "kontakt",
            "content": "<p>x</p>", "status": "publish"}, follow_redirects=True)
        self.assertIn("już istnieje", r.get_data(as_text=True))

    def test_sanityzacja_tresci_przy_zapisie(self):
        self.client.post("/panel/strony/dodaj", data={
            "title": "Probe", "slug": "probe", "status": "publish",
            "content": '<p>OK</p><script>alert(1)</script><a href="javascript:x()">z</a>'})
        conn = db.connect_direct()
        try:
            tresc = db.page_by_slug(conn, "probe")["content"]
        finally:
            conn.close()
        self.assertNotIn("<script", tresc)
        self.assertNotIn("alert(1)", tresc)
        self.assertNotIn("javascript:", tresc)
        self.assertIn("<p>OK</p>", tresc)

    def test_usuniecie_strony_glownej_zablokowane(self):
        r = self.client.post(f"/panel/strony/{self.page_id('strona-glowna')}/usun",
                             follow_redirects=True)
        self.assertIn("Nie można usunąć strony ustawionej jako główna",
                      r.get_data(as_text=True))

    def test_usuniecie_strony_usuwa_pozycje_menu(self):
        self.client.post("/panel/strony/dodaj", data={
            "title": "Galeria", "slug": "galeria", "status": "publish",
            "content": "<p>Zdjecia.</p>", "add_to_menu": "1"})
        self.assertIn("/strona/galeria", {u for _, u in self.menu_state()})
        self.client.post(f"/panel/strony/{self.page_id('galeria')}/usun")
        self.assertNotIn("/strona/galeria", {u for _, u in self.menu_state()})
        self.assertEqual(self.client.get("/strona/galeria").status_code, 404)


class TestWarsztaty(BazaTestu):
    def formularz(self, **dodatkowe):
        dane = {
            "title": "Tabelka przegladu w arkuszu",
            "date_text": "2 grudnia 2026", "time_text": "godzina 17.00",
            "place": "sala 3",
            "description": "Porzadkowanie notatek z zajec w prostej tabeli.",
            "faq_html": '<details><summary>Co przygotowac</summary>'
                        '<p>Zabierz notatki.</p></details>',
        }
        dane.update(dodatkowe)
        return dane

    def test_dodanie_warsztatu(self):
        self.client.post("/panel/warsztaty/dodaj", data=self.formularz())
        html = self.client.get("/warsztaty").get_data(as_text=True)
        self.assertEqual(html.count("<h2>"), 3)
        self.assertIn("Tabelka przegladu", html)

    def test_brak_danych_odrzucony(self):
        """Kryterium: przy kazdym warsztacie sa data, godzina i miejsce."""
        r = self.client.post("/panel/warsztaty/dodaj",
                             data=self.formularz(date_text="", time_text="", place=""),
                             follow_redirects=True)
        txt = r.get_data(as_text=True)
        self.assertIn("Uzupełnij", txt)
        for slowo in ("data", "godzina", "miejsce"):
            self.assertIn(slowo, txt)
        self.assertEqual(self.client.get("/warsztaty").get_data(as_text=True).count("<h2>"), 2)

    def test_blok_html_bez_details_odrzucony(self):
        r = self.client.post("/panel/warsztaty/dodaj",
                             data=self.formularz(faq_html="<p>bez details</p>"),
                             follow_redirects=True)
        self.assertIn("details, summary i p", r.get_data(as_text=True))

    def test_wlasny_warsztat_jest_wieczorny(self):
        """Instrukcja 4.1: odbiorca moze przyjsc dopiero wieczorem."""
        conn = db.connect_direct()
        try:
            w = [dict(r) for r in db.workshops(conn)]
        finally:
            conn.close()
        self.assertGreaterEqual(len(w), 2)
        drugi = w[1]
        self.assertEqual(drugi["title"], "Plan tygodnia w kalendarzu internetowym")
        godzina = int(re.search(r"(\d{1,2})[.:](\d{2})", drugi["time_text"]).group(1))
        self.assertGreaterEqual(godzina, 16, "termin nie powinien byc rano")

    def test_usuniecie_warsztatu(self):
        self.client.post("/panel/warsztaty/dodaj", data=self.formularz())
        conn = db.connect_direct()
        try:
            ids = [r["id"] for r in conn.execute("SELECT id FROM workshops ORDER BY sort_order")]
        finally:
            conn.close()
        self.client.post(f"/panel/warsztaty/{ids[-1]}/usun")
        self.assertEqual(self.client.get("/warsztaty").get_data(as_text=True).count("<h2>"), 2)


class TestMenu(BazaTestu):
    def test_poprawa_adresu_docelowego_bez_usuwania(self):
        """Instrukcja 3.3/3.5: napis dobry, ale otwiera zla strone."""
        wid = self.menu_id("Warsztaty")
        self.client.post("/panel/nawigacja", data={
            "action": "edytuj", "item_id": str(wid),
            "label": "Warsztaty", "url": "/strona/kontakt"})
        self.assertIn(("Warsztaty", "/strona/kontakt"), self.menu_state())
        self.assertEqual(len(self.menu_state()), 4, "pozycja ma byc poprawiona, nie dodana")

    def test_ostrzezenie_gdy_adres_prowadzi_donikad(self):
        r = self.client.post("/panel/nawigacja", data={
            "action": "edytuj", "item_id": str(self.menu_id("Kontakt")),
            "label": "Kontakt", "url": "/strona/nie-ma-takiej"}, follow_redirects=True)
        self.assertIn("nie prowadzi do żadnej opublikowanej strony",
                      r.get_data(as_text=True))
        self.assertIn("nie prowadzi do opublikowanej strony",
                      self.client.get("/panel/nawigacja").get_data(as_text=True))

    def test_normalizacja_adresu_bez_ukosnika(self):
        self.client.post("/panel/nawigacja", data={
            "action": "dodaj", "label": "Probe", "url": "strona/o-klubie"})
        self.assertIn("/strona/o-klubie", [u for l, u in self.menu_state() if l == "Probe"])

    def test_puste_pola_odrzucone(self):
        r = self.client.post("/panel/nawigacja", data={
            "action": "edytuj", "item_id": "1", "label": "", "url": "/"},
            follow_redirects=True)
        self.assertIn("nie mogą być puste", r.get_data(as_text=True))

    def test_usuniecie_pozycji_nie_usuwa_strony(self):
        self.client.post("/panel/nawigacja", data={
            "action": "usun", "item_id": str(self.menu_id("Kontakt"))})
        self.assertNotIn("/strona/kontakt", {u for _, u in self.menu_state()})
        self.assertEqual(self.client.get("/strona/kontakt").status_code, 200)

    def test_przenoszenie_pozycji(self):
        przed = [l for l, _ in self.menu_state()]
        self.client.post("/panel/nawigacja", data={
            "action": "przenies", "item_id": str(self.menu_id("Kontakt")),
            "kierunek": "gora"})
        po = [l for l, _ in self.menu_state()]
        self.assertNotEqual(przed, po)
        self.assertEqual(sorted(przed), sorted(po), "kolejnosc sie zmienia, zbior nie")

    def test_formularz_edycji_poza_tabela(self):
        """<form> jako dziecko <tr> jest niepoprawny - przeglądarka by go wyniosla."""
        html = self.client.get(f"/panel/nawigacja?edytuj={self.menu_id('Kontakt')}"
                               ).get_data(as_text=True)
        self.assertRegex(html, r'<form method="post" id="form-edytuj"></form>\s*<table')
        self.assertNotRegex(html, r'<tr>\s*<form')
        self.assertGreaterEqual(html.count('form="form-edytuj"'), 4)

    def test_kolumna_prowadzi_do_pokazuje_tytul_strony(self):
        html = self.client.get("/panel/nawigacja").get_data(as_text=True)
        for tytul in ("Strona główna", "Warsztaty", "O klubie", "Kontakt"):
            self.assertIn(f'<span class="tag publikacja">{tytul}</span>', html)

    def test_auto_menu_z_opublikowanych_stron(self):
        self.client.post("/panel/nawigacja", data={"action": "usun",
                                                   "item_id": str(self.menu_id("Kontakt"))})
        self.client.post("/panel/nawigacja", data={"action": "auto"})
        self.assertTrue(WYMAGANE_MENU.issubset({u for _, u in self.menu_state()}))


class TestUzytkownicy(BazaTestu):
    def test_ponowne_utworzenie_redaktora_ostrzega(self):
        """Instrukcja 4.4: istniejace konto trzeba sprawdzic zamiast tworzyc ponownie."""
        r = self.client.post("/panel/uzytkownicy/dodaj", data={
            "username": config.EDITOR_USER, "email": "r@example.com",
            "password": "abc12345", "role": "editor"}, follow_redirects=True)
        self.assertIn("już istnieje", r.get_data(as_text=True))

    def test_utworzenie_konta_redaktora(self):
        r = self.client.post("/panel/uzytkownicy/dodaj", data={
            "username": "redaktor2_kpu", "email": "redaktor2@example.com",
            "password": "Kpu#Test2026!", "role": "editor"}, follow_redirects=True)
        self.assertIn("Utworzono konto redaktor2_kpu", r.get_data(as_text=True))
        conn = db.connect_direct()
        try:
            u = conn.execute("SELECT * FROM users WHERE username = 'redaktor2_kpu'").fetchone()
        finally:
            conn.close()
        self.assertEqual(u["role"], "editor")
        self.assertFalse(u["email_enabled"])

    def test_krotkie_haslo_odrzucone(self):
        r = self.client.post("/panel/uzytkownicy/dodaj", data={
            "username": "krotki_kpu", "email": "k@example.com",
            "password": "abc", "role": "editor"}, follow_redirects=True)
        self.assertIn("co najmniej 8 znaków", r.get_data(as_text=True))

    def test_checkbox_email_odzwierciedla_stan(self):
        """Poprawka: wyrażenie Jinja zwracalo pusty lancuch w obu galeziach."""
        conn = db.connect_direct()
        try:
            uid = conn.execute("SELECT id FROM users WHERE username = ?",
                               (config.EDITOR_USER,)).fetchone()["id"]
            conn.execute("UPDATE users SET email_enabled = 1 WHERE id = ?", (uid,))
            conn.commit()
        finally:
            conn.close()
        self.assertRegex(
            self.client.get(f"/panel/uzytkownicy/{uid}").get_data(as_text=True),
            r'name="email_enabled"[^>]*checked')
        conn = db.connect_direct()
        try:
            conn.execute("UPDATE users SET email_enabled = 0 WHERE id = ?", (uid,))
            conn.commit()
        finally:
            conn.close()
        self.assertNotRegex(
            self.client.get(f"/panel/uzytkownicy/{uid}").get_data(as_text=True),
            r'name="email_enabled"[^>]*checked')

    def test_ochrona_konta_administratora(self):
        conn = db.connect_direct()
        try:
            aid = conn.execute("SELECT id FROM users WHERE username = ?",
                               (config.ADMIN_USER,)).fetchone()["id"]
        finally:
            conn.close()
        r = self.client.post(f"/panel/uzytkownicy/{aid}", data={
            "email": config.ADMIN_EMAIL, "role": "editor"}, follow_redirects=True)
        self.assertIn("musi zachować rolę Administrator", r.get_data(as_text=True))


class TestSanityzator(unittest.TestCase):
    def test_biala_lista_znacznikow(self):
        wynik = clean_html("<p>OK</p><div>blok</div><iframe src='//x'></iframe>")
        self.assertEqual(wynik, "<p>OK</p>blok")

    def test_script_i_style_usuwane_z_trescia(self):
        wynik = clean_html("<p>A</p><script>alert(1)</script>"
                           "<style>body{color:red}</style><p>B</p>")
        self.assertEqual(wynik, "<p>A</p><p>B</p>")
        self.assertNotIn("alert", wynik)

    def test_svg_usuwane_z_trescia(self):
        self.assertEqual(clean_html('<svg onload="alert(1)"><circle r="5"/></svg><p>x</p>'),
                         "<p>x</p>")

    def test_niebezpieczne_hrefy_usuwane(self):
        wynik = clean_html('<a href="javascript:alert(1)">z</a><a href="/warsztaty">d</a>'
                           '<a href="mailto:klub@example.com">m</a>')
        self.assertNotIn("javascript:", wynik)
        self.assertIn('href="/warsztaty"', wynik)
        self.assertIn('href="mailto:klub@example.com"', wynik)

    def test_atrybuty_on_usuwane(self):
        self.assertNotIn("onclick", clean_html('<p onclick="x()">t</p>'))

    def test_komentarze_usuwane(self):
        self.assertEqual(clean_html("<!-- komentarz --><h2>T</h2>"), "<h2>T</h2>")

    def test_struktura_details_zachowana(self):
        blok = "<details><summary>Pytanie</summary><p>Odpowiedz</p></details>"
        self.assertEqual(clean_html(blok), blok)

    def test_has_details(self):
        self.assertTrue(has_details("<details><summary>a</summary><p>b</p></details>"))
        self.assertFalse(has_details("<details><p>b</p></details>"))
        self.assertFalse(has_details("<summary>a</summary><p>b</p>"))
        self.assertFalse(has_details(""))
        self.assertFalse(has_details(None))

    def test_details_bez_summary_rozwijane_do_tresci(self):
        self.assertNotIn("<details", clean_html("<details><p>x</p></details>"))


class TestEksportZip(BazaTestu):
    def pobierz(self):
        r = self.client.get("/panel/eksport")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, "application/zip")
        return r, zipfile.ZipFile(io.BytesIO(r.data))

    def test_nazwa_pliku(self):
        r, _ = self.pobierz()
        self.assertIn("LAB01_", r.headers["Content-Disposition"])
        self.assertIn(".zip", r.headers["Content-Disposition"])

    def test_zawartosc_kopii(self):
        _, z = self.pobierz()
        nazwy = z.namelist()
        for plik in ("app.py", "config.py", "sanitizer.py", "run.py", "README.md",
                     "requirements.txt", "templates/base.html",
                     "templates/warsztaty.html", "static/style.css",
                     "instance/lab01.sqlite3", "manifest.json", "JAK_ODTWORZYC.txt"):
            with self.subTest(plik=plik):
                self.assertIn(plik, nazwy)

    def test_manifest_opisuje_cala_witryne(self):
        _, z = self.pobierz()
        m = json.loads(z.read("manifest.json"))
        self.assertEqual(len(m["strony"]), 5)
        self.assertIn("plan-projektu-lab01", [s["slug"] for s in m["strony"]])
        self.assertEqual(len(m["warsztaty"]), 2)
        self.assertTrue(WYMAGANE_MENU.issubset({i["url"] for i in m["menu"]}))
        self.assertTrue(all(w["ok"] for w in m["kontrola_wymagan"]))
        self.assertIn({"username": config.EDITOR_USER, "email": "redaktor@example.com",
                       "role": "Redaktor", "email_enabled": False}, m["uzytkownicy"])

    def test_manifest_nie_zawiera_haszy_hasel(self):
        _, z = self.pobierz()
        for wpis in z.namelist():
            if wpis.endswith(".json"):
                self.assertNotIn("pbkdf2", z.read(wpis).decode("utf-8", "ignore"))
                self.assertNotIn("password_hash", z.read(wpis).decode("utf-8", "ignore"))

    def test_brak_srodowiska_i_artyfaktow_w_zip(self):
        _, z = self.pobierz()
        for nazwa in z.namelist():
            self.assertFalse(nazwa.startswith(".venv/"), nazwa)
            self.assertFalse(nazwa.startswith(".git/"), nazwa)
            self.assertFalse(nazwa.startswith("dist/"), nazwa)
            self.assertNotIn("__pycache__", nazwa)

    def test_baza_dolaczona_nawet_gdy_lezy_poza_katalogiem(self):
        """Regresja: kopia ZIP byla niepelna, gdy bazy nie znalazl spacer po katalogu.

        Testy celowo trzymaja baze w katalogu tymczasowym (poza BASE_DIR), czyli
        dokladnie tak, jak wyglada swieze srodowisko bez instance/ - stary kod
        wysylal wtedy ZIP bez bazy, a instrukcja 5.3 wymaga, zeby kopia zawierala
        strony, szkic planu i wlasny warsztat.
        """
        self.assertFalse(
            os.path.abspath(config.DB_PATH).startswith(
                os.path.abspath(config.BASE_DIR) + os.sep),
            "zalozenie testu: baza musi lezec poza katalogiem projektu")
        _, z = self.pobierz()
        self.assertIn(application.DB_ARCNAME, z.namelist())
        self.assertGreater(z.getinfo(application.DB_ARCNAME).file_size, 0)

    def test_baza_z_kopii_daje_sie_otworzyc_i_ma_cala_tresc(self):
        """Mocniejsze niz sama obecnosc pliku: baza z ZIP musi byc uzywalna."""
        _, z = self.pobierz()
        sciezka = os.path.join(_TMP, "baza_z_kopii.sqlite3")
        with open(sciezka, "wb") as fh:
            fh.write(z.read(application.DB_ARCNAME))
        conn = sqlite3.connect(sciezka)
        try:
            conn.row_factory = sqlite3.Row
            strony = conn.execute("SELECT * FROM pages").fetchall()
            self.assertEqual(len(strony), 5)
            self.assertIn("plan-projektu-lab01", [s["slug"] for s in strony])
            self.assertEqual(
                [s["status"] for s in strony if s["slug"] == "plan-projektu-lab01"], ["draft"])
            self.assertEqual(len(conn.execute("SELECT * FROM workshops").fetchall()), 2)
            self.assertTrue(
                WYMAGANE_MENU.issubset(
                    {r["url"] for r in conn.execute("SELECT * FROM menu_items")}))
            self.assertEqual(len(conn.execute("SELECT * FROM users").fetchall()), 2)
            self.assertEqual(
                conn.execute("SELECT value FROM settings WHERE key='site_title'"
                             ).fetchone()["value"],
                config.NAZWA_WITRYNY)
        finally:
            conn.close()
            os.remove(sciezka)

    def test_manifest_zglosi_baze(self):
        _, z = self.pobierz()
        m = json.loads(z.read("manifest.json"))
        self.assertIn("baza_w_kopii", m)
        self.assertTrue(m["baza_w_kopii"]["dolaczona"])
        self.assertEqual(m["baza_w_kopii"]["adres_w_archiwum"], application.DB_ARCNAME)
        self.assertGreater(m["baza_w_kopii"]["rozmiar_bajtow"], 0)

    def test_gitignore_jest_w_kopii(self):
        """Bez .gitignore po odtworzeniu instance/ i dist/ trafilyby do Gita."""
        _, z = self.pobierz()
        self.assertIn(".gitignore", z.namelist())
        self.assertIn("instance/", z.read(".gitignore").decode("utf-8"))

    def test_brak_duplikatu_bazy_w_archiwum(self):
        _, z = self.pobierz()
        bazy = [n for n in z.namelist() if n.endswith(".sqlite3")]
        self.assertEqual(bazy, [application.DB_ARCNAME])

    def test_klucz_sesji_nie_trafia_do_kopii(self):
        """Regresja bezpieczeństwa: instance/secret_key był w oddawanym ZIP-ie.

        To klucz podpisywania sesji Flaska - kto go ma, może podrobić ciasteczko
        sesji i wejść jako administrator_kpu bez hasła. Kopia jest oddawana przez
        Teams i może być przekazywana dalej, więc sekret nie ma prawa się w niej
        znaleźć.

        Znacznik jest losowany w trakcie testu (uuid), bo ZIP zawiera także kod
        źródłowy tego pliku - stały łańcuch trafiałby sam w siebie i test
        wykrywałby "wyciek" we własnym źródle.
        """
        import uuid
        znacznik = f"tajny-klucz-{uuid.uuid4().hex}"
        katalog = os.path.join(config.BASE_DIR, "instance")
        plik = os.path.join(katalog, "secret_key")
        os.makedirs(katalog, exist_ok=True)
        poprzednia = None
        if os.path.exists(plik):
            with open(plik, "r", encoding="utf-8") as fh:
                poprzednia = fh.read()
        with open(plik, "w", encoding="utf-8") as fh:
            fh.write(znacznik)
        try:
            _, z = self.pobierz()
            nazwy = z.namelist()
            self.assertNotIn("instance/secret_key", nazwy)
            self.assertFalse([n for n in nazwy if "secret_key" in n],
                             "klucz sesji wyciekł do kopii ZIP")
            for wpis in nazwy:
                self.assertNotIn(znacznik, z.read(wpis).decode("utf-8", "ignore"),
                                 f"zawartość klucza sesji znalezione w {wpis}")
            # baza nadal ma być obecna - wykluczenie instance/ nie może jej zabrać
            self.assertIn(application.DB_ARCNAME, nazwy)
        finally:
            if poprzednia is None:
                os.remove(plik)
            else:
                with open(plik, "w", encoding="utf-8") as fh:
                    fh.write(poprzednia)

    def test_filtr_sekretow(self):
        for nazwa in ("secret_key", ".env", "credentials", ".netrc",
                      "serwer.pem", "klucz.key", "cert.p12", "produkcyjna.env"):
            with self.subTest(nazwa=nazwa):
                self.assertTrue(application.czy_to_sekret(nazwa))
        for nazwa in ("app.py", "README.md", ".gitignore", "style.css",
                      "lab01.sqlite3", "klawiatura.py"):
            with self.subTest(nazwa=nazwa):
                self.assertFalse(application.czy_to_sekret(nazwa))

    def test_instance_wykluczony_ale_baza_dolaczona(self):
        """Wykluczenie katalogu instance/ nie może zgubić bazy."""
        self.assertIn("instance", application.EXCLUDE_DIRS)
        _, z = self.pobierz()
        nazwy = z.namelist()
        self.assertEqual([n for n in nazwy if n.startswith("instance/")],
                         [application.DB_ARCNAME])

    def test_nazwy_wpisow_zip_bez_backslashy(self):
        """Regresja Windows: specyfikacja ZIP wymaga "/", nie "\".

        Na Windows os.path.relpath zwraca "templates\\base.html", więc wpis
        nazywałby się dosłownie tak (jedna nazwa z backslashem) zamiast być
        plikiem w katalogu templates/. Rozpakowanie takiej kopii daje
        połamaną strukturę, a import z instrukcji 5.3 by nie zadziałał.
        """
        _, z = self.pobierz()
        for nazwa in z.namelist():
            self.assertNotIn("\\", nazwa, f"backslash w nazwie wpisu: {nazwa}")
            self.assertFalse(nazwa.startswith("/"), f"ścieżka absolutna: {nazwa}")
            self.assertNotRegex(nazwa, r"^[A-Za-z]:", f"ścieżka z dyskiem: {nazwa}")

    def test_db_arcname_uzywa_ukosnikow(self):
        """DB_ARCNAME nie może być z os.path.join - na Windows dałby backslash."""
        self.assertEqual(application.DB_ARCNAME, "instance/lab01.sqlite3")
        self.assertNotIn("\\", application.DB_ARCNAME)

    def test_arcname_normalizuje_windowsowe_separatory(self):
        oryginalny = os.path.relpath
        try:
            os.path.relpath = lambda p, b=None: "templates\\panel\\zrzuty.html"
            self.assertEqual(application.arcname("dowolna"),
                             "templates/panel/zrzuty.html")
        finally:
            os.path.relpath = oryginalny

    def test_instrukcja_odtworzenia_ma_sciezki_windows(self):
        """Plik JAK_ODTWORZYC.txt jedzie w oddawanym ZIP-ie - musi działać na Windows."""
        _, z = self.pobierz()
        txt = z.read("JAK_ODTWORZYC.txt").decode("utf-8")
        self.assertIn(".venv\\Scripts\\python.exe", txt)
        self.assertIn("Windows (PowerShell)", txt)
        self.assertIn(".venv/bin/python", txt)  # wariant linuksowy też zostaje
        self.assertNotIn(".venv/bin/pip install", txt.split("Linux / macOS")[0],
                         "sekcja windowsowa nie może podawać ścieżki .venv/bin/")

    def test_instrukcja_backslashe_sie_nie_gubia(self):
        """`.venv\\Scripts` w surowym f-stringu: backslash ma być jeden, nie dwa.

        Bez przedrostka r Python traktuje `\\S` i `\\p` jako niepoprawne
        sekwencje eskejpu - dziś tylko ostrzega, w przyszłej wersji języka
        będzie to błąd składni, a tekst instrukcji i tak by się zniekształcił.
        """
        _, z = self.pobierz()
        txt = z.read("JAK_ODTWORZYC.txt").decode("utf-8")
        self.assertNotIn("\\\\Scripts", txt, "podwójny backslash w ścieżce Windows")
        self.assertIn(r"py -3 -m venv .venv", txt,
                      "launcher `py` to obejście aliasu sklepu Microsoft Store")


class TestNazwyPlikowOddania(unittest.TestCase):
    def test_zip_jedno_nazwisko(self):
        self.assertEqual(config.nazwa_pliku_zip(("Kowalska",)), "LAB01_Kowalska.zip")

    def test_zip_para(self):
        """Instrukcja 5.4: w parze nazwy moga zawierac oba nazwiska."""
        self.assertEqual(config.nazwa_pliku_zip(("Kowalska", "Nowak")),
                         "LAB01_Kowalska-Nowak.zip")

    def test_zip_puste_dane(self):
        self.assertEqual(config.nazwa_pliku_zip(()), "LAB01_Nazwisko.zip")

    def test_png(self):
        png = config.nazwy_plikow_png(("Kowalska",))
        self.assertEqual(png[0], "LAB01_Kowalska_01.png")
        self.assertEqual(png[1], "LAB01_Kowalska_02.png")


class TestSpojnoscNazwPlikow(BazaTestu):
    """ZIP i PNG musza brac nazwiska z tego samego zrodla.

    Regresja: nazwa ZIP brala sie z ustawien witryny, a nazwy PNG zawsze
    z config.NAZWISKA - po zmianie autorow w panelu para dostawalaby
    "LAB01_Kowalska-Nowak.zip" przy jednoczesnej podpowiedzi, ze zrzuty
    maja sie nazywac "LAB01_Nazwisko_01.png".
    """

    def ustaw_autorow(self, submitter):
        self.client.post("/panel/ustawienia/ogolne", data={
            "site_title": config.NAZWA_WITRYNY, "language": "pl_PL",
            "timezone": "Europe/Warsaw", "submitter": submitter})

    def nazwa_zip_z_eksportu(self):
        r = self.client.get("/panel/eksport")
        self.assertEqual(r.status_code, 200)
        nazwa = r.headers["Content-Disposition"].split("filename=")[-1].strip('"')
        manifest = json.loads(zipfile.ZipFile(io.BytesIO(r.data)).read("manifest.json"))
        return nazwa, manifest

    def sprawdz_spojnosc(self, submitter, oczekiwany_czlon):
        self.ustaw_autorow(submitter)
        nazwa, manifest = self.nazwa_zip_z_eksportu()
        kontrola = self.client.get("/panel/kontrola?format=json").get_json()
        widok = self.client.get("/panel/zrzuty").get_data(as_text=True)

        oczekiwany_zip = f"LAB01_{oczekiwany_czlon}.zip"
        oczekiwane_png = [f"LAB01_{oczekiwany_czlon}_01.png",
                          f"LAB01_{oczekiwany_czlon}_02.png"]

        self.assertEqual(nazwa, oczekiwany_zip)
        self.assertEqual(manifest["nazwa_pliku"], oczekiwany_zip)
        self.assertEqual(kontrola["plik_zip"], oczekiwany_zip)
        self.assertEqual(manifest["oczekiwane_pliki"][:2], oczekiwane_png)
        self.assertEqual(kontrola["pliki_png"], oczekiwane_png)
        for png in oczekiwane_png:
            self.assertIn(png, widok, f"{png} brak w widoku /panel/zrzuty")
        return kontrola

    def test_placeholder(self):
        k = self.sprawdz_spojnosc("Nazwisko", "Nazwisko")
        self.assertEqual(k["nazwiska"], ["Nazwisko"])
        self.assertIn("Nazwisko nie jest jeszcze uzupełnione",
                      self.client.get("/panel/zrzuty").get_data(as_text=True))

    def test_jedno_nazwisko(self):
        k = self.sprawdz_spojnosc("Kowalska", "Kowalska")
        self.assertEqual(k["nazwiska"], ["Kowalska"])
        self.assertNotIn("Nazwisko nie jest jeszcze uzupełnione",
                         self.client.get("/panel/zrzuty").get_data(as_text=True))
        self.assertIn("Autorzy:", self.client.get("/panel/zrzuty").get_data(as_text=True))

    def test_para(self):
        """Instrukcja 5.4: w parze nazwy plikow zawieraja oba nazwiska."""
        k = self.sprawdz_spojnosc("Kowalska-Nowak", "Kowalska-Nowak")
        self.assertEqual(k["nazwiska"], ["Kowalska", "Nowak"])

    def test_autorzy_w_szkicu_planu_po_zmianie(self):
        """Szkic planu powstaje przy seedzie - nazwiska zmienia sie w config/panelu."""
        self.ustaw_autorow("Kowalska-Nowak")
        conn = db.connect_direct()
        try:
            plan = db.page_by_slug(conn, "plan-projektu-lab01")
        finally:
            conn.close()
        self.assertIn("Autorzy:", plan["content"])

    def test_podpis_w_planie_pelny_a_nazwy_plikow_same_nazwiska(self):
        """Plan ma imie i numer albumu, nazwy plikow tylko nazwisko.

        Pkt 1.1 wymaga, zeby szkic planu zawieral autorow, a instrukcja 5.4
        okresla nazwe kopii jako LAB01_<Nazwisko>.zip - numer albumu w nazwie
        pliku bylby odstepstwem od tego zapisu. Te dwie rzeczy sa wiec
        rozlaczne: AUTORZY_PLANU do planu, NAZWISKA do nazw plikow.
        """
        conn = db.connect_direct()
        try:
            conn.execute("UPDATE settings SET value = '' WHERE key = 'submitter'")
            conn.commit()
            plan = db.page_by_slug(conn, "plan-projektu-lab01")
        finally:
            conn.close()

        for autor in config.AUTORZY_PLANU:
            self.assertIn(autor, plan["content"],
                          "szkic planu nie zawiera podpisu z AUTORZY_PLANU")

        nazwy = (application.nazwa_zip(None),) + application.nazwy_png(None)
        numery = re.findall(r"\d{4,}", " ".join(config.AUTORZY_PLANU))
        self.assertTrue(numery, "test zaklada numer albumu w AUTORZY_PLANU")
        for nazwa in nazwy:
            for nazwisko in config.NAZWISKA:
                self.assertIn(nazwisko, nazwa)
            for numer in numery:
                self.assertNotIn(numer, nazwa,
                                 "numer albumu nie nalezy do nazwy pliku")

    def test_nazwiska_z_pustym_ustawieniem_biora_sie_z_config(self):
        """Gdy ustawienie submitter jest puste, obowiazuje config.NAZWISKA."""
        conn = db.connect_direct()
        try:
            conn.execute("UPDATE settings SET value = '' WHERE key = 'submitter'")
            conn.commit()
            self.assertEqual(application.nazwiska_autorow(conn),
                             tuple(n for n in config.NAZWISKA if str(n).strip()))
            self.assertEqual(application.nazwa_zip(conn),
                             config.nazwa_pliku_zip(config.NAZWISKA))
        finally:
            conn.close()

    def test_nazwiska_bez_polaczenia_z_baza(self):
        self.assertEqual(application.nazwiska_autorow(None),
                         tuple(n for n in config.NAZWISKA if str(n).strip()))


class TestCzystoscKompilacji(unittest.TestCase):
    """Kod nie może sypać ostrzeżeniami przy starcie.

    Student uruchamia `python run.py` na czystym komputerze i ostrzeżenie
    SyntaxWarning wygląda jak awaria projektu. Sprawdzamy wszystkie pliki
    źródłowe, a nie tylko app.py, bo niepoprawna sekwencja eskejpu to błąd
    składni w przyszłych wersjach Pythona.
    """

    PLIKI = ("app.py", "config.py", "run.py", "sanitizer.py",
             "data/db.py", "data/seed.py", "tests/test_lab01.py")

    def test_brak_ostrzezen_skladniowych(self):
        """Kompilacja z `-W error` w osobnym procesie.

        W procesie testów ostrzeżenie składni bywa tłumione przez rejestr
        ostrzeżeń zaimportowanych modułów, więc sprawdzamy tak, jak zobaczy
        to student: świeży interpreter, ostrzeżenia podniesione do błędów.
        """
        import subprocess

        for nazwa in self.PLIKI:
            sciezka = os.path.join(REPO_ROOT, *nazwa.split("/"))
            with self.subTest(plik=nazwa):
                self.assertTrue(os.path.exists(sciezka), f"brak pliku {nazwa}")
                wynik = subprocess.run(
                    [sys.executable, "-W", "error", "-m", "py_compile", sciezka],
                    capture_output=True, text=True,
                )
                self.assertEqual(
                    0, wynik.returncode,
                    f"{nazwa}: kompilacja z -W error nie powiodła się\n"
                    f"{wynik.stdout}{wynik.stderr}",
                )


def tearDownModule():
    shutil.rmtree(_TMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)

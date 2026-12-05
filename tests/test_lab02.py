"""Testy LAB02 - wzorce CSS i wlasna wtyczka.

Uruchamianie razem z calym zestawem:
    .venv/bin/python -m unittest discover -s tests -t .

Izolacja bazy pochodzi z tests.test_lab01 - import tego modulu ustawia
tymczasowy katalog PRZED importem aplikacji, wiec tutejsze testy nie tykaja
instance/lab01.sqlite3.
"""

import os
import re
import unittest

from tests.test_lab01 import REPO_ROOT, BazaTestu, _TMP

import config  # noqa: E402
import wtyczki  # noqa: E402
import wtyczki.kpuwarsztaty as kpu  # noqa: E402
from data import db  # noqa: E402

KARTA_ZNACZNIK = 'data-wzorzec="karta-warsztatu-lab02"'


def czytaj(sciezka):
    with open(os.path.join(REPO_ROOT, *sciezka.split("/")), encoding="utf-8") as fh:
        return fh.read()


def tytuly_kart(html):
    """Tytuly kart katalogu - czyli naglowki H2 wewnatrz <article>."""
    return re.findall(r"<article[^>]*>\s*<h2>(.*?)</h2>", html or "")


# --------------------------------------------------------------------------
# Wtyczka: dane, sortowanie, filtry (bez bazy i bez Flask)
# --------------------------------------------------------------------------

class TestWtyczkaKpu(unittest.TestCase):
    def test_wersja_podniesiona_do_1_1_0(self):
        """Sekcja 5, krok 2: po dopisaniu rekordu wersja rosnie z 1.0.0."""
        self.assertEqual(kpu.WERSJA, "1.1.0")

    def test_cztery_rekordy_w_tym_jeden_wlasny_rozszerzony(self):
        dane = kpu.dane()
        self.assertEqual(len(dane), 4, "oczekiwano trzech bazowych i jednego wlasnego")
        rozszerzone = [w for w in dane if w["poziom"] == "rozszerzony"]
        self.assertEqual(len(rozszerzone), 1)
        for pole in ("tytul", "data", "godzina", "miejsce", "opis", "poziom"):
            self.assertTrue(str(rozszerzone[0][pole]).strip(), f"puste pole {pole}")

    def test_wlasny_rekord_ma_wczesniejszy_termin(self):
        """Sekcja 5: dopisany na koncu danych, ale w katalogu pierwszy."""
        dane = kpu.dane()
        self.assertEqual(dane[-1]["poziom"], "rozszerzony",
                         "wlasny rekord jest dopisany na koncu listy danych")
        pierwszy = kpu.posortuj(dane)[0]
        self.assertEqual(pierwszy["poziom"], "rozszerzony")
        self.assertEqual(min(w["data"] for w in dane), pierwszy["data"])

    def test_sortowanie_po_terminie_potem_po_tytule(self):
        dane = kpu.dane()
        posortowane = kpu.posortuj(dane)
        klucze = [f"{w['data']} {w['godzina']}" for w in posortowane]
        self.assertEqual(klucze, sorted(klucze))
        # bez wlasnego rekordu kolejnosc bazowa to 18, 25 listopada i 2 grudnia
        bazowe = [w["data"] for w in posortowane if w["poziom"] == "podstawowy"]
        self.assertEqual(bazowe, ["2026-11-18", "2026-11-25", "2026-12-02"])

    def test_format_daty_i_godziny(self):
        """Sekcja 5, krok 1: data rok-miesiąc-dzien, godzina dwie cyfry."""
        for w in kpu.dane():
            self.assertRegex(w["data"], r"^\d{4}-\d{2}-\d{2}$", w["tytul"])
            self.assertRegex(w["godzina"], r"^\d{2}:\d{2}$", w["tytul"])

    def test_katalog_bez_atrybutu_pokazuje_wszystkie(self):
        self.assertEqual(tytuly_kart(kpu.katalog({})),
                         [w["tytul"] for w in kpu.posortuj(kpu.dane())])

    def test_filtr_podstawowy_daje_trzy_karty(self):
        self.assertEqual(len(tytuly_kart(kpu.katalog({"poziom": "podstawowy"}))), 3)

    def test_filtr_rozszerzony_daje_jedna_wlasna_karte(self):
        karty = tytuly_kart(kpu.katalog({"poziom": "rozszerzony"}))
        self.assertEqual(len(karty), 1)
        self.assertEqual(karty[0], [w for w in kpu.dane()
                                    if w["poziom"] == "rozszerzony"][0]["tytul"])

    def test_bledny_poziom_daje_komunikat(self):
        for zly in ("inny", "PODSTAWOWY", "", "podstawowy "):
            with self.subTest(poziom=zly):
                self.assertEqual(kpu.katalog({"poziom": zly}),
                                 "<p>Nieprawidłowy poziom warsztatów.</p>")

    def test_pusty_wynik_filtra_ma_wlasny_komunikat(self):
        """Gdyby zadny rekord nie pasowal, katalog nie moze byc pusty."""
        wynik = kpu.katalog({"poziom": "wszystkie"})
        self.assertIn("<article", wynik)

    def test_karta_ma_klase_i_pola(self):
        html = kpu.karta({"tytul": "T", "data": "2026-11-04", "godzina": "16:00",
                          "miejsce": "sala 14", "opis": "O", "poziom": "rozszerzony"})
        self.assertIn('class="kartawarsztatu"', html)
        for fragment in ("<h2>T</h2>", "Termin: 2026-11-04, godzina 16:00.",
                         "Miejsce: sala 14.", "Poziom: rozszerzony.",
                         "Czas trwania: 60 minut.", "Opis: O"):
            self.assertIn(fragment, html)

    def test_esc_html_nie_pozwala_na_znaczniki(self):
        """Odpowiednik esc_html(): wpisane znaki sa tekstem, nie HTML-em."""
        html = kpu.karta({"tytul": "<script>alert(1)</script>",
                          "data": "2026-11-04", "godzina": "16:00",
                          "miejsce": '<b class="x">sala</b>', "opis": "a & b",
                          "poziom": "rozszerzony"})
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn('<b class="x">', html)
        self.assertIn("a &amp; b", html)

    def test_apostrof_w_tytule_jest_escaped(self):
        html = kpu.karta({"tytul": "Praca z 'cytatem'", "data": "2026-11-04",
                          "godzina": "16:00", "miejsce": "sala 14", "opis": "O",
                          "poziom": "rozszerzony"})
        self.assertIn("Praca z &#x27;cytatem&#x27;", html)


# --------------------------------------------------------------------------
# Silnik skrotow
# --------------------------------------------------------------------------

class TestSilnikSkrotow(unittest.TestCase):
    def test_wtyczka_jest_zarejestrowana(self):
        self.assertIn("kpuwarsztaty", wtyczki.WTYCZKI)
        self.assertIn("kpu_warsztaty", wtyczki.SKROTY)

    def test_skrot_bez_atrybutu(self):
        self.assertEqual(len(tytuly_kart(wtyczki.do_shortcode("[kpu_warsztaty]"))), 4)

    def test_atrybut_w_podwojnych_i_pojedynczych_cudzyslowach(self):
        for zapis in ('[kpu_warsztaty poziom="podstawowy"]',
                      "[kpu_warsztaty poziom='podstawowy']"):
            with self.subTest(zapis=zapis):
                self.assertEqual(len(tytuly_kart(wtyczki.do_shortcode(zapis))), 3)

    def test_atrybut_bez_cudzyslowow(self):
        self.assertEqual(
            len(tytuly_kart(wtyczki.do_shortcode("[kpu_warsztaty poziom=podstawowy]"))),
            3)

    def test_skrot_wsrod_tekstu_i_w_akapicie(self):
        html = wtyczki.do_shortcode('<p>Przed [kpu_warsztaty poziom="inny"] po</p>')
        self.assertTrue(html.startswith("<p>Przed "))
        self.assertIn("Nieprawidłowy poziom warsztatów.", html)
        self.assertTrue(html.rstrip().endswith("po</p>"))

    def test_nieznany_skrot_zostaje_doslownie(self):
        self.assertEqual(wtyczki.do_shortcode("[czego_nie_ma]"), "[czego_nie_ma]")

    def test_tresc_bez_nawiasow_niezmieniona(self):
        self.assertEqual(wtyczki.do_shortcode("<p>zwykly tekst</p>"),
                         "<p>zwykly tekst</p>")

    def test_pusta_i_none_tresc(self):
        self.assertEqual(wtyczki.do_shortcode(""), "")
        self.assertEqual(wtyczki.do_shortcode(None), "")

    def test_shortcode_atts_uzupelnia_braki(self):
        self.assertEqual(wtyczki.shortcode_atts({"poziom": "wszystkie"}, {}),
                         {"poziom": "wszystkie"})
        self.assertEqual(
            wtyczki.shortcode_atts({"poziom": "wszystkie"}, {"poziom": "inny"}),
            {"poziom": "inny"})

    def test_wiele_skrotow_w_jednej_tresci(self):
        html = wtyczki.do_shortcode(
            '[kpu_warsztaty poziom="podstawowy"]'
            '[kpu_warsztaty poziom="rozszerzony"]')
        self.assertEqual(len(tytuly_kart(html)), 4)


# --------------------------------------------------------------------------
# Wzorce: niesynchronizowana karta i zsynchronizowany komunikat
# --------------------------------------------------------------------------

class TestWzorce(BazaTestu):
    def warsztaty_html(self):
        return self.client.get("/warsztaty").get_data(as_text=True)

    def test_karta_jest_jednym_wzorcem_uzytym_dwa_razy(self):
        szablon = czytaj("templates/_karta_warsztatu.html")
        self.assertIn("kartawarsztatu", szablon)
        self.assertEqual(self.warsztaty_html().count(KARTA_ZNACZNIK), 2)

    def test_dwie_karty_maja_niezalezna_tresc(self):
        """Sekcja 2, krok 3: zmiana drugiej nie moze zmienic pierwszej."""
        html = self.warsztaty_html()
        for tytul in ("Pierwszy plakat w edytorze graficznym",
                      "Plan tygodnia w kalendarzu internetowym"):
            self.assertIn(tytul, html)
        self.assertIn("18 listopada 2026", html)
        self.assertIn("25 listopada 2026", html)
        self.assertIn("sala 12", html)
        self.assertIn("sala 7", html)

    def test_zmiana_jednej_karty_nie_zmienia_drugiej(self):
        conn = db.connect_direct()
        try:
            drugi = conn.execute(
                "SELECT id FROM workshops ORDER BY sort_order DESC LIMIT 1").fetchone()
        finally:
            conn.close()
        self.client.post(f"/panel/warsztaty/{drugi['id']}", data={
            "title": "Zmieniony tytul drugiej karty",
            "date_text": "25 listopada 2026", "time_text": "godzina 18.30",
            "place": "sala 7", "description": "Nowy opis drugiej karty.",
            "faq_html": "<details><summary>S</summary><p>P</p></details>",
            "poziom": "podstawowy",
        })
        html = self.warsztaty_html()
        self.assertIn("Zmieniony tytul drugiej karty", html)
        self.assertIn("Pierwszy plakat w edytorze graficznym", html,
                      "pierwsza karta zmienila sie razem z druga")

    def test_karty_zachowuja_informacje_html(self):
        """Sekcja 2, krok 2: znaczniki details/summary/p zostaja w karcie."""
        html = self.warsztaty_html()
        self.assertEqual(html.count("<details>"), 2)
        self.assertEqual(html.count("<summary>"), 2)

    def test_poziom_widoczny_w_obu_kartach(self):
        """Sekcja 3, krok 5: do opisow obu kart dopisany poziom."""
        self.assertEqual(self.warsztaty_html().count("Poziom:"), 2)

    def test_regula_css_ma_cztery_deklaracje(self):
        css = czytaj("static/style.css")
        m = re.search(r"\.kartawarsztatu\s*\{([^}]*)\}", css)
        self.assertIsNotNone(m, "brak reguly .kartawarsztatu w style.css")
        for deklaracja, wartosc in (("border", "2px solid #000000"),
                                    ("padding", "24px"),
                                    ("background", "#f5f5f5"),
                                    ("margin-bottom", "24px")):
            with self.subTest(deklaracja=deklaracja):
                self.assertRegex(m.group(1),
                                 rf"{deklaracja}\s*:\s*{re.escape(wartosc)}")

    def test_ta_sama_klasa_w_kartach_recznych_i_z_wtyczki(self):
        """Sekcja 4, krok 3: karty katalogu korzystaja z tej samej klasy."""
        szablon = czytaj("templates/_karta_warsztatu.html")
        self.assertRegex(
            szablon, r'<section[^>]*class="[^"]*\bkartawarsztatu\b[^"]*"',
            "karta reczna nie ma klasy kartawarsztatu")
        self.assertIn('class="kartawarsztatu"', kpu.karta(kpu.dane()[0]))
        # i obie faktycznie trafiaja na swoje strony z ta sama klasa
        self.assertIn("kartawarsztatu", self.warsztaty_html())
        self.assertIn("kartawarsztatu",
                      self.client.get("/strona/katalog-warsztatow").get_data(as_text=True))

    def test_komunikat_jest_jeden_i_na_dwoch_stronach(self):
        conn = db.connect_direct()
        try:
            bloki = db.blocks(conn)
            self.assertEqual(len(bloki), 1)
            self.assertTrue(bloki[0]["synced"])
            wystapienia = db.strony_bloku(conn, bloki[0]["slug"])
        finally:
            conn.close()
        self.assertEqual(sorted(wystapienia), ["strona-glowna", "warsztaty"])
        for adres in ("/", "/warsztaty"):
            with self.subTest(strona=adres):
                html = self.client.get(adres).get_data(as_text=True)
                self.assertIn("Informacja organizacyjna", html)
                self.assertIn("Poziom każdego warsztatu podano w jego opisie", html)

    def test_poprawka_oryginalu_zmienia_oba_wystapienia(self):
        """Sekcja 3, krok 4: jedno miejsce edycji, dwie zaktualizowane strony."""
        conn = db.connect_direct()
        try:
            blok = db.blocks(conn)[0]
        finally:
            conn.close()
        nowe_zdanie = "Zapisy przyjmuje prowadzący do piątku."
        r = self.client.post(f"/panel/wzorce/{blok['id']}", data={
            "title": blok["title"],
            "content": f"<h2>Informacja organizacyjna</h2><p>{nowe_zdanie}</p>",
        }, follow_redirects=True)
        self.assertIn("wszystkich wystąpień", r.get_data(as_text=True))
        for adres in ("/", "/warsztaty"):
            with self.subTest(strona=adres):
                self.assertIn(nowe_zdanie,
                              self.client.get(adres).get_data(as_text=True))

    def test_komunikat_na_warsztatach_jest_poza_kartami(self):
        """Sekcja 3, krok 5: komunikat po ostatniej karcie, nie wewnatrz niej."""
        html = self.warsztaty_html()
        self.assertGreater(html.index("Informacja organizacyjna"),
                           html.rindex("</section>"))

    def test_komunikat_na_stronie_glownej_jest_na_koncu(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertGreater(html.index("Informacja organizacyjna"),
                           html.index("Katalog warsztatów"))


# --------------------------------------------------------------------------
# Katalog z wtyczki i szkic testow
# --------------------------------------------------------------------------

class TestKatalog(BazaTestu):
    def katalog_html(self):
        return self.client.get("/strona/katalog-warsztatow").get_data(as_text=True)

    def test_katalog_jest_opublikowany(self):
        self.assertEqual(self.client.get("/strona/katalog-warsztatow").status_code, 200)
        conn = db.connect_direct()
        try:
            strona = db.page_by_slug(conn, "katalog-warsztatow")
        finally:
            conn.close()
        self.assertEqual(strona["status"], "publish")

    def test_katalog_ma_wstep_i_cztery_karty(self):
        html = self.katalog_html()
        self.assertIn("Katalog generowany przez wtyczkę", html)
        self.assertIn("uporządkowane według terminu", html)
        self.assertEqual(len(tytuly_kart(html)), 4)

    def test_surowy_zapis_skrotu_nie_wycieka_na_strone(self):
        self.assertNotIn("[kpu_warsztaty", self.katalog_html())

    def test_kolejnosc_kart_w_katalogu(self):
        """Sekcja 4, krok 3 i sekcja 5: wlasna karta pierwsza."""
        self.assertEqual(tytuly_kart(self.katalog_html()), [
            "Kopia zapasowa projektu na dwóch komputerach",
            "Pierwszy plakat w edytorze graficznym",
            "Plan tygodnia w kalendarzu internetowym",
            "Porządek w plikach projektu",
        ])

    def test_odnosnik_do_katalogu_na_stronie_glownej(self):
        """Sekcja 4, krok 4: akapit pod istniejącym „Zobacz warsztaty”."""
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('<a href="/strona/katalog-warsztatow">Katalog warsztatów</a>', html)
        self.assertLess(html.index('Zobacz warsztaty</a>'),
                        html.index('Katalog warsztatów</a>'))

    def test_dawny_odnosnik_do_warsztatow_zostal(self):
        self.assertIn('<a href="/warsztaty">Zobacz warsztaty</a>',
                      self.client.get("/").get_data(as_text=True))

    def test_katalog_nie_jest_w_menu(self):
        """Menu ma zostac czteroelementowe z LAB01."""
        self.assertEqual(len(self.menu_state()), 4)
        self.assertNotIn("/strona/katalog-warsztatow",
                         [u for _, u in self.menu_state()])

    def test_wtyczka_nie_nadpisuje_recznych_kart(self):
        """Sekcja 4: zmiana danych wtyczki nie przenosi sie do recznych blokow."""
        html = self.client.get("/warsztaty").get_data(as_text=True)
        self.assertEqual(html.count(KARTA_ZNACZNIK), 2)
        self.assertIn("18 listopada 2026", html)
        self.assertNotIn("Porządek w plikach projektu", html,
                         "rekord wtyczki pojawil sie wsrod recznych kart")

    def test_szkic_testow_nie_jest_opublikowany(self):
        conn = db.connect_direct()
        try:
            strona = db.page_by_slug(conn, "testy-katalogu")
        finally:
            conn.close()
        self.assertEqual(strona["status"], "draft")
        self.assertEqual(self.client.get("/strona/testy-katalogu").status_code, 404)
        self.assertNotIn("/strona/testy-katalogu", [u for _, u in self.menu_state()])

    def test_podglad_szkicu_pokazuje_trzy_wyniki_filtrow(self):
        """Sekcja 5, krok 3: szkic oglada sie przez podglad, nie publicznie."""
        html = self.client.get("/panel/podglad/testy-katalogu").get_data(as_text=True)
        for naglowek in ("Podstawowy", "Rozszerzony", "Nieprawidłowy poziom"):
            self.assertIn(f"<h2>{naglowek}</h2>", html)
        self.assertNotIn("[kpu_warsztaty", html)
        self.assertIn("Nieprawidłowy poziom warsztatów.", html)
        self.assertEqual(len(tytuly_kart(html)), 4)

    def test_anonim_nie_zobaczy_podgladu_szkicu(self):
        c = self.app.test_client()
        r = c.get("/panel/podglad/testy-katalogu", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertIn("/panel/logowanie", r.headers["Location"])


# --------------------------------------------------------------------------
# Rubryka LAB02
# --------------------------------------------------------------------------

class TestRubrykaLab02(BazaTestu):
    def pozycje(self):
        return [w for w in self.kontrola()["wyniki"] if w["lab"] == "LAB02"]

    def pozycja(self, fragment):
        for w in self.pozycje():
            if fragment in w["opis"]:
                return w
        raise AssertionError(f"brak kryterium zawierajacego {fragment!r}")

    def test_siedem_kryteriow_lab02(self):
        self.assertEqual(len(self.pozycje()), 7)

    def test_wszystkie_kryteria_lab02_zaliczone(self):
        for w in self.pozycje():
            with self.subTest(kryterium=w["opis"][:40]):
                self.assertTrue(w["ok"], w["szczegoly"])

    def test_lab01_nadal_w_calosci_zaliczone(self):
        d = self.kontrola()
        self.assertTrue(d["lab01"]["zaliczone"], "LAB02 popsulo rubryke LAB01")

    def test_nazwy_plikow_lab02(self):
        d = self.kontrola()["lab02"]
        self.assertEqual(d["plik_zip"], "LAB02_Gospodarczyk.zip")
        self.assertEqual(d["pliki_png"], ["01_wzorce.png", "02_katalog.png"])
        self.assertEqual(d["wtyczki"][0]["wersja"], "1.1.0")

    def test_wylaczona_wtyczka_odrazu_widoczna_w_rubryce(self):
        """Kontrola ma przestac zaliczac punkt, gdy wtyczka nie dziala."""
        zapamietany = wtyczki.SKROTY.pop("kpu_warsztaty")
        try:
            self.assertFalse(self.pozycja("Aktywna wtyczka")["ok"])
        finally:
            wtyczki.SKROTY["kpu_warsztaty"] = zapamietany
        self.assertTrue(self.pozycja("Aktywna wtyczka")["ok"])

    def test_usuniecie_komunikatu_odrazu_widoczne(self):
        conn = db.connect_direct()
        try:
            conn.execute("DELETE FROM block_placements WHERE page_slug = 'warsztaty'")
            conn.commit()
        finally:
            conn.close()
        self.assertFalse(self.pozycja("synchronizowany komunikat")["ok"])

    def test_brak_reguly_css_odrazu_widoczny(self):
        """Gdyby reguła zniknęła, rubryka musi to pokazac."""
        sciezka = os.path.join(REPO_ROOT, "static", "style.css")
        oryginal = czytaj("static/style.css")
        try:
            with open(sciezka, "w", encoding="utf-8") as fh:
                fh.write(oryginal.replace(".kartawarsztatu {", ".kartax {"))
            self.assertFalse(self.pozycja("Klasa kartawarsztatu")["ok"])
        finally:
            with open(sciezka, "w", encoding="utf-8") as fh:
                fh.write(oryginal)
        self.assertTrue(self.pozycja("Klasa kartawarsztatu")["ok"])

    def test_czwarty_rekord_widoczny_w_rubryce(self):
        self.assertTrue(self.pozycja("czwarty rekord")["ok"])
        self.assertIn("Kopia zapasowa", self.pozycja("czwarty rekord")["szczegoly"])


def tearDownModule():
    import shutil
    shutil.rmtree(_TMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)

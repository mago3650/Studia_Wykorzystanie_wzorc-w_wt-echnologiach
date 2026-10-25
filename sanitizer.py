"""Biala lista znacznikow HTML uzywanych w tresci stron.

Odpowiednik bloku "Wlasny HTML" z WordPressa: autor moze wstawic znaczniki
(akapit, naglowek H2, odnośnik, <details>/<summary>), ale wszystko spoza listy
(skrypt, styl, iframe, atrybuty on*) jest usuwane przy zapisie.
"""

from html.parser import HTMLParser

ALLOWED_TAGS = {
    "p", "br", "hr",
    "h2", "h3", "h4",
    "strong", "b", "em", "i", "u", "s", "code", "mark", "small", "span",
    "ul", "ol", "li",
    "a",
    "details", "summary",
    "table", "thead", "tbody", "tr", "th", "td",
    "figure", "figcaption", "blockquote",
}

VOID_TAGS = {"br", "hr", "img"}

ALLOWED_ATTRS = {
    "a": {"href", "title", "rel", "target"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan"},
    "ol": {"start"},
}

BLOCK_ATTRS = {"style", "class", "id"} | {f"on{ev}" for ev in (
    "click", "error", "load", "mouseover", "submit", "focus", "blur", "change",
)}

# Znaczniki, ktorych cala tresc trzeba usunac (nie tylko same znaczniki):
# skrypt i styl zawieraja kod, a nie tekst widoczny dla czytelnika.
DROP_CONTENT_TAGS = {"script", "style", "noscript", "template", "svg", "math"}

SAFE_SCHEMES = ("http://", "https://", "mailto:", "/", "#", "?")


class _Cleaner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._pomijany = None   # nazwa znacznika, ktorego tresc wlasnie gubimy

    def handle_starttag(self, tag, attrs):
        if tag in DROP_CONTENT_TAGS:
            self._pomijany = tag
            return
        if tag not in ALLOWED_TAGS:
            return
        allowed = ALLOWED_ATTRS.get(tag, set())
        clean = []
        for name, value in attrs:
            name = name.lower()
            if name in BLOCK_ATTRS or name.startswith("on"):
                continue
            if name not in allowed:
                continue
            if name == "href":
                value = (value or "").strip()
                low = value.lower().replace(" ", "")
                if not low.startswith(SAFE_SCHEMES):
                    continue
            clean.append(f' {name}="{_escape_attr(value or "")}"')
        if tag in VOID_TAGS:
            self.parts.append(f"<{tag}{''.join(clean)}>")
        else:
            self.parts.append(f"<{tag}{''.join(clean)}>")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if self._pomijany == tag:
            self._pomijany = None
            return
        if self._pomijany is not None:
            return
        if tag in ALLOWED_TAGS and tag not in VOID_TAGS:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        if self._pomijany is not None:
            return          # tresc <script>/<style> znika razem ze znacznikiem
        self.parts.append(data)

    def handle_comment(self, data):
        pass                # komentarze HTML nie sa trescia strony


def _escape_attr(value):
    return (
        value.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def clean_html(text):
    """Zwraca tresc zawierajaca wylacznie znaczniki z bialej listy."""
    if not text:
        return ""
    cleaner = _Cleaner()
    cleaner.feed(text)
    cleaner.close()
    result = "".join(cleaner.parts)
    # <details> bez <summary> nie ma sensu - zostawiamy sama tresc.
    if "<details" in result and "<summary" not in result:
        result = result.replace("<details>", "").replace("</details>", "")
    return result.strip()


def has_details(text):
    """Sprawdza, czy blok zawiera wymagana strukture details/summary/p."""
    t = (text or "").lower()
    return "<details" in t and "<summary" in t and "<p" in t

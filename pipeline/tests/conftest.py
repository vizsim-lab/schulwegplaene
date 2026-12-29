"""Nachgestellte Webseiten statt Netz, für die Tests der Suche."""

import pytest

from schulwegplaene import abruf

HTML = {"Content-Type": "text/html; charset=utf-8"}


class Antwort:
    def __init__(self, inhalt, url, kopf=HTML):
        self.url, self.headers, self._content = url, kopf, inhalt.encode()

    @property
    def content(self):
        return self._content

    def iter_content(self, n):
        yield self._content

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


@pytest.fixture
def netz(monkeypatch):
    """netz(robots, {Adresse: HTML}) -> Liste der geholten Adressen"""

    def f(robots, seiten):
        geholt = []

        def hole(url, **k):
            abruf.pruefe(url)
            geholt.append(url)
            if url not in seiten:
                raise abruf.requests.HTTPError(f"404 {url}")
            return Antwort(seiten[url], url)

        monkeypatch.setattr(abruf, "_TEXTE", {})
        monkeypatch.setattr(abruf, "_REGELN", {})
        monkeypatch.setattr(abruf, "_WEITERE", list(abruf.KENNUNGEN_CLAUDE))
        monkeypatch.setattr(abruf, "_robots_text", lambda basis: (200, robots))
        monkeypatch.setattr(abruf, "hole", hole)
        # nur die nachgestellten Webseiten antworten
        da = {abruf._basis(u) for u in seiten}
        monkeypatch.setattr(abruf, "klopfe", lambda url: "" if abruf._basis(url) in da
                            else "ConnectionError: Name or service not known")
        return geholt

    return f

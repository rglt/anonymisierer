"""Word-Dateien (.docx) lesen, anonymisieren und zurückübersetzen, ohne das Layout anzufassen.

Eine .docx ist ein ZIP mit XML-Dateien. Hier wird nur der Text in den vorhandenen XML-Knoten ausgetauscht;
Formatvorlagen, Tabellen, Bilder und Seitenaufbau bleiben, wie sie sind.

Namen stehen in Word an mehr Stellen als auf der Seite: in Kopfzeilen, Fußnoten, Kommentaren, gelöschtem Text
(Änderungsverfolgung), Linkzielen, Bildbeschreibungen, Diagrammen und Dateieigenschaften. Alle diese Stellen
werden mitbehandelt. Was sich nicht prüfen lässt (Bilder, eingebettete Dateien), steht in den Hinweisen.
"""
import io, re, zipfile
from urllib.parse import quote, unquote

from lxml import etree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
W15 = "{http://schemas.microsoft.com/office/word/2012/wordml}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
CT = "{http://schemas.openxmlformats.org/package/2006/content-types}"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

FORMAT = {"rFonts", "pStyle", "rStyle", "tblStyle", "latin", "ea", "cs", "sym", "lang", "font", "style"}  # Namen von Schriften und Vorlagen
MAX_ENTPACKT = 400_000_000
UNSICHTBAR = "\u00ad\u200b\u200c\u200d\u2060\ufeff"  # weiches Trennzeichen usw.: würden Namen zerteilen
GLEICHWERTIG = str.maketrans({**{c: " " for c in "\u00a0\u202f\u2007\u2009"}, "\u2011": "-"})  # geschützte Leer- und Trennzeichen
# Beschreibende Attribute, in denen Klartext stehen kann: (Element, Attribut)
TEXTATTRIBUTE = [("docPr", "descr"), ("docPr", "title"), ("cNvPr", "descr"), ("cNvPr", "title"), ("listItem", W + "displayText"),
                 ("listItem", W + "value"), ("alias", W + "val"), ("tag", W + "val"), ("default", W + "val"), ("listEntry", W + "val"),
                 ("helpText", W + "val"), ("statusText", W + "val"), ("tblCaption", W + "val"), ("tblDescription", W + "val"),
                 ("shape", "alt"), ("shape", "title"), ("textpath", "string"), ("hyperlink", W + "tooltip"),
                 ("hyperlink", W + "docLocation"), ("hlinkClick", "tooltip")]


VERWEISARTEN = {"header": "header+xml", "footer": "footer+xml", "footnotes": "footnotes+xml", "endnotes": "endnotes+xml",
                "comments": "wordprocessingml.comments+xml", "glossaryDocument": "document.glossary+xml"}
# Elemente, die weitere Absätze enthalten (Inhaltssteuerelemente, Änderungsverfolgung, Kommentare, Bausteine)
BEHAELTER = {W + n for n in ("sdt", "sdtContent", "customXml", "smartTag", "ins", "del", "moveTo", "moveFrom", "comment",
                             "docParts", "docPart", "docPartBody")} | {MC + "AlternateContent", MC + "Choice"}


class _Halter:
    """Eine Stelle im XML, die Text enthält (Knoten oder Attribut)."""

    def __init__(self, element, attribut=None, link=False):
        self.element, self.attribut, self.link = element, attribut, link

    def lesen(self):
        wert = self.element.text if self.attribut is None else self.element.get(self.attribut)
        return (unquote(wert) if self.link else wert) or ""

    def schreiben(self, wert):
        if self.link:
            wert = quote(wert, safe="/:?#[]@!$&'()*+,;=-._~")
        if self.attribut is not None:
            self.element.set(self.attribut, wert)
            return
        self.element.text = wert
        if self.element.tag.startswith(W) and wert != wert.strip():
            self.element.set(XML_SPACE, "preserve")


class _Sammler:
    """Baut aus vielen Haltern einen fortlaufenden Text und merkt sich, welches Zeichen woher stammt."""

    def __init__(self, belegt=None):
        self.teile, self.laenge, self.stuecke, self.trenner = [], 0, [], []
        self.belegt = {} if belegt is None else belegt  # jede Stelle gehört nur zu einem Sammler

    def fest(self, text):
        """Trennzeichen, das nur zur Orientierung dient und im Dokument nicht als Text steht."""
        self.trenner += range(self.laenge, self.laenge + len(text))
        self.teile.append(text)
        self.laenge += len(text)

    def halter(self, h):
        if (h.element, h.attribut) in self.belegt:
            return
        self.belegt[h.element, h.attribut] = True
        wert, a = h.lesen(), 0
        for stueck in re.split(f"([{UNSICHTBAR}]+)", wert):
            if stueck and stueck[0] not in UNSICHTBAR:
                self.stuecke.append((self.laenge, self.laenge + len(stueck), h, a))
                self.teile.append(re.sub(r"[\r\n\t]", " ", stueck.translate(GLEICHWERTIG)))
                self.laenge += len(stueck)
            a += len(stueck)

    def text(self):
        return "".join(self.teile)

    def ersetzen(self, stellen):
        """stellen: überschneidungsfreie (Anfang, Ende, neuer Text), nach Anfang sortiert."""
        aenderungen, i = {}, 0
        for a, e, neu in stellen:
            while i < len(self.stuecke) and self.stuecke[i][1] <= a:
                i += 1
            je_halter, k = [], i
            while k < len(self.stuecke) and self.stuecke[k][0] < e:
                von, bis, h, ab = self.stuecke[k]
                x, y = ab + max(a, von) - von, ab + min(e, bis) - von
                if je_halter and je_halter[-1][0] is h:
                    je_halter[-1][2] = y
                else:
                    je_halter.append([h, x, y])
                k += 1
            for n, (h, x, y) in enumerate(je_halter):  # neuer Text in den ersten Knoten, Rest des Namens weg
                aenderungen.setdefault(id(h), (h, []))[1].append((x, y, neu if n == 0 else ""))
        for h, liste in aenderungen.values():
            wert = h.lesen()
            for x, y, neu in sorted(liste, key=lambda t: t[0], reverse=True):
                wert = wert[:x] + neu + wert[y:]
            h.schreiben(wert)


def _lokal(element):
    return element.tag.rpartition("}")[2] if isinstance(element.tag, str) else ""


class WordDatei:
    """Eine geöffnete .docx. text = sichtbarer Text, rest = alles, was man auf der Seite nicht direkt sieht."""

    def __init__(self, data):
        if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            raise ValueError("Die Word-Datei ist mit einem Kennwort geschützt oder im alten .doc-Format. "
                             "Bitte in Word öffnen und ohne Kennwort als .docx speichern.")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if sum(i.file_size for i in z.infolist()) > MAX_ENTPACKT:
                    raise ValueError("Die Word-Datei ist zu groß.")
                self.eintraege = [(i.filename, z.read(i)) for i in z.infolist() if not i.is_dir()]
        except (zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError):
            raise ValueError("Die Datei ist keine lesbare Word-Datei (.docx).")
        self.xml, self.hinweise = {}, []
        typen = self._teil("[Content_Types].xml")
        if typen is None:
            raise ValueError("Die Datei ist keine lesbare Word-Datei (.docx).")
        self.typen = {o.get("PartName", "").lstrip("/"): o.get("ContentType", "") for o in typen.iter(CT + "Override")}
        self.haupt = next((z for art, z in self._verweise("_rels/.rels", "") if art == "officeDocument"), "")
        if self._teil(self.haupt) is None:
            raise ValueError("Die Datei ist keine lesbare Word-Datei (.docx).")
        for art, ziel in self._verweise(_rels_name(self.haupt), self.haupt):  # manche Programme geben die Art nur im Verweis an
            if art in VERWEISARTEN:
                self.typen.setdefault(ziel, VERWEISARTEN[art])
        if not self._teil(self.haupt).tag.startswith(W):
            raise ValueError("Dieses besondere Word-Format (Strict Open XML) wird nicht unterstützt. "
                             "Bitte in Word als normales „Word-Dokument (*.docx)“ speichern.")
        self._sammeln()

    # ---- Teile des ZIP
    def _teil(self, name):
        if name not in self.xml:
            daten = next((d for n, d in self.eintraege if n == name), None)
            if daten is None:
                return None
            try:
                self.xml[name] = etree.fromstring(daten, etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True))
            except etree.XMLSyntaxError:
                raise ValueError("Die Word-Datei ist beschädigt.")
            if self.xml[name].getroottree().docinfo.internalDTD is not None:  # kommt in echten Word-Dateien nicht vor
                raise ValueError("Die Word-Datei enthält unzulässige Bestandteile und wird nicht geöffnet.")
        return self.xml[name]

    def _verweise(self, rels, von):
        wurzel = self._teil(rels)
        for rel in wurzel.iter(REL + "Relationship") if wurzel is not None else ():
            if rel.get("TargetMode") != "External":
                yield rel.get("Type", "").rpartition("/")[2], _ziel(von, rel.get("Target", ""))

    def _mit_typ(self, *endungen):
        namen = {n for n, _ in self.eintraege}
        return sorted((n for n, t in self.typen.items() if t.endswith(endungen) and n in namen), key=_natuerlich)

    # ---- Text einsammeln
    def _sammeln(self):
        belegt = {}
        self.sichtbar, self.verdeckt, self.technik = (_Sammler(belegt) for _ in range(3))
        koerper = self._teil(self.haupt).find(W + "body")
        gesehen = set()
        self._rand("header+xml", gesehen)
        if koerper is not None:
            self._bloecke(koerper, self.sichtbar)
        for typ in ("footnotes+xml", "endnotes+xml"):
            for name in self._mit_typ(typ):
                for note in self._teil(name):
                    if note.get(W + "type") in (None, "normal"):
                        self._bloecke(note, self.sichtbar)
        self._rand("footer+xml", gesehen)
        for name in self._mit_typ("wordprocessingml.comments+xml", "document.glossary+xml"):
            self._bloecke(self._teil(name), self.verdeckt)
        # Diagramme und SmartArt: Absätze mit a:t, dazu zwischengespeicherte Beschriftungen
        for name in self._mit_typ("chart+xml", "chartex+xml", "diagramData+xml", "diagramDrawing+xml", "drawingml.chartshapes+xml"):
            wurzel = self._teil(name)
            for p in wurzel.iter(A + "p"):
                for t in p.iter(A + "t"):
                    self.verdeckt.halter(_Halter(t))
                self.verdeckt.fest("\n")
            for cache in wurzel.iter(C + "strCache"):
                for v in cache.iter(C + "v"):
                    self.verdeckt.halter(_Halter(v))
                    self.verdeckt.fest("\n")
        for name in self._textteile():
            self._nebentexte(self._teil(name))
        for name, _ in self.eintraege:  # Linkziele (mailto:, tel:, Webadressen)
            if name.startswith("word/") and name.endswith(".rels"):
                for rel in self._teil(name).iter(REL + "Relationship"):
                    if rel.get("TargetMode") == "External" and rel.get("Type", "").endswith("/hyperlink"):
                        self.technik.halter(_Halter(rel, "Target", link=True))
                        self.technik.fest("\n")
        self.text = self.sichtbar.text().strip("\n")
        self._hinweise_sammeln()

    def _textteile(self):
        """Alle Teile mit Word-Inhalt (Hauptteil, Kopf- und Fußzeilen, Fußnoten, Kommentare)."""
        return [self.haupt] + self._mit_typ("header+xml", "footer+xml", "footnotes+xml", "endnotes+xml",
                                            "wordprocessingml.comments+xml", "document.glossary+xml", "diagramDrawing+xml")

    def _rand(self, typ, gesehen):
        """Kopf- und Fußzeilen: gleiche Texte (erste Seite, gerade Seiten) nur einmal zeigen, aber überall ersetzen."""
        for name in self._mit_typ(typ):
            probe = _Sammler()
            self._bloecke(self._teil(name), probe, neben=False)
            inhalt = probe.text().strip()
            if inhalt:
                self._bloecke(self._teil(name), self.verdeckt if inhalt in gesehen else self.sichtbar)
                gesehen.add(inhalt)

    def _bloecke(self, behaelter, ziel, neben=True, zelle=False):
        """Absätze und Tabellen in der Reihenfolge des Dokuments; Tabellenzeilen als "Zelle | Zelle"."""
        erster = True
        for block in behaelter:
            art = block.tag
            if art in (W + "p", W + "tbl"):
                if zelle and not erster:
                    ziel.fest(" ")
                erster = False
            if art == W + "p":
                self._absatz(block, ziel, neben)
                if not zelle:
                    ziel.fest("\n")
            elif art == W + "tbl":
                for zeile in _zeilen(block):
                    for i, z in enumerate(_zellen(zeile)):
                        if i:
                            ziel.fest(" | ")
                        self._bloecke(z, ziel, neben, zelle=True)
                    ziel.fest(" " if zelle else "\n")
            elif art == MC + "Fallback":
                if neben:
                    self._bloecke(block, self.verdeckt, neben)
            elif art in BEHAELTER:
                self._bloecke(block, ziel, neben, zelle)

    def _absatz(self, p, ziel, neben):
        """Text eines Absatzes. Textfelder darin folgen als eigene Zeilen, Doppelfassungen landen im verdeckten Text."""
        felder = []

        def lauf(element):
            for kind in element:
                art = kind.tag
                if not isinstance(art, str):
                    continue
                if art == W + "txbxContent":
                    felder.append(kind)
                elif art in (W + "t", M + "t"):
                    ziel.halter(_Halter(kind))
                elif art in (W + "tab", W + "ptab"):
                    ziel.fest("\t")
                elif art in (W + "br", W + "cr"):
                    ziel.fest("\n")
                elif art == W + "noBreakHyphen":
                    ziel.fest("-")
                elif art == MC + "Fallback":
                    if neben:
                        for feld in kind.iter(W + "txbxContent"):
                            self._bloecke(feld, self.verdeckt, neben)
                elif art not in (W + "pPr", W + "rPr", W + "sdtPr"):
                    lauf(kind)

        lauf(p)
        for feld in felder:
            ziel.fest("\n")
            self._bloecke(feld, ziel, neben)

    def _nebentexte(self, wurzel):
        """Gelöschter Text, Feldbefehle und beschreibende Attribute."""
        for p in wurzel.iter(W + "p"):
            geloescht = [t for t in p.iter(W + "delText")]
            for t in geloescht:
                self.verdeckt.halter(_Halter(t))
            if geloescht:
                self.verdeckt.fest("\n")
            befehle = [t for t in p.iter(W + "instrText", W + "delInstrText")]
            for t in befehle:
                self.technik.halter(_Halter(t))
            if befehle:
                self.technik.fest("\n")
        for feld in wurzel.iter(W + "fldSimple"):
            self.technik.halter(_Halter(feld, W + "instr"))
            self.technik.fest("\n")
        for element in wurzel.iter():
            lokal = _lokal(element)
            for name, attribut in TEXTATTRIBUTE:
                if lokal == name and element.get(attribut):
                    self.verdeckt.halter(_Halter(element, attribut))
                    self.verdeckt.fest("\n")

    def _hinweise_sammeln(self):
        bilder = sum(n.startswith("word/media/") for n, _ in self.eintraege)
        if bilder:
            self.hinweise.append(("1 Bild" if bilder == 1 else f"{bilder} Bilder") + " im Dokument: Namen, Gesichter und Unterschriften in Bildern werden nicht erkannt.")
        diagramme = {ziel for name, d in self.eintraege if name.startswith("word/charts/_rels/") for ziel in re.findall(rb"embeddings/([^\"]+)", d)}
        andere = [n for n, _ in self.eintraege if n.startswith(("word/embeddings/", "word/activeX/")) and n.rpartition("/")[2].encode() not in diagramme]
        if andere:
            self.hinweise.append("Eingebettete Dateien im Dokument (z. B. Excel-Tabellen): Deren Inhalt wird nicht geprüft. Bitte vorher in Word entfernen.")

    # ---- Schreiben
    def _speichern(self, weglassen=()):
        aus = io.BytesIO()
        with zipfile.ZipFile(aus, "w", zipfile.ZIP_DEFLATED) as z:
            for name, daten in self.eintraege:
                if name in weglassen:
                    continue
                if name in self.xml:
                    baum = self.xml[name].getroottree()
                    daten = etree.tostring(baum, xml_declaration=True, encoding="UTF-8", standalone=baum.docinfo.standalone)
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))  # kein Datum: verrät sonst, wann bearbeitet wurde
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, daten)
        return aus.getvalue()

    def anonymisieren(self, finden, finden_bekannte, mapping):
        """Alle Texte ersetzen und versteckte Angaben entfernen. Gibt (Datei, sichtbarer Text, Zuordnung) zurück.

        finden(text, mapping, trenner) und finden_bekannte(text, mapping) geben (Fundstellen, Zuordnung) zurück."""
        # Sichtbares und Verdecktes zusammen prüfen: Ein Name aus dem Kommentar wird so auch im Text gefunden
        kopf, rest = self.sichtbar.text(), self.verdeckt.text()
        n = len(kopf)
        stellen, mapping = finden(kopf + rest, mapping, self.sichtbar.trenner + [n + i for i in self.verdeckt.trenner])
        oben = [s for s in stellen if s[1] <= n]
        self.sichtbar.ersetzen(oben)
        self.verdeckt.ersetzen([(a - n, e - n, neu) for a, e, neu in stellen if a >= n])
        stellen, mapping = finden_bekannte(self.technik.text(), mapping)
        self.technik.ersetzen(stellen)
        weg = self._verstecktes_entfernen()
        return self._speichern(weg), _einsetzen(kopf, oben).strip("\n"), mapping

    def zurueckuebersetzen(self, finden):
        """finden(text) gibt (Fundstellen, unbekannte Platzhalter) zurück."""
        offen = []
        for teil in (self.sichtbar, self.verdeckt, self.technik):
            stellen, unbekannt = finden(teil.text())
            teil.ersetzen(stellen)
            offen += [u for u in unbekannt if u not in offen]
        return self._speichern(), offen

    def _verstecktes_entfernen(self):
        """Dateieigenschaften, Bearbeiter, Vorlagenpfade, Serienbrief-Quellen und Vorschaubild. Gibt wegfallende Teile zurück."""
        weg = {n for n, _ in self.eintraege if n.startswith(("customXml/", "docProps/thumbnail", "_xmlsignatures/", "docProps/custom"))}
        # Beschriftungen in Diagrammen bleiben, die eingebettete Excel-Tabelle mit den Rohdaten nicht
        for name in self._mit_typ("chart+xml", "chartex+xml"):
            wurzel = self._teil(name)
            for d in [d for d in wurzel.iter() if _lokal(d) == "externalData"]:
                d.getparent().remove(d)
            rels = _rels_name(name)
            if self._teil(rels) is not None:
                for rel in list(self._teil(rels)):
                    if "embeddings/" in rel.get("Target", "") or rel.get("TargetMode") == "External":
                        weg.add(_ziel(name, rel.get("Target", "")))
                        rel.getparent().remove(rel)
        personen = {}

        def neutral(name):
            return personen.setdefault(name, f"Autor {len(personen) + 1}")

        namen = [n for n, _ in self.eintraege if n.startswith("word/") and n.endswith(".xml") and n not in weg]
        for name in namen:
            wurzel = self._teil(name)
            for element in list(wurzel.iter()):
                if not isinstance(element.tag, str):
                    continue
                if element.get(W + "author") is not None:
                    element.set(W + "author", neutral(element.get(W + "author")))
                if element.get(W + "initials") is not None:
                    element.set(W + "initials", "A")
                if element.tag == W15 + "person":
                    element.set(W15 + "author", neutral(element.get(W15 + "author", "")))
                    for info in list(element):
                        element.remove(info)
                lokal = _lokal(element)
                if lokal in ("docPr", "cNvPr") and element.get("name"):  # oft der Dateiname eines Fotos
                    element.set("name", f"Objekt {element.get('id', '')}".strip())
                # Verknüpfte Inhaltssteuerelemente holen sich den alten Wert sonst beim Öffnen zurück
                if lokal in ("dataBinding", "attachedTemplate", "mailMerge", "docVars") and element.getparent() is not None:
                    element.getparent().remove(element)
        for name in [n for n, _ in self.eintraege if n.endswith(".rels") and n not in weg]:
            wurzel = self._teil(name)
            for rel in list(wurzel.iter(REL + "Relationship")):
                art, extern = rel.get("Type", "").rpartition("/")[2], rel.get("TargetMode") == "External"
                if art in ("customXml", "customXmlProps", "thumbnail", "origin", "custom-properties", "attachedTemplate", "mailMergeSource", "mailMergeHeaderSource"):
                    rel.getparent().remove(rel)
                elif extern and re.match(r"(?i)file:|[a-z]:|\\\\|%5c", rel.get("Target", "")):  # Pfade enthalten oft Benutzer- und Schülernamen
                    rel.set("Target", "about:blank")
        kern = next((n for n, t in self.typen.items() if t.endswith("core-properties+xml")), None)
        if kern and self._teil(kern) is not None:
            for e in self._teil(kern):
                if _lokal(e) not in ("created", "modified", "revision"):
                    e.text = ""
        eigenschaften = next((n for n, t in self.typen.items() if t.endswith("extended-properties+xml")), None)
        if eigenschaften and self._teil(eigenschaften) is not None:
            for e in list(self._teil(eigenschaften)):
                if _lokal(e) in ("Company", "Manager", "TitlesOfParts", "HeadingPairs", "HLinks", "HyperlinkBase", "Template"):
                    e.getparent().remove(e)
        typen = self._teil("[Content_Types].xml")
        for o in list(typen.iter(CT + "Override")):
            if o.get("PartName", "").lstrip("/") in weg:
                typen.remove(o)
        return weg

    def klartext_reste(self, werte):
        """Kontrolle einer fertigen Datei: Welche der Werte stehen noch irgendwo im Dokument?"""
        muster = sorted({w for w in werte if len(w) >= 3}, key=len, reverse=True)
        if not muster:
            return []
        rx = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, muster)) + r")(?!\w)")
        gefunden = set()
        for teil in (self.sichtbar, self.verdeckt, self.technik):
            gefunden.update(rx.findall(teil.text()))
        for name, _ in self.eintraege:  # auch dort suchen, wo eigentlich kein Text stehen sollte
            if not name.endswith((".xml", ".rels")) or re.search(r"styles|fontTable|numbering|webSettings|/theme/|Content_Types", name):
                continue
            for e in self._teil(name).iter():
                if isinstance(e.tag, str):
                    attribute = () if _lokal(e) in FORMAT else e.attrib.values()
                    for text in (e.text, e.tail, *attribute):
                        if text and not text.isspace():
                            gefunden.update(rx.findall(unquote(text)))
        return sorted(gefunden)


def _einsetzen(text, stellen):
    teile, pos = [], 0
    for a, e, neu in stellen:
        teile += [text[pos:a], neu]
        pos = e
    return "".join(teile) + text[pos:]


def _natuerlich(name):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name)]


def _rels_name(name):
    ordner, _, datei = name.rpartition("/")
    return f"{ordner}/_rels/{datei}.rels"


def _ziel(name, ziel):
    """Verweis relativ zum Teil in einen Pfad im ZIP umrechnen."""
    if ziel.startswith("/"):
        return ziel.lstrip("/")
    teile = name.split("/")[:-1]
    for t in ziel.split("/"):
        if t == "..":
            teile = teile[:-1]
        elif t not in (".", ""):
            teile.append(t)
    return "/".join(teile)


def _zeilen(tabelle):
    for kind in tabelle:
        if kind.tag == W + "tr":
            yield kind
        elif kind.tag in (W + "sdt", W + "sdtContent", W + "ins", W + "customXml"):
            yield from _zeilen(kind)


def _zellen(zeile):
    for kind in zeile:
        if kind.tag == W + "tc":
            yield kind
        elif kind.tag in (W + "sdt", W + "sdtContent", W + "customXml"):
            yield from _zellen(kind)

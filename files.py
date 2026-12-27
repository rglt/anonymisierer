"""Text aus .txt, .pdf, .docx und .eml lesen (lokal)."""
import html, io, re

ENDUNGEN = (".pdf", ".docx", ".txt", ".md", ".csv", ".eml")


def _dekodieren(data: bytes) -> str:
    """Text aus Windows- und UTF-Dateien, damit Umlaute (und damit Namen) heil bleiben."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _pdf(data):
    from pypdf import PdfReader
    leser = PdfReader(io.BytesIO(data))
    if leser.is_encrypted and not leser.decrypt(""):
        raise ValueError("Das PDF ist mit einem Passwort geschützt.")
    text = "\n\n".join(p.extract_text() or "" for p in leser.pages).strip()
    if not text:
        raise ValueError("Kein Text im PDF gefunden (vermutlich ein Scan; Texterkennung fehlt noch).")
    return text


def _bloecke(container):
    """Absätze und Tabellen eines Word-Bereichs in der Reihenfolge des Dokuments."""
    from docx.table import Table
    for block in container.iter_inner_content():
        if isinstance(block, Table):
            for zeile in block.rows:
                zellen, gesehen = [], set()
                for zelle in zeile.cells:
                    if id(zelle._tc) in gesehen:  # verbundene Zellen nur einmal
                        continue
                    gesehen.add(id(zelle._tc))
                    zellen.append(" ".join(t for t in _bloecke(zelle) if t.strip()))
                yield " | ".join(zellen)
        else:
            yield block.text
            yield from _textfelder(block._p)


def _textfelder(p):
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    ersatz = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
    for feld in p.iter(w + "txbxContent"):
        if any(True for _ in feld.iterancestors(ersatz)):  # Word speichert Textfelder doppelt
            continue
        for absatz in feld.iter(w + "p"):
            yield "".join(t.text or "" for t in absatz.iter(w + "t"))


def _fussnoten(dokument):
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    from lxml import etree
    for rel in dokument.part.rels.values():
        if rel.reltype.endswith(("/footnotes", "/endnotes")):
            wurzel = etree.fromstring(rel.target_part.blob, etree.XMLParser(resolve_entities=False, no_network=True))
            for p in wurzel.iter(w + "p"):
                text = "".join(t.text or "" for t in p.iter(w + "t"))
                if text.strip():
                    yield text


def _docx(data):
    import docx
    d = docx.Document(io.BytesIO(data))
    kopf, fuss = [], []
    for s in d.sections:
        for ziel, teile in ((kopf, (s.first_page_header, s.header)), (fuss, (s.first_page_footer, s.footer))):
            for teil in teile:
                if not teil.is_linked_to_previous:
                    ziel += [t for t in _bloecke(teil) if t.strip() and t not in ziel]
    return "\n".join(kopf + list(_bloecke(d)) + list(_fussnoten(d)) + fuss).strip()


def _eml(data):
    from email import message_from_bytes, policy
    m = message_from_bytes(data, policy=policy.default)
    kopf = [f"{name}: {m[feld]}" for name, feld in (("Von", "from"), ("An", "to"), ("Cc", "cc"), ("Datum", "date"), ("Betreff", "subject")) if m[feld]]
    teil = m.get_body(preferencelist=("plain", "html"))
    text = teil.get_content() if teil else ""
    if teil and teil.get_content_subtype() == "html":
        text = re.sub(r"(?is)<(style|script|head)\b.*?</\1>", "", text)
        text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", text)))
        text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)
    return ("\n".join(kopf) + "\n\n" + text).strip()


def extract_text(name: str, data: bytes) -> str:
    n = name.lower()
    if n.endswith(".pdf"):
        return _pdf(data)
    if n.endswith(".docx"):
        return _docx(data)
    if n.endswith(".eml"):
        return _eml(data)
    if n.endswith((".txt", ".md", ".csv")):
        return _dekodieren(data)
    if n.endswith(".doc"):
        raise ValueError("Altes Word-Format (.doc): bitte in Word öffnen und als .docx speichern.")
    raise ValueError("Unterstützt werden PDF, Word (.docx), E-Mail (.eml) und Text (.txt).")

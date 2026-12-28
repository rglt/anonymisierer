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


def _docx(data):
    from word import WordDatei
    return WordDatei(data).text.strip()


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

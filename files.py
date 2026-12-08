"""Text aus .txt, .pdf und .docx lesen (lokal)."""
import io

def extract_text(name: str, data: bytes) -> str:
    n = name.lower()
    if n.endswith(".pdf"):
        from pypdf import PdfReader
        pages = [p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages]
        text = "\n\n".join(pages).strip()
        if not text:
            raise ValueError("Kein Text im PDF gefunden (vermutlich ein Scan; Texterkennung fehlt noch).")
        return text
    if n.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(data))
        parts = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        for s in d.sections:
            parts += [p.text for p in s.header.paragraphs] + [p.text for p in s.footer.paragraphs]
        return "\n".join(parts).strip()
    if n.endswith((".txt", ".md", ".eml")):
        return data.decode("utf-8", errors="replace")
    raise ValueError("Nur .pdf, .docx und .txt werden unterstützt.")

"""Programmlogik hinter der Oberfläche, gemeinsam für Browser (gui.py) und App-Fenster (app.py).

Die Zuordnung der echten Namen liegt nur in diesem Objekt im Arbeitsspeicher.
Sie wird nie auf die Festplatte geschrieben und bleibt gültig, bis sie gelöscht
oder das Programm beendet wird: So lassen sich mehrere Texte nacheinander
anonymisieren und die Antworten in beliebiger Reihenfolge zurückübersetzen.

pro und speichern gibt es nur in der Store-App:
  pro        kennt Grenze und Kauf (kauf.Pro); None = keine Grenze
  speichern  zeigt „Speichern unter“ und schreibt die Datei: speichern(name, daten) -> Dateiname oder None
"""
import base64, threading, webbrowser
from pathlib import Path

import anon
from files import extract_text
from kauf import ANGEBOTE, GRENZE, KONTO
from word import WordDatei

VERSION = "1.1.0"


def _zahl(n):
    return f"{n:,}".replace(",", ".")


class NurPro(ValueError):
    """Geht nur mit Pro. Die Oberfläche zeigt dazu das Kaufangebot."""


class Dienst:
    OPS = ("status", "extract", "anonymize", "ergaenzen", "zuruecknehmen", "deanonymize", "clear",
           "word_speichern", "word_zurueck", "kaufen", "abo_verwalten", "lizenzen")

    def __init__(self, pro=None, speichern=None):
        self._pro, self._speichern = pro, speichern
        self._mapping = {}
        self._ausnahmen = set()  # Begriffe, die auf Wunsch stehen bleiben
        self._word = None  # zuletzt geladene Word-Datei: (Daten, sichtbarer Text)
        self._lock = threading.Lock()
        self._bereit = threading.Event()
        self._fehler = None

    # ---- Start
    def vorladen(self):
        """Sprachmodelle im Hintergrund laden, damit der erste Klick schnell ist."""
        def laden():
            try:
                with self._lock:
                    anon.vorladen()
            except Exception as e:
                self._fehler = f"Die Sprachmodelle konnten nicht geladen werden: {e}"
            self._bereit.set()
        threading.Thread(target=laden, daemon=True).start()

    # ---- einziger Zugang von außen
    def ruf(self, op, daten=None):
        if op not in self.OPS:
            return {"error": "Unbekannter Befehl."}
        try:
            return getattr(self, "_" + op)(daten or {})
        except NurPro as e:
            return {"error": str(e), "pro": True}
        except ValueError as e:
            return {"error": str(e)}
        except Exception as e:  # keine Inhalte ausgeben, nur die Art des Fehlers
            return {"error": f"Unerwarteter Fehler ({type(e).__name__}). Bitte noch einmal versuchen."}

    def _status(self, d):
        s = {"bereit": self._bereit.is_set(), "error": self._fehler, "version": VERSION, "anzahl": len(self._mapping),
             "word": self._speichern is not None, "shop": self._pro is not None, "grenze": None, "aktiv": True}
        p = self._pro
        if p is not None:
            s.update(aktiv=p.aktiv, grenze=None if p.aktiv else GRENZE, art=p.art if p.aktiv else "", abo_laeuft=p.abo_laeuft,
                     bis=p.bis.astimezone().strftime("%d.%m.%Y") if p.bis and p.art == "abo" else None,
                     preise={art: p.preise[art][0] for art in ANGEBOTE if art in p.preise}, guenstiger_ab=p.guenstiger_ab())
        return s

    def _kostenlos(self):
        return self._pro is not None and not self._pro.aktiv

    def _extract(self, d):
        self._word = None
        name = str(d.get("name", ""))
        try:
            daten = base64.b64decode(d.get("inhalt", ""))
            text = extract_text(name, daten)
        except ValueError:
            raise
        except Exception:
            raise ValueError("Die Datei konnte nicht gelesen werden. Vielleicht ist sie beschädigt oder geschützt.")
        word = name.lower().endswith(".docx") and self._speichern is not None
        if word:
            self._word = (daten, text)
        return {"text": text, "word": word, "hinweise": WordDatei(daten).hinweise if word else []}

    def _ergebnis(self, text):
        return {"text": text, "ersetzt": {ph: w for ph, w in self._mapping.items() if ph in text}}

    def _anonymize(self, d):
        text = str(d.get("text", ""))
        laenge = len(text.strip())
        if self._kostenlos() and laenge > GRENZE:
            raise NurPro(f"Der Text hat {_zahl(laenge)} Zeichen. Kostenlos sind {_zahl(GRENZE)} Zeichen pro Text. "
                         "Es wurde nichts anonymisiert.")
        with self._lock:
            out, self._mapping = anon.anonymize(text, bestand=self._mapping)
            for ph, wert in self._mapping.items():
                if wert in self._ausnahmen:
                    out = out.replace(ph, wert)
            return {**self._ergebnis(out), "word": self._word_passt(text)}

    def _ergaenzen(self, d):
        with self._lock:
            wert = str(d.get("wert", "")).strip()
            self._ausnahmen.discard(wert)
            text, self._mapping = anon.ergaenzen(str(d.get("text", "")), wert, self._mapping)
            return self._ergebnis(text)

    def _zuruecknehmen(self, d):
        """Fehltreffer: Der Begriff bleibt ab jetzt im Klartext stehen."""
        with self._lock:
            ph, text = str(d.get("platzhalter", "")), str(d.get("text", ""))
            if ph in self._mapping:  # Eintrag behalten: ältere Antworten können ihn noch enthalten
                self._ausnahmen.add(self._mapping[ph])
                text = text.replace(ph, self._mapping[ph])
            return self._ergebnis(text)

    def _deanonymize(self, d):
        with self._lock:
            text = str(d.get("text", ""))
            return {"text": anon.deanonymize(text, self._mapping),
                    "offen": anon.unbekannte_platzhalter(text, self._mapping)}

    # ---- Word rein, Word raus
    def _word_passt(self, original):
        """Gehört der Text im linken Feld noch zur geladenen Word-Datei?"""
        return self._word is not None and self._word[1].split() == original.split()

    def _finden(self, text, mapping, trenner):
        stellen, mapping = anon.finden(text, "de", mapping, trenner)
        return self._ohne_ausnahmen(stellen, mapping), mapping

    def _finden_bekannte(self, text, mapping):
        stellen, mapping = anon.finden_bekannte(text, mapping)
        return self._ohne_ausnahmen(stellen, mapping), mapping

    def _ohne_ausnahmen(self, stellen, mapping):
        return [s for s in stellen if mapping[s[2]] not in self._ausnahmen]

    def _word_speichern(self, d):
        """Die geladene Word-Datei mit Platzhaltern statt echter Angaben speichern."""
        if self._speichern is None:
            raise ValueError("Word-Ausgabe gibt es nur in der App aus dem Microsoft Store.")
        if self._kostenlos():
            raise NurPro("Word-Dateien mit gleichem Layout speichern gehört zu Pro.")
        if not self._word_passt(str(d.get("original", ""))):
            raise ValueError("Bitte zuerst eine Word-Datei laden. Der Text links darf danach nicht geändert werden.")
        with self._lock:
            datei = WordDatei(self._word[0])
            daten, sichtbar, self._mapping = datei.anonymisieren(self._finden, self._finden_bekannte, self._mapping)
            wichtig = [w for ph, w in self._mapping.items() if ph.startswith(("<Name_", "<Mail_", "<Zusatz_")) and w not in self._ausnahmen]
            reste = WordDatei(daten).klartext_reste(wichtig)
        hinweise = list(datei.hinweise)
        if reste:
            hinweise.insert(0, "Bitte in Word prüfen, hier steht vielleicht noch etwas im Klartext: " + ", ".join(reste[:8]))
        if str(d.get("anonym", "")).split() != sichtbar.split():
            hinweise.insert(0, "Änderungen, die du rechts von Hand getippt hast, stehen nicht in der Word-Datei.")
        # Der Dateiname enthält oft selbst einen Namen, darum ein neutraler Vorschlag
        return {"gespeichert": self._speichern("Dokument_anonym.docx", daten), "hinweise": hinweise}

    def _word_zurueck(self, d):
        """Word-Datei mit Platzhaltern (z. B. von der KI bearbeitet) wieder mit echten Angaben füllen."""
        if self._speichern is None:
            raise ValueError("Word-Ausgabe gibt es nur in der App aus dem Microsoft Store.")
        if not str(d.get("name", "")).lower().endswith(".docx"):
            raise ValueError("Bitte eine Word-Datei (.docx) wählen.")
        datei = WordDatei(base64.b64decode(d.get("inhalt", "")))
        with self._lock:
            m = self._mapping
            daten, offen = datei.zurueckuebersetzen(lambda t: (anon.finden_platzhalter(t, m), anon.unbekannte_platzhalter(t, m)))
            ersetzt = len(anon.finden_platzhalter(datei.text, m))
        if not ersetzt and not offen:
            raise ValueError("In dieser Word-Datei stehen keine Platzhalter.")
        if not ersetzt:
            raise ValueError("Zu den Platzhaltern dieser Datei gibt es keine echten Angaben mehr. Die Zuordnung wird beim Schließen der App gelöscht.")
        return {"gespeichert": self._speichern("Dokument_fertig.docx", daten), "offen": offen}

    # ---- Pro, Lizenzen, Löschen
    def _kaufen(self, d):
        if self._pro is None:
            raise ValueError("In dieser Version gibt es keine Einschränkungen.")
        if d.get("nur_pruefen"):
            aktiv = self._pro.pruefen()
            meldung = "Pro ist freigeschaltet." if aktiv else "Für dieses Microsoft-Konto wurde kein Kauf und kein Abo gefunden."
        else:
            meldung = self._pro.kaufen(str(d.get("art", "")))
        return {**self._status({}), "meldung": meldung}

    def _abo_verwalten(self, d):
        """Kündigen geht nur im Microsoft-Konto. Öffnet die Seite im normalen Browser, nicht in der App."""
        if self._pro is None:
            raise ValueError("In dieser Version gibt es kein Abo.")
        webbrowser.open(KONTO)
        return {}

    def _lizenzen(self, d):
        teile = []
        for name in ("LICENSE", "LIZENZEN-DRITTER.txt"):
            datei = Path(__file__).resolve().parent / name
            if datei.is_file():
                teile.append(datei.read_text(encoding="utf-8", errors="replace"))
        return {"text": "\n\n".join(teile) or "Die Lizenztexte liegen den einzelnen Paketen bei."}

    def _clear(self, d):
        with self._lock:
            self._mapping = {}
            self._ausnahmen = set()
            self._word = None
            return {"text": ""}

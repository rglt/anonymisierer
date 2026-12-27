"""Programmlogik hinter der Oberfläche, gemeinsam für Browser (gui.py) und App-Fenster (app.py).

Die Zuordnung der echten Namen liegt nur in diesem Objekt im Arbeitsspeicher.
Sie wird nie auf die Festplatte geschrieben und bleibt gültig, bis sie gelöscht
oder das Programm beendet wird: So lassen sich mehrere Texte nacheinander
anonymisieren und die Antworten in beliebiger Reihenfolge zurückübersetzen.
"""
import base64, threading

import anon
from files import extract_text

VERSION = "1.0.0"
MAX_ZEICHEN = 900_000  # darüber lehnen die Sprachmodelle den Text ab


class Dienst:
    OPS = ("status", "extract", "anonymize", "ergaenzen", "zuruecknehmen", "deanonymize", "clear")

    def __init__(self):
        self._mapping = {}
        self._ausnahmen = set()  # Begriffe, die auf Wunsch stehen bleiben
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
        except ValueError as e:
            return {"error": str(e)}
        except Exception as e:  # keine Inhalte ausgeben, nur die Art des Fehlers
            return {"error": f"Unerwarteter Fehler ({type(e).__name__}). Bitte noch einmal versuchen."}

    def _status(self, d):
        return {"bereit": self._bereit.is_set(), "error": self._fehler, "version": VERSION, "anzahl": len(self._mapping)}

    def _extract(self, d):
        try:
            return {"text": extract_text(str(d.get("name", "")), base64.b64decode(d.get("inhalt", "")))}
        except ValueError:
            raise
        except Exception:
            raise ValueError("Die Datei konnte nicht gelesen werden. Vielleicht ist sie beschädigt oder geschützt.")

    def _ergebnis(self, text):
        return {"text": text, "ersetzt": {ph: w for ph, w in self._mapping.items() if ph in text}}

    def _anonymize(self, d):
        text = str(d.get("text", ""))
        if len(text) > MAX_ZEICHEN:
            raise ValueError("Der Text ist zu lang. Bitte in mehrere Teile aufteilen.")
        with self._lock:
            out, self._mapping = anon.anonymize(text, bestand=self._mapping)
            for ph, wert in self._mapping.items():
                if wert in self._ausnahmen:
                    out = out.replace(ph, wert)
            return self._ergebnis(out)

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

    def _clear(self, d):
        with self._lock:
            self._mapping = {}
            self._ausnahmen = set()
            return {"text": ""}

"""Pro-Version: einmaliger Kauf über den Microsoft Store (nur in der Store-App).

Der Kauf läuft vollständig in Windows: Die App bittet Windows, das Kauffenster zu zeigen, und fragt danach,
ob Pro gekauft ist. Zahlungsdaten sieht die App nie, und sie baut selbst keine Internetverbindung auf.
Gespeichert wird nur eine kleine Datei „Pro ist gekauft“, damit Pro auch ohne Internet funktioniert.
"""
import json, os, sys, threading
from pathlib import Path

ANGEBOT = "anonymisierer_pro"  # „Produkt-ID“ des Add-ons im Partner Center
GRENZE = 2_500  # Zeichen pro Text in der kostenlosen Version


class Pro:
    """Weiß, ob Pro freigeschaltet ist. laden: StoreLaden oder ein Ersatz für Tests."""

    def __init__(self, laden, merkdatei):
        self._laden, self._datei = laden, Path(merkdatei)
        self._lock = threading.Lock()
        self.preis = None
        self.aktiv = self._gemerkt()

    def _gemerkt(self):
        try:
            return json.loads(self._datei.read_text(encoding="utf-8")).get("pro") is True
        except (OSError, ValueError, AttributeError):
            return False

    def _merken(self, aktiv):
        self.aktiv = aktiv
        try:
            if aktiv:
                self._datei.parent.mkdir(parents=True, exist_ok=True)
                self._datei.write_text('{"pro": true}', encoding="utf-8")
            else:
                self._datei.unlink(missing_ok=True)
        except OSError:
            pass  # dann wird beim nächsten Start eben neu gefragt

    def pruefen(self):
        """Beim Store nachfragen. Ohne klare Antwort (z. B. offline) bleibt es beim gemerkten Stand."""
        with self._lock:
            gekauft, preis = self._laden.stand()
            self.preis = preis or self.preis
            if gekauft is not None and gekauft != self.aktiv:
                self._merken(gekauft)
        return self.aktiv

    def kaufen(self):
        """Kauffenster zeigen. Gibt eine Meldung für den Menschen zurück."""
        if self.pruefen():
            return "Pro ist schon freigeschaltet."
        ergebnis = self._laden.kaufen()
        if ergebnis in ("gekauft", "schon gekauft"):
            with self._lock:
                self._merken(True)
            return "Danke! Pro ist freigeschaltet."
        return {"abgebrochen": "Der Kauf wurde abgebrochen. Es wurde nichts berechnet.",
                "nicht verfügbar": "Pro ist im Microsoft Store gerade nicht verfügbar. Bitte später noch einmal versuchen.",
                }.get(ergebnis, "Der Microsoft Store ist gerade nicht erreichbar. Bitte Internetverbindung und Anmeldung im Store prüfen.")


class StoreLaden:
    """Verbindung zu Windows.Services.Store. Die Kaufanzeige braucht das Fenster und dessen Thread."""

    def __init__(self, im_fenster):
        self._im_fenster = im_fenster  # ruft funktion(fenster_handle) im Thread des Fensters auf
        self._kontext = None
        self.fehler = None

    def _oeffnen(self):
        if self._kontext is None:
            from winrt.runtime.interop import initialize_with_window
            from winrt.windows.services.store import StoreContext

            def tun(handle):
                k = StoreContext.get_default()
                initialize_with_window(k, handle)
                return k
            self._kontext = self._im_fenster(tun)
        return self._kontext

    @staticmethod
    def _warten(vorgang, sekunden):
        from winrt.windows.foundation import AsyncStatus
        if vorgang.wait(sekunden) != AsyncStatus.COMPLETED:
            raise TimeoutError("Der Store antwortet nicht.")
        return vorgang.get_results()

    def _produkt(self):
        antwort = self._warten(self._oeffnen().get_associated_store_products_async(["Durable"]), 20)
        if antwort.extended_error.value if hasattr(antwort.extended_error, "value") else antwort.extended_error:
            raise OSError(f"Store-Fehler {antwort.extended_error}")
        return next((p for p in antwort.products.values() if p.in_app_offer_token == ANGEBOT), None)

    def stand(self):
        """(gekauft?, Preis). gekauft ist None, wenn der Store keine klare Antwort gibt."""
        try:
            lizenz = self._warten(self._oeffnen().get_app_license_async(), 20)
            if any(l.is_active and l.in_app_offer_token == ANGEBOT for l in lizenz.add_on_licenses.values()):
                return True, None
            produkt = self._produkt()
            if produkt is None:
                return None, None
            return bool(produkt.is_in_user_collection), produkt.price.formatted_price
        except Exception as e:  # kein Store, offline, nicht angemeldet: nie die App stören
            self.fehler = f"{type(e).__name__}: {e}"
            return None, None

    def kaufen(self):
        try:
            produkt = self._produkt()
            if produkt is None:
                return "nicht verfügbar"
            nummer, kontext = produkt.store_id, self._oeffnen()
            vorgang = self._im_fenster(lambda handle: kontext.request_purchase_async(nummer))
            ergebnis = self._warten(vorgang, 1800)
            return {0: "gekauft", 1: "schon gekauft", 2: "abgebrochen"}.get(int(ergebnis.status), "nicht erreichbar")
        except Exception as e:
            self.fehler = f"{type(e).__name__}: {e}"
            return "nicht erreichbar"


def merkdatei():
    """Im Datenordner der App; Windows löscht ihn beim Deinstallieren der Store-App mit."""
    basis = os.environ.get("LOCALAPPDATA") if sys.platform == "win32" else os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share"))
    return Path(basis or Path.home()) / "Anonymisierer-App" / "pro.json"

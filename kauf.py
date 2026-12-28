"""Pro-Version über den Microsoft Store (nur in der Store-App): einmaliger Kauf oder Monatsabo.

Beides läuft vollständig in Windows: Die App bittet Windows, das Kauffenster zu zeigen, und fragt danach,
ob Pro freigeschaltet ist. Zahlungsdaten sieht die App nie, und sie baut selbst keine Internetverbindung auf.
Gespeichert wird nur eine kleine Datei „Pro ist freigeschaltet“ (beim Abo mit Datum), damit Pro auch ohne
Internet funktioniert.
"""
import json, math, os, sys, threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

# „Produkt-ID“ der beiden Add-ons im Partner Center: dauerhaft (Durable) und Abonnement (1 Monat)
ANGEBOTE = {"kauf": "anonymisierer_pro", "abo": "anonymisierer_pro_monat"}
GRENZE = 2_500  # Zeichen pro Text in der kostenlosen Version
KULANZ = timedelta(days=7)  # so lange gilt ein Abo nach dem gemerkten Ablauf weiter, wenn der Store nicht erreichbar ist
KONTO = "https://account.microsoft.com/services"  # hier kündigt man Abos aus dem Store


class Stand:
    """Antwort des Stores. art: "kauf", "abo", "" (sicher nichts gekauft) oder None (keine klare Antwort)."""

    def __init__(self, art=None, bis=None, preise=None, abo_laeuft=False):
        self.art, self.bis, self.preise, self.abo_laeuft = art, bis, preise or {}, abo_laeuft


class Pro:
    """Weiß, ob Pro freigeschaltet ist. laden: StoreLaden oder ein Ersatz für Tests."""

    def __init__(self, laden, merkdatei):
        self._laden, self._datei = laden, Path(merkdatei)
        self._lock = threading.Lock()
        self.preise = {}  # {"kauf": ("29,00 €", 29.0), "abo": ("2,99 €", 2.99)}
        self.abo_laeuft = False  # Abo aktiv, auch wenn zusätzlich einmalig gekauft wurde
        self.art, self.bis = self._gemerkt()

    @property
    def aktiv(self):
        return self.art == "kauf" or (self.art == "abo" and self.bis is not None and datetime.now(timezone.utc) < self.bis + KULANZ)

    def _gemerkt(self):
        try:
            d = json.loads(self._datei.read_text(encoding="utf-8"))
            if d["pro"] == "kauf":
                return "kauf", None
            if d["pro"] == "abo":
                return "abo", datetime.fromisoformat(d["bis"]).astimezone(timezone.utc)
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return "", None

    def _merken(self, art, bis=None):
        self.art, self.bis = art, bis
        try:
            if art:
                self._datei.parent.mkdir(parents=True, exist_ok=True)
                self._datei.write_text(json.dumps({"pro": art, **({"bis": bis.isoformat()} if bis else {})}), encoding="utf-8")
            else:
                self._datei.unlink(missing_ok=True)
        except OSError:
            pass  # dann wird beim nächsten Start eben neu gefragt

    def pruefen(self):
        """Beim Store nachfragen. Ohne klare Antwort (z. B. offline) bleibt es beim gemerkten Stand."""
        with self._lock:
            s = self._laden.stand()
            self.preise.update(s.preise)
            if s.art is not None:
                self.abo_laeuft = s.abo_laeuft
                if (s.art, s.bis) != (self.art, self.bis):
                    self._merken(s.art, s.bis)
        return self.aktiv

    def kaufen(self, art):
        """Kauffenster zeigen. Gibt eine Meldung für den Menschen zurück."""
        if art not in ANGEBOTE:
            raise ValueError("Unbekanntes Angebot.")
        if self.pruefen() and (self.art == "kauf" or art == "abo"):  # vom Abo zum einmaligen Kauf wechseln ist erlaubt
            return "Pro ist schon freigeschaltet."
        ergebnis = self._laden.kaufen(art)
        if ergebnis in ("gekauft", "schon gekauft"):
            hatte_abo = self.art == "abo"
            self.pruefen()  # holt beim Abo das Ablaufdatum
            if art == "kauf" and self.art != "kauf":
                self._merken("kauf")
            elif art == "abo" and not self.aktiv:  # der Store braucht nach dem Kauf manchmal einen Moment
                self._merken("abo", datetime.now(timezone.utc) + timedelta(days=1))
            if art == "kauf" and (hatte_abo or self.abo_laeuft):
                self.abo_laeuft = True
                return "Danke! Pro gehört dir jetzt dauerhaft. Dein Abo läuft weiter, bis du es im Microsoft-Konto kündigst."
            return "Danke! Pro ist freigeschaltet."
        return {"abgebrochen": "Der Kauf wurde abgebrochen. Es wurde nichts berechnet.",
                "nicht verfügbar": "Dieses Angebot ist im Microsoft Store gerade nicht verfügbar. Bitte später noch einmal versuchen.",
                }.get(ergebnis, "Der Microsoft Store ist gerade nicht erreichbar. Bitte Internetverbindung und Anmeldung im Store prüfen.")

    def guenstiger_ab(self):
        """Ab welchem Monat der einmalige Kauf günstiger ist als das Abo (None ohne Preise)."""
        kauf, abo = (self.preise.get(a, (None, None))[1] for a in ("kauf", "abo"))
        return math.floor(kauf / abo) + 1 if kauf and abo else None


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

    def _produkte(self):
        """Beide Angebote aus dem Store. Auch Abos führt Windows unter der Art „Durable“."""
        antwort = self._warten(self._oeffnen().get_associated_store_products_async(["Durable"]), 20)
        fehler = getattr(antwort.extended_error, "value", antwort.extended_error)
        if fehler:
            raise OSError(f"Store-Fehler {fehler}")
        nach_id = {p.in_app_offer_token: p for p in antwort.products.values()}
        return {art: nach_id[kennung] for art, kennung in ANGEBOTE.items() if kennung in nach_id}

    @staticmethod
    def _preis(produkt, art):
        p = produkt.price
        text, zahl = p.formatted_price, p.unformatted_price
        if art == "abo":
            text, zahl = p.formatted_recurrence_price or text, p.unformatted_recurrence_price or zahl
        try:
            zahl = float(zahl.replace(",", "."))
        except (ValueError, AttributeError):
            zahl = None
        return text, zahl

    def stand(self):
        try:
            lizenzen = [l for l in self._warten(self._oeffnen().get_app_license_async(), 20).add_on_licenses.values() if l.is_active]
        except Exception as e:  # kein Store, offline, nicht angemeldet: nie die App stören
            self.fehler = f"{type(e).__name__}: {e}"
            return Stand()
        try:
            produkte, self.fehler = self._produkte(), None
        except Exception as e:
            produkte, self.fehler = {}, f"{type(e).__name__}: {e}"

        def lizenz(art):  # laut Microsoft über die Store-ID erkennen, die Produkt-ID steht nicht immer dabei
            return next((l for l in lizenzen if l.in_app_offer_token == ANGEBOTE[art]
                         or (art in produkte and l.sku_store_id.startswith(produkte[art].store_id))), None)
        kauf, abo = lizenz("kauf"), lizenz("abo")
        preise = {art: self._preis(p, art) for art, p in produkte.items()}
        if kauf or ("kauf" in produkte and produkte["kauf"].is_in_user_collection):
            return Stand("kauf", None, preise, abo is not None)
        if abo:
            bis = abo.expiration_date
            return Stand("abo", bis if bis.tzinfo else bis.replace(tzinfo=timezone.utc), preise, True)
        return Stand("" if produkte else None, None, preise)

    def kaufen(self, art):
        try:
            produkt = self._produkte().get(art)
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

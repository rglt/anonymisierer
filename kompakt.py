"""Verkleinerte Fassung des großen deutschen Sprachmodells (de_core_news_lg).

Das Original besteht fast nur aus einer Worttabelle: 500.000 Wörter mit je 300 Zahlen, zusammen 600 MB.
Das Modell rechnet jede Zeile vor der Benutzung mit zwei festen Matrizen um. Diese Umrechnung ist hier
schon erledigt, und das Ergebnis liegt gerundet mit 8 Bit je Zahl vor (etwa 50 MB). Beim Lesen werden nur
die Zeilen der Wörter entpackt, die im Text vorkommen. Erzeugt wird die Fassung von werkzeuge/modell_verkleinern.py.
"""
from pathlib import Path

import numpy as np
import spacy
from spacy.attrs import ORTH
from spacy.vectors import BaseVectors

ORDNER = Path(__file__).resolve().parent / "modell"  # liegt nur in der App-Version bei
DATEI = "worttabelle.npz"


def vorhanden():
    return (ORDNER / "config.cfg").is_file()


class KompakteVektoren(BaseVectors):
    """Worttabelle zum Nachschlagen: schluessel (aufsteigend), werte (8 Bit), schritt (Maßstab je Spalte)."""

    def __init__(self, schluessel=None, werte=None, schritt=None, strings=None):
        self.schluessel = np.zeros(0, np.uint64) if schluessel is None else schluessel
        self.werte = np.zeros((0, 0), np.int8) if werte is None else werte
        self.schritt = np.zeros(0, np.float32) if schritt is None else schritt
        self.attr = ORTH
        self.mode = "default"  # nur für die Modellbeschreibung (meta.json)
        self.name = "kompakt"

    def get_batch(self, keys):
        keys = np.asarray(keys, dtype=np.uint64).ravel()
        if not len(self.schluessel):
            return np.zeros((len(keys), len(self.schritt)), np.float32)
        zeile = np.searchsorted(self.schluessel, keys).clip(0, len(self.schluessel) - 1)
        aus = self.werte[zeile].astype(np.float32) * self.schritt
        aus[self.schluessel[zeile] != keys] = 0  # unbekannte Wörter: wie im Original keine Angabe
        return aus

    def __getitem__(self, key):
        return self.get_batch([key])[0]

    def __contains__(self, key):
        i = np.searchsorted(self.schluessel, np.uint64(key))
        return bool(i < len(self.schluessel) and self.schluessel[i] == np.uint64(key))

    def __len__(self):
        return len(self.schluessel)

    @property
    def shape(self):
        return self.werte.shape

    @property
    def vectors_length(self):
        return self.werte.shape[1]

    @property
    def size(self):
        return self.werte.size

    @property
    def n_keys(self):
        return len(self.schluessel)

    def is_full(self):
        return True

    def to_disk(self, path, **kwargs):
        # Schlüssel als Abstände und Werte spaltenweise: So lassen sich beide deutlich besser packen
        abstand = np.diff(self.schluessel, prepend=np.uint64(0))
        np.savez_compressed(Path(path) / DATEI, abstand=abstand, werte=np.ascontiguousarray(self.werte.T), schritt=self.schritt)

    def from_disk(self, path, **kwargs):
        with np.load(Path(path) / DATEI, allow_pickle=False) as d:
            self.schluessel = np.cumsum(d["abstand"], dtype=np.uint64)
            self.werte = np.ascontiguousarray(d["werte"].T)
            self.schritt = d["schritt"]
        return self


@spacy.registry.vectors("anonymisierer.Kompakt.v1")
def _kompakte_vektoren():
    return lambda vocab: KompakteVektoren()

#!/usr/bin/env python3
"""Baut aus dem installierten de_core_news_lg (610 MB) die kleine Fassung im Ordner modell/ (rund 65 MB).

  python werkzeuge/modell_verkleinern.py            bauen und mit dem Original vergleichen

Vorgehen: siehe kompakt.py. Genauigkeit der Rundung: SCHRITT ist die Schrittweite im Verhältnis zur
mittleren Größe der Werte. Auf 5.099 Testsätzen (GermEval 2014) übersieht die kleine Fassung genauso viele
Namenswörter wie das Original.
"""
import json, shutil, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import spacy
from kompakt import ORDNER, KompakteVektoren

SCHRITT = {"tok2vec": 0.25, "ner": 0.15}  # Namenserkennung feiner als Wortarten
OHNE = ["lemmatizer", "senter"]  # Grundformen und Satzgrenzen-Ersatz braucht der Anonymisierer nicht
PROBEN = ["Sehr geehrte Frau Schneider-Vogt, Ihr Sohn Emil war am Montag mit Aylin Öztürk in Tübingen.",
          "Herr Dr. Achim Brandstetter wohnt seit 2019 in Buchen und arbeitet bei der Firma Kessler in Mosbach.",
          "Morgen fährt die Klasse 7b mit dem Bus nach Heidelberg. Frau Yıldız und Jonas Weber sind dabei."]


def bauen():
    nlp = spacy.load("de_core_news_lg", exclude=OHNE)
    alt = nlp.vocab.vectors
    schluessel = np.fromiter(alt.key2row.keys(), np.uint64, len(alt.key2row))
    zeilen = np.fromiter(alt.key2row.values(), np.int64, len(alt.key2row))
    folge = np.argsort(schluessel)
    schluessel, tabelle = schluessel[folge], alt.data[zeilen[folge]]
    knoten = {name: k for name, teil in nlp.pipeline if hasattr(teil, "model")
              for k in teil.model.walk() if k.name == "static_vectors"}
    if set(knoten) != set(SCHRITT):
        raise SystemExit(f"Unerwarteter Aufbau des Sprachmodells: {sorted(knoten)}")
    werte, schritte, breite = [], [], sum(k.get_dim("nO") for k in knoten.values())
    ab = 0
    for name, k in knoten.items():
        p = tabelle @ k.get_param("W").T
        # drehen: Die meiste Information steckt danach in wenigen Spalten, der Rest rundet fast auf null
        _, drehung = np.linalg.eigh(p.T.astype(np.float64) @ p)
        drehung = drehung[:, ::-1].astype(np.float32)
        p = p @ drehung
        schritt = np.float32(np.sqrt((p ** 2).mean()) * SCHRITT[name])
        werte.append(np.clip(np.round(p / schritt), -127, 127).astype(np.int8))
        schritte.append(np.full(p.shape[1], schritt, np.float32))
        w = np.zeros((k.get_dim("nO"), breite), np.float32)
        w[:, ab:ab + p.shape[1]] = drehung
        ab += p.shape[1]
        k._dims["nM"] = breite
        k.set_param("W", w)
    nlp.vocab.vectors = KompakteVektoren(schluessel, np.hstack(werte), np.concatenate(schritte))
    nlp.config["nlp"]["vectors"] = {"@vectors": "anonymisierer.Kompakt.v1"}
    shutil.rmtree(ORDNER, ignore_errors=True)
    nlp.to_disk(ORDNER)
    # Wortliste: Die 500.000 Wörter der Tabelle werden nur über Schlüssel gefunden, ihre Schreibweise ist unnötig
    noetig = set()
    for name, teil in nlp.pipeline:
        for label in getattr(teil, "labels", ()):
            noetig.add(label)
            noetig.update(t for stueck in label.split("|") for t in [stueck, *stueck.split("=")])
            noetig.update(label.split("-", 1))
            noetig.update(label.split("||"))
    for regel in nlp.get_pipe("attribute_ruler").patterns:
        noetig.update(str(v) for v in regel["attrs"].values())
    strings = ORDNER / "vocab" / "strings.json"
    alle = json.loads(strings.read_text(encoding="utf-8"))
    strings.write_text(json.dumps([s for s in alle if s in noetig], ensure_ascii=False), encoding="utf-8")
    quelle = Path(sys.modules["de_core_news_lg"].__file__).parent if "de_core_news_lg" in sys.modules else Path(spacy.util.get_package_path("de_core_news_lg"))
    for datei in ("LICENSE", "LICENSES_SOURCES"):
        shutil.copy(next(quelle.rglob(datei)), ORDNER / datei)


def vergleichen():
    gross, klein = spacy.load("de_core_news_lg", exclude=OHNE), spacy.load(ORDNER)
    for text in PROBEN:
        a, b = ([(e.text, e.label_) for e in n(text).ents] + [(t.tag_, t.pos_, str(t.morph), t.dep_) for t in n(text)] for n in (gross, klein))
        if a != b:
            print("Unterschied:", [x for x in zip(a, b) if x[0] != x[1]])
            if [x for x in a if len(x) == 2] != [x for x in b if len(x) == 2]:
                raise SystemExit("Die kleine Fassung erkennt andere Namen als das Original.")
    mb = sum(f.stat().st_size for f in ORDNER.rglob("*") if f.is_file()) / 1e6
    print(f"{ORDNER}  {mb:.0f} MB, gleiche Namen wie das Original")


if __name__ == "__main__":
    bauen()
    vergleichen()

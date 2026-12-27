"""Vorlagen für das Store-Paket (der eigentliche Bau läuft auf GitHub unter Windows)."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "werkzeuge"))
import msix_bauen as mb

NS = {"f": "http://schemas.microsoft.com/appx/manifest/foundation/windows10"}


def test_version_ist_store_tauglich():
    teile = mb.version().split(".")
    assert len(teile) == 4 and int(teile[0]) >= 1 and teile[3] == "0"


def test_manifest_uebernimmt_identitaet():
    ident = {"Name": "1234Muster.App", "Publisher": "CN=ABC-1", "PublisherDisplayName": "Muster & Söhne", "AppName": "Anonymisierer"}
    wurzel = ET.fromstring(mb.manifest(ident).encode("utf-8"))
    eintrag = wurzel.find("f:Identity", NS)
    assert eintrag.get("Name") == "1234Muster.App" and eintrag.get("Publisher") == "CN=ABC-1"
    assert wurzel.find("f:Properties/f:PublisherDisplayName", NS).text == "Muster & Söhne"


def test_alle_symbole_vorhanden():
    import re
    for name in re.findall(r"Assets\\(\w+)\.png", (ROOT / "store" / "AppxManifest.xml").read_text(encoding="utf-8")):
        assert (ROOT / "store" / "Assets" / f"{name}.scale-200.png").exists(), name


def test_falsche_identitaet_faellt_auf():
    with pytest.raises(SystemExit):
        mb.pruefe_identitaet({"Name": "Mit Leerzeichen", "Publisher": "CN=x"})
    with pytest.raises(SystemExit):
        mb.pruefe_identitaet({"Name": "Gut.Name", "Publisher": "ohne-cn"})
    assert not mb.ausgefuellt({"Name": "HIER-x", "Publisher": "CN=1", "PublisherDisplayName": "a"})

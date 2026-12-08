from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_uninstall_bat_crlf_und_fragt_nach():
    roh = (ROOT / "uninstall.bat").read_bytes()
    assert b"\r\n" in roh and b"\n" not in roh.replace(b"\r\n", b"")
    text = roh.decode("ascii")
    assert "choice /c JN" in text  # nichts ohne Rueckfrage loeschen
    assert text.index("schutz_hook") < text.index('rmdir /s /q "%BASIS%"')  # Hook vor dem venv entfernen


def test_uninstall_im_paket():
    import importlib.util
    spec = importlib.util.spec_from_file_location("pb", ROOT / "werkzeuge" / "paket_bauen.py")
    pb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pb)
    assert "uninstall.bat" in pb.DATEIEN

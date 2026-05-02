from pathlib import Path

from pomo.paths import data_dir, db_path


def test_pomo_home_override(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("POMO_HOME", str(tmp_path / "custom"))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    assert data_dir() == tmp_path / "custom"


def test_xdg_data_home(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("POMO_HOME", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    assert data_dir() == tmp_path / "xdg" / "pomo"


def test_db_path_creates_dir(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("POMO_HOME", str(tmp_path / "p"))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    p = db_path()
    assert p.parent.exists()
    assert p.name == "pomo.db"

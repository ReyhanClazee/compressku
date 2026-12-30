"""Config Compressku: preset custom, riwayat, pengaturan terakhir.

Lokasi: Windows %APPDATA%\\Compressku, Linux $XDG_CONFIG_HOME/compressku
(atau ~/.config/compressku), macOS ~/Library/Application Support/Compressku.
Override untuk tes/portabel: COMPRESSKU_CONFIG_DIR (folder) atau
COMPRESSKU_CONFIG (file). File rusak dicadangkan lalu mulai kosong,
tidak pernah crash. Tulis aman: file sementara + os.replace atomik.
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

KOSONG = {"preset": {}, "riwayat": [], "terakhir": None}


def folder_config() -> Path:
    if os.environ.get("COMPRESSKU_CONFIG_DIR"):
        return Path(os.environ["COMPRESSKU_CONFIG_DIR"])
    if sys.platform == "win32":
        dasar = os.environ.get("APPDATA") or str(Path.home())
        return Path(dasar) / "Compressku"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Compressku"
    dasar = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(dasar) / "compressku"


def berkas_config() -> Path:
    if os.environ.get("COMPRESSKU_CONFIG"):
        return Path(os.environ["COMPRESSKU_CONFIG"])
    return folder_config() / "config.json"


def muat(buat_cadangan=True):
    """(data, pesan|None). Rusak: cadangkan, mulai kosong, beri pesan."""
    berkas = berkas_config()
    if not berkas.exists():
        return dict(KOSONG, preset={}, riwayat=[]), None
    try:
        data = json.loads(berkas.read_text(encoding="utf-8"))
        if not isinstance(data, dict) \
                or not isinstance(data.get("preset", {}), dict) \
                or not isinstance(data.get("riwayat", []), list):
            raise ValueError("struktur tidak dikenal")
        data.setdefault("preset", {})
        data.setdefault("riwayat", [])
        data.setdefault("terakhir", None)
        return data, None
    except Exception:
        pesan = (f"Config rusak di {berkas}; mulai dari kosong "
                 "(preset/riwayat lama tidak terbaca).")
        if buat_cadangan:
            cap = datetime.now().strftime("%Y%m%d-%H%M%S")
            cadangan = berkas.with_name(f"{berkas.name}.rusak-{cap}")
            try:
                berkas.replace(cadangan)
                pesan = (f"Config rusak dicadangkan ke {cadangan}; "
                         "mulai dari kosong, aplikasi tetap jalan.")
            except OSError:
                pass
        return dict(KOSONG, preset={}, riwayat=[]), pesan


def simpan(data) -> None:
    """Tulis atomik: sementara di folder sama, lalu os.replace."""
    berkas = berkas_config()
    berkas.parent.mkdir(parents=True, exist_ok=True)
    sementara = berkas.with_name(berkas.name + ".tmp")
    sementara.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(sementara, berkas)

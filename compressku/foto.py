"""Kompres foto JPG/PNG/WebP lokal pakai Pillow."""
import io
from pathlib import Path

from PIL import Image, ImageOps

EKSTENSI = {".jpg", ".jpeg", ".png", ".webp"}
# preset: (kualitas, sisi terpanjang maks atau None)
PRESET = {
    "low": (92, None),
    "medium": (80, None),
    "high": (60, 1280),
    "wa": (75, 1600),
}
ALIAS = {"asli": "low", "hemat": "medium", "kecil": "high"}
BATAS_KECIL = 100 * 1024  # di bawah ini dianggap sudah kecil


def _transparan(im) -> bool:
    return im.mode in ("RGBA", "LA") or (
        im.mode == "P" and "transparency" in im.info)


def nama_akhir(sumber: Path, tujuan: Path) -> Path:
    """Nama hasil akhir; PNG tanpa transparansi menjadi JPG."""
    if sumber.suffix.lower() != ".png":
        return tujuan
    try:
        with Image.open(sumber) as im:
            return tujuan if _transparan(im) else tujuan.with_suffix(".jpg")
    except Exception:
        return tujuan  # file rusak dilaporkan saat kompres sungguhan


def kompres(sumber: Path, tujuan: Path, preset="medium", kualitas=None,
            tanpa_exif=False) -> Path:
    """Kompres satu foto ke tujuan. Balikkan path hasil akhir
    (ekstensi bisa berubah .png -> .jpg bila PNG tanpa transparansi)."""
    q, maks = PRESET[ALIAS.get(preset.lower(), preset.lower())]
    if kualitas is not None:
        q = kualitas
    with Image.open(sumber) as im:
        im = ImageOps.exif_transpose(im)
        # Ambil sesudah transpose: orientasi lama sudah dibuang Pillow,
        # jadi foto tidak diputar lagi oleh penampil.
        exif = b"" if tanpa_exif else im.info.get("exif", b"")
        if maks and max(im.size) > maks:
            im.thumbnail((maks, maks), Image.LANCZOS)
        akhir = tujuan
        if sumber.suffix.lower() == ".png" and not _transparan(im):
            akhir = tujuan.with_suffix(".jpg")
        akhir.parent.mkdir(parents=True, exist_ok=True)
        if akhir.suffix.lower() in (".jpg", ".jpeg"):
            im.convert("RGB").save(akhir, "JPEG", quality=q, optimize=True,
                                   progressive=True, exif=exif)
        elif akhir.suffix.lower() == ".webp":
            im.save(akhir, "WEBP", quality=q, method=6, exif=exif)
        else:  # PNG transparan: tetap PNG, kualitas tak berlaku
            im.save(akhir, "PNG", optimize=True)
    return akhir


# Target ukuran: kualitas diturunkan bertahap dulu, baru resolusi.
# Batas minimum layak: sisi terpanjang tidak dikecilkan di bawah
# 320px dan kualitas tidak di bawah 10; target lebih kecil dari
# hasil lantai itu dilaporkan belum masuk, bukan dipaksa hancur.
LANTAI_PX = 320
LANTAI_Q = 10


def kompres_target(sumber: Path, tujuan: Path, target: int,
                   tanpa_exif=False):
    """Kompres foto supaya hasil <= target byte sebisa mungkin.

    Balikkan (path hasil, masuk_target, ukuran hasil). Bila target
    mustahil dicapai di atas batas minimum layak, hasil terkecil
    yang layak tetap ditulis dan masuk_target False."""
    with Image.open(sumber) as im:
        im = ImageOps.exif_transpose(im)
        exif = b"" if tanpa_exif else im.info.get("exif", b"")
        akhir = tujuan
        if sumber.suffix.lower() == ".png" and not _transparan(im):
            akhir = tujuan.with_suffix(".jpg")
        akhir.parent.mkdir(parents=True, exist_ok=True)
        jenis = akhir.suffix.lower()
        dasar = im.convert("RGB") if jenis in (".jpg", ".jpeg") else im

        def encode(gambar, q):
            buf = io.BytesIO()
            if jenis in (".jpg", ".jpeg"):
                gambar.save(buf, "JPEG", quality=q, optimize=True,
                            progressive=True, exif=exif)
            elif jenis == ".webp":
                gambar.save(buf, "WEBP", quality=q, method=6, exif=exif)
            else:  # PNG transparan: kualitas tak berlaku, resize saja
                gambar.save(buf, "PNG", optimize=True)
            return buf.getvalue()

        terkecil = None  # (ukuran, data) hasil layak terkecil
        gambar, skala = dasar, 1.0
        while True:
            # Tangga kualitas di ukuran sekarang: yang pertama masuk
            # target adalah kualitas terbaik yang muat.
            for q in (92, 85, 78, 70, 62, 54, 46, 38, 30, 22, 15,
                      LANTAI_Q):
                data = encode(gambar, q)
                if terkecil is None or len(data) < terkecil[0]:
                    terkecil = (len(data), data)
                if len(data) <= target:
                    akhir.write_bytes(data)
                    return akhir, True, len(data)
                if jenis == ".png":
                    break  # q tidak mengubah PNG, langsung resize
            # Masih kegedean di kualitas lantai: kecilkan resolusi
            # sebanding akar rasio ukuran (luas ~ byte), jangan
            # lewati lantai 320px sisi terpanjang.
            sisi = max(dasar.size)
            if sisi <= LANTAI_PX or max(gambar.size) <= LANTAI_PX:
                break
            rasio = (target / terkecil[0]) ** 0.5 * 0.92
            skala = max(LANTAI_PX / sisi, min(skala * 0.85, skala * rasio))
            baru = (max(1, round(dasar.size[0] * skala)),
                    max(1, round(dasar.size[1] * skala)))
            if baru == gambar.size:  # sudah mentok di lantai
                break
            gambar = dasar.resize(baru, Image.LANCZOS)
        akhir.write_bytes(terkecil[1])
        return akhir, False, terkecil[0]

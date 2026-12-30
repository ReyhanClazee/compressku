"""Kompres video/audio lokal lewat FFmpeg eksternal."""
import re
import shutil
import subprocess
from pathlib import Path

EKSTENSI_VIDEO = {".mp4", ".mov", ".mkv", ".webm"}
EKSTENSI_AUDIO = {".mp3", ".wav", ".m4a", ".flac"}
EKSTENSI = EKSTENSI_VIDEO | EKSTENSI_AUDIO
BATAS_KECIL = 500 * 1024
# preset: (tinggi maks video/None, CRF H.264, bitrate audio kbps)
PRESET = {
    "low": (None, 18, 192),
    "medium": (1080, 23, 128),
    "high": (480, 30, 64),
    "wa": (720, 28, 96),
}
ALIAS = {"asli": "low", "hemat": "medium", "kecil": "high"}
PESAN_FFMPEG = ("FFmpeg belum terpasang. Pasang dulu, lalu coba lagi: "
                "Windows: winget install Gyan.FFmpeg | "
                "macOS: brew install ffmpeg | "
                "Ubuntu/Debian: sudo apt install ffmpeg")
_DURASI = re.compile(r"Duration:\s*(\d+):(\d+):([\d.]+)")
_WAKTU = re.compile(r"\btime=(\d+):(\d+):([\d.]+)")


def ffmpeg_ada() -> bool:
    return shutil.which("ffmpeg") is not None


def nama_akhir(sumber: Path, tujuan: Path) -> Path:
    """Video jadi MP4 (H.264/AAC); WAV/FLAC jadi M4A; MP3/M4A tetap."""
    akhiran = sumber.suffix.lower()
    if akhiran in EKSTENSI_VIDEO:
        return tujuan.with_suffix(".mp4")
    if akhiran in (".wav", ".flac"):
        return tujuan.with_suffix(".m4a")
    return tujuan


def _detik(cocok) -> float:
    return int(cocok.group(1)) * 3600 + int(cocok.group(2)) * 60 \
        + float(cocok.group(3))


def kompres(sumber: Path, tujuan: Path, preset="medium", kualitas=None,
            tanpa_exif=False, progres=None) -> Path:
    """Kompres satu video/audio. `progres(persen)` dipanggil 0-100
    selama FFmpeg jalan (persen dari durasi masukan)."""
    if not ffmpeg_ada():
        raise RuntimeError(PESAN_FFMPEG)
    tinggi, crf, kbps = PRESET[ALIAS.get(preset.lower(), preset.lower())]
    if kualitas is not None:  # 1-100 -> CRF 48-18, audio 32-320 kbps
        crf = round(48 - kualitas * 0.3)
        kbps = round(32 + kualitas * 2.88)
    akhir = nama_akhir(sumber, tujuan)
    akhir.parent.mkdir(parents=True, exist_ok=True)
    if sumber.suffix.lower() in EKSTENSI_VIDEO:
        tengah = []
        if tinggi:
            tengah += ["-vf", f"scale=-2:'min(ih,{tinggi})'"]
        tengah += ["-c:v", "libx264", "-crf", str(crf), "-preset", "medium",
                   "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", f"{kbps}k",
                   "-movflags", "+faststart"]
    else:
        codec = "libmp3lame" if akhir.suffix.lower() == ".mp3" else "aac"
        tengah = ["-vn", "-c:a", codec, "-b:a", f"{kbps}k"]
    return _encode(sumber, akhir, tengah, tanpa_exif, progres)


def _encode(sumber, akhir, tengah, tanpa_exif=False, progres=None):
    """Jalankan satu encode FFmpeg ke `akhir`, progress persen durasi."""
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-i", str(sumber),
           "-map_metadata", "-1" if tanpa_exif else "0"] + tengah + \
        ["-y", str(akhir)]
    # stderr dibaca baris demi baris: baris statistik FFmpeg membawa
    # time=..., header masukan membawa Duration: ...; persennya dari situ.
    # Baris lain disimpan ekornya untuk pesan gagal. Tanpa shell, jadi
    # aman di Windows CMD maupun saat keluaran dipipa (bukan TTY).
    proses = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, text=True,
                              errors="replace")
    durasi = None
    ekor = []
    if progres:
        progres(0)
    for baris in proses.stderr:
        baris = baris.strip()
        if not baris:
            continue
        cocok = _DURASI.search(baris)
        if cocok:
            durasi = _detik(cocok)
        cocok = _WAKTU.search(baris)
        if cocok and durasi:
            if progres:
                progres(min(99, int(_detik(cocok) / durasi * 100)))
            continue  # baris statistik bukan pesan galat
        ekor.append(baris)
        del ekor[:-5]
    if proses.wait() != 0:
        akhir.unlink(missing_ok=True)
        raise RuntimeError("FFmpeg gagal: " +
                           (ekor[-1][:200] if ekor else "file rusak?"))
    if progres:
        progres(100)
    return akhir


# Target ukuran: bitrate dihitung dari durasi, hasil diverifikasi,
# diulang lebih rendah bila masih kegedean (maks 4 percobaan).
# Batas minimum layak: video 100 kbps/240p, audio 24 kbps; target
# di bawah hasil lantai itu dilaporkan belum masuk.
LANTAI_VIDEO_KBPS = 100
LANTAI_AUDIO_KBPS = 24
MAKS_PERCOBAAN = 4


def _probe(sumber):
    """(durasi detik, ada trek audio) dari header FFmpeg; tanpa
    ffprobe supaya cukup FFmpeg saja yang wajib terpasang."""
    hasil = subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-i", str(sumber)],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
        errors="replace")
    cocok = _DURASI.search(hasil.stderr)
    if not cocok:
        raise RuntimeError("durasi tidak terbaca (file rusak?)")
    return _detik(cocok), "Audio:" in hasil.stderr


def kompres_target(sumber: Path, tujuan: Path, target: int,
                   tanpa_exif=False, progres=None):
    """Kompres video/audio supaya hasil <= target byte sebisa mungkin.

    Balikkan (path hasil, masuk_target, ukuran hasil). Bitrate dari
    durasi, tiap hasil diverifikasi ukurannya; kegedean diulang
    lebih rendah, kekecilan jauh diulang lebih tinggi sekali,
    maks 4 percobaan. Mustahil di atas lantai layak: hasil
    terkecil tetap disimpan, masuk_target False."""
    if not ffmpeg_ada():
        raise RuntimeError(PESAN_FFMPEG)
    akhir = nama_akhir(sumber, tujuan)
    akhir.parent.mkdir(parents=True, exist_ok=True)
    video = sumber.suffix.lower() in EKSTENSI_VIDEO
    durasi, ada_audio = _probe(sumber)
    if durasi <= 0:
        raise RuntimeError("durasi tidak terbaca (file rusak?)")
    # 3% cadangan overhead kontainer MP4/M4A/MP3.
    total = target * 8 / durasi / 1000 * 0.97
    terkecil = None  # (ukuran, path sementara)
    naik_sudah = False
    for percobaan in range(MAKS_PERCOBAAN):
        if video:
            audio_kbps = round(min(128, max(LANTAI_AUDIO_KBPS,
                                            total * 0.12))) \
                if ada_audio else 0
            video_kbps = max(LANTAI_VIDEO_KBPS,
                             round(total - audio_kbps))
            tinggi = 1080 if video_kbps >= 2500 else 720 \
                if video_kbps >= 1200 else 480 if video_kbps >= 600 \
                else 360 if video_kbps >= 300 else 240
            tengah = ["-vf", f"scale=-2:'min(ih,{tinggi})'",
                      "-c:v", "libx264", "-b:v", f"{video_kbps}k",
                      "-maxrate", f"{video_kbps}k",
                      "-bufsize", f"{video_kbps * 2}k",
                      "-preset", "medium", "-pix_fmt", "yuv420p"]
            tengah += ["-c:a", "aac", "-b:a", f"{audio_kbps}k"] \
                if ada_audio else ["-an"]
            tengah += ["-movflags", "+faststart"]
            lantai = video_kbps <= LANTAI_VIDEO_KBPS and \
                audio_kbps <= LANTAI_AUDIO_KBPS
        else:
            kbps = max(LANTAI_AUDIO_KBPS, min(320, round(total)))
            codec = "libmp3lame" if akhir.suffix.lower() == ".mp3" \
                else "aac"
            tengah = ["-vn", "-c:a", codec, "-b:a", f"{kbps}k"]
            lantai = kbps <= LANTAI_AUDIO_KBPS
        sementara = akhir.with_stem(akhir.stem + f".coba{percobaan}")
        try:
            _encode(sumber, sementara, tengah, tanpa_exif, progres)
        except Exception:
            sementara.unlink(missing_ok=True)
            if terkecil:
                terkecil[1].unlink(missing_ok=True)
            raise
        ukuran_hasil = sementara.stat().st_size
        if ukuran_hasil <= target and not (
                ukuran_hasil < target * 0.75 and not naik_sudah
                and percobaan + 1 < MAKS_PERCOBAAN):
            # Hasil percobaan ini yang dipakai (kualitas terbaik
            # yang masuk), cadangan terkecil dibuang.
            if terkecil:
                terkecil[1].unlink(missing_ok=True)
            sementara.replace(akhir)
            return akhir, True, ukuran_hasil
        if terkecil is None or ukuran_hasil < terkecil[0]:
            if terkecil:
                terkecil[1].unlink(missing_ok=True)
            terkecil = (ukuran_hasil, sementara)
        else:
            sementara.unlink(missing_ok=True)
        if ukuran_hasil <= target:
            # Jauh di bawah target: coba bitrate lebih tinggi
            # sekali demi kualitas, hasil ini tetap cadangan.
            naik_sudah = True
            total *= min(2.0, target / ukuran_hasil * 0.95)
            continue
        if lantai:
            break  # sudah batas minimum layak, tetap kegedean
        total *= target / ukuran_hasil * 0.97
    masuk = terkecil[0] <= target  # cadangan sempat masuk target
    terkecil[1].replace(akhir)
    return akhir, masuk, terkecil[0]

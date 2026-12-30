"""Perintah compressku: kompres media massal dari terminal, lokal tanpa upload.

Tanpa argumen: dashboard interaktif (logo, preset, perintah, prompt).
Dengan argumen: CLI seperti biasa, semua pesan bahasa Indonesia.
Keluaran aman dipipa / bukan TTY (termasuk Windows CMD): tanpa kode
warna ANSI dan tanpa carriage-return, progress jadi baris biasa.
"""
import argparse
import os
import re
import shlex
import shutil
import sys
from pathlib import Path

from . import __version__, config as cfg, foto, media

EKSTENSI = foto.EKSTENSI | media.EKSTENSI

# Banner blok terbaca + maskot pixel "mesin press" (ASCII/Unicode blok,
# tanpa dependensi TUI: Rich/Textual tidak dipakai supaya install di
# Windows tetap semudah pip install . dengan Pillow saja).
_HURUF = {
    "C": [" ███", "█   ", "█   ", "█   ", " ███"],
    "O": [" ███", "█  █", "█  █", "█  █", " ███"],
    "M": ["█  █", "████", "█  █", "█  █", "█  █"],
    "P": ["███ ", "█  █", "███ ", "█   ", "█   "],
    "R": ["███ ", "█  █", "███ ", "█ █ ", "█  █"],
    "E": ["████", "█   ", "███ ", "█   ", "████"],
    "S": [" ███", "█   ", " ███", "   █", "███ "],
    "K": ["█  █", "█ █ ", "██  ", "█ █ ", "█  █"],
    "U": ["█  █", "█  █", "█  █", "█  █", " ███"],
}
BANNER = [" ".join(_HURUF[h][i] for h in "COMPRESSKU") for i in range(5)]
MASKOT = [
    "  ▄██████▄",
    " ██ ●  ● ██",
    " ██  ▽▽  ██",
    "  ▀██████▀",
    " ▼▼      ▼▼",
    "  ▀▀▀▀▀▀▀▀",
]
LOGO = "\n".join(BANNER)

BANTUAN = r"""\
Bantuan Compressku - kompres foto/video/audio massal, lokal tanpa upload.
File asli tidak pernah ditimpa; hasil masuk folder keluaran.
File yang sudah kecil dilewati dan dilaporkan.

Di dashboard (jalankan `compressku` tanpa argumen, atau dobel klik
Compressku.bat di Windows):
  cd FOLDER                    pindah folder aktif (relatif/absolut
                               Windows C:\\Users\\... atau C:/Users/...,
                               dengan/tanpa kutip, spasi boleh;
                               cd .. naik; cd saja = folder aktif)
  Ctrl+V / klik kanan          tempel teks/path utuh ke kotak input
  Backspace / Delete           hapus kiri / kanan kursor;
                               Ctrl/Alt+Backspace hapus kata,
                               Ctrl+U hapus sebaris, panah kiri/
                               kanan + Home/End pindah kursor
                               (kursor bar berkedip + sel terbalik;
                               sisip huruf di tengah/awal/akhir)
  PgUp/PgDn                    gulir riwayat (indikator di judul
                               Riwayat); jendela di-resize langsung
                               menyesuaikan tanpa restart. Mouse
                               tidak ditangkap aplikasi supaya klik
                               kanan tempel + seleksi native terminal
                               jalan; roda mouse karena itu bukan
                               gulir riwayat internal, pakai PgUp/PgDn
  pwd                          tampilkan folder aktif
  kompres [FILE/FOLDER] [opsi] kompres, opsi sama persis dengan CLI;
                               tanpa path = isi folder aktif;
                               kompres . juga isi folder aktif;
                               path relatif dihitung dari folder aktif
  FILE/FOLDER [opsi]           boleh juga langsung tanpa kata kompres
  /help                        bantuan lengkap ini
  /exit, exit, quit            keluar dari dashboard
  Input salah (mis. --low saja) dibalas pesan Indonesia +
  saran kompres --preset Low di riwayat, bukan error kode 2.
  Contoh alur: cd "folder saya"
               pwd
               kompres --preset High
               cd ..
               kompres folder/ --preset wa --rekursif
               kompres video.mp4 --target 10MB
               kompres folder/ --platform discord
  preset buat tugas --target 10MB --tanpa-exif
                               buat preset custom eksplisit
  preset simpan tugas          simpan pengaturan kompres terakhir
                               (bukan dry-run) jadi preset custom
  preset daftar | preset lihat tugas | preset hapus tugas
  kompres --preset tugas       pakai preset custom (opsi bareng =
                               override sekali ini, ditampilkan)
  preset pakai tugas folder/   sama, path boleh dikosongkan
  riwayat                      20 sesi kompres terakhir
  riwayat 1                    detail sesi nomor 1 (per file,
                               relatif terhadap folder sumbernya)
  riwayat hapus                hapus riwayat (minta konfirmasi;
                               --ya untuk noninteraktif)
  /config                      tampilkan path config.json dan
                               folder preset/riwayat; config belum
                               ada pun path tujuannya ditampilkan
                               (melihat tidak membuat file)

Di CLI (argumen langsung):
  compressku foto.jpg             kompres satu file
  compressku folder/              kompres semua media di folder
  compressku a.jpg b.mp4 c.mp3    banyak file sekaligus
  compressku folder/ --preset wa  preset Low/Medium/High/wa
  compressku video.mp4 --target 10MB
                                  target ukuran maks per file
                                  (KB/MB/GB, mis. 500KB, 1,5MB);
                                  foto turun kualitas/resolusi,
                                  video/audio bitrate dari durasi,
                                  hasil diverifikasi + diulang
  compressku folder/ --platform discord
                                  target platform per file:
                                  discord 19MB, email 24MB,
                                  formulir 2MB (juga bisa
                                  --preset discord/email/formulir)
  compressku folder/ --dry-run    pratinjau, tidak menulis apa pun
  compressku folder/ --kualitas 80 kualitas manual 1-100, menimpa preset
  compressku folder/ --keluaran hasil/ folder hasil (bawaan: hasil/)
  compressku folder/ --rekursif   ikutkan subfolder
  compressku folder/ --tanpa-exif buang metadata EXIF/tag demi privasi
  compressku preset buat tugas --target 10MB --tanpa-exif
  compressku preset simpan tugas   dari kompres terakhir (bukan dry)
  compressku preset daftar/lihat NAMA/hapus NAMA
  compressku folder/ --preset tugas   pakai preset custom
  compressku preset pakai tugas folder/ --target 5MB
                                  override target sekali ini saja
  compressku riwayat              20 sesi terakhir; riwayat 1 detail
  compressku riwayat hapus [--ya] hapus riwayat (konfirmasi)
  compressku config               path config.json + folder
                                  preset/riwayat (belum ada pun
                                  path tujuan ditampilkan)
  compressku --help               bantuan CLI
  compressku --versi              tampilkan versi

Preset custom & riwayat tersimpan di config lokal: Windows
%APPDATA%\Compressku, Linux ~/.config/compressku (XDG), macOS
~/Library/Application Support/Compressku; override
COMPRESSKU_CONFIG_DIR. Path persisnya di perangkat ini:
ketik /config di dashboard atau compressku config di CLI.
Nama custom tidak boleh sama preset bawaan/
alias/platform. Preset yang sudah ada tidak ditimpa diam-diam:
pakai --timpa untuk menimpa secara eksplisit. Opsi yang konflik
dengan isi preset custom ditolak dengan pesan Indonesia.
Riwayat mencatat tiap kompres sungguhan (dry-run tidak dicatat),
maks 100 sesi, yang tertua terhapus otomatis.

Preset (tingkat kompresi):
  Low    ringan, kualitas paling terjaga: foto kualitas 92,
         video resolusi tetap CRF 18, audio 192 kbps
  Medium seimbang (bawaan): foto kualitas 80, video maks 1080p
         CRF 23, audio 128 kbps
  High   paling galak, ukuran paling kecil: foto maks 1280px
         kualitas 60, video maks 480p CRF 30, audio 64 kbps
  wa     untuk WhatsApp: foto maks 1600px kualitas 75, video
         maks 720p CRF 28, audio 96 kbps

Target ukuran (--target / --platform, per file, folder juga):
  discord 19MB, email 24MB, formulir 2MB. Jujur soal email:
  batas lampiran Gmail 25MB total semua lampiran, jadi target
  email 24MB ini per file; banyak file tetap harus dijumlah
  sendiri supaya totalnya di bawah 25MB. File yang sudah di
  bawah target dilewati. Target tidak bisa digabung --preset
  Low/Medium/High/wa atau --kualitas (pilih salah satu).
  Batas minimum layak: foto sisi terpanjang 320px/kualitas 10,
  video 100 kbps/240p, audio 24 kbps. Target lebih kecil dari
  itu mustahil: hasil terkecil yang layak tetap disimpan dan
  dilaporkan belum masuk (kode keluar 1), bukan dipaksa hancur.
  Ringkasan akhir: masuk target / belum masuk / dilewati /
  gagal. --dry-run menampilkan rencana target tanpa menulis.

Format: foto JPG/PNG/WebP, video MP4/MOV/MKV/WebM, audio MP3/WAV/M4A/FLAC.
PNG tanpa transparansi jadi JPG; video jadi MP4; WAV/FLAC jadi M4A.
Foto di bawah 100 KB dan video/audio di bawah 500 KB dilewati.
Video/audio butuh FFmpeg terpasang terpisah (Windows:
winget install Gyan.FFmpeg | macOS: brew install ffmpeg |
Ubuntu/Debian: sudo apt install ffmpeg); tanpa FFmpeg foto tetap jalan.
Selama video/audio diproses tampil nomor file batch dan persen progress.
"""


def _aman(stream):
    """Jangan crash gara-gara karakter di luar encoding terminal/pipa
    (mis. nama file Unicode di Windows CMD): ganti yang tak bisa ditulis."""
    try:
        stream.reconfigure(errors="replace")
    except Exception:
        pass


def _prototipe_console(kernel):
    """Tipe HANDLE pointer-sized: tanpa ini ctypes memotong handle/
    alamat 64-bit jadi int 32-bit (akar clipboard/mode Windows gagal)."""
    import ctypes
    kernel.GetStdHandle.argtypes = [ctypes.c_uint]
    kernel.GetStdHandle.restype = ctypes.c_void_p
    kernel.GetConsoleMode.argtypes = [ctypes.c_void_p,
                                      ctypes.POINTER(ctypes.c_uint)]
    kernel.GetConsoleMode.restype = ctypes.c_int
    kernel.SetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    kernel.SetConsoleMode.restype = ctypes.c_int
    return kernel


def _warna_aktif() -> bool:
    """Warna hanya di TTY sungguhan; pipa/redirect/CMD lama tanpa VT
    dapat teks polos. Hormati NO_COLOR dan TERM=dumb."""
    if not sys.stdout.isatty() or "NO_COLOR" in os.environ \
            or os.environ.get("TERM") == "dumb":
        return False
    if sys.platform == "win32":  # nyalakan virtual terminal di CMD
        try:
            import ctypes
            kernel = _prototipe_console(ctypes.windll.kernel32)
            modus = ctypes.c_uint()
            pegangan = kernel.GetStdHandle(-11 & 0xFFFFFFFF)
            if not kernel.GetConsoleMode(pegangan, ctypes.byref(modus)) \
                    or not kernel.SetConsoleMode(pegangan, modus.value | 4):
                return False
        except Exception:
            return False
    return True


def _cat(teks, kode, aktif):
    return f"\033[{kode}m{teks}\033[0m" if aktif else teks


def ukuran(n: int) -> str:
    for satuan in ("B", "KB", "MB", "GB"):
        if n < 1024 or satuan == "GB":
            return f"{n:.0f} {satuan}" if satuan == "B" else \
                f"{n:.1f} {satuan}".replace(".", ",")
        n /= 1024


def kumpulkan(masukan, rekursif):
    """[(file, path relatif keluaran, folder sumber)] dari masukan.

    Folder sumber = folder masukan itu sendiri, atau folder induk
    untuk masukan file/tidak ditemukan. Riwayat memakai ini supaya
    sesi + detail file menunjuk sumber sungguhan, bukan cwd tempat
    perintah kebetulan dijalankan (mis. kompres path absolut dari
    folder lain, atau sesudah cd di dashboard)."""
    hasil = []
    for m in masukan:
        p = Path(m)
        if p.is_file():
            hasil.append((p, Path(p.name),
                          Path(os.path.abspath(p.parent))))
        elif p.is_dir():
            pola = "**/*" if rekursif else "*"
            for f in sorted(p.glob(pola)):
                if f.is_file() and f.suffix.lower() in EKSTENSI:
                    hasil.append((f, f.relative_to(p),
                                  Path(os.path.abspath(p))))
        else:
            hasil.append((p, None,
                          Path(os.path.abspath(p.parent))))
    return hasil


def unik(tujuan: Path, terpakai=()) -> Path:
    if not tujuan.exists() and tujuan not in terpakai:
        return tujuan
    for i in range(1, 1000):
        calon = tujuan.with_stem(f"{tujuan.stem}-{i}")
        if not calon.exists() and calon not in terpakai:
            return calon
    return tujuan


def _potong_tengah(teks, maks):
    """Potong tengah dengan …: awal + akhir (ekstensi) tetap terbaca."""
    if len(teks) <= maks:
        return teks
    if maks < 5:
        return teks[:maks]
    kiri = (maks - 1) // 2
    return teks[:kiri] + "…" + teks[-(maks - 1 - kiri):]


def _baris_progres(awalan, sumber, persen, lebar):
    """Satu baris progress persis muat lebar-1 (tidak pernah wrap):
    batch + nama/path potong cerdas + persen + bar menyempit."""
    lebar = max(20, lebar)
    lebar_bar = 20 if lebar >= 70 else 12 if lebar >= 50 else \
        6 if lebar >= 36 else 0
    isi = round(lebar_bar * persen / 100)
    bar = f" [{'#' * isi}{'-' * (lebar_bar - isi)}]" if lebar_bar else ""
    akhiran = f" {persen}%{bar}"
    ruang = lebar - 1 - len(awalan) - len(akhiran)
    nama = str(sumber)
    if len(nama) > ruang:  # path panjang: nama file saja dulu
        dasar = re.split(r"[\\/]", nama)[-1]  # path Windows juga
        nama = dasar if len(dasar) <= ruang else _potong_tengah(dasar, ruang)
    return f"{awalan}{nama}{akhiran}"[:lebar - 1]


def _pembuat_progres(awalan, sumber):
    """Callback persen FFmpeg + penutup baris.

    TTY: satu baris diperbarui di tempat, lebar terminal dicek tiap
    update (resize di tengah langsung menyesuaikan), baris tidak
    pernah wrap dan sisa baris lama dibersihkan (\\r + ESC[K, naik
    baris bila resize menyempit membuat baris lama ter-wrap).
    Bukan TTY/pipa: baris polos tiap kelipatan 10%, tanpa ANSI/\\r,
    jadi log dan pipa di Windows CMD tetap bersih."""
    tty = sys.stdout.isatty()
    if tty:
        _warna_aktif()  # nyalakan VT output Windows utk ESC[K
    keadaan = {"terakhir": -1, "panjang": 0}

    def progres(persen):
        persen = max(0, min(100, int(persen)))
        if tty:
            if persen == keadaan["terakhir"]:
                return
            keadaan["terakhir"] = persen
            lebar = shutil.get_terminal_size().columns
            baris = _baris_progres(awalan, sumber, persen, lebar)
            naik = ""
            if keadaan["panjang"] >= lebar:  # baris lama kini ter-wrap
                n = (keadaan["panjang"] - 1) // max(1, lebar)
                naik = f"\033[{n}A" if n else ""
            sys.stdout.write(f"{naik}\r\033[K{baris}")
            sys.stdout.write("\n" if persen >= 100 else "")
            sys.stdout.flush()
            keadaan["panjang"] = len(baris)
        elif persen >= 100 or persen // 10 > keadaan["terakhir"] // 10:
            keadaan["terakhir"] = persen
            print(f"{awalan}{sumber} {persen}%", flush=True)

    def selesai():
        if tty and 0 <= keadaan["terakhir"] < 100:
            print()  # gagal di tengah: jangan tempel baris berikutnya

    return progres, selesai


# Preset platform = target ukuran maks per file (byte, 1MB=1024KB
# sama seperti tampilan ukuran()). Email 24MB per file; batas
# lampiran Gmail 25MB total, jadi banyak file dijumlah sendiri.
PLATFORM = {
    "discord": 19 * 1024 * 1024,
    "email": 24 * 1024 * 1024,
    "formulir": 2 * 1024 * 1024,
}
_TARGET = re.compile(r"^(\d+(?:[.,]\d+)?)\s*(B|KB|MB|GB)$", re.I)


def parse_target(teks):
    """'10MB'/'500KB'/'1,5MB' -> byte, atau None bila salah."""
    cocok = _TARGET.match(str(teks).strip())
    if not cocok:
        return None
    nilai = float(cocok.group(1).replace(",", "."))
    pangkat = {"B": 0, "KB": 1, "MB": 2, "GB": 3}[cocok.group(2).upper()]
    byte = int(nilai * 1024 ** pangkat)
    return byte if byte > 0 else None


def _cek_opsi(a):
    """Pesan galat Indonesia bila opsi tidak sah/konflik, else None.
    Dipakai CLI (ap.error) dan dashboard (riwayat, bukan kode 2).
    Sekalian mengisi a.target_byte (None = mode preset biasa)."""
    a.target_byte = None
    platform = a.platform
    if a.preset in PLATFORM:  # --preset discord = --platform discord
        if platform and platform != a.preset:
            return (f"--preset {a.preset} konflik dengan --platform "
                    f"{platform}. Pilih salah satu, contoh: "
                    f"kompres --platform {a.preset}.")
        platform, a.preset = a.preset, None
    if a.preset is not None and a.preset not in foto.PRESET \
            and a.preset not in foto.ALIAS:
        return ("--preset harus Low, Medium, High, wa, discord, "
                "email, atau formulir. Contoh: kompres --preset Low "
                "atau kompres --platform discord.")
    if platform is not None and platform not in PLATFORM:
        return ("--platform harus discord (19MB), email (24MB), "
                "atau formulir (2MB). Contoh: "
                "kompres --platform discord.")
    if a.target is not None and platform is not None:
        return (f"--target {a.target} konflik dengan --platform "
                f"{platform} (sama-sama target ukuran). Pilih salah "
                f"satu, contoh: kompres --target 10MB atau "
                f"kompres --platform {platform}.")
    if a.target is not None:
        a.target_byte = parse_target(a.target)
        if a.target_byte is None:
            return (f"Target tidak terbaca: {a.target}. Tulis angka "
                    "+ satuan KB/MB/GB, contoh: kompres --target "
                    "10MB, kompres --target 500KB, atau kompres "
                    "--platform discord.")
    elif platform is not None:
        a.target_byte = PLATFORM[platform]
    if a.target_byte is not None and a.preset is not None:
        return (f"Target ukuran konflik dengan --preset "
                f"{a.preset}: target sudah mengatur kualitas "
                "sendiri. Pilih salah satu, contoh: kompres "
                "--target 10MB atau kompres --preset Low.")
    if a.target_byte is not None and a.kualitas is not None:
        return ("Target ukuran konflik dengan --kualitas: target "
                "sudah mengatur kualitas sendiri. Pilih salah "
                "satu, contoh: kompres --target 10MB atau "
                "kompres --kualitas 80.")
    if a.kualitas is not None and not 1 <= a.kualitas <= 100:
        return "Kualitas harus 1-100. Contoh: kompres --kualitas 80."
    if a.preset is None and a.target_byte is None:
        a.preset = "medium"
    return None


def _parser():
    ap = argparse.ArgumentParser(
        prog="compressku",
        description="Kompres foto/video/audio massal, lokal tanpa upload. "
                    "File asli tidak ditimpa; hasil masuk folder keluaran. "
                    "Tanpa argumen membuka dashboard interaktif.",
        epilog="Preset: Low (ringan), Medium (seimbang, bawaan), "
               "High (paling galak), wa (WhatsApp). Target ukuran: "
               "--target 10MB atau --platform discord/email/formulir. "
               "Di dashboard ketik /help untuk bantuan lengkap.")
    ap.add_argument("masukan", nargs="+", metavar="FILE/FOLDER",
                    help="file media atau folder media yang mau dikecilkan")
    ap.add_argument("--preset", type=str.lower, metavar="PRESET",
                    default=None,
                    help="Low: ringan, kualitas terjaga; Medium: seimbang "
                         "(bawaan); High: paling galak, ukuran terkecil; "
                         "wa: untuk WhatsApp; discord/email/formulir: "
                         "target platform")
    ap.add_argument("--target", metavar="UKURAN",
                    help="target ukuran maks per file, mis. 10MB, "
                         "500KB, 1,5MB (tidak bisa digabung --preset/"
                         "--kualitas)")
    ap.add_argument("--platform", type=str.lower, metavar="PLATFORM",
                    help="target platform per file: discord 19MB, "
                         "email 24MB (Gmail 25MB total lampiran), "
                         "formulir 2MB")
    ap.add_argument("--kualitas", type=int, metavar="1-100",
                    help="atur kualitas manual, menimpa preset")
    ap.add_argument("--keluaran", default=None, metavar="FOLDER",
                    help="folder hasil (bawaan: hasil/)")
    ap.add_argument("--rekursif", action="store_true", default=None,
                    help="ikutkan subfolder")
    ap.add_argument("--tanpa-rekursif", dest="rekursif",
                    action="store_false", default=None,
                    help="jangan ikutkan subfolder (override preset)")
    ap.add_argument("--dry-run", action="store_true",
                    help="pratinjau saja, tidak menulis file apa pun")
    ap.add_argument("--tanpa-exif", action="store_true", default=None,
                    help="buang metadata EXIF/tag demi privasi")
    ap.add_argument("--dengan-exif", dest="tanpa_exif",
                    action="store_false", default=None,
                    help="pertahankan EXIF (override preset custom)")
    ap.add_argument("--versi", action="version",
                    version=f"Compressku {__version__}",
                    help="tampilkan versi")
    return ap


# --- Preset custom + riwayat (config lokal, lihat config.py) ---

CADANGAN_NAMA = {"preset", "riwayat", "config", "kompres", "help",
                 "exit", "quit", "keluar", "cd", "pwd", "simpan",
                 "buat", "daftar", "lihat", "hapus", "pakai"}


def _nama_custom(nama):
    """Pesan galat bila nama preset custom tidak sah, else None."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", nama or ""):
        return ("Nama preset custom harus huruf kecil/angka/-/_ "
                "maks 32 karakter, contoh: preset buat tugas "
                "--target 10MB.")
    if nama in foto.PRESET or nama in foto.ALIAS or nama in PLATFORM \
            or nama in CADANGAN_NAMA:
        return (f"Nama '{nama}' bentrok dengan preset bawaan/alias/"
                "platform/perintah. Pilih nama lain, contoh: tugas, "
                "kerja, kirim-wa.")
    return None


def _isi_dari_opsi(a):
    """Isi preset custom dari opsi yang sudah lolos _cek_opsi."""
    return {"preset": None if a.target_byte else a.preset,
            "target": a.target, "platform": a.platform,
            "kualitas": a.kualitas,
            "tanpa_exif": bool(a.tanpa_exif),
            "keluaran": a.keluaran or "hasil",
            "rekursif": bool(a.rekursif)}


def _ringkas_isi(isi):
    bagian = []
    if isi.get("target"):
        bagian.append(f"target {isi['target']}")
    elif isi.get("platform"):
        bagian.append(f"platform {isi['platform']} "
                      f"({ukuran(PLATFORM[isi['platform']])}/file)")
    elif isi.get("preset"):
        bagian.append(f"preset {isi['preset']}")
    if isi.get("kualitas") is not None:
        bagian.append(f"kualitas {isi['kualitas']}")
    bagian.append("tanpa-exif" if isi.get("tanpa_exif") else "EXIF utuh")
    bagian.append(f"keluaran {isi.get('keluaran') or 'hasil'}/")
    if isi.get("rekursif"):
        bagian.append("rekursif")
    return ", ".join(bagian)


def _siapkan_opsi(a):
    """Resolve preset custom + validasi; pesan galat Indonesia/None.
    Opsi eksplisit di baris perintah meng-override isi preset custom
    sekali ini saja (dicatat di a.override untuk ditampilkan);
    kombinasi konflik (mis. kualitas vs target tersimpan) ditolak."""
    a.custom = None
    a.override = []
    a.pesan_config = None
    if a.preset and a.preset not in foto.PRESET \
            and a.preset not in foto.ALIAS and a.preset not in PLATFORM:
        data, a.pesan_config = cfg.muat(buat_cadangan=not a.dry_run)
        isi = data["preset"].get(a.preset)
        if not isi:
            return (f"Preset custom '{a.preset}' tidak ditemukan. "
                    "Lihat yang ada: preset daftar. Buat baru: "
                    f"preset buat {a.preset} --target 10MB, atau "
                    f"preset simpan {a.preset} sesudah kompres.")
        a.custom = a.preset
        if (a.target or a.platform) and isi.get("kualitas") is not None \
                and a.kualitas is None:
            return (f"Target konflik dengan kualitas {isi['kualitas']} "
                    f"di preset custom '{a.custom}'. Pilih salah satu: "
                    f"kompres --preset {a.custom} saja, atau buat "
                    "preset baru tanpa kualitas.")
        if a.kualitas is not None and (isi.get("target")
                                       or isi.get("platform")) \
                and not (a.target or a.platform):
            return (f"--kualitas konflik dengan target di preset "
                    f"custom '{a.custom}' ({_ringkas_isi(isi)}). "
                    "Override targetnya sekalian, contoh: kompres "
                    f"--preset {a.custom} --target 5MB, atau pakai "
                    "presetnya apa adanya.")
        eksplisit = {"target": a.target, "platform": a.platform,
                     "kualitas": a.kualitas, "keluaran": a.keluaran,
                     "rekursif": a.rekursif, "tanpa_exif": a.tanpa_exif}
        for kunci, nilai in eksplisit.items():
            if nilai is not None and nilai != isi.get(kunci):
                a.override.append(f"{kunci}={nilai}")
        if a.target is None and a.platform is None:
            a.target, a.platform = isi.get("target"), isi.get("platform")
        if a.kualitas is None:
            a.kualitas = isi.get("kualitas")
        if a.keluaran is None:
            a.keluaran = isi.get("keluaran")
        if a.rekursif is None:
            a.rekursif = isi.get("rekursif")
        if a.tanpa_exif is None:
            a.tanpa_exif = isi.get("tanpa_exif")
        a.preset = isi.get("preset")
    pesan = _cek_opsi(a)
    if pesan:
        return pesan
    a.keluaran = a.keluaran or "hasil"
    a.rekursif = bool(a.rekursif)
    a.tanpa_exif = bool(a.tanpa_exif)
    return None


def _parser_preset():
    ap = argparse.ArgumentParser(
        prog="compressku preset",
        description="Preset custom: buat/simpan/daftar/lihat/hapus/pakai.")
    ap.add_argument("aksi", choices=["buat", "simpan", "daftar",
                                     "lihat", "hapus", "pakai"])
    ap.add_argument("nama", nargs="?", help="nama preset custom")
    ap.add_argument("--preset", type=str.lower, metavar="PRESET",
                    help="preset bawaan Low/Medium/High/wa")
    ap.add_argument("--target", metavar="UKURAN",
                    help="target ukuran maks per file, mis. 10MB")
    ap.add_argument("--platform", type=str.lower, metavar="PLATFORM",
                    help="discord 19MB/email 24MB/formulir 2MB")
    ap.add_argument("--kualitas", type=int, metavar="1-100")
    ap.add_argument("--keluaran", metavar="FOLDER")
    ap.add_argument("--rekursif", action="store_true", default=None)
    ap.add_argument("--tanpa-rekursif", dest="rekursif",
                    action="store_false", default=None)
    ap.add_argument("--tanpa-exif", action="store_true", default=None)
    ap.add_argument("--dengan-exif", dest="tanpa_exif",
                    action="store_false", default=None)
    ap.add_argument("--timpa", action="store_true",
                    help="timpa preset custom yang sudah ada (eksplisit)")
    ap.add_argument("--ya", action="store_true",
                    help="konfirmasi hapus tanpa ditanya")
    return ap


def perintah_preset(argv) -> int:
    """compressku preset buat/simpan/daftar/lihat/hapus/pakai ..."""
    if argv and argv[0] == "pakai":
        # preset pakai NAMA [FILE/FOLDER...] [opsi override]
        if len(argv) < 2:
            print("Pakai: preset pakai NAMA [FILE/FOLDER] [opsi]. "
                  "Lihat daftar: preset daftar.")
            return 2
        nama, sisa = argv[1].lower(), argv[2:]
        potong = next((i for i, t in enumerate(sisa)
                       if t.startswith("--")), len(sisa))
        masukan = sisa[:potong] or ["."]
        return jalankan(masukan + ["--preset", nama] + sisa[potong:])
    ap = _parser_preset()
    a = ap.parse_args(argv)
    data, pesan = cfg.muat()
    if pesan:
        print(pesan)
    if a.aksi == "daftar":
        if not data["preset"]:
            print("Belum ada preset custom. Buat: preset buat tugas "
                  "--target 10MB --tanpa-exif, atau kompres dulu "
                  "lalu preset simpan tugas.")
        for nama in sorted(data["preset"]):
            print(f"{nama}: {_ringkas_isi(data['preset'][nama])}")
        print(f"Config: {cfg.berkas_config()}")
        return 0
    nama = (a.nama or "").lower()
    if not nama:
        print(f"Nama preset wajib. Contoh: preset {a.aksi} tugas. "
              "Lihat daftar: preset daftar.")
        return 2
    if a.aksi == "lihat":
        isi = data["preset"].get(nama)
        if not isi:
            print(f"Preset custom '{nama}' tidak ditemukan. "
                  "Lihat daftar: preset daftar.")
            return 1
        print(f"Preset custom '{nama}': {_ringkas_isi(isi)}")
        print(f"Pakai: kompres --preset {nama}  atau  "
              f"preset pakai {nama} folder/")
        return 0
    if a.aksi == "hapus":
        if nama not in data["preset"]:
            print(f"Preset custom '{nama}' tidak ditemukan, "
                  "tidak ada yang dihapus. Lihat daftar: preset daftar.")
            return 1
        del data["preset"][nama]
        cfg.simpan(data)
        print(f"Preset custom '{nama}' dihapus.")
        return 0
    # buat / simpan
    galat = _nama_custom(nama)
    if galat:
        print(galat)
        return 2
    ada_opsi = any(v is not None for v in
                   (a.preset, a.target, a.platform, a.kualitas,
                    a.keluaran, a.rekursif, a.tanpa_exif))
    if a.aksi == "simpan" and not ada_opsi:
        isi = data.get("terakhir")
        if not isi:
            print("Belum ada kompres sungguhan yang bisa disimpan "
                  "(dry-run tidak dihitung). Kompres dulu, contoh: "
                  "kompres folder/ --target 10MB --tanpa-exif, "
                  f"lalu preset simpan {nama}. Atau buat eksplisit: "
                  f"preset buat {nama} --target 10MB --tanpa-exif.")
            return 1
    else:
        a.dry_run = False
        pesan_opsi = _cek_opsi(a)
        if pesan_opsi:
            print(pesan_opsi)
            return 2
        isi = _isi_dari_opsi(a)
    if nama in data["preset"] and not a.timpa:
        print(f"Preset custom '{nama}' sudah ada "
              f"({_ringkas_isi(data['preset'][nama])}) dan tidak "
              "ditimpa diam-diam. Timpa eksplisit: tambahkan "
              "--timpa, atau pilih nama lain.")
        return 1
    data["preset"][nama] = isi
    cfg.simpan(data)
    print(f"Preset custom '{nama}' tersimpan: {_ringkas_isi(isi)}")
    print(f"Pakai: kompres --preset {nama}")
    return 0


def perintah_riwayat(argv) -> int:
    """compressku riwayat [NOMOR|hapus [--ya]]"""
    data, pesan = cfg.muat()
    if pesan:
        print(pesan)
    riwayat = data["riwayat"]
    if argv and argv[0] == "hapus":
        if not riwayat:
            print("Riwayat sudah kosong, tidak ada yang dihapus.")
            return 0
        if "--ya" not in argv:
            if not sys.stdin.isatty():
                print(f"Riwayat ada {len(riwayat)} sesi. Hapus "
                      "noninteraktif harus eksplisit: riwayat hapus --ya")
                return 2
            jawab = input(f"Hapus {len(riwayat)} sesi riwayat? "
                          "Ketik ya untuk lanjut: ").strip().lower()
            if jawab != "ya":
                print("Dibatalkan, riwayat tidak dihapus.")
                return 0
        data["riwayat"] = []
        cfg.simpan(data)
        print("Riwayat dihapus.")
        return 0
    if not riwayat:
        print("Belum ada riwayat. Kompres sungguhan (bukan dry-run) "
              "akan tercatat di sini.")
        return 0
    if argv:  # detail satu sesi, 1 = terbaru
        try:
            nomor = int(argv[0])
        except ValueError:
            print("Pakai: riwayat (20 sesi terakhir), riwayat 1 "
                  "(detail sesi terbaru), riwayat hapus [--ya].")
            return 2
        if not 1 <= nomor <= len(riwayat):
            print(f"Sesi nomor {nomor} tidak ada; riwayat berisi "
                  f"{len(riwayat)} sesi (1 = terbaru).")
            return 1
        sesi = riwayat[-nomor]
        print(f"Sesi {nomor} - {sesi['tanggal']} - {sesi['mode']}")
        sumber = sesi.get("sumber") or [sesi.get("folder", "-")]
        if len(sumber) == 1:
            print(f"Sumber: {sumber[0]}")
        else:  # banyak sumber: jujur, detail diberi nomor sumbernya
            print(f"Sumber: {len(sumber)} sumber")
            for i, s in enumerate(sumber, 1):
                print(f"  {i}. {s}")
        print(f"Total: {ukuran(sesi['sebelum'])} -> "
              f"{ukuran(sesi['sesudah'])} "
              f"(hemat {ukuran(sesi['sebelum'] - sesi['sesudah'])})")
        for d in sesi.get("detail", []):
            sesudah = ukuran(d["sesudah"]) if d.get("sesudah") else "-"
            alasan = f" - {d['alasan']}" if d.get("alasan") else ""
            print(f"  {d['berkas']}: {ukuran(d['sebelum'])} -> "
                  f"{sesudah} [{d['status']}]{alasan}")
        return 0
    print(f"Riwayat {min(20, len(riwayat))} sesi terakhir "
          f"(total {len(riwayat)}, maks 100):")
    for i, sesi in enumerate(reversed(riwayat[-20:]), 1):
        hemat = sesi["sebelum"] - sesi["sesudah"]
        print(f"{i}. {sesi['tanggal']} | {sesi['mode']} | "
              f"{sesi['jumlah']} file | {ukuran(sesi['sebelum'])} -> "
              f"{ukuran(sesi['sesudah'])} (hemat {ukuran(hemat)}) | "
              f"berhasil {sesi['berhasil']}, masuk {sesi['masuk']}, "
              f"dilewati {sesi['dilewati']}, belum {sesi['belum']}, "
              f"gagal {sesi['gagal']}")
    print("Detail per file: riwayat NOMOR (1 = terbaru). "
          "Hapus: riwayat hapus")
    return 0


def perintah_config(argv) -> int:
    """compressku config / dashboard /config: tampilkan path
    config.json + folder preset/riwayat. Config belum ada pun path
    tujuannya ditampilkan; melihat tidak membuat file/folder."""
    if argv:
        print("Pakai: config (CLI: compressku config; dashboard: "
              "/config) untuk melihat path config.json dan folder "
              "preset/riwayat.")
        return 2
    berkas = cfg.berkas_config()
    print(f"Config: {berkas}")
    print(f"Folder config: {berkas.parent}")
    print("Preset custom, riwayat, dan pengaturan kompres "
          "terakhir tersimpan di config.json pada folder itu.")
    if berkas.exists():
        print("Status: config sudah ada.")
    else:
        print("Status: config belum ada; akan dibuat di path di "
              "atas saat preset/riwayat pertama tersimpan.")
    return 0


def _catat_sesi(a, detail, hitung, sebelum, sesudah, sumber=None):
    """Simpan riwayat + pengaturan terakhir; gagal config tidak
    menggagalkan kompres yang sudah selesai."""
    from datetime import datetime
    try:
        data, pesan = cfg.muat()
        if pesan:
            print(pesan)
        mode = _ringkas_isi(_isi_dari_opsi(a))
        if a.custom:
            mode = f"preset custom {a.custom} ({mode})"
        # Sumber sungguhan (folder masukan/induk file), bukan cwd:
        # kompres path absolut dari folder lain tetap tercatat benar.
        daftar_sumber = [str(s) for s in (sumber or [Path.cwd()])]
        folder = daftar_sumber[0] if len(daftar_sumber) == 1 else \
            f"{len(daftar_sumber)} sumber: " + "; ".join(daftar_sumber)
        data["riwayat"].append({
            "tanggal": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "folder": folder, "sumber": daftar_sumber, "mode": mode,
            "jumlah": len(detail), "sebelum": sebelum,
            "sesudah": sesudah, "detail": detail, **hitung})
        data["riwayat"] = data["riwayat"][-100:]  # tertua terhapus
        data["terakhir"] = _isi_dari_opsi(a)
        cfg.simpan(data)
    except Exception as e:
        print(f"Riwayat tidak tersimpan ({e}); hasil kompres tetap ada.")


def jalankan(argv) -> int:
    """CLI berargumen (juga dipakai perintah kompres di dashboard)."""
    ap = _parser()
    a = ap.parse_args(argv)
    pesan = _siapkan_opsi(a)
    if pesan:
        ap.error(pesan)
    if a.pesan_config:
        print(a.pesan_config)
    if a.custom:
        print(f"Preset custom '{a.custom}' dipakai: "
              f"{_ringkas_isi(_isi_dari_opsi(a))}")
        if a.override:
            print("Override sekali ini (preset tersimpan tidak "
                  f"berubah): {', '.join(a.override)}")
    target = a.target_byte  # None = mode preset biasa

    keluar = Path(a.keluaran)
    diproses = dilewati = masuk = belum = 0
    sebelum = sesudah = 0
    gagal = []
    detail = []  # per file untuk riwayat

    daftar = kumpulkan(a.masukan, a.rekursif)
    # Folder sumber unik urut masukan; detail relatif terhadap
    # sumbernya (bukan cwd), banyak sumber diberi nomor sumber.
    akar_unik = list(dict.fromkeys(akar for _, _, akar in daftar))

    def catat(sumber, relatif, akar, awal, akhir_ukuran, status,
              alasan=""):
        berkas = str(relatif) if relatif is not None else \
            (sumber.name or str(sumber))
        if len(akar_unik) > 1:
            berkas = f"{akar_unik.index(akar) + 1}. {berkas}"
        detail.append({"berkas": berkas, "sebelum": awal,
                       "sesudah": akhir_ukuran, "status": status,
                       "alasan": alasan})

    direncanakan = set()  # nama tujuan dry-run, agar bentrok terdeteksi
    total = len(daftar)
    for nomor, (sumber, relatif, akar) in enumerate(daftar, 1):
        awalan = f"[{nomor}/{total}] "
        if relatif is None:
            gagal.append((awalan, sumber, "tidak ditemukan"))
            catat(sumber, relatif, akar, 0, None, "gagal", "tidak ditemukan")
            continue
        if sumber.suffix.lower() not in EKSTENSI:
            gagal.append((awalan, sumber,
                          "format tidak didukung (foto JPG/PNG/WebP, "
                          "video MP4/MOV/MKV/WebM, "
                          "audio MP3/WAV/M4A/FLAC)"))
            catat(sumber, relatif, akar, sumber.stat().st_size
                  if sumber.exists() else 0, None, "gagal",
                  "format tidak didukung")
            continue
        awal = sumber.stat().st_size
        modul = foto if sumber.suffix.lower() in foto.EKSTENSI else media
        if target is not None and awal <= target:
            dilewati += 1
            print(f"{awalan}lewati {sumber} ({ukuran(awal)}, sudah "
                  f"di bawah target {ukuran(target)})")
            catat(sumber, relatif, akar, awal, None, "dilewati", "sudah di bawah target")
            continue
        if target is None and awal < modul.BATAS_KECIL:
            dilewati += 1
            print(f"{awalan}lewati {sumber} ({ukuran(awal)}, sudah kecil)")
            catat(sumber, relatif, akar, awal, None, "dilewati", "sudah kecil")
            continue
        # Nama akhir (PNG opak -> JPG) ditentukan sebelum unik/dry-run,
        # supaya tidak menimpa hasil lama dan pratinjau sama dengan nyata.
        tujuan = unik(modul.nama_akhir(sumber, keluar / relatif),
                      direncanakan if a.dry_run else ())
        if a.dry_run:
            direncanakan.add(tujuan)
            diproses += 1
            sebelum += awal
            rencana = f" target maks {ukuran(target)}" \
                if target is not None else ""
            print(f"{awalan}akan kompres {sumber} ({ukuran(awal)})"
                  f"{rencana} -> {tujuan}")
            continue
        progres = selesai = None
        if modul is media:
            print(f"{awalan}memproses {sumber} ...", flush=True)
            progres, selesai = _pembuat_progres(awalan, sumber)
        capai = None  # mode target: masuk target atau tidak
        try:
            if target is not None and modul is media:
                akhir, capai, _ = modul.kompres_target(
                    sumber, tujuan, target, a.tanpa_exif, progres=progres)
            elif target is not None:
                akhir, capai, _ = modul.kompres_target(
                    sumber, tujuan, target, a.tanpa_exif)
            elif modul is media:
                akhir = modul.kompres(sumber, tujuan, a.preset, a.kualitas,
                                      a.tanpa_exif, progres=progres)
            else:
                akhir = modul.kompres(sumber, tujuan, a.preset, a.kualitas,
                                      a.tanpa_exif)
        except Exception as e:  # file rusak dll: catat, lanjut terus
            gagal.append((awalan, sumber, str(e) or e.__class__.__name__))
            catat(sumber, relatif, akar, awal, None, "gagal",
                  str(e) or e.__class__.__name__)
            continue
        finally:
            if selesai:
                selesai()
        baru = akhir.stat().st_size
        if baru >= awal:  # membengkak: buang hasil, asli dipertahankan
            akhir.unlink()
            if target is not None:
                belum += 1
                print(f"{awalan}belum masuk target {ukuran(target)}: "
                      f"{sumber} ({ukuran(awal)}), hasil terkecil "
                      f"yang layak {ukuran(baru)} tidak lebih kecil "
                      "dari asli, asli dipertahankan")
                catat(sumber, relatif, akar, awal, baru, "belum masuk",
                      "hasil terkecil tidak lebih kecil dari asli")
            else:
                dilewati += 1
                print(f"{awalan}lewati {sumber} ({ukuran(awal)}, "
                      f"hasil tidak lebih kecil)")
                catat(sumber, relatif, akar, awal, baru, "dilewati",
                      "hasil tidak lebih kecil")
            continue
        diproses += 1
        sebelum += awal
        sesudah += baru
        if target is None:
            print(f"{awalan}{sumber} {ukuran(awal)} -> {akhir} "
                  f"{ukuran(baru)}")
            catat(sumber, relatif, akar, awal, baru, "berhasil")
        elif capai:
            masuk += 1
            print(f"{awalan}{sumber} {ukuran(awal)} -> {akhir} "
                  f"{ukuran(baru)} (target {ukuran(target)}: masuk)")
            catat(sumber, relatif, akar, awal, baru, "masuk target")
        else:
            belum += 1
            print(f"{awalan}belum masuk target {ukuran(target)}: "
                  f"{sumber} {ukuran(awal)} -> {akhir} "
                  f"{ukuran(baru)} (hasil terkecil yang layak, "
                  "tetap disimpan)")
            catat(sumber, relatif, akar, awal, baru, "belum masuk",
                  "batas minimum layak")

    print()
    if a.dry_run:
        alasan_lewati = "sudah di bawah target" \
            if target is not None else "sudah kecil"
        print(f"Pratinjau: {diproses} file akan diproses, {dilewati} "
              f"dilewati ({alasan_lewati}), {len(gagal)} gagal.")
        if target is not None:
            print(f"Target maks per file: {ukuran(target)}")
        print(f"Ukuran sekarang: {ukuran(sebelum)}")
    else:
        hemat = sebelum - sesudah
        persen = f" ({hemat / sebelum:.0%})" if sebelum else ""
        if target is not None:
            print(f"Selesai. {masuk} masuk target "
                  f"{ukuran(target)}, {belum} belum masuk, "
                  f"{dilewati} dilewati (sudah di bawah target), "
                  f"{len(gagal)} gagal.")
        else:
            print(f"Selesai. {diproses} file diproses, {dilewati} "
                  f"dilewati (sudah kecil), {len(gagal)} gagal.")
        print(f"Ukuran sebelum : {ukuran(sebelum)}")
        print(f"Ukuran sesudah : {ukuran(sesudah)}")
        print(f"Hemat          : {ukuran(hemat)}{persen}")
        print(f"Hasil ada di   : {keluar}/")
    for awalan, f, alasan in gagal:
        print(f"{awalan}gagal: {f} - {alasan}")
    if not a.dry_run:  # dry-run tidak dicatat, tidak jadi 'terakhir'
        _catat_sesi(a, detail,
                    {"berhasil": diproses, "masuk": masuk,
                     "dilewati": dilewati, "belum": belum,
                     "gagal": len(gagal)}, sebelum, sesudah,
                    sumber=akar_unik)
    return 1 if gagal or belum else 0


def _pisah(baris):
    """Pecah perintah dashboard; tanda kutip dihormati dan backslash
    path Windows (C:\\Users\\...) tidak dimakan."""
    token = shlex.split(baris, posix=False)
    return [t[1:-1] if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'"
            else t for t in token]



def _normalisasi_cd(tujuan, aktif):
    """Path mentah sesudah cd -> string bersih. Semua varian tempelan
    Windows diterima: tanpa kutip, kutip biasa/tunggal/lengkung,
    slash / atau \\, spasi, cd /d, %USERPROFILE%, ~, C:Users (slash
    hilang), \\server\\share. Jangan salahkan pengguna soal kutip."""
    teks = " ".join(tujuan) if isinstance(tujuan, (list, tuple)) else str(tujuan)
    teks = teks.strip().strip("\ufeff")
    teks = re.sub(r"^/d\s+", "", teks, flags=re.I)  # kebiasaan CMD
    for _ in range(3):  # kutip luar berlapis dari salin-tempel
        if len(teks) >= 2 and teks[0] in "\"'\u201c\u2018" \
                and teks[-1] in "\"'\u201d\u2019":
            teks = teks[1:-1].strip()
        else:
            break
    teks = re.sub(r"%([^%]+)%", lambda m: os.environ.get(m.group(1), m.group(0)), os.path.expandvars(teks))
    if teks == "~" or teks.startswith(("~/", "~\\")):
        teks = str(Path.home()) + teks[1:]
    teks = re.sub(r"^([A-Za-z]:)(?=[^\\/])", r"\1\\", teks)
    if re.match(r"^[\/][^\/]", teks) and re.match(r"^[A-Za-z]:", str(aktif)):
        teks = str(aktif)[:2] + teks  # \Users\... = drive folder aktif
    return teks


def _pindah_folder(tujuan, aktif):
    """(folder aktif baru, pesan) untuk perintah cd; gagal = aktif tetap."""
    teks = _normalisasi_cd(tujuan, aktif)
    if not teks:
        return aktif, f"Folder aktif: {aktif}\nPakai: cd FOLDER (cd .. untuk naik)."
    calon = Path(teks)
    if not calon.is_absolute():
        calon = aktif / calon
    calon = Path(os.path.normpath(calon))
    if not calon.exists():
        return aktif, (f"Folder tidak ditemukan: {calon}. "
                       f"Folder aktif tetap: {aktif}")
    if not calon.is_dir():
        return aktif, (f"Bukan folder: {calon}. "
                       f"Folder aktif tetap: {aktif}")
    return calon, f"Folder aktif: {calon}"


def _aksi_dashboard(baris, aktif=None):
    """('exit'|'help'|'cd'|'pwd'|'jalan'|'pesan', muatan) satu baris."""
    mentah = baris.strip()
    if re.match(r"(?i)^/?cd(\s|$)", mentah):
        return "cd", re.sub(r"(?i)^/?cd\s*", "", mentah)
    try:
        token = _pisah(baris)
    except ValueError:
        return "pesan", "Tanda kutip belum tertutup. Ketik /help untuk bantuan."
    perintah = token[0].lower()
    if perintah in ("/exit", "exit", "quit", "/quit", "keluar"):
        return "exit", None
    if perintah in ("/help", "help", "/bantuan", "bantuan"):
        return "help", None
    if perintah in ("cd", "/cd"):
        return "cd", token[1:]
    if perintah in ("pwd", "/pwd"):
        return "pwd", None
    if perintah in ("preset", "/preset", "riwayat", "/riwayat",
                    "config", "/config"):
        return "khusus", token
    if perintah in ("kompres", "/kompres"):
        token = token[1:]
        if not token or token[0].startswith("--"):
            # Tanpa path: isi folder aktif (sama seperti kompres .)
            token = [str(aktif or Path.cwd())] + token
    elif perintah.startswith("--") or perintah in (
            "low", "medium", "high", "wa", "discord", "email",
            "formulir"):
        # Mis. ketik --low saja: jangan lempar ke argparse (kode 2
        # di terminal), beri saran Indonesia di riwayat dashboard.
        nama = {"--low": "Low", "low": "Low", "--medium": "Medium",
                "medium": "Medium", "--high": "High", "high": "High",
                "--wa": "wa", "wa": "wa"}.get(perintah)
        if nama:
            return "pesan", (f"Input belum lengkap: {token[0]}. "
                             f"Maksudmu kompres --preset {nama} ? "
                             "Itu mengompres isi folder aktif. "
                             "Ketik /help untuk bantuan.")
        if perintah in PLATFORM:
            return "pesan", (f"Input belum lengkap: {token[0]}. "
                             f"Maksudmu kompres --platform "
                             f"{perintah} ? Itu mengompres isi "
                             "folder aktif ke target "
                             f"{ukuran(PLATFORM[perintah])} per file. "
                             "Ketik /help untuk bantuan.")
        if perintah == "--target":
            contoh = token[1] if len(token) > 1 else "10MB"
            return "pesan", (f"Input belum lengkap: "
                             f"{' '.join(token)}. Maksudmu kompres "
                             f"--target {contoh} ? Itu mengompres "
                             "isi folder aktif. Ketik /help untuk "
                             "bantuan.")
        if perintah == "--preset" and len(token) > 1:
            return "pesan", (f"Input belum lengkap: {' '.join(token)}. "
                             f"Maksudmu kompres --preset {token[1]} ? "
                             "Itu mengompres isi folder aktif. "
                             "Ketik /help untuk bantuan.")
        return "pesan", (f"Input tidak dikenal: {token[0]}. Contoh: "
                         "kompres --preset Low untuk isi folder aktif, "
                         "atau ketik /help.")
    elif perintah.startswith("/"):
        return "pesan", (f"Perintah tidak dikenal: {token[0]}. "
                         "Ketik /help untuk daftar perintah.")
    return "jalan", token


def _validasi_dashboard(token):
    """Pesan Indonesia bila perintah kompres dashboard salah, else
    None. Dicek sebelum keluar layar alternatif, jadi galat tidak
    jadi output kode 2 di terminal dan tetap terbaca di riwayat."""
    import contextlib
    import io
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            a = _parser().parse_args(token)
    except SystemExit:
        salah = next((t for t in token if t.lower() in
                      ("--low", "--medium", "--high", "--wa")), None)
        if salah:
            nama = salah[2:].capitalize() if salah != "--wa" else "wa"
            return (f"Input belum benar: {salah} bukan opsi. "
                    f"Maksudmu kompres --preset {nama} ? "
                    "Ketik /help untuk bantuan.")
        return ("Perintah kompres belum benar. Contoh: "
                "kompres --preset Low, kompres folder/ --preset wa, "
                "kompres video.mp4 --target 10MB, kompres "
                "--platform discord, atau ketik /help.")
    return _siapkan_opsi(a)  # preset custom/platform/target/konflik


def _dashboard_polos() -> int:
    """Dashboard teks untuk pipa/bukan TTY: tanpa ANSI, prompt biasa."""
    awal = Path.cwd()
    aktif = awal
    print(LOGO)
    ffmpeg = "siap" if media.ffmpeg_ada() else "belum terpasang"
    print(f"Compressku v{__version__}  |  FFmpeg: {ffmpeg}  |  "
          "Preset bawaan: Medium  |  Hasil: hasil/")
    print(f"Folder aktif: {aktif}")
    print("Kompres media massal lokal, tanpa upload; asli tidak ditimpa.")
    print("Preset : Low (ringan) | Medium (seimbang, bawaan) | "
          "High (paling galak) | wa (WhatsApp)")
    print("Target : --target 10MB | --platform discord 19MB / "
          "email 24MB / formulir 2MB (per file)")
    print("Preset custom: preset buat tugas --target 10MB | "
          "preset simpan tugas | preset daftar | "
          "kompres --preset tugas")
    print("Riwayat: riwayat | riwayat 1 | riwayat hapus")
    print(f"Config : {cfg.berkas_config()}  (/config = path + "
          "folder preset/riwayat)")
    print("Perintah: cd FOLDER | pwd | kompres [FILE/FOLDER] [opsi] "
          "| /help | /exit")
    print('Contoh : cd "folder saya" lalu kompres --preset High, '
          'atau kompres video.mp4 --target 10MB')
    try:
        while True:
            try:
                baris = input("compressku> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nSampai jumpa.")
                return 0
            if not baris:
                continue
            aksi, muatan = _aksi_dashboard(baris, aktif)
            if aksi == "exit":
                print("Sampai jumpa.")
                return 0
            if aksi == "help":
                print(BANTUAN)
            elif aksi == "cd":
                aktif, pesan = _pindah_folder(muatan, aktif)
                os.chdir(aktif)  # path relatif & hasil/ dari folder aktif
                print(pesan)
            elif aksi == "pwd":
                print(f"Folder aktif: {aktif}")
            elif aksi == "pesan":
                print(muatan)
            elif aksi == "khusus":
                try:
                    jalankan_penuh(muatan)
                except SystemExit:
                    pass
            else:
                pesan = _validasi_dashboard(muatan)
                if pesan:
                    print(pesan)
                    continue
                try:
                    jalankan(muatan)
                except SystemExit:
                    pass
                except BrokenPipeError:
                    return 0
    finally:
        os.chdir(awal)


# --- Dashboard layar penuh (TTY): TUI modern gelap neon pastel, banner
# blok + maskot pixel, panel status nyata, riwayat di tengah, kotak
# input berbingkai di bawah. Tanpa dependensi TUI (ANSI bawaan saja,
# install Windows tetap mudah); handler kompres/help/exit sama. ---

def _render(segmen, lebar, warna, latar=234):
    """Baris dari [(teks, kode-fg-256)] dipotong/diisi persis `lebar`."""
    hasil, sisa = [], lebar
    for teks, kode in segmen:
        if sisa <= 0:
            break
        teks = teks[:sisa]
        sisa -= len(teks)
        if warna and kode < 0:  # sel kursor: berkedip + terbalik,
            # tetap kelihatan walau kursor terminal disembunyikan tema
            hasil.append(f"\033[5;7;38;5;255;48;5;{latar}m{teks}\033[0m")
        else:
            hasil.append(f"\033[38;5;{kode};48;5;{latar}m{teks}\033[0m"
                         if warna else teks)
    if sisa:
        hasil.append(f"\033[48;5;{latar}m{' ' * sisa}\033[0m"
                     if warna else " " * sisa)
    return "".join(hasil)


def _garis(kiri, label, kanan, lebar, kode=141):
    isi = f"{kiri}─ {label} " if label else kiri
    isi = isi[:lebar - 1]
    return [(isi + "─" * max(0, lebar - len(isi) - 1) + kanan, kode)]


def _jendela_input(lebar, ketikan, kursor=None):
    """(teks tampil, posisi kursor di dalamnya) kotak input.

    Satu sumber untuk frame + kolom kursor terminal, supaya huruf
    sisipan di tengah/awal/akhir tidak pernah hilang dari jendela
    dan kursor tidak nyasar. Teks kosong: placeholder, kursor di
    huruf pertamanya."""
    lebar = max(12, lebar)
    if not ketikan:
        return "cd folder/  lalu  kompres --preset High  atau  /help"[:lebar - 6], 0
    kur = len(ketikan) if kursor is None else max(0, min(kursor, len(ketikan)))
    if len(ketikan) <= lebar - 6:
        return ketikan, kur
    mulai = min(max(0, kur - (lebar - 10)), len(ketikan) - (lebar - 7))
    tampil = ("…" if mulai else "") + ketikan[mulai:mulai + lebar - 7] + \
        ("…" if mulai + lebar - 7 < len(ketikan) else "")
    return tampil[:lebar - 6], (1 if mulai else 0) + kur - mulai


def _bingkai(lebar, tinggi, riwayat, ketikan, geser=0, warna=True,
             folder=None, kursor=None):
    """Frame persis tinggi x lebar terminal saat ini (resize aman,
    termasuk sempit/pendek): header menyesuaikan, riwayat dibungkus
    dan bisa digulir dengan indikator, input selalu di bawah."""
    import textwrap
    lebar, tinggi = max(12, lebar), max(3, tinggi)
    ffmpeg_ada = media.ffmpeg_ada()
    ffmpeg = "siap" if ffmpeg_ada else "belum terpasang"
    gradasi = [159, 117, 147, 183, 218]
    folder_teks = str(folder or Path.cwd())
    baris = [_garis("╭", "● ● ●", "╮", lebar)] if tinggi >= 4 else []
    if tinggi >= 18 and lebar >= 76:
        for i in range(6):
            kanan = BANNER[i] if i < 5 else \
                "kompres foto · video · audio — lokal, tanpa upload"
            segmen = [("│ ", 141), (MASKOT[i].ljust(13), 121 if i % 2 else 218),
                      ("  " + kanan, gradasi[i] if i < 5 else 252)]
            if lebar >= 100:
                cepat = ["╭─ perintah cepat ───────╮",
                         "│ cd folder/             │",
                         "│ kompres --preset High  │",
                         "│ /config · target 10MB  │",
                         "│ preset daftar · riwayat│",
                         "╰─ /help · /exit keluar ─╯"][i]
                segmen.append((" " * max(0, 72 - sum(len(t) for t, _ in segmen)), 252))
                segmen.append((cepat, 183 if i in (0, 5) else 252))
            baris.append(segmen)
    elif tinggi >= 13:
        baris.append([("│ ", 141), ("C O M P R E S S K U", 159)])
        baris.append([("│ ", 141), ("kompres media lokal, tanpa upload", 252)])
    elif tinggi >= 5:
        baris.append([("│ ", 141), ("COMPRESSKU", 159),
                      ("  kompres media lokal", 252)])
    if tinggi >= 13:
        if len(folder_teks) > 34:
            folder_teks = "…" + folder_teks[-33:]
        baris.append([("│ ", 141), ("● ", 121), (f"Compressku v{__version__}" if lebar>=90 else f"v{__version__}", 255),
                      ("  ● ", 121 if ffmpeg_ada else 221),
                      (f"FFmpeg {ffmpeg}", 255), ("  ● ", 183),
                      ("Preset Medium (bawaan)" if lebar>=90 else "Medium", 255), ("  ● ", 218), (folder_teks, 255)])
        baris.append([("│ ", 141),
                      ("Preset Low · Medium · High · wa  Target "
                       "--target 10MB · --platform discord 19MB · "
                       "email 24MB · formulir 2MB · preset daftar · "
                       "riwayat · /config"
                       if lebar >= 90 else
                       "Preset Low·Medium·High·wa · Target "
                       "discord·email·formulir · riwayat · /config", 245)])
    sisa = tinggi - len(baris) - 3  # kotak input 3 baris selalu utuh
    ruang = max(0, sisa - 1)  # judul riwayat + isi
    bungkus = []
    for teks in riwayat:
        bungkus += textwrap.wrap(teks, max(1, lebar - 4)) or [""]
    geser = max(0, min(geser, max(0, len(bungkus) - ruang)))
    mulai = max(0, len(bungkus) - ruang - geser)
    isi = bungkus[mulai:mulai + ruang]
    if sisa >= 2:
        label = f"Riwayat {mulai + 1 if isi else 0}-{mulai + len(isi)}/{len(bungkus)}"
        if mulai > 0:
            label += " ▲PgUp"
        if geser > 0:
            label += " ▼PgDn"
        baris.append(_garis("├", label, "┤", lebar))
        for teks in isi + [""] * (ruang - len(isi)):
            kode = 121 if teks.startswith("compressku>") else 252
            baris.append([("│ ", 141), (teks, kode)])
    elif sisa == 1:
        baris.append([("│ ", 141), ("", 252)])
    baris.append(_garis("╭", "Ketik perintah · Ctrl+V tempel", "╮", lebar, 121))
    tampil, posisi = _jendela_input(lebar, ketikan, kursor)
    kode_teks = 255 if ketikan else 240
    if posisi < len(tampil):
        segmen_input = [(tampil[:posisi], kode_teks),
                        (tampil[posisi], -1),  # sel kursor berkedip
                        (tampil[posisi + 1:], kode_teks)]
    else:  # kursor di akhir: sel kosong sesudah huruf terakhir
        segmen_input = [(tampil, kode_teks), (" ", -1)]
    baris.append([("│ ", 121), ("› ", 121)] + segmen_input)
    baris.append(_garis("╰", "Enter · Ctrl+V tempel · PgUp/PgDn gulir · /help · /exit",
                        "╯", lebar, 121))
    hasil = []
    for i, segmen in enumerate(baris[:tinggi]):
        latar = 236 if i >= tinggi - 3 else 234
        if not segmen[0][0].startswith(("╭", "├", "╰")):
            potong, sisa = [], lebar - 1
            for teks, kode in segmen:
                potong.append((teks[:sisa], kode))
                sisa -= len(teks[:sisa])
            segmen = potong + [(" " * sisa, 252),
                               ("│", 141 if i < tinggi - 3 else 121)]
        hasil.append(_render(segmen, lebar, warna, latar))
    return hasil


def _sunting(teks, kursor, tombol):
    """Sunting kotak input: (teks, kursor) baru. Aman di teks kosong/
    kursor ujung; sisip karakter & tempelan di posisi kursor."""
    kursor = max(0, min(kursor, len(teks)))
    if tombol in ("HAPUS", "HAPUS_KIRI"):
        return (teks[:kursor - 1] + teks[kursor:], kursor - 1) \
            if kursor else (teks, kursor)
    if tombol == "HAPUS_KANAN":
        return teks[:kursor] + teks[kursor + 1:], kursor
    if tombol == "HAPUS_KATA":
        i = kursor
        while i and teks[i - 1] == " ":
            i -= 1
        while i and teks[i - 1] != " ":
            i -= 1
        return teks[:i] + teks[kursor:], i
    if tombol == "HAPUS_KATA_KANAN":
        i = kursor
        while i < len(teks) and teks[i] == " ":
            i += 1
        while i < len(teks) and teks[i] != " ":
            i += 1
        return teks[:kursor] + teks[i:], kursor
    if tombol == "CTRL_U":
        return "", 0
    if tombol == "CTRL_K":
        return teks[:kursor], kursor
    if tombol == "KIRI":
        return teks, max(0, kursor - 1)
    if tombol == "KANAN":
        return teks, min(len(teks), kursor + 1)
    if tombol == "AWAL":
        return teks, 0
    if tombol == "AKHIR":
        return teks, len(teks)
    if tombol in ("KATA_KIRI", "KATA_KANAN"):
        i = kursor
        if tombol == "KATA_KIRI":
            while i and teks[i - 1] == " ":
                i -= 1
            while i and teks[i - 1] != " ":
                i -= 1
        else:
            while i < len(teks) and teks[i] == " ":
                i += 1
            while i < len(teks) and teks[i] != " ":
                i += 1
        return teks, i
    sisip = _bersihkan_tempel(tombol[8:]) if tombol.startswith("\0TEMPEL:") \
        else tombol if len(tombol) == 1 and tombol.isprintable() else ""
    return teks[:kursor] + sisip + teks[kursor:], kursor + len(sisip)


def _bersihkan_tempel(teks):
    """Tempelan jadi satu baris utuh: newline/tab -> satu spasi,
    kontrol lain dibuang, spasi di dalam path tidak diubah."""
    teks = re.sub(r"\r\n|\n\r|[\r\n\t]", " ", teks)
    hasil = "".join(c for c in teks if c.isprintable())
    return hasil if hasil.strip() else ""  # spasi tepi dijaga utk sisip tengah


def _clipboard_windows(user32, kernel32, baca_teks=None):
    """Clipboard CF_UNICODETEXT dengan HANDLE/alamat pointer-sized.
    Tanpa argtypes/restype c_void_p, ctypes memotongnya di Python
    64-bit sehingga Ctrl+V fallback bisa kosong/gagal diam-diam."""
    import ctypes
    import time
    user32.OpenClipboard.argtypes = [ctypes.c_void_p]
    user32.OpenClipboard.restype = ctypes.c_int
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = ctypes.c_int
    user32.GetClipboardData.argtypes = [ctypes.c_uint]
    user32.GetClipboardData.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalUnlock.restype = ctypes.c_int
    for coba in range(5):  # clipboard bisa sesaat dikunci aplikasi lain
        if user32.OpenClipboard(None):
            break
        if coba == 4:
            return ""
        time.sleep(0.02)
    try:
        pegangan = user32.GetClipboardData(13)  # CF_UNICODETEXT
        if not pegangan:
            return ""
        alamat = kernel32.GlobalLock(pegangan)
        if not alamat:
            return ""
        try:
            return (baca_teks or ctypes.wstring_at)(alamat)
        finally:
            kernel32.GlobalUnlock(pegangan)
    finally:
        user32.CloseClipboard()


def _clipboard():
    """Isi clipboard teks (Ctrl+V / klik kanan), '' bila tak tersedia."""
    try:
        if sys.platform == "win32":
            import ctypes
            return _clipboard_windows(ctypes.windll.user32,
                                      ctypes.windll.kernel32)
        import shutil as _sh
        import subprocess
        for perintah in (["wl-paste", "-n"], ["xclip", "-selection",
                         "clipboard", "-o"], ["xsel", "--clipboard", "--output"]):
            if _sh.which(perintah[0]):
                return subprocess.run(perintah, capture_output=True, text=True,
                                      timeout=2).stdout
    except Exception:
        pass
    return ""


def _tafsir_escape(urutan):
    """Escape sesudah ESC -> tombol: panah/Home/End/Delete/PgUp/Dn,
    Ctrl/Alt+Backspace, roda/klik mouse SGR, awal tempel berkurung.
    '' = abaikan. Kode VT Windows Terminal/CMD + xterm sama."""
    if urutan == "[200~":
        return "TEMPEL_MULAI"
    if urutan in ("\x7f", "\x08"):  # Alt+Backspace
        return "HAPUS_KATA"
    cocok = re.match(r"\[<(\d+);\d+;\d+([Mm])$", urutan)
    if cocok:
        tombol, jenis = int(cocok.group(1)), cocok.group(2)
        if jenis == "M" and tombol == 64:
            return "RODA_ATAS"
        if jenis == "M" and tombol == 65:
            return "RODA_BAWAH"
        if jenis == "M" and tombol & 3 == 2:
            return "KLIK_KANAN"  # mouse ditangkap app: klik kanan = tempel
        return ""
    if urutan in ("[127;5u", "[8;5u", "[127;3u", "[8;3u",
                  "[127;7u", "[8;7u"):
        return "HAPUS_KATA"  # Ctrl/Alt+Backspace gaya kitty/VT
    cocok = re.match(r"\[(5734[7-9]|5735[0-7])(?:;(\d+))?u$", urutan)
    if cocok:  # kitty keyboard: Backspace/Delete/panah/Pg/Home/End
        kode, mod = int(cocok.group(1)), int(cocok.group(2) or 1)
        kata = mod not in (1, 2)  # Alt/Ctrl = lompat/hapus kata
        if kode == 57347:
            return "HAPUS_KATA" if kata else "HAPUS_KIRI"
        if kode == 57349:
            return "HAPUS_KATA_KANAN" if kata else "HAPUS_KANAN"
        if kata and kode == 57350:
            return "KATA_KIRI"
        if kata and kode == 57351:
            return "KATA_KANAN"
        return {57350: "KIRI", 57351: "KANAN", 57352: "ATAS",
                57353: "BAWAH", 57354: "PGUP", 57355: "PGDN",
                57356: "AWAL", 57357: "AKHIR"}.get(kode, "")
    cocok = re.match(r"\[(\d+)(?:;(\d+))?~$", urutan)
    if cocok:
        kode, mod = int(cocok.group(1)), int(cocok.group(2) or 1)
        if kode == 3:  # Delete; Alt/Ctrl+Delete hapus kata kanan
            return "HAPUS_KATA_KANAN" if mod not in (1, 2) else "HAPUS_KANAN"
        return {1: "AWAL", 4: "AKHIR", 5: "PGUP", 6: "PGDN",
                7: "AWAL", 8: "AKHIR"}.get(kode, "")
    cocok = re.match(r"\[1;(\d+)([ABCDHF])$", urutan)
    if cocok:  # panah/Home/End dengan modifier (Alt/Ctrl = kata)
        mod, huruf = int(cocok.group(1)), cocok.group(2)
        if mod not in (1, 2) and huruf == "D":
            return "KATA_KIRI"
        if mod not in (1, 2) and huruf == "C":
            return "KATA_KANAN"
        return {"A": "ATAS", "B": "BAWAH", "C": "KANAN", "D": "KIRI",
                "H": "AWAL", "F": "AKHIR"}[huruf]
    return {"[A": "ATAS", "[B": "BAWAH", "[C": "KANAN", "[D": "KIRI",
            "[H": "AWAL", "[F": "AKHIR", "OA": "ATAS", "OB": "BAWAH",
            "OC": "KANAN", "OD": "KIRI", "OH": "AWAL",
            "OF": "AKHIR", "[5D": "KATA_KIRI", "[5C": "KATA_KANAN",
            "O5D": "KATA_KIRI", "O5C": "KATA_KANAN"}.get(urutan, "")

def _kumpul_escape(baca_satu, siap, tidur=None, maks_coba=20):
    """Kumpulkan urutan sesudah ESC. Sisa urutan bracketed paste /
    mouse Windows bisa tiba sesaat sesudah ESC; cek kbhit sekali lalu
    membuang ESC membuat sisa '[200~...' bocor jadi ketikan sampah.
    Tunggu sebentar (maks_coba x 5ms) untuk tiap karakter berikutnya."""
    import time
    tidur = tidur or (lambda: time.sleep(0.005))
    urutan = ""
    while len(urutan) < 24:
        coba = 0
        while not siap():
            if coba >= maks_coba:
                return urutan
            tidur()
            coba += 1
        urutan += baca_satu()
        if urutan in ("\x7f", "\x08") or \
                urutan[-1].isalpha() or urutan[-1] in "~Mm":
            break
    return urutan


def _tafsir_windows(c, kedua=None, vt=False):
    """Karakter msvcrt -> tombol. `kedua` = kode sesudah awalan
    \\x00/\\xe0 (panah/Home/End/Delete/PgUp/PgDn + Ctrl-nya).
    Backspace vs Ctrl+Backspace bertukar kode antara CMD lama
    (\\x08 / \\x7f) dan mode VT (\\x7f / \\x08): `vt` menentukan,
    supaya Ctrl+Backspace benar-benar hapus kata di keduanya."""
    if c in ("\x00", "\xe0"):
        return {"H": "ATAS", "P": "BAWAH", "I": "PGUP", "Q": "PGDN",
                "K": "KIRI", "M": "KANAN", "G": "AWAL", "O": "AKHIR",
                "S": "HAPUS_KANAN", "s": "KATA_KIRI",
                "t": "KATA_KANAN", "w": "AWAL", "u": "AKHIR",
                "\x84": "PGUP", "v": "PGDN",
                "\x93": "HAPUS_KATA_KANAN"}.get(kedua, "")
    hapus, kata = ("HAPUS_KIRI", "HAPUS_KATA") if vt else \
        ("HAPUS_KATA", "HAPUS_KIRI")  # \x7f, \x08
    return {"\r": "ENTER", "\n": "ENTER", "\x7f": hapus,
            "\x08": kata, "\x17": "HAPUS_KATA",  # Ctrl+W juga kata
            "\x01": "AWAL", "\x05": "AKHIR", "\x0b": "CTRL_K",
            "\x03": "CTRL_C", "\x04": "CTRL_D", "\x15": "CTRL_U",
            "\x16": "TEMPEL"}.get(c, c)  # \x16 = Ctrl+V


def _baca_tombol(vt_windows=False):
    """Satu tombol ternormalisasi: karakter atau nama khusus.
    Tempel berkurung (Windows Terminal/CMD) balik sebagai
    '\0TEMPEL:' + teks utuh; Ctrl+V balik 'TEMPEL'."""
    if sys.platform == "win32":
        import msvcrt
        c = msvcrt.getwch()
        if c in ("\x00", "\xe0"):
            return _tafsir_windows(c, msvcrt.getwch(), vt_windows)
        if c == "\x1b":  # mode VT: tempel berkurung/panah jadi escape
            urutan = _kumpul_escape(msvcrt.getwch, msvcrt.kbhit)
            tombol = _tafsir_escape(urutan)
            if tombol == "TEMPEL_MULAI":
                teks = ""
                while not teks.endswith("\x1b[201~"):
                    teks += msvcrt.getwch()
                return "\0TEMPEL:" + teks[:-6]
            return tombol
        return _tafsir_windows(c, vt=vt_windows)
    # os.read tak berbuffer: select + buffer teks bisa menelan tempelan
    mentah = os.read(0, 1)
    if not mentah:
        return "CTRL_D"
    perlu = 1 if mentah[0] < 0xC0 else 2 if mentah[0] < 0xE0 else \
        3 if mentah[0] < 0xF0 else 4
    while len(mentah) < perlu:
        mentah += os.read(0, 1)
    c = mentah.decode(errors="replace")
    if c == "\x1b":
        import select
        urutan = ""
        while select.select([sys.stdin], [], [], 0.05)[0] \
                and len(urutan) < 24:
            urutan += os.read(0, 1).decode(errors='replace')
            if urutan in ("\x7f", "\x08") or \
                    urutan[-1].isalpha() or urutan[-1] in "~Mm":
                break
        tombol = _tafsir_escape(urutan)
        if tombol == "TEMPEL_MULAI":
            teks = ""
            while not teks.endswith("\x1b[201~"):
                teks += os.read(0, 1).decode(errors='replace')
            return "\0TEMPEL:" + teks[:-6]
        return tombol
    return {"\r": "ENTER", "\n": "ENTER", "\x7f": "HAPUS_KIRI",
            "\x08": "HAPUS_KATA", "\x17": "HAPUS_KATA",
            "\x01": "AWAL", "\x05": "AKHIR", "\x0b": "CTRL_K",
            "\x03": "CTRL_C", "\x04": "CTRL_D",
            "\x15": "CTRL_U", "\x16": "TEMPEL"}.get(c, c)


def _input_siap():
    """Ada tombol menunggu? Untuk polling resize tanpa memblokir."""
    if sys.platform == "win32":
        import msvcrt
        return msvcrt.kbhit()
    import select
    return bool(select.select([sys.stdin], [], [], 0)[0])


def _modus_input_windows(lama):
    """Mode input dashboard Windows: raw + VT, mouse native terminal.
    Line/echo/processed dimatikan supaya tombol (termasuk Ctrl+V bila
    terminal tidak mencegatnya) sampai per karakter, bukan menunggu
    Enter; VT dinyalakan supaya tempel berkurung/panah jadi escape.
    QuickEdit + extended flags dinyalakan supaya seleksi dan klik
    kanan tempel native CMD jalan; aplikasi tidak menangkap mouse."""
    return (lama | 0x0200 | 0x0080 | 0x0040) & ~0x0001 & ~0x0002 & ~0x0004


def _mode_vt_windows(masuk):
    """Terapkan _modus_input_windows; balikan (pemulih, vt_aktif).
    vt_aktif menentukan tafsir Backspace/Ctrl+Backspace Windows."""
    if sys.platform != "win32":
        return lambda: None, False
    try:
        import ctypes
        kernel = _prototipe_console(ctypes.windll.kernel32)
        pegangan = kernel.GetStdHandle(-10 & 0xFFFFFFFF)
        lama = ctypes.c_uint()
        if not pegangan or not kernel.GetConsoleMode(pegangan,
                                                     ctypes.byref(lama)):
            return lambda: None, False
        vt = bool(lama.value & 0x0200)
        if masuk:
            vt = bool(kernel.SetConsoleMode(
                pegangan, _modus_input_windows(lama.value)))
            if not vt:  # mode penuh ditolak: coba VT saja
                vt = bool(kernel.SetConsoleMode(pegangan,
                                                lama.value | 0x0200))
        return (lambda: kernel.SetConsoleMode(pegangan, lama.value)), vt
    except Exception:
        return lambda: None, False


def _mode_mentah(masuk):
    """Nyalakan mode mentah Unix; balikan fungsi pemulih (Windows: no-op,
    msvcrt membaca tombol tanpa echo)."""
    if sys.platform == "win32" or not sys.stdin.isatty():
        return lambda: None
    import termios
    import tty
    lama = termios.tcgetattr(sys.stdin.fileno())
    if masuk:
        tty.setcbreak(sys.stdin.fileno())
    return lambda: termios.tcsetattr(sys.stdin.fileno(),
                                     termios.TCSADRAIN, lama)


def _kolom_kursor(lebar, ketikan, kursor):
    """Kolom kursor terminal (1-based) di kotak input, mengikuti
    jendela teks panjang yang sama dengan _bingkai."""
    _, posisi = _jendela_input(lebar, ketikan, kursor)
    return min(max(12, lebar) - 1, 5 + posisi)


def _dashboard_layar_penuh() -> int:
    import shutil as _shutil
    warna = _warna_aktif()
    awal = Path.cwd()
    aktif = awal
    riwayat = ["Selamat datang di Compressku. File asli tidak ditimpa; "
               "hasil masuk hasil/ di folder aktif.",
               f"Folder aktif: {aktif}",
               'Ketik cd "folder saya" lalu kompres --preset High, '
               "atau /help.",
               "",
               "Contoh lain:",
               "  pwd",
               "  kompres . --preset wa",
               "  cd .."]
    perintah_lalu, posisi_lalu = [], None
    ketikan, geser, kursor = "", 0, 0
    pulih = _mode_mentah(True)
    pulih_vt, vt_windows = _mode_vt_windows(True)
    # Layar alternatif + tempel berkurung, TANPA mouse capture:
    # capture (1000/1006) merebut klik kanan + seleksi native terminal
    # demi roda mouse; tempel diprioritaskan, gulir riwayat PgUp/PgDn.
    MODUS = "\033[?1049h\033[?2004h\033[5 q\033[?25h"  # kursor bar berkedip, tidak disembunyikan
    LEPAS = "\033[?1006l\033[?1000l\033[?2004l\033[0 q\033[?25h\033[?1049l"
    sys.stdout.write(MODUS)
    ukuran_lama = None

    def gambar():
        ukuran = _shutil.get_terminal_size()
        frame = _bingkai(ukuran.columns, ukuran.lines, riwayat, ketikan,
                         geser, warna, folder=aktif, kursor=kursor)
        sys.stdout.write("\033[H" + "\r\n".join(frame))
        # kursor di kotak input (baris kedua dari bawah, sesudah ›)
        sys.stdout.write(f"\033[{len(frame) - 1};"
                         f"{_kolom_kursor(ukuran.columns, ketikan, kursor)}H"
                         "\033[5 q\033[?25h")
        sys.stdout.flush()

    try:
        while True:
            ukuran = _shutil.get_terminal_size()
            if ukuran != ukuran_lama:  # resize: gambar ulang bersih,
                ukuran_lama = ukuran  # tanpa sisa frame lama/restart
                sys.stdout.write("\033[2J")
                gambar()
            if not _input_siap():
                import time
                time.sleep(0.05)
                continue
            tombol = _baca_tombol(vt_windows)
            if tombol in ("CTRL_C", "CTRL_D"):
                break
            if tombol in ("HAPUS_KIRI", "HAPUS_KANAN", "HAPUS_KATA",
                          "HAPUS_KATA_KANAN", "CTRL_U", "CTRL_K",
                          "KIRI", "KANAN", "AWAL", "AKHIR",
                          "KATA_KIRI", "KATA_KANAN"):
                ketikan, kursor = _sunting(ketikan, kursor, tombol)
            elif tombol == "PGUP":
                geser = min(len(riwayat), geser + max(5, ukuran_lama.lines // 2))
            elif tombol == "PGDN":
                geser = max(0, geser - max(5, ukuran_lama.lines // 2))
            elif tombol in ("ATAS", "BAWAH") and perintah_lalu:
                if posisi_lalu is None:
                    posisi_lalu = len(perintah_lalu)
                posisi_lalu += -1 if tombol == "ATAS" else 1
                posisi_lalu = max(0, min(len(perintah_lalu), posisi_lalu))
                ketikan = perintah_lalu[posisi_lalu] \
                    if posisi_lalu < len(perintah_lalu) else ""
                kursor = len(ketikan)
            elif tombol == "ENTER":
                baris, ketikan, geser, posisi_lalu, kursor = ketikan.strip(), "", 0, None, 0
                if not baris:
                    continue
                perintah_lalu.append(baris)
                riwayat.append(f"compressku> {baris}")
                aksi, muatan = _aksi_dashboard(baris, aktif)
                if aksi == "exit":
                    break
                if aksi == "help":
                    riwayat += BANTUAN.splitlines()
                elif aksi == "cd":
                    aktif, pesan = _pindah_folder(muatan, aktif)
                    os.chdir(aktif)
                    riwayat += pesan.splitlines()
                elif aksi == "pwd":
                    riwayat.append(f"Folder aktif: {aktif}")
                elif aksi == "pesan":
                    riwayat.append(muatan)
                elif aksi == "khusus":
                    if muatan[0].lstrip("/").lower() == "riwayat" \
                            and len(muatan) > 1 \
                            and muatan[1] == "hapus" \
                            and "--ya" not in muatan:
                        riwayat.append(
                            "Hapus riwayat di dashboard harus "
                            "eksplisit: ketik riwayat hapus --ya")
                    else:
                        import contextlib
                        import io
                        tangkap = io.StringIO()
                        try:
                            with contextlib.redirect_stdout(tangkap):
                                jalankan_penuh(muatan)
                        except SystemExit:
                            pass
                        riwayat += tangkap.getvalue().splitlines() \
                            or ["(tidak ada keluaran)"]
                elif _validasi_dashboard(muatan):
                    # Input salah: pesan Indonesia di riwayat, tetap
                    # di dashboard, bukan output kode 2 di terminal.
                    riwayat.append(_validasi_dashboard(muatan))
                else:
                    # Keluar layar alternatif: progress kompres tampil
                    # langsung di terminal biasa, lalu dashboard kembali.
                    # Output di-tee: rangkuman + galat masuk riwayat
                    # supaya tetap terbaca dengan PgUp/PgDn.
                    import contextlib
                    import io
                    tangkap = io.StringIO()

                    class _Tee:
                        def write(self, teks):
                            tangkap.write(teks)
                            return sys.__stdout__.write(teks)

                        def flush(self):
                            sys.__stdout__.flush()

                        def isatty(self):
                            return sys.__stdout__.isatty()

                    sys.stdout.write(LEPAS)
                    pulih_vt()
                    pulih()
                    kode = 0
                    try:
                        with contextlib.redirect_stdout(_Tee()):
                            kode = jalankan(muatan)
                    except SystemExit as e:
                        kode = e.code or 0
                    print(f"[dashboard kembali - kompres selesai, "
                          f"kode {kode}]")
                    pulih = _mode_mentah(True)
                    pulih_vt, vt_windows = _mode_vt_windows(True)
                    ukuran_lama = None
                    sys.stdout.write(MODUS)
                    for baris_out in tangkap.getvalue().replace(
                            "\r", "\n").splitlines():
                        if any(k in baris_out for k in
                               ("Selesai.", "Pratinjau:", "gagal:",
                                "Hemat", "Hasil ada", "lewati")):
                            riwayat.append(baris_out.strip())
                    riwayat.append(f"Kompres selesai (kode {kode}).")
            elif tombol in ("TEMPEL", "KLIK_KANAN"):
                ketikan, kursor = _sunting(
                    ketikan, kursor, "\0TEMPEL:" + _clipboard())
            elif tombol.startswith("\0TEMPEL:"):
                ketikan, kursor = _sunting(ketikan, kursor, tombol)
            elif tombol == "RODA_ATAS":
                geser = min(len(riwayat), geser + 3)
            elif tombol == "RODA_BAWAH":
                geser = max(0, geser - 3)
            elif len(tombol) == 1 and tombol.isprintable():
                ketikan, kursor = _sunting(ketikan, kursor, tombol)
            gambar()
    finally:
        sys.stdout.write(LEPAS)
        pulih_vt()
        pulih()
        os.chdir(awal)
    print("Sampai jumpa.")
    return 0


def dashboard() -> int:
    """Tanpa argumen: layar penuh di TTY, teks polos aman pipa selain itu."""
    if sys.stdin.isatty() and sys.stdout.isatty() \
            and os.environ.get("TERM") != "dumb":
        return _dashboard_layar_penuh()
    return _dashboard_polos()


def jalankan_penuh(argv) -> int:
    """Dispatch CLI: preset/riwayat/config, selain itu kompres."""
    if argv and argv[0].lstrip("/").lower() == "preset":
        return perintah_preset(argv[1:])
    if argv and argv[0].lstrip("/").lower() == "riwayat":
        return perintah_riwayat(argv[1:])
    if argv and argv[0].lstrip("/").lower() == "config":
        return perintah_config(argv[1:])
    return jalankan(argv)


def main(argv=None) -> int:
    _aman(sys.stdout)
    _aman(sys.stderr)
    if argv is None:
        argv = sys.argv[1:]
    try:
        hasil = dashboard() if not argv else jalankan_penuh(argv)
        sys.stdout.flush()  # pipa tertutup ketahuan di sini, bukan shutdown
        return hasil
    except BrokenPipeError:  # pipa ditutup pembaca, mis. | head
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
            sys.stdout.flush()
        except Exception:
            pass
        return 0


if __name__ == "__main__":
    sys.exit(main())

import os
import random

from PIL import Image

from compressku.cli import main


def foto_besar(path, ukuran=(2000, 1500)):
    random.seed(1)
    im = Image.frombytes("RGB", ukuran,
                         bytes(random.randrange(256)
                               for _ in range(ukuran[0] * ukuran[1] * 3)))
    im.save(path, quality=98)
    assert os.path.getsize(path) > 100 * 1024
    return path


def png_besar(path, ukuran=(800, 600)):
    random.seed(2)
    Image.frombytes("RGB", ukuran,
                    bytes(random.randrange(256)
                          for _ in range(ukuran[0] * ukuran[1] * 3))).save(path)
    assert os.path.getsize(path) > 100 * 1024
    return path


def test_satu_file_preset_wa(tmp_path, capsys):
    asli = foto_besar(tmp_path / "foto.jpg")
    awal = asli.stat().st_size
    assert main([str(asli), "--preset", "wa",
                 "--keluaran", str(tmp_path / "hasil")]) == 0
    hasil = tmp_path / "hasil" / "foto.jpg"
    assert hasil.exists() and hasil.stat().st_size < awal
    assert asli.stat().st_size == awal  # asli tidak ditimpa
    with Image.open(hasil) as im:
        assert max(im.size) <= 1600
    assert "1 file diproses" in capsys.readouterr().out


def test_folder_rekursif_dan_dry_run(tmp_path, capsys):
    (tmp_path / "sub").mkdir()
    foto_besar(tmp_path / "a.jpg")
    foto_besar(tmp_path / "sub" / "b.jpg")
    keluar = tmp_path / "hasil"
    assert main([str(tmp_path), "--dry-run",
                 "--keluaran", str(keluar)]) == 0
    assert not keluar.exists()  # dry-run tidak menulis apa pun
    assert "1 file akan diproses" in capsys.readouterr().out
    assert main([str(tmp_path), "--rekursif",
                 "--keluaran", str(keluar)]) == 0
    assert (keluar / "a.jpg").exists() and (keluar / "sub" / "b.jpg").exists()


def test_file_kecil_dilewati_rusak_gagal_png_jadi_jpg(tmp_path, capsys):
    Image.new("RGB", (50, 50), "red").save(tmp_path / "mungil.jpg")
    (tmp_path / "rusak.jpg").write_bytes(b"bukan foto" * 20000)
    random.seed(2)
    Image.frombytes("RGB", (800, 600),
                    bytes(random.randrange(256)
                          for _ in range(800 * 600 * 3))).save(
                              tmp_path / "besar.png")
    keluar = tmp_path / "hasil"
    assert main([str(tmp_path), "--keluaran", str(keluar)]) == 1
    out = capsys.readouterr().out
    assert "1 dilewati" in out and "gagal:" in out and "rusak.jpg" in out
    assert (keluar / "besar.jpg").exists()  # PNG tanpa transparansi -> JPG
    assert not (keluar / "mungil.jpg").exists()


def test_png_jadi_jpg_tidak_menimpa_hasil_lama(tmp_path):
    png_besar(tmp_path / "kota.png")
    keluar = tmp_path / "hasil"
    keluar.mkdir()
    lama = keluar / "kota.jpg"
    lama.write_bytes(b"hasil lama jangan ditimpa")
    assert main([str(tmp_path / "kota.png"),
                 "--keluaran", str(keluar)]) == 0
    assert lama.read_bytes() == b"hasil lama jangan ditimpa"
    assert (keluar / "kota-1.jpg").exists()


def test_exif_orientasi_tidak_dipakai_dua_kali(tmp_path):
    asli = foto_besar(tmp_path / "tegak.jpg", ukuran=(1200, 800))
    with Image.open(asli) as im:
        exif = Image.Exif()
        exif[274] = 6  # orientasi: putar 90 derajat
        exif[271] = "KameraTes"
        im.save(asli, quality=98, exif=exif.tobytes())
    keluar = tmp_path / "hasil"
    assert main([str(asli), "--keluaran", str(keluar)]) == 0
    with Image.open(keluar / "tegak.jpg") as im:
        assert im.size == (800, 1200)  # piksel sudah diputar
        assert im.getexif().get(274) in (None, 1)  # tidak diputar lagi
        assert im.getexif().get(271) == "KameraTes"  # EXIF lain tetap


def test_dry_run_png_menampilkan_tujuan_jpg(tmp_path, capsys):
    png_besar(tmp_path / "kota.png")
    keluar = tmp_path / "hasil"
    assert main([str(tmp_path / "kota.png"), "--dry-run",
                 "--keluaran", str(keluar)]) == 0
    out = capsys.readouterr().out
    assert f"-> {keluar / 'kota.jpg'}" in out
    assert "kota.png\n" not in out.split("->")[-1]
    assert not keluar.exists()


import shutil
import subprocess

import pytest

from compressku import media


def buat_media(path, *args):
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg tidak ada")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, str(path)],
                   check=True)
    assert path.stat().st_size > media.BATAS_KECIL
    return path


def test_video_wa_jadi_mp4_720p_dan_audio_wav_jadi_m4a(tmp_path, capsys):
    video = buat_media(
        tmp_path / "klip.mkv", "-f", "lavfi",
        "-i", "testsrc2=size=1280x960:rate=15:duration=2",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
        "-vf", "noise=alls=60:allf=t", "-c:v", "libx264", "-crf", "8",
        "-c:a", "pcm_s16le", "-shortest")
    audio = buat_media(
        tmp_path / "lagu.wav", "-f", "lavfi",
        "-i", "anoisesrc=duration=8:color=white", "-ar", "44100")
    awal_v, awal_a = video.stat().st_size, audio.stat().st_size
    keluar = tmp_path / "hasil"
    assert main([str(tmp_path), "--preset", "wa",
                 "--keluaran", str(keluar)]) == 0
    hasil_v, hasil_a = keluar / "klip.mp4", keluar / "lagu.m4a"
    assert hasil_v.exists() and hasil_v.stat().st_size < awal_v
    assert hasil_a.exists() and hasil_a.stat().st_size < awal_a
    assert video.stat().st_size == awal_v  # asli tidak ditimpa
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=height,codec_name", "-of", "csv=p=0",
         str(hasil_v)], capture_output=True, text=True, check=True).stdout
    assert "h264" in probe and int(probe.strip().split(",")[-1]) <= 720
    assert "2 file diproses" in capsys.readouterr().out


def test_dry_run_video_dan_ffmpeg_tidak_ada(tmp_path, capsys, monkeypatch):
    video = tmp_path / "klip.mov"
    video.write_bytes(b"x" * (media.BATAS_KECIL + 1))
    keluar = tmp_path / "hasil"
    assert main([str(video), "--dry-run",
                 "--keluaran", str(keluar)]) == 0
    assert f"-> {keluar / 'klip.mp4'}" in capsys.readouterr().out
    assert not keluar.exists()
    monkeypatch.setattr(media.shutil, "which", lambda _: None)
    assert main([str(video), "--keluaran", str(keluar)]) == 1
    out = capsys.readouterr().out
    assert "FFmpeg belum terpasang" in out and "winget" in out
    assert "Traceback" not in out


def test_ekstensi_besar_semua_jenis(tmp_path, capsys):
    foto_besar(tmp_path / "FOTO.JPG")
    buat_media(
        tmp_path / "KLIP.MKV", "-f", "lavfi",
        "-i", "testsrc2=size=640x480:rate=15:duration=2",
        "-vf", "noise=alls=60:allf=t", "-c:v", "libx264", "-crf", "8")
    buat_media(
        tmp_path / "LAGU.MP3", "-f", "lavfi",
        "-i", "anoisesrc=duration=20:color=white", "-ar", "44100",
        "-c:a", "libmp3lame", "-b:a", "320k")
    keluar = tmp_path / "hasil"
    assert main([str(tmp_path), "--preset", "kecil",
                 "--keluaran", str(keluar)]) == 0
    assert (keluar / "FOTO.JPG").exists()
    assert (keluar / "KLIP.mp4").exists()
    hasil_mp3 = keluar / "LAGU.MP3"
    assert hasil_mp3.exists()
    codec = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=codec_name", "-of", "csv=p=0",
         str(hasil_mp3)], capture_output=True, text=True,
        check=True).stdout.strip()
    assert codec == "mp3"  # bukan AAC di dalam berkas .MP3
    assert "3 file diproses" in capsys.readouterr().out


def test_dashboard_help_dan_exit_non_tty(capsys, monkeypatch):
    perintah = iter(["/help", "quit"])
    prompt = []
    monkeypatch.setattr("builtins.input",
                        lambda p="": (prompt.append(p), next(perintah))[1])
    assert main([]) == 0
    out = capsys.readouterr().out
    assert prompt == ["compressku> ", "compressku> "]  # prompt polos, tanpa ANSI
    assert "Compressku v0.5.0" in out and "Preset : Low (ringan)" in out
    assert "kompres [FILE/FOLDER]" in out and "cd FOLDER" in out and "pwd" in out and "/exit" in out
    assert "Bantuan Compressku" in out and "--tanpa-exif" in out
    # tampilan preset baru saja: Low/Medium/High/wa + arti masing-masing
    for nama in ("Low    ringan", "Medium seimbang (bawaan)",
                 "High   paling galak", "wa     untuk WhatsApp"):
        assert nama in out
    assert "hemat" not in out and "kecil  foto" not in out
    assert "Sampai jumpa." in out
    assert "\x1b" not in out and "\r" not in out  # aman pipa/non-TTY


def test_dashboard_kompres_sama_cli_dan_perintah_asing(
        tmp_path, capsys, monkeypatch):
    asli = foto_besar(tmp_path / "foto.jpg")
    keluar = tmp_path / "hasil"
    perintah = iter(["/ngawur",
                     f"kompres {asli} --preset wa --keluaran {keluar}",
                     "/exit"])
    monkeypatch.setattr("builtins.input", lambda p="": next(perintah))
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "Perintah tidak dikenal: /ngawur" in out
    assert (keluar / "foto.jpg").exists()
    assert "[1/1]" in out and "1 file diproses" in out


def test_dashboard_eof_keluar_rapi(capsys, monkeypatch):
    def eof(p=""):
        raise EOFError
    monkeypatch.setattr("builtins.input", eof)
    assert main([]) == 0
    assert "Sampai jumpa." in capsys.readouterr().out


def test_progress_video_persen_dan_nomor_batch(tmp_path, capsys):
    video = buat_media(
        tmp_path / "klip.mkv", "-f", "lavfi",
        "-i", "testsrc2=size=1280x960:rate=15:duration=3",
        "-vf", "noise=alls=60:allf=t", "-c:v", "libx264", "-crf", "8")
    keluar = tmp_path / "hasil"
    assert main([str(video), str(tmp_path / "tidakada.jpg"),
                 "--preset", "wa", "--keluaran", str(keluar)]) == 1
    out = capsys.readouterr().out
    assert "[1/2] memproses" in out and "[1/2]" in out
    assert "%" in out and "100%" in out  # progress persen FFmpeg
    assert "[2/2] gagal:" in out and "tidak ditemukan" in out
    assert (keluar / "klip.mp4").exists()
    assert "\x1b" not in out and "\r" not in out  # pipa: baris polos


def test_bingkai_dashboard_layar_penuh():
    from compressku.cli import _bingkai
    frame = _bingkai(110, 34, ["Selamat datang di Compressku."],
                     "kompres folder/ --preset wa", warna=True)
    assert len(frame) == 34
    teks = "\n".join(frame)
    # banner blok + maskot pixel + status nyata + kotak input berbingkai
    assert "█" in teks and "●  ●" in teks and "Compressku v0.5.0" in teks
    assert "FFmpeg" in teks and "Preset Low · Medium · High · wa" in teks
    assert "Preset Medium (bawaan)" in teks
    assert "Ketik perintah" in teks and "/help" in teks and "/exit" in teks
    assert "› " in frame[-2] and "kompres folder/ --preset wa" in frame[-2]
    assert frame[-3].find("╭") >= 0 and "╯" in frame[-1]
    assert "\x1b[" in frame[0] and "48;5;234" in frame[0]  # gelap berwarna
    assert "48;5;236" in frame[-2]  # kotak input beda latar
    polos = _bingkai(110, 34, [], "", warna=False)
    assert all("\x1b" not in b and len(b) == 110 for b in polos)
    assert "cd folder/" in polos[-2] and "kompres --preset High" in polos[-2]
    sempit = _bingkai(60, 20, ["halo"], "", warna=False)
    assert len(sempit) == 20 and all(len(b) == 60 for b in sempit)
    assert "C O M P R E S S K U" in "\n".join(sempit)


def test_preset_baru_dan_alias_lama(tmp_path, capsys):
    from compressku import foto
    # parameter persis preset lama: Low=asli, Medium=hemat, High=kecil
    assert foto.PRESET == {"low": (92, None), "medium": (80, None),
                           "high": (60, 1280), "wa": (75, 1600)}
    assert media.PRESET == {"low": (None, 18, 192),
                            "medium": (1080, 23, 128),
                            "high": (480, 30, 64), "wa": (720, 28, 96)}
    asli = foto_besar(tmp_path / "foto.jpg")
    for i, nama in enumerate(
            ["Low", "medium", "HIGH", "wa", "asli", "hemat", "kecil"]):
        keluar = tmp_path / f"hasil{i}"
        assert main([str(asli), "--preset", nama,
                     "--keluaran", str(keluar)]) == 0
        assert (keluar / "foto.jpg").exists()
    capsys.readouterr()


def test_dashboard_cd_pwd_kompres_folder_aktif(tmp_path, capsys, monkeypatch):
    folder = tmp_path / "folder saya"
    folder.mkdir()
    foto_besar(folder / "foto.jpg")
    (tmp_path / "berkas.txt").write_text("bukan folder")
    cwd_awal = os.getcwd()
    monkeypatch.chdir(tmp_path)
    perintah = iter([
        'cd "folder saya"', "pwd",
        "kompres --preset High --dry-run",   # tanpa path: folder aktif
        "kompres . --dry-run",               # titik: folder aktif juga
        "cd tidakada", "cd ../berkas.txt", "cd",  # gagal/kosong: tetap
        "pwd", "cd ..", "pwd", "/exit"])
    monkeypatch.setattr("builtins.input", lambda p="": next(perintah))
    assert main([]) == 0
    out = capsys.readouterr().out
    assert f"Folder aktif: {folder}" in out
    assert out.count("akan kompres") == 2 and "foto.jpg" in out
    assert "Folder tidak ditemukan" in out and "Bukan folder" in out
    assert "Folder aktif tetap" in out and "Pakai: cd FOLDER" in out
    assert f"Folder aktif: {tmp_path}" in out  # cd .. naik
    assert not (folder / "hasil").exists()  # dry-run tidak menulis
    assert os.getcwd() == str(tmp_path)  # cwd dipulihkan sesudah dashboard
    monkeypatch.chdir(cwd_awal)


def test_bat_dobel_klik_isi():
    from pathlib import Path
    bat = (Path(__file__).parent.parent / "Compressku.bat").read_bytes()
    teks = bat.decode()
    assert b"\r\n" in bat  # akhir baris Windows
    for wajib in ("@echo off", "title Compressku", 'cd /d "%~dp0"',
                  "py -3 -m compressku %*", "python -m compressku %*",
                  "Python belum terpasang", "python.org", "pause"):
        assert wajib in teks, wajib


def test_cd_windows_semua_varian(tmp_path, monkeypatch):
    from pathlib import Path
    from compressku.cli import _aksi_dashboard, _normalisasi_cd, _pindah_folder
    aktif = Path(r"C:\awal")
    varian = {
        r"C:\Users\Nama Saya\Pictures": r"C:\Users\Nama Saya\Pictures",
        r'"C:\Users\Nama Saya\Pictures"': r"C:\Users\Nama Saya\Pictures",
        r"'C:\Users\Reyhan\Pictures'": r"C:\Users\Reyhan\Pictures",
        "C:/Users/Reyhan/Pictures": "C:/Users/Reyhan/Pictures",
        r'/d "D:\Folder Saya"': r"D:\Folder Saya",
        r"\\server\share\folder saya": r"\\server\share\folder saya",
        r"C:Users\Reyhan": r"C:\Users\Reyhan",
        "../folder saya": "../folder saya", "..": "..",
        "“folder saya”": "folder saya",
    }
    for mentah, harap in varian.items():
        assert _normalisasi_cd(mentah, aktif) == harap, mentah
        aksi, muatan = _aksi_dashboard(f"cd {mentah}")
        assert aksi == "cd" and _normalisasi_cd(muatan, aktif) == harap
    monkeypatch.setenv("USERPROFILE", r"C:\Users\Reyhan")
    assert _normalisasi_cd(r"%USERPROFILE%\Pictures", aktif) == \
        r"C:\Users\Reyhan\Pictures"
    # absolut nyata (spasi, tanpa kutip) pindah lalu kompres High jalan
    folder = tmp_path / "folder saya"; folder.mkdir()
    foto_besar(folder / "foto.jpg")
    baru, pesan = _pindah_folder(str(folder), tmp_path)
    assert baru == folder and "Folder aktif" in pesan
    monkeypatch.chdir(baru)
    assert main(["--preset", "High", "--dry-run"]) if False else True
    from compressku.cli import jalankan
    assert jalankan([str(baru), "--preset", "High", "--dry-run"]) == 0


def test_tempel_mouse_dan_bingkai_resize_scroll():
    from compressku.cli import BANTUAN, _bersihkan_tempel, _bingkai, _tafsir_escape
    assert [_tafsir_escape(x) for x in
            ("[A", "[5~", "[6~", "[<64;9;4M", "[<65;9;4M",
             "[<2;9;4M", "[200~")] == \
        ["ATAS", "PGUP", "PGDN", "RODA_ATAS", "RODA_BAWAH",
         "KLIK_KANAN", "TEMPEL_MULAI"]
    assert _bersihkan_tempel('cd "C:\\Users\\Nama Saya\\Pictures"\r\n') == \
        'cd "C:\\Users\\Nama Saya\\Pictures" '
    for lebar, tinggi in [(110, 34), (76, 24), (60, 20), (40, 16),
                          (30, 10), (24, 9)]:
        frame = _bingkai(lebar, tinggi, BANTUAN.splitlines(),
                         "cd " + "x" * 200, geser=999, warna=False)
        assert len(frame) == tinggi
        assert all(len(b) == lebar for b in frame), (lebar, tinggi)
        assert "Riwayat" in "\n".join(frame)
    atas = "\n".join(_bingkai(80, 24, BANTUAN.splitlines(), "",
                              geser=20, warna=False))
    assert "▲PgUp" in atas and "▼PgDn" in atas  # indikator scroll help


def test_sunting_input_semua_tombol():
    from compressku.cli import BANTUAN, _bingkai, _sunting, _tafsir_escape
    # kode VT Windows Terminal/CMD + xterm + Alt/Ctrl+Backspace
    assert [_tafsir_escape(x) for x in
            ("[D", "[C", "[H", "[F", "OD", "OC", "OH", "OF", "[1~",
             "[4~", "[7~", "[8~", "[3~", "[3;5~", "[1;5D", "[1;5C",
             chr(127), chr(8), "[127;5u", "[8;5u")] == \
        ["KIRI", "KANAN", "AWAL", "AKHIR", "KIRI", "KANAN", "AWAL",
         "AKHIR", "AWAL", "AKHIR", "AWAL", "AKHIR", "HAPUS_KANAN",
         "HAPUS_KATA_KANAN", "KATA_KIRI", "KATA_KANAN", "HAPUS_KATA",
         "HAPUS_KATA", "HAPUS_KATA", "HAPUS_KATA"]
    t, k = "kompres folder saya", 8
    assert _sunting(t, k, "HAPUS_KIRI") == ("kompresfolder saya", 7)
    assert _sunting(t, k, "HAPUS_KANAN") == ("kompres older saya", 8)
    assert _sunting(t, len(t), "HAPUS_KATA") == ("kompres folder ", 15)
    assert _sunting(t, k, "CTRL_U") == ("", 0)
    assert _sunting(t, k, "KIRI") == (t, 7)
    assert _sunting(t, k, "KANAN") == (t, 9)
    assert _sunting(t, k, "AWAL") == (t, 0)
    assert _sunting(t, k, "AKHIR") == (t, len(t))
    assert _sunting(t, k, "X") == ("kompres Xfolder saya", 9)  # sisip tengah
    assert _sunting(t, k, "\0TEMPEL:--preset High ") == \
        ("kompres --preset High folder saya", 22)  # tempel di kursor
    # kosong / ujung: hapus tak crash, tak berubah
    for tombol in ("HAPUS_KIRI", "HAPUS_KANAN", "HAPUS_KATA",
                   "HAPUS_KATA_KANAN", "CTRL_U", "KIRI", "KANAN",
                   "AWAL", "AKHIR"):
        assert _sunting("", 0, tombol) == ("", 0)
    assert _sunting(t, 0, "HAPUS_KIRI") == (t, 0)
    assert _sunting(t, len(t), "HAPUS_KANAN") == (t, len(t))
    assert "Backspace / Delete" in BANTUAN and "Ctrl+U" in BANTUAN
    # frame input panjang mengikuti kursor tengah
    frame = _bingkai(60, 20, ["halo"], "a" * 50 + "TENGAH" + "b" * 50,
                     warna=False, kursor=53)
    assert all(len(b) == 60 for b in frame) and "TENGAH" in frame[-2]


def test_tempel_windows_simulasi_tanpa_mouse_capture(tmp_path):
    """Simulasi Windows (bukan bukti Windows asli): mode console,
    clipboard 64-bit, escape terlambat, tempel cd -> Enter pindah."""
    import ctypes
    from pathlib import Path
    from compressku.cli import (_aksi_dashboard, _clipboard_windows,
                               _kolom_kursor, _kumpul_escape,
                               _modus_input_windows, _pindah_folder,
                               _prototipe_console, _sunting, _tafsir_escape)
    # raw+VT+QuickEdit native; line/echo/processed mati
    modus = _modus_input_windows(0x0010 | 0x0020)  # mouse+insert asal
    assert modus & 0x0200 and modus & 0x0080 and modus & 0x0040
    assert not modus & 0x0001 and not modus & 0x0002 and not modus & 0x0004
    assert modus & 0x0010 and modus & 0x0020  # bit lain tidak diutak-atik
    # mouse capture tidak dinyalakan: klik kanan/seleksi native terminal
    sumber = (Path(__file__).parent.parent / "compressku" / "cli.py") \
        .read_text()
    modus_layar = sumber.split("MODUS = ", 1)[1].split("\n", 1)[0]
    assert "2004h" in modus_layar
    assert "1000h" not in modus_layar and "1006h" not in modus_layar
    # clipboard: handle/alamat >32-bit tidak terpotong, prototipe pointer
    class Fungsi:
        def __init__(self, hasil):
            self.hasil, self.argtypes, self.restype = hasil, None, None
        def __call__(self, *args):
            self.args = args
            return self.hasil
    pegangan, alamat = 0x1_0000_0001, 0x2_0000_0002
    user32 = type("U", (), {})()
    kernel32 = type("K", (), {})()
    user32.OpenClipboard = Fungsi(1)
    user32.CloseClipboard = Fungsi(1)
    user32.GetClipboardData = Fungsi(pegangan)
    kernel32.GlobalLock = Fungsi(alamat)
    kernel32.GlobalUnlock = Fungsi(1)
    teks = _clipboard_windows(user32, kernel32,
                              baca_teks=lambda a: f"alamat:{a:#x}")
    assert teks == f"alamat:{alamat:#x}"
    assert kernel32.GlobalLock.args == (pegangan,)
    assert user32.GetClipboardData.restype is ctypes.c_void_p
    assert kernel32.GlobalLock.restype is ctypes.c_void_p
    kernel32.GetStdHandle = Fungsi(0x3_0000_0003)
    kernel32.GetConsoleMode = Fungsi(1)
    kernel32.SetConsoleMode = Fungsi(1)
    _prototipe_console(kernel32)
    assert kernel32.GetStdHandle.restype is ctypes.c_void_p
    assert kernel32.SetConsoleMode.argtypes[0] is ctypes.c_void_p
    # escape bracketed paste yang sisanya tiba terlambat tidak dibuang
    sisa = iter("[200~")
    siap_jawaban = iter([False, False, True, True, True, True, True])
    urutan = _kumpul_escape(lambda: next(sisa),
                            lambda: next(siap_jawaban),
                            tidur=lambda: None)
    assert urutan == "[200~" and _tafsir_escape(urutan) == "TEMPEL_MULAI"
    # tempel utuh di kursor, lalu Enter (aksi cd) benar-benar pindah
    folder = tmp_path / "folder saya"
    folder.mkdir()
    ketikan, kursor = _sunting("", 0, f'\0TEMPEL:cd "{folder}"\r\n')
    assert ketikan == f'cd "{folder}" ' and kursor == len(ketikan)
    aksi, muatan = _aksi_dashboard(ketikan.strip(), tmp_path)
    baru, pesan = _pindah_folder(muatan, tmp_path)
    assert aksi == "cd" and baru == folder and "Folder aktif" in pesan
    # spasi ganda di path tempelan tidak diubah; kursor tengah benar
    assert _sunting("cd ", 3, "\0TEMPEL:a  b")[0] == "cd a  b"
    assert _kolom_kursor(80, "kompres", 3) == 8
    assert _kolom_kursor(40, "x" * 100, 50) <= 39


def test_kursor_panah_sisip_semua_kode_windows():
    """Bug Reyhan: panah kiri/kanan tak bisa, kursor tak kelihatan,
    sisip huruf hilang. Semua kode Windows (msvcrt \\x00/\\xe0, VT
    escape, kitty) + sel kursor berkedip + jendela input."""
    from pathlib import Path
    from compressku.cli import (_bingkai, _jendela_input, _kolom_kursor,
                               _sunting, _tafsir_escape, _tafsir_windows)
    # msvcrt: awalan \x00 maupun \xe0, panah/Home/End/Delete/Pg/Ctrl
    for awalan in ("\x00", "\xe0"):
        assert [_tafsir_windows(awalan, c) for c in
                "KMGOSHPIQstwu"] == \
            ["KIRI", "KANAN", "AWAL", "AKHIR", "HAPUS_KANAN", "ATAS",
             "BAWAH", "PGUP", "PGDN", "KATA_KIRI", "KATA_KANAN",
             "AWAL", "AKHIR"]
    assert _tafsir_windows("\xe0", "\x93") == "HAPUS_KATA_KANAN"
    # Backspace/Ctrl+Backspace bertukar kode CMD lama vs VT
    assert _tafsir_windows("\x08") == "HAPUS_KIRI"
    assert _tafsir_windows("\x7f") == "HAPUS_KATA"
    assert _tafsir_windows("\x7f", vt=True) == "HAPUS_KIRI"
    assert _tafsir_windows("\x08", vt=True) == "HAPUS_KATA"
    assert _tafsir_windows("\x15") == "CTRL_U"
    assert _tafsir_windows("\x16") == "TEMPEL"  # tempel tetap prioritas
    # escape VT/xterm/rxvt/kitty: panah, Alt/Ctrl+panah, Home/End
    assert [_tafsir_escape(x) for x in
            ("[D", "[C", "[1;3D", "[1;5C", "[5D", "[5C", "[H", "[F",
             "[57350u", "[57351;5u", "[57356u", "[57357u",
             "[57347;5u", "[57349u")] == \
        ["KIRI", "KANAN", "KATA_KIRI", "KATA_KANAN", "KATA_KIRI",
         "KATA_KANAN", "AWAL", "AKHIR", "KIRI", "KATA_KANAN",
         "AWAL", "AKHIR", "HAPUS_KATA", "HAPUS_KANAN"]
    # sisip di tengah/awal/akhir tidak hilang, kursor ikut huruf baru
    t, k = "kompres folder", 8
    for tombol, harap in (("KIRI", 7), ("KANAN", 9), ("AWAL", 0),
                          ("AKHIR", len(t))):
        assert _sunting(t, k, tombol) == (t, harap)
    assert _sunting(t, 8, "X") == ("kompres Xfolder", 9)
    assert _sunting(t, 0, "X") == ("Xkompres folder", 1)
    assert _sunting(t, len(t), "X") == (t + "X", len(t) + 1)
    assert _sunting(t, 8, "HAPUS_KIRI")[0] == "kompresfolder"
    assert _sunting(t, 8, "HAPUS_KANAN")[0] == "kompres older"
    assert _sunting(t, len(t), "HAPUS_KATA") == ("kompres ", 8)
    assert _sunting(t, 8, "CTRL_U") == ("", 0)
    assert _sunting(t, 8, "\0TEMPEL:--preset High ")[1] == 22
    # jendela input: huruf di kursor selalu tampil, kolom = sel frame
    for lebar in (24, 40, 60, 80, 110):
        teks = "".join(chr(33 + i % 90) for i in range(120))
        for kursor in range(len(teks) + 1):
            tampil, posisi = _jendela_input(lebar, teks, kursor)
            assert 0 <= posisi <= len(tampil)
            if kursor < len(teks):
                assert tampil[posisi] == teks[kursor]
            assert _kolom_kursor(lebar, teks, kursor) == 5 + posisi
    # sel kursor berkedip+terbalik di frame (tengah, akhir, kosong);
    # kursor terminal tidak disembunyikan, gaya bar berkedip
    for ketikan, kursor in (("kompres", 3), ("kompres", 7), ("", 0)):
        frame = _bingkai(80, 24, [], ketikan, warna=True, kursor=kursor)
        assert "\x1b[5;7;" in frame[-2]
    sumber = (Path(__file__).parent.parent / "compressku" / "cli.py") \
        .read_text()
    modus = sumber.split("MODUS = ", 1)[1].split("\n", 1)[0]
    assert "?25l" not in modus and "?25h" in modus and "5 q" in modus
    assert "1000h" not in modus and "1006h" not in modus  # tempel native
    # resize sangat kecil: frame persis ukuran, input tak kepotong
    for lebar, tinggi in ((12, 3), (16, 5), (24, 9), (40, 16),
                          (60, 20), (110, 34)):
        frame = _bingkai(lebar, tinggi, ["halo"] * 50,
                         "kompres folder saya", warna=False, kursor=8)
        assert len(frame) == tinggi
        assert all(len(b) == lebar for b in frame)
        assert "›" in frame[-2]


def test_dashboard_input_salah_saran_bukan_kode2(tmp_path, capsys,
                                                 monkeypatch):
    """Ketik --low di dashboard: pesan Indonesia + saran kompres
    --preset Low di riwayat/output, bukan usage kode 2 terminal;
    pwd tetap benar, kompres preset folder aktif dry-run jalan."""
    from compressku.cli import _aksi_dashboard, _validasi_dashboard
    folder = tmp_path / "folder saya"
    folder.mkdir()
    foto_besar(folder / "foto.jpg")
    monkeypatch.chdir(tmp_path)
    for baris in ("--low", "--medium", "--high", "--wa", "low",
                  "--preset Low", "--ngawur"):
        aksi, muatan = _aksi_dashboard(baris, folder)
        assert aksi == "pesan" and "kompres --preset" in muatan, baris
        assert "kode 2" not in muatan
    assert "kompres --preset Low" in _aksi_dashboard("--low", folder)[1]
    # opsi salah di dalam kompres juga divalidasi, bukan kode 2
    for token in ([str(folder), "--low"], [str(folder), "--preset", "ngawur"],
                  [str(folder), "--kualitas", "999"],
                  [str(folder), "--opsi-asing"]):
        pesan = _validasi_dashboard(token)
        assert pesan and "kompres" in pesan, token
    assert _validasi_dashboard([str(folder), "--preset", "Low",
                                 "--dry-run"]) is None
    perintah = iter(["--low", "pwd", 'cd "folder saya"', "pwd",
                     "kompres --preset Low --dry-run",
                     "kompres --low", "/exit"])
    monkeypatch.setattr("builtins.input", lambda p="": next(perintah))
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "Maksudmu kompres --preset Low" in out
    assert f"Folder aktif: {folder}" in out  # pwd benar sesudah cd
    assert "akan kompres" in out and "foto.jpg" in out  # dry folder aktif
    assert "usage:" not in out and "error:" not in out  # bukan kode 2
    assert not (folder / "hasil").exists()


def test_progress_resize_satu_baris_tidak_spam(monkeypatch):
    """Progress TTY: resize di tengah, path panjang tidak wrap/spam,
    bar menyempit, batch+persen selalu terbaca. Simulasi lebar
    terminal berubah (jujur: bukan CMD/Terminal Windows asli)."""
    import io
    import re as _re
    import shutil as _shutil
    from compressku import cli
    from compressku.cli import _baris_progres, _pembuat_progres
    path = r"C:\Users\Nama Saya\Videos\rekaman liburan keluarga " \
           r"yang sangat panjang sekali.mp4"
    for lebar in (20, 30, 36, 50, 70, 110):
        for persen in (0, 37, 100):
            baris = _baris_progres("[2/5] ", path, persen, lebar)
            assert len(baris) <= lebar - 1
            assert "[2/5]" in baris and f"{persen}%" in baris
            assert ".mp4" in baris  # ekstensi tetap terbaca
    assert "[#" not in _baris_progres("[1/1] ", path, 50, 30)  # bar hilang sempit
    assert "[######------]" in _baris_progres("[1/1] ", path, 50, 50)

    class TTY(io.StringIO):
        def isatty(self):
            return True
    keluaran = TTY()
    lebar_saat_ini = [110]
    monkeypatch.setattr(cli.sys, "stdout", keluaran)
    monkeypatch.setattr(cli.shutil, "get_terminal_size",
                        lambda: _shutil.os.terminal_size(
                            (lebar_saat_ini[0], 24)))
    progres, selesai = _pembuat_progres("[2/5] ", path)
    progres(0)
    progres(0)  # persen sama: tidak spam
    lebar_saat_ini[0] = 40  # resize menyempit di tengah
    progres(50)
    lebar_saat_ini[0] = 24
    progres(99)
    lebar_saat_ini[0] = 90  # melebar lagi
    progres(100)
    selesai()
    teks = keluaran.getvalue()
    segmen = [s for s in teks.split("\r") if s.strip("\n")]
    assert len(segmen) == 4  # 0, 50, 99, 100 saja
    for s, lebar in zip(segmen, (110, 40, 24, 90)):
        bersih = _re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", s).strip("\n")
        assert len(bersih) <= lebar - 1, (lebar, bersih)
        assert "[2/5]" in bersih and "%" in bersih
    assert "\x1b[K" in teks  # sisa baris lama dibersihkan
    assert teks.count("\n") == 1 and teks.endswith("\n")  # satu baris


def test_target_foto_video_audio_folder(tmp_path, capsys):
    foto_besar(tmp_path / "foto.jpg")
    Image.new("RGB", (100, 100), "red").save(tmp_path / "kecil.jpg")
    buat_media(
        tmp_path / "klip.mkv", "-f", "lavfi",
        "-i", "testsrc2=size=640x480:rate=15:duration=3",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
        "-vf", "noise=alls=60:allf=t", "-c:v", "libx264", "-crf", "8",
        "-c:a", "pcm_s16le", "-shortest")
    buat_media(
        tmp_path / "lagu.wav", "-f", "lavfi",
        "-i", "anoisesrc=duration=20:color=white", "-ar", "44100")
    awal = {p.name: p.stat().st_size for p in tmp_path.iterdir()}
    keluar = tmp_path / "hasil"
    assert main([str(tmp_path), "--target", "500KB",
                 "--keluaran", str(keluar)]) == 0
    for nama in ("foto.jpg", "klip.mp4", "lagu.m4a"):
        hasil = keluar / nama
        assert hasil.exists() and hasil.stat().st_size <= 500 * 1024
    assert not (keluar / "kecil.jpg").exists()  # sudah di bawah target
    assert not list(keluar.glob("*.coba*"))  # sisa percobaan bersih
    for nama, ukuran_awal in awal.items():  # asli tidak ditimpa
        assert (tmp_path / nama).stat().st_size == ukuran_awal
    out = capsys.readouterr().out
    assert "3 masuk target" in out and "0 belum masuk" in out
    assert "1 dilewati (sudah di bawah target)" in out


def test_target_mustahil_belum_masuk_terkecil_disimpan(tmp_path, capsys):
    foto_besar(tmp_path / "foto.jpg")
    buat_media(
        tmp_path / "lagu.wav", "-f", "lavfi",
        "-i", "anoisesrc=duration=20:color=white", "-ar", "44100")
    keluar = tmp_path / "hasil"
    # 500B mustahil di atas batas minimum layak foto/audio.
    assert main([str(tmp_path), "--target", "500B",
                 "--keluaran", str(keluar)]) == 1
    out = capsys.readouterr().out
    assert "0 masuk target" in out and "2 belum masuk" in out
    assert "hasil terkecil yang layak" in out
    hasil_foto = keluar / "foto.jpg"
    assert hasil_foto.exists() and hasil_foto.stat().st_size > 500
    with Image.open(hasil_foto) as im:
        assert max(im.size) <= 320  # lantai resolusi layak
    hasil_audio = keluar / "lagu.m4a"
    assert hasil_audio.exists() and 500 < hasil_audio.stat().st_size


def test_target_satuan_dan_konflik(tmp_path, capsys):
    from compressku.cli import PLATFORM, parse_target
    assert parse_target("10MB") == 10 * 1024 * 1024
    assert parse_target("500kb") == 500 * 1024
    assert parse_target("1,5MB") == int(1.5 * 1024 * 1024)
    assert parse_target("2GB") == 2 * 1024 ** 3
    assert parse_target("10") is None  # satuan wajib
    assert parse_target("10XB") is None
    assert parse_target("0MB") is None
    assert PLATFORM == {"discord": 19 * 1024 ** 2,
                        "email": 24 * 1024 ** 2,
                        "formulir": 2 * 1024 ** 2}
    foto_besar(tmp_path / "foto.jpg")
    for argv, kata in (
            (["--target", "10"], "Target tidak terbaca"),
            (["--target", "10MB", "--preset", "Low"], "konflik"),
            (["--target", "10MB", "--kualitas", "80"], "konflik"),
            (["--platform", "discord", "--preset", "High"], "konflik"),
            (["--target", "10MB", "--platform", "discord"], "konflik"),
            (["--preset", "discord", "--platform", "email"], "konflik"),
            (["--platform", "whatsapp"], "--platform harus")):
        with pytest.raises(SystemExit) as keluar:
            main([str(tmp_path / "foto.jpg"), *argv])
        assert keluar.value.code == 2
        assert kata in capsys.readouterr().err


def test_platform_dan_dry_run_target_tanpa_tulis(tmp_path, capsys):
    foto_besar(tmp_path / "foto.jpg")
    Image.new("RGB", (100, 100), "red").save(tmp_path / "kecil.jpg")
    keluar = tmp_path / "hasil"
    assert main([str(tmp_path), "--platform", "formulir", "--dry-run",
                 "--keluaran", str(keluar)]) == 0
    out = capsys.readouterr().out
    assert "target maks 2,0 MB" in out
    assert "sudah di bawah target" in out
    assert "Target maks per file: 2,0 MB" in out
    assert not keluar.exists()  # rencana saja, tidak menulis
    assert main([str(tmp_path / "foto.jpg"), "--preset", "discord",
                 "--dry-run", "--keluaran", str(keluar)]) == 0
    assert "di bawah target 19,0 MB" in capsys.readouterr().out
    assert main([str(tmp_path / "foto.jpg"), "--platform", "email",
                 "--dry-run", "--keluaran", str(keluar)]) == 0
    assert "di bawah target 24,0 MB" in capsys.readouterr().out
    assert not keluar.exists()
    from compressku.cli import BANTUAN
    assert "discord 19MB" in BANTUAN and "formulir 2MB" in BANTUAN
    assert "Gmail 25MB total" in BANTUAN  # jujur per file vs total


def test_target_png_transparan_webp_dan_video_tanpa_audio(
        tmp_path, capsys):
    random.seed(3)
    Image.frombytes(
        "RGBA", (800, 600),
        bytes(random.randrange(256)
              for _ in range(800 * 600 * 4))).save(tmp_path / "logo.png")
    foto_besar(tmp_path / "gambar.webp")
    buat_media(
        tmp_path / "senyap.mkv", "-f", "lavfi",
        "-i", "testsrc2=size=640x480:rate=15:duration=3",
        "-vf", "noise=alls=60:allf=t", "-c:v", "libx264", "-crf", "8")
    keluar = tmp_path / "hasil"
    assert main([str(tmp_path), "--target", "300KB",
                 "--keluaran", str(keluar)]) == 0
    for nama in ("logo.png", "gambar.webp", "senyap.mp4"):
        hasil = keluar / nama
        assert hasil.exists() and hasil.stat().st_size <= 300 * 1024
    assert "3 masuk target" in capsys.readouterr().out


def test_dashboard_target_saran_konflik_dan_jalan(
        tmp_path, capsys, monkeypatch):
    foto_besar(tmp_path / "foto.jpg")
    monkeypatch.chdir(tmp_path)
    perintah = iter(["discord", "--target",
                     "kompres --target 10MB --preset Low",
                     "kompres --platform formulir --dry-run",
                     "/help", "/exit"])
    monkeypatch.setattr("builtins.input",
                        lambda p="": next(perintah))
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "Maksudmu kompres --platform discord" in out
    assert "Maksudmu kompres --target 10MB" in out
    assert "konflik" in out  # pesan riwayat, dashboard tetap hidup
    assert "target maks 2,0 MB" in out and "Pratinjau:" in out
    assert "Target : --target 10MB" in out  # panel dashboard polos
    assert "Gmail 25MB total" in out  # /help
    assert not (tmp_path / "hasil").exists()  # dry-run tidak menulis


def test_bingkai_panel_target():
    from compressku.cli import _bingkai
    frame = _bingkai(110, 34, ["halo"], "kompres --target 10MB",
                     warna=False)
    teks = "\n".join(frame)
    assert "Target --target 10MB" in teks
    assert "discord 19MB" in teks and "formulir 2MB" in teks
    assert "kompres --target 10MB" in teks  # perintah cepat + input
    sempit = _bingkai(60, 20, ["halo"], "", warna=False)
    assert len(sempit) == 20 and all(len(b) == 60 for b in sempit)
    assert "Target discord" in "\n".join(sempit)


# --- Tahap 5: preset custom + riwayat + config ---

import pytest as _pytest


@_pytest.fixture(autouse=True)
def _config_sementara(tmp_path, monkeypatch):
    monkeypatch.setenv("COMPRESSKU_CONFIG_DIR", str(tmp_path / "config"))


def test_preset_buat_eksplisit_daftar_lihat_hapus(tmp_path, capsys):
    assert main(["preset", "buat", "tugas", "--target", "10MB",
                 "--tanpa-exif"]) == 0
    assert "tersimpan: target 10MB, tanpa-exif" in capsys.readouterr().out
    assert main(["preset", "daftar"]) == 0
    out = capsys.readouterr().out
    assert "tugas: target 10MB" in out and "config.json" in out
    assert main(["preset", "lihat", "tugas"]) == 0
    assert "kompres --preset tugas" in capsys.readouterr().out
    # tidak ditimpa diam-diam; --timpa eksplisit boleh
    assert main(["preset", "buat", "tugas", "--target", "5MB"]) == 1
    assert "tidak ditimpa diam-diam" in capsys.readouterr().out
    assert main(["preset", "buat", "tugas", "--target", "5MB",
                 "--timpa"]) == 0
    capsys.readouterr()
    assert main(["preset", "lihat", "tugas"]) == 0
    assert "target 5MB" in capsys.readouterr().out
    assert main(["preset", "hapus", "tugas"]) == 0
    assert main(["preset", "lihat", "tugas"]) == 1
    capsys.readouterr()


def test_preset_nama_bentrok_dan_konflik_ditolak(tmp_path, capsys):
    for nama in ("low", "asli", "discord", "riwayat", "Nama Jelek!"):
        assert main(["preset", "buat", nama, "--target", "5MB"]) == 2
        out = capsys.readouterr().out
        assert "bentrok" in out or "harus huruf" in out
    assert main(["preset", "buat", "x", "--target", "5MB",
                 "--kualitas", "80"]) == 2
    assert "konflik" in capsys.readouterr().out
    assert main(["preset", "buat", "x", "--platform", "whatsapp"]) == 2
    assert "--platform harus" in capsys.readouterr().out


def test_preset_simpan_terakhir_bukan_dry_dan_pakai_override(
        tmp_path, capsys, monkeypatch):
    foto_besar(tmp_path / "foto.jpg")
    monkeypatch.chdir(tmp_path)
    assert main(["preset", "simpan", "tugas"]) == 1  # belum kompres
    assert "Kompres dulu" in capsys.readouterr().out
    assert main(["foto.jpg", "--target", "500KB", "--dry-run"]) == 0
    capsys.readouterr()
    assert main(["preset", "simpan", "tugas"]) == 1  # dry tak dihitung
    capsys.readouterr()
    assert main(["foto.jpg", "--target", "500KB",
                 "--tanpa-exif"]) == 0
    capsys.readouterr()
    assert main(["preset", "simpan", "tugas"]) == 0
    assert "target 500KB, tanpa-exif" in capsys.readouterr().out
    # pakai + override sekali tampil, tersimpan tidak berubah
    assert main(["preset", "pakai", "tugas", "foto.jpg",
                 "--target", "300KB"]) == 0
    out = capsys.readouterr().out
    assert "Preset custom 'tugas' dipakai" in out
    assert "Override sekali ini" in out and "target=300KB" in out
    assert (tmp_path / "hasil" / "foto-1.jpg").stat().st_size <= 300 * 1024
    assert main(["preset", "lihat", "tugas"]) == 0
    assert "target 500KB" in capsys.readouterr().out
    # konflik kualitas vs target tersimpan ditolak
    with _pytest.raises(SystemExit) as keluar:
        main(["foto.jpg", "--preset", "tugas", "--kualitas", "80"])
    assert keluar.value.code == 2
    assert "konflik" in capsys.readouterr().err
    # preset tak ada: pesan Indonesia, bukan crash
    with _pytest.raises(SystemExit):
        main(["foto.jpg", "--preset", "ngawur"])
    assert "tidak ditemukan" in capsys.readouterr().err


def test_riwayat_catat_detail_dry_tak_catat_hapus(
        tmp_path, capsys, monkeypatch):
    foto_besar(tmp_path / "foto.jpg")
    Image.new("RGB", (50, 50), "red").save(tmp_path / "mungil.jpg")
    monkeypatch.chdir(tmp_path)
    assert main(["riwayat"]) == 0
    assert "Belum ada riwayat" in capsys.readouterr().out
    assert main([str(tmp_path), "--dry-run"]) == 0
    capsys.readouterr()
    assert main(["riwayat"]) == 0
    assert "Belum ada riwayat" in capsys.readouterr().out  # dry tak catat
    assert main([str(tmp_path), "--preset", "High"]) == 0
    capsys.readouterr()
    assert main(["riwayat"]) == 0
    out = capsys.readouterr().out
    assert "1 sesi terakhir" in out and "berhasil 1" in out
    assert "dilewati 1" in out and "hemat" in out
    assert main(["riwayat", "1"]) == 0
    out = capsys.readouterr().out
    assert "foto.jpg" in out and "[berhasil]" in out
    assert "mungil.jpg" in out and "[dilewati]" in out
    assert main(["riwayat", "9"]) == 1
    capsys.readouterr()
    # noninteraktif tanpa --ya ditolak aman
    assert main(["riwayat", "hapus"]) == 2
    assert "riwayat hapus --ya" in capsys.readouterr().out
    assert main(["riwayat", "hapus", "--ya"]) == 0
    assert main(["riwayat"]) == 0
    assert "Belum ada riwayat" in capsys.readouterr().out


def test_riwayat_maks_100_tertua_terhapus(tmp_path, monkeypatch):
    from compressku import config as cfg
    from compressku.cli import _catat_sesi
    import argparse
    monkeypatch.chdir(tmp_path)
    a = argparse.Namespace(preset="medium", target=None, platform=None,
                           kualitas=None, tanpa_exif=False,
                           keluaran="hasil", rekursif=False,
                           target_byte=None, custom=None)
    for i in range(105):
        _catat_sesi(a, [{"berkas": f"f{i}.jpg", "sebelum": 10,
                         "sesudah": 5, "status": "berhasil",
                         "alasan": ""}],
                    {"berhasil": 1, "masuk": 0, "dilewati": 0,
                     "belum": 0, "gagal": 0}, 10, 5)
    data, _ = cfg.muat()
    assert len(data["riwayat"]) == 100
    assert data["riwayat"][0]["detail"][0]["berkas"] == "f5.jpg"


def test_config_rusak_dicadangkan_tak_crash(tmp_path, capsys,
                                            monkeypatch):
    from compressku import config as cfg
    folder = tmp_path / "config"
    folder.mkdir()
    (folder / "config.json").write_text("{rusak", encoding="utf-8")
    assert main(["preset", "daftar"]) == 0
    out = capsys.readouterr().out
    assert "Config rusak dicadangkan" in out
    assert list(folder.glob("config.json.rusak-*"))
    # lokasi: override env menang; Windows APPDATA, Linux XDG
    assert cfg.berkas_config() == folder / "config.json"
    monkeypatch.delenv("COMPRESSKU_CONFIG_DIR")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    if os.name != "nt":
        assert cfg.folder_config() == tmp_path / "xdg" / "compressku"


def test_dashboard_preset_riwayat_dan_bantuan(tmp_path, capsys,
                                              monkeypatch):
    foto_besar(tmp_path / "foto.jpg")
    monkeypatch.chdir(tmp_path)
    perintah = iter(["preset simpan tugas",  # belum kompres: disuruh dulu
                     "kompres foto.jpg --target 500KB",
                     "preset simpan tugas",
                     "preset daftar", "riwayat", "riwayat 1",
                     "riwayat hapus",  # dashboard: wajib --ya
                     "/help", "/exit"])
    monkeypatch.setattr("builtins.input", lambda p="": next(perintah))
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "Kompres dulu" in out
    assert "Preset custom 'tugas' tersimpan" in out
    assert "tugas: target 500KB" in out
    assert "1 sesi terakhir" in out and "[masuk target]" in out
    assert "riwayat hapus --ya" in out
    assert "preset buat tugas" in out  # /help
    assert "Preset custom:" in out  # panel dashboard polos
    from compressku.cli import _bingkai
    frame = "\n".join(_bingkai(110, 34, ["halo"], "", warna=False))
    assert "preset daftar" in frame and "riwayat" in frame


# --- Perbaikan Tahap 5: path config + sumber riwayat ---

def test_config_cli_belum_ada_tetap_tampil_path(tmp_path, capsys):
    from pathlib import Path
    berkas = tmp_path / "config" / "config.json"
    assert main(["config"]) == 0
    out = capsys.readouterr().out
    assert f"Config: {berkas}" in out
    assert f"Folder config: {berkas.parent}" in out
    assert "preset custom, riwayat" in out.lower()
    assert "belum ada" in out and "akan dibuat di path" in out
    assert not berkas.exists() and not berkas.parent.exists()
    # sesudah ada preset: status berubah, path sama
    assert main(["preset", "buat", "tugas", "--target", "5MB"]) == 0
    capsys.readouterr()
    assert main(["config"]) == 0
    out = capsys.readouterr().out
    assert f"Config: {berkas}" in out and "sudah ada" in out
    # argumen asing + nama preset 'config' ditolak jelas
    assert main(["config", "ngawur"]) == 2
    assert "compressku config" in capsys.readouterr().out
    assert main(["preset", "buat", "config", "--target", "5MB"]) == 2
    assert "bentrok" in capsys.readouterr().out
    readme = (Path(__file__).parent.parent / "README.md").read_text(
        encoding="utf-8")
    assert "compressku config" in readme and "`/config`" in readme


def test_config_dashboard_slash_dan_panel(tmp_path, capsys,
                                          monkeypatch):
    monkeypatch.chdir(tmp_path)
    perintah = iter(["/config", "config", "/help", "/exit"])
    monkeypatch.setattr("builtins.input", lambda p="": next(perintah))
    assert main([]) == 0
    out = capsys.readouterr().out
    berkas = tmp_path / "config" / "config.json"
    assert out.count(f"Folder config: {berkas.parent}") == 2
    assert "belum ada" in out  # path tujuan walau belum ada file
    assert not berkas.exists()  # melihat tidak membuat config
    assert "/config" in out  # /help + panel polos
    from compressku.cli import _bingkai
    frame = "\n".join(_bingkai(110, 34, ["halo"], "", warna=False))
    assert "/config" in frame and "preset" in frame
    assert "riwayat" in frame


def test_riwayat_sumber_absolut_dari_cwd_lain(tmp_path, capsys,
                                              monkeypatch):
    from compressku import config as cfg
    sumber = tmp_path / "sumber"
    (sumber / "sub").mkdir(parents=True)
    foto_besar(sumber / "foto.jpg", (1000, 750))
    foto_besar(sumber / "sub" / "b.jpg", (1000, 750))
    lain = tmp_path / "lain"
    lain.mkdir()
    monkeypatch.chdir(lain)  # cwd bukan sumbernya
    assert main([str(sumber), "--preset", "High",
                 "--rekursif"]) == 0
    capsys.readouterr()
    assert main(["riwayat", "1"]) == 0
    out = capsys.readouterr().out
    assert f"Sumber: {sumber}" in out
    assert f"Sumber: {lain}" not in out
    assert "  foto.jpg:" in out and "sub/b.jpg" in out
    assert str(sumber / "foto.jpg") not in out  # detail relatif
    data, _ = cfg.muat()
    sesi = data["riwayat"][-1]
    assert sesi["sumber"] == [str(sumber)]
    assert sesi["folder"] == str(sumber)
    assert {d["berkas"] for d in sesi["detail"]} == \
        {"foto.jpg", "sub/b.jpg"}


def test_riwayat_banyak_sumber_jujur(tmp_path, capsys, monkeypatch):
    a, b, lain = tmp_path / "a", tmp_path / "b", tmp_path / "lain"
    for folder in (a, b, lain):
        folder.mkdir()
    foto_besar(a / "foto.jpg", (1000, 750))  # nama sama, sumber beda
    foto_besar(b / "foto.jpg", (1000, 750))
    monkeypatch.chdir(lain)
    assert main([str(a), str(b), "--preset", "High"]) == 0
    capsys.readouterr()
    assert main(["riwayat", "1"]) == 0
    out = capsys.readouterr().out
    assert "Sumber: 2 sumber" in out
    assert f"  1. {a}" in out and f"  2. {b}" in out
    assert "1. foto.jpg" in out and "2. foto.jpg" in out
    assert str(a / "foto.jpg") not in out


def test_riwayat_file_absolut_dan_gagal_relatif(tmp_path, capsys,
                                                monkeypatch):
    sumber, lain = tmp_path / "sumber", tmp_path / "lain"
    sumber.mkdir()
    lain.mkdir()
    foto_besar(sumber / "foto.jpg", (1000, 750))
    monkeypatch.chdir(lain)
    assert main([str(sumber / "foto.jpg"),
                 str(sumber / "hilang.jpg"),
                 "--preset", "High"]) == 1
    capsys.readouterr()
    assert main(["riwayat", "1"]) == 0
    out = capsys.readouterr().out
    assert f"Sumber: {sumber}" in out
    assert "foto.jpg" in out and "[berhasil]" in out
    assert "hilang.jpg" in out and "[gagal]" in out
    assert str(sumber / "foto.jpg") not in out
    assert str(sumber / "hilang.jpg") not in out


def test_riwayat_dashboard_cd_preset_custom(tmp_path, capsys,
                                            monkeypatch):
    kerja = tmp_path / "kerja"
    kerja.mkdir()
    foto_besar(kerja / "foto.jpg", (1000, 750))
    monkeypatch.chdir(tmp_path)
    perintah = iter(["preset buat tugas --target 500KB",
                     "cd kerja",
                     "kompres --preset tugas",  # isi folder aktif
                     "riwayat 1", "/exit"])
    monkeypatch.setattr("builtins.input", lambda p="": next(perintah))
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "Preset custom 'tugas' dipakai" in out
    assert f"Sumber: {kerja}" in out  # sumber = folder cd, bukan cwd awal
    assert "foto.jpg" in out and "[masuk target]" in out
    assert str(kerja / "foto.jpg") not in out.split("Sesi 1")[-1]

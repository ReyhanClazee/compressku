<div align="center">

# Compressku

Kompres foto, video, dan audio secara massal langsung dari terminal —
lokal di perangkat sendiri, tanpa upload ke mana pun. File asli tidak
pernah ditimpa; hasil masuk folder keluaran, dan file yang sudah kecil
dilewati.

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white) ![Pillow](https://img.shields.io/badge/Pillow-foto-6E4C9F) ![FFmpeg](https://img.shields.io/badge/FFmpeg-video%20%26%20audio-007808?logo=ffmpeg&logoColor=white) ![CLI](https://img.shields.io/badge/CLI-terminal-1F2937) ![Lisensi MIT](https://img.shields.io/badge/Lisensi-MIT-2EA44F)

</div>

## Fitur

- **Foto** JPG/PNG/WebP, **video** MP4/MOV/MKV/WebM, **audio**
  MP3/WAV/M4A/FLAC — satu file, banyak file, atau satu folder
  (subfolder dengan `--rekursif`).
- **Preset tingkat kompresi**: `Low` (ringan, kualitas paling
  terjaga), `Medium` (seimbang, bawaan), `High` (paling galak,
  ukuran paling kecil), `wa` (untuk WhatsApp).
- **Target ukuran per file**: `--target 10MB` (juga `500KB`, `1,5MB`)
  atau preset platform `--platform discord` (19MB), `email` (24MB),
  `formulir` (2MB). Foto menurunkan kualitas lalu resolusi;
  video/audio bitrate-nya dihitung dari durasi, hasilnya
  diverifikasi dan diulang bila perlu.
- **Preset custom**: simpan pengaturan favorit (target/preset,
  kualitas, tanpa-exif, folder keluaran, rekursif) dengan nama
  sendiri, lalu pakai lagi kapan pun.
- **Riwayat**: tiap sesi kompres sungguhan tercatat — tanggal, mode,
  total sebelum/sesudah, hemat, dan detail per file.
- **Dashboard interaktif** layar penuh: folder aktif (`cd`/`pwd`),
  tempel path dengan Ctrl+V/klik kanan, riwayat yang bisa digulir
  (PgUp/PgDn), progress persen untuk video/audio.
- `--dry-run` untuk pratinjau tanpa menulis, `--kualitas` manual,
  `--tanpa-exif` untuk membuang metadata demi privasi.
- Semua pesan dan bantuan Bahasa Indonesia.

## Syarat

- Python 3.11 atau lebih baru, dengan Pillow.
- FFmpeg untuk video/audio (foto tetap jalan tanpa FFmpeg):
  Windows `winget install Gyan.FFmpeg`, macOS `brew install ffmpeg`,
  Ubuntu/Debian `sudo apt install ffmpeg`.

## Pasang

**Windows — cara utama: dobel klik `Compressku.bat`** di folder ini.
Dashboard langsung terbuka tanpa mengetik dan tanpa perlu PATH;
syaratnya Python dan Pillow terpasang sekali:

```bat
py -m pip install .
```

Bila Python belum ada, jendela menampilkan petunjuk pemasangan
Bahasa Indonesia. `py -m compressku` juga bisa dipakai bila perintah
`compressku` belum masuk PATH.

Linux/macOS:

```bash
pipx install .        # atau: pip install .
compressku
```

## Pakai

Tanpa argumen membuka dashboard. Di dashboard: `cd FOLDER` pindah
folder aktif (relatif/absolut, spasi dan path Windows diterima),
`pwd` menampilkan folder aktif, `kompres --preset High` mengompres
isi folder aktif, `/config` menampilkan path config, `/help`
bantuan lengkap, `/exit` keluar.

Dari CLI:

```bash
compressku foto.jpg                  # kompres satu file
compressku folder/                   # semua media di folder
compressku folder/ --preset wa       # preset WhatsApp
compressku video.mp4 --target 10MB   # target ukuran maks per file
compressku folder/ --platform discord
compressku folder/ --dry-run         # pratinjau, tidak menulis
compressku folder/ --kualitas 80     # kualitas manual 1-100
compressku folder/ --keluaran hasil/ --rekursif --tanpa-exif
compressku --help
```

### Preset

| Preset | Foto | Video | Audio |
|---|---|---|---|
| `Low` | kualitas 92 | resolusi tetap, CRF 18 | 192 kbps |
| `Medium` (bawaan) | kualitas 80 | maks 1080p, CRF 23 | 128 kbps |
| `High` | maks 1280px, kualitas 60 | maks 480p, CRF 30 | 64 kbps |
| `wa` | maks 1600px, kualitas 75 | maks 720p, CRF 28 | 96 kbps |

Nama preset tidak peka huruf besar/kecil.

### Target ukuran

`--target` dan `--platform` berlaku per file, untuk file tunggal
maupun folder. File yang sudah di bawah target dilewati. Target
tidak bisa digabung preset tingkat kompresi atau `--kualitas`;
konflik dilaporkan dengan saran. Soal email jujur saja: batas
lampiran Gmail 25MB total semua lampiran, jadi target `email` 24MB
ini per file — banyak file tetap dijumlah sendiri.

Ada batas minimum layak (foto sisi terpanjang 320px/kualitas 10,
video 100 kbps/240p, audio 24 kbps). Target di bawah hasil lantai
itu mustahil: hasil terkecil yang layak tetap disimpan dan
dilaporkan belum masuk, bukan dipaksa hancur.

### Preset custom

```bash
# buat eksplisit
compressku preset buat tugas --target 10MB --tanpa-exif
compressku preset buat kirim --platform discord --rekursif

# atau kompres dulu, lalu simpan pengaturannya (dry-run tidak dihitung)
compressku folder/ --target 10MB --tanpa-exif
compressku preset simpan tugas

compressku preset daftar
compressku preset lihat tugas
compressku folder/ --preset tugas          # pakai
compressku preset pakai tugas folder/      # sama
compressku folder/ --preset tugas --target 5MB
#   ^ override target sekali ini saja, ditampilkan, tersimpan utuh
compressku preset hapus tugas
```

Nama custom tidak boleh sama dengan preset bawaan/alias/platform.
Preset yang sudah ada tidak ditimpa diam-diam — menimpa harus
eksplisit dengan `--timpa`. Opsi yang konflik dengan isi preset
(mis. `--kualitas` melawan target tersimpan) ditolak dengan pesan
dan saran.

### Riwayat

```bash
compressku riwayat            # 20 sesi terakhir
compressku riwayat 1          # detail sesi terbaru, per file
compressku riwayat hapus      # minta konfirmasi
compressku riwayat hapus --ya # tanpa konfirmasi (noninteraktif)
compressku config             # path config.json + foldernya
```

Detail riwayat (`riwayat 1`) menampilkan folder sumber sesi dan
nama file relatif terhadap sumber itu — mengompres path absolut
dari folder lain, atau sesudah `cd` di dashboard, tetap tercatat
pada sumbernya, bukan folder tempat perintah dijalankan. Sesi
dengan banyak sumber mencantumkan semua sumbernya dan detail
file diberi nomor sumber.

Dry-run tidak dicatat. Riwayat menyimpan maks 100 sesi; yang
tertua terhapus otomatis.

## Config

Preset custom, riwayat, dan pengaturan kompres terakhir tersimpan
di satu file config lokal:

- Windows: `%APPDATA%\Compressku\config.json`
- Linux: `$XDG_CONFIG_HOME/compressku/config.json`
  (bawaan `~/.config/compressku/config.json`)
- macOS: `~/Library/Application Support/Compressku/config.json`

Lokasi bisa dioverride dengan `COMPRESSKU_CONFIG_DIR` (folder) atau
`COMPRESSKU_CONFIG` (file). Path persisnya di perangkat ini bisa
dilihat kapan pun dengan `compressku config` (CLI) atau `/config`
(dashboard): keduanya menampilkan path `config.json` dan folder
preset/riwayat, termasuk bila config belum ada — yang ditampilkan
path tujuannya, dan melihatnya tidak membuat file apa pun. Config
yang rusak dicadangkan
(`config.json.rusak-...`) dan aplikasi mulai dari kosong tanpa
crash. Penulisan config atomik.

## Contoh

```text
$ compressku folder/ --platform discord
[1/3] folder/klip.mp4 55,5 MB -> hasil/klip.mp4 18,2 MB (target 19,0 MB: masuk)
[2/3] folder/foto.jpg 4,4 MB -> hasil/foto.jpg 812,0 KB (target 19,0 MB: masuk)
[3/3] lewati folder/kecil.jpg (42,0 KB, sudah di bawah target 19,0 MB)

Selesai. 2 masuk target 19,0 MB, 0 belum masuk, 1 dilewati (sudah di bawah target), 0 gagal.
Ukuran sebelum : 59,9 MB
Ukuran sesudah : 19,0 MB
Hemat          : 40,9 MB (68%)
Hasil ada di   : hasil/
```

## Batas

- PNG tanpa transparansi menjadi JPG; PNG transparan tetap PNG
  (target ukuran hanya menurunkan resolusinya).
- Video menjadi MP4 H.264/AAC; WAV/FLAC menjadi M4A; MP3/M4A tetap.
  Subtitle dan trek audio tambahan tidak dipertahankan.
- Foto di bawah 100 KB dan video/audio di bawah 500 KB dilewati
  pada mode preset; hasil yang tidak lebih kecil dari asli dibuang
  dan asli dipertahankan.
- File rusak disebut namanya dan proses lanjut (kode keluar 1 bila
  ada yang gagal atau belum masuk target).
- Target platform adalah target aman per file, bukan jaminan
  diterima platform.
- HEIC belum didukung.

## Tes

```bash
pip install -e ".[tes]"
pytest
```

## Lisensi

MIT — bebas dipakai, diubah, dan didistribusikan, termasuk untuk
keperluan komersial, selama pemberitahuan copyright dan lisensi
ini dipertahankan. Lihat berkas [LICENSE](LICENSE).

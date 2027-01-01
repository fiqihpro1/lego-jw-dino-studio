# Dino Studio V14: Pulau Brik 🦖🎬

Mesin pembuat video cerita dinosaurus 3D bergaya mainan brik. Satu file cerita menjadi video jadi: narasi, banyak karakter, banyak lokasi, kamera yang terus bergerak, musik, efek suara, teks, dan kit YouTube. Bisa **short 9:16** dan **video panjang 16:9**, gratis, di komputer sendiri.

<img src="docs/v14/preview_short.webp" width="288" alt="Cuplikan short Piko dan Momo">

![Semua shot dari short contoh](docs/v14/preview_short.jpg)

## Yang baru di V14

| | V13 | V14 |
|---|---|---|
| Karakter per video | 3 | 30 lebih: 12 dinosaurus, 24 orang, semuanya bisa dipakai bersama |
| Lokasi per video | 1 | 6 lebih, dari 9 lokasi dengan pilihan siang, senja, malam, hujan, fajar |
| Format | short | short dan panjang, dari format cerita yang sama |
| Akting | beberapa pose | 45 aksi, langkah kaki menapak, kedipan, lirikan, alis, mulut mengikuti ucapan |
| Kamera | gerak per preset | 11 gerakan, membingkai wajah, menghindari tembok, tidak pernah diam |
| Suara | satu narator | tiap tokoh punya suara sendiri, musik mengikuti suasana, efek suara disintesis |
| Waktu potong gambar | per kalimat | tepat di kata yang diucapkan |

Dunianya orisinal: taman dinosaurus **Pulau Brik**, tempat tiap dinosaurus punya angka di atas kepalanya. Tokoh utamanya **Piko**, raptor terkecil dengan angka 1.

## Pasang

Butuh [Blender](https://www.blender.org/download/), [FFmpeg](https://ffmpeg.org/download.html), dan Python 3.10 ke atas. Diuji di Blender 5.3 pada Windows 11 dengan RTX 4050. Kodenya juga menyiapkan jalur untuk Blender 4.2 ke atas dan kartu AMD, Intel, serta Apple, tetapi itu belum diuji.

Narasi memakai suara gratis Microsoft Edge, jadi pembuatan suara pertama kali butuh internet. Sesudah itu suaranya tersimpan.

```bash
git clone https://github.com/fiqihpro1/lego-jw-dino-studio.git
cd lego-jw-dino-studio
pip install -r requirements.txt
```

Skill untuk Claude, Codex, Gemini, Cursor, dan Muse dipasang dengan `.\install.ps1` (Windows) atau `./install.sh` (macOS, Linux).

## Pakai

```bash
python studio.py daftar                                   # semua tokoh, lokasi, aksi, kamera
python studio.py cek    stories/v14/piko_angka_satu.json  # audit naskah, gerakan, dan kamera tanpa render
python studio.py lembar stories/v14/piko_angka_satu.json  # satu gambar per shot
python studio.py render stories/v14/piko_angka_satu.json  # video jadi
```

Hasilnya ada di `out/v14/<slug>/`: video MP4, subtitle SRT, dan folder `kit_youtube` berisi judul, deskripsi dengan bab, tag, komentar sematan, dan sampul.

Render bisa dihentikan dan dilanjutkan kapan saja. Kalau cerita diubah, hanya shot yang berubah yang dirender ulang.

| `--kualitas` | untuk | waktu per frame (RTX 4050 laptop, 2 proses) |
|---|---|---|
| `kilat` | melihat gerakan | kurang dari 1 detik |
| `preview` | contoh cepat | sekitar 1 detik |
| `tinggi` (bawaan) | diunggah | sekitar 2 detik |
| `maks` | kualitas paling tinggi | sekitar 4 detik |

## Cerita contoh

- **`piko_angka_satu.json`** (short, 67 detik, 47 shot). Piko berangka 1 dikejar monster berangka 1000, sampai ia sadar monster itu cuma bayi yang ketakutan.
- **`piko_telur_sejuta.json`** (panjang, 2 menit 22 detik, 61 shot, 6 bab). Dua maling kabur membawa telur berangka satu juta, dan tim penyelamat mengejarnya sampai dermaga.

![Semua shot dari episode panjang contoh](docs/v14/preview_long.jpg)

Buat cerita sendiri dengan `python studio.py baru nama_cerita --format short`, lalu ikuti [panduan format cerita](docs/v14/FORMAT_CERITA.md). Cerita bisa ditulis sendiri atau oleh AI; `cek` menolak naskah yang salah dan menjelaskan letak kesalahannya.

## Tes

```bash
python tests/test_v14_studio.py
blender -b --factory-startup -P tests/blender_v14_checks.py
```

## Jalur lama

Mesin V13 (`src/dino_autopilot.py`, satu lokasi dan tiga tokoh) masih ada dan cara pakainya tidak berubah. Lihat [skill](skills/lego-jw-dino-studio/SKILL.md) bagian "Jalur lama V13".

## Lisensi

[MIT](LICENSE) untuk kode. Font Black Han Sans dan DM Sans memakai SIL Open Font License, teksnya ada di `assets/fonts`.

Proyek ini tidak terafiliasi dengan LEGO Group, Universal, atau Roblox. Semua tokoh, nama, dan cerita V14 orisinal; jangan menambahkan tokoh atau logo milik mereka ke video yang akan Anda unggah.

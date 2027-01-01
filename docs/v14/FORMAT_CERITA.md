# Format cerita V14

Satu file JSON di `stories/v14/` = satu video. Format yang sama dipakai untuk short 9:16 dan video panjang 16:9, bedanya hanya `"format"`.

```jsonc
{
  "slug": "piko_angka_satu",        // nama folder hasil di out/v14/
  "judul": "Dino Terkecil vs Monster Angka 1000",
  "format": "short",                // "short" 1080x1920, "long" 1920x1080
  "bahasa": "id",                   // "id" atau "en", menentukan suara
  "kata_kunci": ["satu", "seribu"], // kata yang dibuat kuning di teks short
  "adegan": [ ... ]
}
```

Lihat semua pilihan tokoh, lokasi, aksi, dan kamera dengan `python studio.py daftar`.

## Adegan

Satu adegan = satu kalimat yang diucapkan, dengan satu shot atau lebih.

| kunci | isi |
|---|---|
| `id` | nama pendek unik, misalnya `"h1"` |
| `siapa` | siapa yang bicara. `piko` adalah narator. Tokoh yang terlihat dan sedang bicara otomatis menggerakkan mulut |
| `kata` | kalimatnya |
| `durasi` | pengganti `kata` untuk adegan tanpa dialog, dalam detik |
| `set` | `"lokasi@waktu"`, misalnya `"jalan@malam"`. Cukup ditulis saat pindah lokasi |
| `musik` | suasana musik. Berlaku terus sampai diganti |
| `jeda`, `tunda` | diam setelah atau sebelum kalimat, dalam detik |
| `keras` | pengali keras suara untuk kalimat ini, misalnya `1.4` saat ada ledakan |
| `bab` | judul bab untuk deskripsi YouTube (video panjang) |
| `shot` | daftar shot |

## Shot

| kunci | isi |
|---|---|
| `di` | kapan shot ini mulai: kata yang diucapkan (`"seribu"`), persen (`"60%"`), atau detik. Shot pertama tidak perlu |
| `cam` | kamera, lihat di bawah |
| `cast` | tokoh yang ada di shot ini |
| `ramai` | kerumunan: `{"n": 8, "area": [x0, x1, y0, y1], "do": ["sorak"], "dir": 0, "mood": ["senang"]}` |
| `lanjut` | `true` = tokoh melanjutkan posisi dan gerakan shot sebelumnya |
| `lampu` | `normal`, `redup`, `alarm`, `mati`, `"korslet@merah"` |
| `aksi` | kejadian di lokasi: `"jebol@menjebol"`, `"buka:tutup@0.2"`, `{"a": "percik", "di": [x, y, z], "t": "merah"}` |
| `props` | benda di tangan: `{"bebek": "raka.dua_tangan>piko.mulut@bebek"}` artinya berpindah tangan saat kata "bebek" |
| `sfx` | efek suara tambahan: `"wahwah@0.6"`, `"ting@seribu:0.3"` (angka terakhir = keras suara) |
| `kwek`, `guncang`, `air_mata`, `terang` | bunyi bebek, guncangan kamera, tokoh yang menangis, pengali lampu tokoh |
| `teks_y` | posisi teks di layar untuk shot ini, 0 atas sampai 1 bawah (bawaan 0,715) |

Semua waktu boleh ditulis sebagai detik sejak shot mulai, atau sebagai kata dalam kalimat. `"bebek+0.3"` artinya 0,3 detik setelah kata itu.

### Tokoh di `cast`

```jsonc
"piko": {"at": [0.1, 9], "dir": 180, "speed": 4.4, "mood": "takut>senang@bebek", "do": ["lompat@0.2", "miring"], "look": "momo", "angka": "1>2000@bunyi~2.0"}
```

- **Posisi:** `at` `[x, y]` atau nama tanda (`"panggung"`). Kamera biasanya melihat ke arah +Y, jadi y kecil = dekat kamera.
- **Arah:** `dir` dalam derajat. `180` menghadap penonton, `0` membelakangi, `90` ke kiri, `270` ke kanan. Boleh juga id tokoh lain.
- **Ketinggian:** `z` untuk berdiri di atas benda, `z_ke` untuk naik atau turun selama shot.
- **Bergerak:** `speed` (unit per detik ke arah `dir`) atau `to` `[x, y]`. Jalan atau lari dipilih otomatis dari kecepatannya: sekitar 1,4 jalan, 4 ke atas lari.
- **Lihat:** `look` ke tokoh, `"kamera"`, atau titik `[x, y, z]`.
- **Angka di atas kepala:** dino memakai angkanya sendiri. `false` menyembunyikan, `"1>2000@bunyi~2.0"` menghitung naik selama 2 detik.

Tokoh tanpa aksi pun tetap bernapas, melirik, berkedip, dan memindahkan berat badan.

### Kamera di `cam`

| kunci | isi |
|---|---|
| `on` | id tokoh, daftar tokoh, atau titik `[x, y, z]` (dengan `h` = tinggi benda) |
| `size` | `ECU` mata, `CU` wajah, `MCU` bahu, `MS` setengah badan, `FS` seluruh badan, `WS` lebar, `EWS` sangat lebar |
| `move` | `dorong` `tarik` `orbit` `ikut` `geser` `naik` `turun` `kejut` (zoom mendadak) `sambar` (whip, butuh `dari`) `udara` (turun dari atas) `lewat` |
| `az` | sudut dari depan tokoh, derajat. 0 = tepat di depan, 180 = dari belakang. Dengan `"dunia": true`, 0 = dari arah penonton |
| `el` | tinggi sudut. Negatif = dari bawah, membuat tokoh tampak besar |
| `amt` | besar gerakan, `fov` lebar lensa, `sy` posisi vertikal tokoh di layar, `roll` `[awal, akhir]` miring |
| `kunci_sudut` | `true` = jangan biarkan sistem menggeser sudut untuk menghindari benda |

Kamera selalu bergerak. Kalau sudut yang diminta tertutup tembok atau tokoh lain, sistem mencari sudut terdekat yang bersih.

## Arti catatan dari `cek`

| catatan | perbaikan |
|---|---|
| `kamera diam` | beri `amt` lebih besar atau ganti `move` |
| `keluar bingkai` | ganti `size` ke yang lebih lebar, atau dekatkan tokohnya |
| `tertutup zona teks` | naikkan tokoh dengan `sy`, atau pindahkan teks dengan `teks_y` |
| `berdempetan` | beri jarak antar-tokoh, atau `"boleh_tembus": true` kalau memang berpelukan |
| `menembus meja` dan sejenisnya | geser `at` tokoh itu |
| `pandangan kamera terhalang` | ubah `az` atau `el`, atau `"kunci_sudut": true` kalau memang disengaja |

## Lokasi dan tandanya

| lokasi | tanda posisi | ruang gerak |
|---|---|---|
| `alun` alun-alun taman dengan panggung | `tengah` `panggung` `kiri` `kanan` `gerbang` | lingkaran 9 unit |
| `kandang` kandang raptor dengan papan angka | `tengah` `papan` `ember` `pintu` | x -7..7, y -6..7 |
| `lab` lab rahasia dengan tabung | `tabung` `konsol` `sekering` `kotak` `pintu` | x -6..6, y -5..5 |
| `jalan` jalan hutan | `semak` `jip` `truk` `ujung` | jalan x -2..2, y -45..45 |
| `hutan` tempat terbuka di hutan | `kolam` `batang` | lingkaran 7 unit |
| `lobi` gedung pengunjung | `pintu` `pojok` `kerangka` `meja` | x -4..4, y -7..9 |
| `sarang` gubuk maling | `meja` `kiri` `kanan` | x -3..3, y -3..3 |
| `kontrol` ruang kontrol | `meja` `kiri` `kanan` | x -4..4, y -3..2 |
| `dermaga` dermaga kapal | `kapal` `kiri` `kanan` | x -4..4, y -8..14 |

Tinggi tokoh untuk patokan: orang 1,9; Piko 1,2; raptor 2; T-Rex 4; Momo 4,8.

## Suara sendiri

Simpan rekaman di `out/v14/<slug>/vo_sendiri/<id adegan>.mp3`. Waktu tiap kata dihitung otomatis dengan faster-whisper.

## Resep cerita yang enak ditonton

1. Buka di tengah kejadian. Kalimat pertama maksimal 9 kata.
2. Aturan dunianya harus kelihatan, bukan cuma diceritakan. Contoh: angka di atas kepala.
3. Tanam satu benda kecil di awal yang menyelamatkan cerita di akhir.
4. Short: 90 sampai 190 kata, minimal 8 tokoh dan 4 lokasi. Panjang: bagi jadi bab, minimal 12 tokoh.
5. Akhiri dengan pertanyaan baru yang nyambung lagi ke kalimat pertama.

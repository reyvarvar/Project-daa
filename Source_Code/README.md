# Panduan menjalankan optimasi rute Gunung Raung

Gunakan Python 3.11 atau lebih baru dan buka terminal di `Source_Code`. Semua jalur relatif di bawah mengasumsikan struktur folder pada README root. Gunakan folder output baru/kosong.

## 1. Instalasi (Windows PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Untuk ringkasnya, perintah berikut memakai `python` dari environment aktif. Pada PowerShell, dapat mengganti `python` dengan `.\.venv\Scripts\python.exe` tanpa perlu aktivasi. Linux/macOS gunakan `.venv/bin/python`.

## Inventaris topografi awal (SRTM)

```powershell
python inspect_dem.py ../Dataset/SRTM/raung_terrain_tiles.tif --source-label "Skadi SRTM" --output ../Hasil_Eksperimen/Topografi_Ulang
```

## 2. Eksperimen medan sintetis

```powershell
python main.py --suite --repeats 10 --output ../Hasil_Eksperimen/Simulasi_Ulang
```

## 3. DEMNAS aktual (utama)

Pastikan empat TIFF berada di `../Dataset/DEMNAS/` dan GPX di `../Dataset/GPX/`. Definisikan variabel PowerShell:

```powershell
$dem = @("../Dataset/DEMNAS/DEMNAS_1607-62_v1.0.tif", "../Dataset/DEMNAS/DEMNAS_1607-64_v1.0.tif", "../Dataset/DEMNAS/DEMNAS_1707-41_v1.0.tif", "../Dataset/DEMNAS/DEMNAS_1707-43_v1.0.tif")
$gpx = "../Dataset/GPX/mount-raung-puncak-sejati-true-summit-via-kalibaru.gpx"
```

Uji cepat 90 m (tanpa suite, satu pengulangan):

```powershell
python main_aktual.py --dem @dem --gpx $gpx --caldera caldera_interpretasi.geojson --provenance provenance_aktual.json --output ../Hasil_Eksperimen/DEMNAS_Uji_Lokal
```

Benchmark lengkap (150 run):

```powershell
python main_aktual.py --dem @dem --gpx $gpx --caldera caldera_interpretasi.geojson --provenance provenance_aktual.json --suite --repeats 10 --output ../Hasil_Eksperimen/DEMNAS_Aktual_Run_Lokal
```

## 4. Evaluasi GPX dan RSS

```powershell
python validasi_aktual.py --results ../Hasil_Eksperimen/DEMNAS_Aktual_Run_Lokal --dem @dem --caldera caldera_interpretasi.geojson
```

## 5. Eksperimen koridor

```powershell
python eksperimen_koridor.py --results ../Hasil_Eksperimen/DEMNAS_Aktual_Run_Lokal --dem @dem --caldera caldera_interpretasi.geojson --output ../Hasil_Eksperimen/DEMNAS_Koridor_Ulang
```

Default grid koridor 90 dan 60 m. Pengujian 30 m dapat dilakukan dengan `--resolutions 30` dan output baru, tetapi tidak termasuk hasil makalah. Radius default 90, 180, 270, 500, 1000, dan 2000 m, ditambah kondisi tanpa koridor. Radius adalah jarak dari garis GPX, bukan lebar total. Mask berdasarkan pusat sel; gradien tetap dihitung dari DEM utuh. Hash TIFF dan poligon dicocokkan dengan metadata baseline. Setiap algoritma dijalankan sekali per konfigurasi (42 hasil, bukan benchmark runtime utama).

## 6. Membaca keluaran

- `metrik.csv`: satu baris per skenario, algoritma dan pengulangan. `OK` berarti graf memiliki lintasan; `NO_PATH` berarti tidak ada lintasan pada graf; `ENDPOINT_BLOCKED` berarti titik ujung tidak memenuhi aturan model.
- `runtime_ringkas.csv`: statistik waktu pencarian, di luar pembangunan graf dan plotting.
- `metadata.json`: konfigurasi, versi lingkungan, sumber, lokasi endpoint dan SHA-256 input. Hash input asli harus sama saat menggunakan hasil arsip; jalur absolut dapat berbeda.
- `validasi_spasial.csv`: deviasi dua arah antara garis model dan GPX berdasarkan sampel interval paling panjang 30 m; bukan uji keamanan.
- `memori_rss.csv`: maksimum RSS teramati dari satu run, delta relatif baseline pascagraf; bukan total memori algoritma. `graph_bytes` berbeda dari RSS.
- `metrik_koridor.csv`, `ringkasan_koridor.csv`: status, biaya dan deviasi untuk skenario koridor; runtime satu run bukan benchmark utama.
- `risk_exposure_kcal` = ΣER; `weighted_penalty_kcal` = λΣER pada objektif gabungan. Satuan biaya jarak adalah meter 3D; energi kcal; gabungan kcal-ekuivalen.

## 7. Konfigurasi dan batasan

`config.json`: massa 75 kg, λ 3, onset 15°, batas arah 35°, batas permukaan 40°. Domain Minetti |s| ≤ 0,45 memberikan batas perpindahan efektif sekitar 24,23°. `q` adalah maksimum sudut perpindahan dan kemiringan permukaan kedua sel. CRS TIFF kosong diasumsikan EPSG:4326; reproyeksi ke EPSG:32750. Start/goal berasal dari GPX; kaldera merupakan interpretasi sementara; KRB belum menjadi masker. Lihat daftar sumber dataset pada README utama dan makalah. Model bukan petunjuk pendakian atau penilaian keselamatan.

- BBOX aktual (113.96, -8.30, 114.075, -8.10); resolusi asli DEMNAS sekitar 8 m, resolusi graf 90/60/30 m. Potensi artefak tepi tile belum diuji.
- GPX dipotong sampai titik maksimum elevasi GPS pertama (3094 titik). Titik awal bukan basecamp resmi; titik akhir bukan hasil survei. Elevasi GPS mentah belum divalidasi dan energi GPX tidak dihitung paksa.
- Urutan algoritma pada benchmark dirotasi. Runtime mencakup inisialisasi pencarian dan rekonstruksi, tidak mencakup pembentukan graf. Bellman–Ford menggunakan NumPy, A* dan Dijkstra menggunakan heap Python; runtime tidak membuktikan keunggulan kompleksitas umum.
- RSS diukur terpisah, satu proses per pasangan algoritma–resolusi, dengan interval sampling target 1 ms dan baseline setelah graf dibentuk. Delta RSS bukan total kebutuhan memori algoritma.
- GPX yang sama dipakai untuk membentuk dan menilai koridor; evaluasi tidak independen. NO_PATH hanya berarti graf model tidak mempunyai lintasan valid, bukan bukti jalur asli putus. Kedekatan GPX tidak membuktikan penurunan risiko.

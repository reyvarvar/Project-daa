# Tahap 03 — Eksperimen koridor GPX

Ekstrak patch dan ZIP hasil ke root `FINAL_PROJECT_KELOMPOK`. Patch menambah tiga file, tidak menimpa source code tahap 1–2. Dataset tidak disertakan. Jalankan dari folder `Source_Code` (PowerShell, satu baris):

```powershell
python eksperimen_koridor.py --results ../Hasil_Eksperimen/DEMNAS_Aktual_Final --dem ../Dataset/DEMNAS/DEMNAS_1607-62_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1607-64_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1707-41_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1707-43_v1.0.tif --caldera caldera_interpretasi.geojson --output ../Hasil_Eksperimen/DEMNAS_Koridor_Ulang
python -m unittest discover -s tests -v
```

Output harus folder baru/kosong. Default resolusi 90 dan 60 m, radius 90, 180, 270, 500, 1000, 2000 m serta tanpa koridor. Radius berarti jarak ke garis GPX, bukan lebar total. Mask menggunakan pusat sel; aturan larangan potong sudut, kemiringan, kaldera, biaya dan titik akhir tetap mengikuti eksperimen aktual tahap 2. Gradien dihitung dari DEM utuh. Input TIFF/poligon dicocokkan dengan hash metadata baseline. Referensi GPX diambil dari CSV keluaran tahap 2. Algoritma diuji satu kali per skenario (bukan benchmark runtime utama). Resolusi 30 m dapat diuji terpisah dengan `--resolutions 30` dan output baru; uji lengkap 30 m di lingkungan ini tidak selesai sebelum batas waktu sehingga tidak dilaporkan sebagai hasil final.

## Hasil terverifikasi
- 14 konfigurasi (2 resolusi x 7 skenario), 42 hasil algoritma: 27 OK dan 15 NO_PATH. Seluruh algoritma sepakat dalam masing-masing konfigurasi.
- 12 unit test lulus (termasuk empat test koridor baru). Biaya optimum tidak meningkat ketika koridor diperluas dalam skenario feasible pada resolusi yang sama.
- Pada 60 m, radius 180 m: deviasi rata-rata model ke GPX 56,26 m (tanpa koridor: 1714,32 m); deviasi GPX ke model 90,05 m. Energi 2523,68 kcal vs 2482,27 kcal; biaya objektif 3311,61 vs 2738,68 kcal-ekuivalen; paparan lereng berbobot energi 262,64 vs 85,47 kcal.
- Pada 90 m, radius 90–500 m menghasilkan NO_PATH. Radius 1000 m feasible. Pada 60 m, radius 90 m menghasilkan NO_PATH; radius 180 m feasible. Ini tidak membuktikan jalur asli putus atau aman; hanya konektivitas graf dengan aturan model saat ini.

## Keterbatasan
GPX yang sama dipakai untuk membentuk dan mengevaluasi koridor (tidak independen). Hasil bukan navigasi atau penilaian keselamatan. Titik awal adalah titik pertama GPX, bukan basecamp resmi. CRS DEMNAS yang kosong diasumsikan EPSG:4326; batas kaldera hasil interpretasi, belum tervalidasi; KRB hanya referensi. Kedekatan GPX tidak berarti risiko menurun; pada koridor sempit biaya penalti lereng meningkat. Jangan menggabungkan runtime single-run tahap 3 dengan benchmark 10 pengulangan tahap 2.

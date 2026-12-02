# Patch 01 — eksperimen DEMNAS aktual

Ekstrak isi ZIP patch di folder FINAL_PROJECT_KELOMPOK (folder yang berisi Source_Code dan Dataset). Timpa hanya file yang sama namanya. Jangan hapus main.py, source lama yang tidak ada di patch, atau hasil simulasi.

Letakkan empat TIFF asli di `Dataset/DEMNAS/`, GPX asli di `Dataset/GPX/`, PDF KRB dan gambar KRB di `Dataset/KRB/`. Tidak perlu menyalin dataset lewat ChatGPT lagi.

Jalankan dari PowerShell/CMD di folder `Source_Code`:

```
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python main_aktual.py --dem ../Dataset/DEMNAS/DEMNAS_1607-62_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1607-64_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1707-41_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1707-43_v1.0.tif --gpx ../Dataset/GPX/mount-raung-puncak-sejati-true-summit-via-kalibaru.gpx --caldera caldera_interpretasi.geojson --provenance provenance_aktual.json --suite --repeats 10 --output ../Hasil_Eksperimen/DEMNAS_Aktual_Run_Lokal
```

Folder output harus kosong atau belum ada. Untuk uji awal gunakan `--repeats 3`. Tanpa `--suite`, hanya konfigurasi utama 90 m dijalankan. `main.py` masih menjalankan eksperimen lama.

## Keputusan metodologi dan batasan
- Grid aktual memakai BBOX (113.96, -8.30, 114.075, -8.10), UTM 50S. BBOX simulasi tidak berubah.
- Empat TIFF tidak memiliki CRS eksplisit. Mode aktual mengasumsikan EPSG:4326 untuk TIFF tanpa CRS; belum tervalidasi independen. Raster diproyeksikan per tile dan diambil nilai valid; potensi artefak tepi tile belum diuji. Resolusi sumber sekitar 8 m, resolusi graf 90/60/30 m; bukan graf 8 m.
- Pembanding GPX adalah rekaman pertama sampai titik maksimum elevasi GPS pertama (3094 titik). Titik awal bukan basecamp resmi; kandidat basecamp hanya dicatat. Titik tujuan bukan survei resmi. Grid menggunakan pusat sel terdekat; metadata menyimpan offset. Rekaman GPS mentah termasuk kemungkinan pendekatan kendaraan, noise elevasi dan detour, sehingga perbandingan jarak/kenaikan hanya deskriptif. Angka jarak horizontal GPX 27,713 km; jarak 3D mentah 28,866 km.
- Mask kaldera adalah digitasi visual sementara dari kontur DEMNAS 1707-43; belum tervalidasi citra satelit atau survei. KRB hanya referensi pembahasan, belum dipakai sebagai mask spasial. Tidak ada validasi kemampuan jalan kaki, jalur resmi, jurang, atau kebutuhan tali. Hasil bukan rekomendasi pendakian.
- Model Minetti dan batas gradien asli dipertahankan. Dijkstra menggunakan pencarian priority queue yang sama seperti A* dengan heuristik nol. Ketiga algoritma diuji pada konfigurasi utama dan variasi resolusi; skenario objektif dan lambda hanya A*.
- Runtime mengukur pencarian, bukan pembuatan graf; DP menggunakan operasi NumPy vektor dan pencarian lain heap Python. Perbandingan runtime bersifat implementasi, bukan klaim kompleksitas umum. `graph_bytes` bukan peak memory. Hasil awal 3 pengulangan, 45 baris, bukan benchmark final 10 pengulangan.
- 6 unit test lulus. Semua 45 baris eksperimen berstatus OK. Makalah, slide, sumber data lama, serta validasi spasial GPX kuantitatif dan peak memory belum direvisi.

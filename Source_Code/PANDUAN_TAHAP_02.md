# Tahap 02 — benchmark dan validasi spasial

Ekstrak Patch_02 ke direktori FINAL_PROJECT_KELOMPOK (timpa requirements.txt saja; file lainnya baru). Patch 01 tetap diperlukan. Jangan hapus hasil simulasi maupun DEMNAS_Aktual_Uji. Folder DEMNAS_Aktual_Final berisi hasil 10 pengulangan dan validasi; hasil dari lingkungan Linux, bukan laptop pengguna.

Jalankan dari folder `Source_Code`:

```
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python main_aktual.py --dem ../Dataset/DEMNAS/DEMNAS_1607-62_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1607-64_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1707-41_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1707-43_v1.0.tif --gpx ../Dataset/GPX/mount-raung-puncak-sejati-true-summit-via-kalibaru.gpx --caldera caldera_interpretasi.geojson --provenance provenance_aktual.json --suite --repeats 10 --output ../Hasil_Eksperimen/DEMNAS_Aktual_Run_Lokal
python validasi_aktual.py --results ../Hasil_Eksperimen/DEMNAS_Aktual_Run_Lokal --dem ../Dataset/DEMNAS/DEMNAS_1607-62_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1607-64_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1707-41_v1.0.tif ../Dataset/DEMNAS/DEMNAS_1707-43_v1.0.tif --caldera caldera_interpretasi.geojson
```

## Definisi hasil
- `metrik.csv`: 15 pasangan skenario-algoritma × 10 pengulangan. Waktu pencarian saja (termasuk inisialisasi struktur pencarian dan rekonstruksi jalur), tidak mencakup preprocessing graf. Urutan algoritma dirotasi. Hasil spesifik perangkat dan implementasi; DP menggunakan NumPy, A*/Dijkstra menggunakan heap Python.
- `validasi_spasial.csv`: model 90 m dan rekaman GPX (titik pertama sampai elevasi maksimum GPS pertama). Sampel titik tengah interval sepanjang garis dengan panjang interval paling besar 30 m; jarak Euclidean UTM ke garis pembanding dihitung dua arah. Persentase dalam 90/180/270 m merupakan ukuran kedekatan, bukan akurasi GPS atau keselamatan. Persentase GPX pada sel passable dihitung dengan snapping pusat sel; tidak menguji apakah tiap edge GPX dapat dilalui. GPX bukan ground truth jalur resmi. Energi GPX tidak dipaksakan karena domain Minetti dan kualitas elevasi GPS belum tervalidasi.
- `memori_rss.csv`: satu proses baru per pasangan algoritma–resolusi, graf sudah dibangun sebelum baseline. RSS diambil oleh proses induk dengan interval target 1 ms. Peak adalah maksimum teramati, bukan peak eksak; RSS mencakup runtime Python, pustaka, graf, allocator dan buffer yang masih resident. Delta terhadap baseline bukan total memori algoritma; allocator dapat menggunakan ulang memori. Pengukuran terpisah agar tidak memengaruhi benchmark runtime. `graph_bytes` tetap ukuran array graf, bukan peak RSS.
- Asumsi CRS EPSG:4326 untuk TIFF tanpa CRS, poligon kaldera hasil interpretasi sementara, koordinat GPX sebagai endpoint, dan KRB hanya referensi diskusi tetap berlaku. Hasil komputasional tidak boleh dianggap jalur pendakian aman atau rekomendasi navigasi.

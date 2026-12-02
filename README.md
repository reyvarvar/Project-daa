# Optimasi Lintasan Pegunungan dengan Penalti Kemiringan dan Koridor GPX

Studi kasus Gunung Raung. Final project Desain dan Analisis Algoritma, Informatika UNS.

Penelitian ini memodelkan elevasi sebagai graf berbobot dengan estimasi energi Minetti dan penalti kemiringan. A*, Dijkstra, dan Bellman–Ford dibandingkan pada medan sintetis dan DEMNAS aktual. Eksperimen koridor GPX menguji hubungan antara biaya minimum, keterhubungan graf, dan kesesuaian spasial.

## Kode penyusun artikel

| File | Fungsi |
| --- | --- |
| `inspect_dem.py` | Inventaris dan visualisasi topografi awal (SRTM). |
| `main.py` | Eksperimen medan sintetis. |
| `main_aktual.py` | Benchmark DEMNAS: biaya, waktu, resolusi, dan sensitivitas lambda. |
| `validasi_aktual.py` | Evaluasi deviasi GPX dan pengukuran RSS. |
| `eksperimen_koridor.py` | Pengaruh radius koridor GPX terhadap biaya, deviasi, dan konektivitas. |

Kelima program memanggil tujuh modul di `Source_Code/src/`: pemuatan DEM, pembentukan graf, fungsi biaya, A*/Dijkstra, Bellman–Ford, evaluasi, dan visualisasi. Folder `tests/` menguji fungsi tersebut. Kode khusus demo presentasi tidak disertakan.

## Menjalankan program

Buka terminal di `Source_Code` dan ikuti [panduan eksperimen](Source_Code/README.md). Gunakan Python 3.11 atau lebih baru.

```sh
cd Source_Code
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Data mentah tidak disertakan dalam unggahan awal. Lihat [panduan dataset](Dataset/README.md). Hasil eksperimen ditulis ke `Hasil_Eksperimen/`.

## Batas penelitian

Hasil hanya berlaku untuk konfigurasi graf dan fungsi biaya yang diuji. CRS TIFF yang tidak tercantum diasumsikan EPSG:4326; batas kaldera merupakan interpretasi sementara. GPX yang sama digunakan untuk membentuk dan mengevaluasi koridor; KRB tidak digunakan sebagai masker graf. Model ini bukan rekomendasi jalur pendakian atau bukti keselamatan.

Pengembangan kode dan naskah dibantu AI generatif; hasil dan interpretasi perlu diverifikasi oleh penulis penelitian.

# Optimasi Lintasan Pegunungan dengan Penalti Kemiringan dan Koridor GPX: Studi Kasus Gunung Raung

Final project Desain dan Analisis Algoritma, Informatika UNS.

Project ini membandingkan A*, Dijkstra, dan Bellman–Ford untuk mencari lintasan dengan biaya minimum. Data ketinggian gunung diubah menjadi graf, lalu biaya perpindahan dihitung berdasarkan estimasi energi dan kemiringan medan. Kami juga menguji pengaruh pembatasan koridor GPX terhadap lintasan yang dihasilkan.

## Dataset

- `Dataset/DEMNAS` - empat file elevasi dari [BIG](https://tanahair.indonesia.go.id/demnas/), sebagai data utama.
- `Dataset/GPX` - [rekaman pendakian Raung via Kalibaru](https://www.wikiloc.com/mountaineering-trails/mount-raung-puncak-sejati-true-summit-via-kalibaru-174536200).
- `Dataset/KRB` - peta kawasan rawan bencana dari PVMBG dan BNPB, sebagai referensi pembahasan.
- `Dataset/SRTM` - data Skadi SRTM untuk pemeriksaan topografi awal.

Data pihak ketiga tetap mengikuti ketentuan sumber masing-masing.

## Source code

- `inspect_dem.py` - pemeriksaan data elevasi dan pembuatan peta topografi.
- `main.py` - eksperimen dengan medan sintetis.
- `main_aktual.py` - eksperimen utama menggunakan DEMNAS.
- `validasi_aktual.py` - perbandingan lintasan dengan GPX dan pengukuran memori.
- `eksperimen_koridor.py` - pengujian variasi radius koridor GPX.

Implementasi algoritma dan fungsi perhitungan ada di folder `Source_Code/src`.

## Cara menjalankan

Gunakan Python 3.11 atau lebih baru.

```bash
cd Source_Code
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Untuk menjalankan eksperimen, lihat [panduan di Source_Code](Source_Code/README.md). Hasil berupa CSV dan grafik akan tersimpan di folder Hasil_Eksperimen secara lokal.

## Catatan

Batas kaldera pada model merupakan hasil interpretasi sementara. Peta KRB tidak digunakan sebagai mask graf. GPX yang sama digunakan untuk membentuk dan mengevaluasi koridor, sehingga hasilnya bukan validasi independen atau rekomendasi jalur pendakian. CRS TIFF yang kosong diasumsikan EPSG:4326.

Kode dan naskah dikembangkan dengan bantuan AI generatif dan perlu diverifikasi oleh penulis.

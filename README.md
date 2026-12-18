# Shafwah POS — Data Science

Pekerjaan Data Science untuk **Shafwah POS**, sistem kasir dan dashboard analitik Salon Muslimah Shafwah (Bojonggede, Bogor).
Capstone Asah 2026 · Tim **A26-CS082** · PIC Data Science: **Aqilla Zeba Fakhira**

> ⚠️ **Seluruh data di repositori ini adalah data sintetis**, dibuat sendiri oleh tim dengan script generator dan dikalibrasi terhadap katalog layanan, tarif, serta aturan komisi salon. Ini **bukan** data penjualan nyata Salon Shafwah. Hasil analisis di sini membuktikan bahwa fitur analisis berjalan benar, bukan menggambarkan kondisi bisnis yang sesungguhnya.

---

## Ringkasan angka

| | |
|---|---|
| Periode dataset | 1 Mei – 31 Oktober 2026 (6 bulan) |
| Transaksi | 3.258 |
| Item layanan | 3.533 |
| Pelanggan | 251 (1 pelanggan umum + 250 member) |
| Total omzet | Rp 202.487.000 |
| Rata-rata tiket | Rp 62.151 |
| Total komisi stylist | Rp 18.018.089 |
| Hasil pengujian | 26 uji dijalankan |

---

## Isi repositori

### Notebook (urut sesuai alur kerja)

| Notebook | Isi | Task |
|---|---|---|
| `01_data_wrangling.ipynb` | Profiling, pembersihan data, validasi relasi, rekonsiliasi harga, pembuatan tabel analitik | 2.1 |
| `02_analisis_rfm_segmentasi.ipynb` | Pola kunjungan, skoring RFM, segmentasi retensi member | 2.3 |
| `03_analisis_promo_ulang_tahun.ipynb` | Aturan promo, simulasi biaya diskon, skenario impas | 2.5 |
| `04_pengujian_integritas_validasi_finansial.ipynb` | Pengujian integritas data, validasi omzet dan komisi, rekonsiliasi dengan backend | 4.1 |

### Data

| Folder | Isi |
|---|---|
| `shafwah_synthetic/` | Dataset mentah yang sengaja dibuat kotor (duplikat, nilai kosong, outlier, format campur). `_log_kotoran_disuntikkan.csv` mencatat seluruh kotoran yang disuntikkan |
| `output_bersih/` | Hasil wrangling: `transaksi_bersih.csv`, `agregat_harian.csv`, `demand_harian_kategori.csv` (dengan kolom `split` train/test), `customer_bersih.csv`, `cleaning_log.csv`, kamus data, README |
| `output_rfm/` | Segmentasi member, ringkasan per segmen, tren bulanan, temuan |
| `output_promo/` | Simulasi promo ulang tahun, skenario impas, aturan promo untuk POS |
| `output_pengujian/` | Laporan pengujian, komisi hasil hitung ulang, rekap komisi per stylist |
| `seed_shafwah_be/` | Data siap impor ke database `shafwah_be` (PostgreSQL), lengkap dengan urutan impor |
| `feri/` | Output modul komisi dari rekan setim, dipakai sebagai pembanding pada notebook 04 |

### Script

| Script | Fungsi |
|---|---|
| `scripts/01_generate_dataset_sintetis.py` | Membuat dataset sintetis mentah (seed 42, hasil reproducible) |
| `scripts/02_patch_customer_v2.py` | Revisi penugasan member agar pola kunjungan realistis |
| `scripts/03_buat_seed_database.py` | Mengubah dataset bersih menjadi data seed sesuai skema `shafwah_be` |

---

## Cara menjalankan

```bash
pip install pandas numpy matplotlib jupyter
jupyter notebook
```

Jalankan notebook berurutan dari `01` sampai `04`. Seluruh path bersifat relatif terhadap folder repositori, jadi notebook dapat langsung dijalankan tanpa mengubah konfigurasi.

---

## Hasil utama

### Pengolahan data
Dataset mentah dibersihkan dari duplikat, nilai kosong, outlier harga, foreign key menggantung, serta format tanggal, telepon, dan metode pembayaran yang tidak konsisten. Seluruh tindakan tercatat di `output_bersih/cleaning_log.csv`.

Transaksi sebelum 16 Juni meniru proses digitalisasi buku kas tulis tangan: satu transaksi berisi satu item, pelanggan dicatat sebagai pelanggan umum, dan layanan tercatat sebagai baris "Transaksi Buku". Baris tersebut ditandai `is_legacy_batch` dan dikecualikan dari analisis per layanan maupun per member.

### Segmentasi member
250 member aktif disegmentasi dengan metode RFM menjadi lima kelompok. Segmen Champions berisi 49 member (19,6%) namun menyumbang 33,7% total belanja member, sedangkan 40 member masuk segmen At Risk sebagai sasaran pengingat atau promo personal.

### Promo ulang tahun
Aturan dari pemilik: diskon 20% untuk seluruh layanan, sekali pakai, berlaku satu bulan, tanpa minimal belanja. Hanya 69% member memiliki tanggal lahir, sehingga sisanya tidak dapat menerima promo. Rekomendasi utamanya adalah mewajibkan pengisian tanggal lahir saat registrasi member pada aplikasi kasir.

### Pengujian
Seluruh angka finansial dihitung ulang secara independen dari master data, lalu dicocokkan dengan tabel analitik, modul komisi, dan angka yang ditampilkan aplikasi. Pengujian menemukan dua ketidaksesuaian pada perhitungan komisi:

1. **Mode pembulatan.** `round()` bawaan Python memakai banker's rounding, sedangkan spesifikasi tim dan `Math.round()` pada backend memakai ROUND_HALF_UP. Setelah disamakan, komisi cocok seluruhnya.
2. **Tarif paket bundling.** Backend masih memakai tarif sementara flat 10%, sedangkan aturan final dari pemilik menghitung komisi per layanan di dalam paket. Selisihnya Rp 21.089 pada 107 item paket.

Rincian lengkap ada di `output_pengujian/ringkasan_pengujian.md`.

---

## Keterbatasan

1. Seluruh data bersifat sintetis. Angka di repositori ini tidak boleh disajikan sebagai kondisi operasional Salon Shafwah.
2. Analisis per layanan dan per member hanya mencakup 16 Juni – 31 Oktober, karena periode sebelumnya merupakan hasil digitalisasi buku tulis tangan.
3. Kolom `jam` hanya valid jika `jam_valid` bernilai `True`, sehingga analisis jam sibuk tidak dilakukan.
4. Pola kunjungan member berasal dari asumsi generator, bukan perilaku pelanggan nyata. Akurasi model prediksi permintaan yang dilatih di atas data ini tidak mencerminkan kondisi riil.
5. Simulasi promo memakai sampel kecil member yang masa promonya teramati penuh, sehingga hasilnya belum stabil.
6. Perhitungan menggunakan omzet, bukan laba, karena data biaya dan margin tidak tersedia.

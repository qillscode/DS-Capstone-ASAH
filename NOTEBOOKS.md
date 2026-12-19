# Kumpulan Notebook Analisis Data

Shafwah POS — Data Science · Capstone Asah 2026 · Tim A26-CS082
PIC: Aqilla Zeba Fakhira

> Seluruh data pada notebook ini **sintetis**, dibuat sendiri oleh tim dan dikalibrasi terhadap katalog layanan, tarif, serta aturan komisi salon. Bukan data penjualan nyata Salon Shafwah.

Jalankan notebook berurutan dari 01 sampai 04. Semua path bersifat relatif terhadap folder repositori.

---

## 01 — Data Wrangling

**[01_data_wrangling.ipynb](01_data_wrangling.ipynb)**

Profiling data mentah, pembersihan duplikat dan nilai kosong, standardisasi format tanggal, telepon, dan metode pembayaran, validasi relasi antartabel, rekonsiliasi harga transaksi dengan item, serta pemisahan data hasil digitalisasi buku tulis tangan.

Keluaran: [`output_bersih/`](output_bersih/) — `transaksi_bersih.csv`, `agregat_harian.csv`, `demand_harian_kategori.csv`, `customer_bersih.csv`, [`cleaning_log.csv`](output_bersih/cleaning_log.csv), [`kamus_data_bersih.md`](output_bersih/kamus_data_bersih.md), [`README_data_bersih.md`](output_bersih/README_data_bersih.md)

---

## 02 — Analisis Pola Kunjungan, RFM & Segmentasi Retensi

**[02_analisis_rfm_segmentasi.ipynb](02_analisis_rfm_segmentasi.ipynb)**

Pola kunjungan member, skoring Recency–Frequency–Monetary, dan pembagian member ke dalam lima segmen retensi: Champions, Loyal, Potensial, At Risk, dan Tidak Aktif.

Keluaran: [`output_rfm/`](output_rfm/) — [`temuan_rfm.md`](output_rfm/temuan_rfm.md), `segmentasi_rfm.csv`, `ringkasan_segmen.csv`, `tren_member_bulanan.csv`, [`grafik_rfm.png`](output_rfm/grafik_rfm.png)

---

## 03 — Analisis Promo Ulang Tahun & Dampak Diskon

**[03_analisis_promo_ulang_tahun.ipynb](03_analisis_promo_ulang_tahun.ipynb)**

Penerapan aturan promo dari pemilik, simulasi biaya diskon, skenario impas, proyeksi beban promo bulanan, dan spesifikasi aturan notifikasi promo di kasir.

Keluaran: [`output_promo/`](output_promo/) — [`temuan_promo_ultah.md`](output_promo/temuan_promo_ultah.md), [`aturan_promo_ulang_tahun.md`](output_promo/aturan_promo_ulang_tahun.md), `simulasi_promo_per_member.csv`, `skenario_breakeven.csv`, [`grafik_promo_ultah.png`](output_promo/grafik_promo_ultah.png)

---

## 04 — Pengujian Integritas Data & Validasi Perhitungan Finansial

**[04_pengujian_integritas_validasi_finansial.ipynb](04_pengujian_integritas_validasi_finansial.ipynb)**

Pengujian integritas data (kode A), validasi perhitungan omzet dan agregasi (kode B), verifikasi perhitungan komisi stylist terhadap modul komisi tim (kode C), dan rekonsiliasi angka aplikasi dengan data sumber (kode D).

Keluaran: [`output_pengujian/`](output_pengujian/) — [`ringkasan_pengujian.md`](output_pengujian/ringkasan_pengujian.md), `laporan_pengujian.csv`, `komisi_hitung_ulang.csv`, `rekap_komisi_validasi.csv`

---

## Data dan script pendukung

| Lokasi | Isi |
|---|---|
| [`shafwah_synthetic/`](shafwah_synthetic/) | Dataset mentah yang sengaja dibuat kotor, beserta catatan seluruh kotoran yang disuntikkan |
| [`seed_shafwah_be/`](seed_shafwah_be/) | Data siap impor ke database `shafwah_be`, lengkap dengan urutan impornya |
| [`scripts/`](scripts/) | Script generator dataset, revisi penugasan member, dan pembuatan data seed |
| [`feri/`](aturan_formula_komisi/) | Output modul komisi dari rekan setim, dipakai sebagai pembanding pada notebook 04 |

Penjelasan lengkap, ringkasan angka, dan daftar keterbatasan ada di [README.md](README.md).

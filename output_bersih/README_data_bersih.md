# Dataset Bersih Salon Shafwah (SINTETIS)
Tim A26-CS082 · Data Science: Aqilla Zeba Fakhira · Output notebook `data_wrangling_shafwah.ipynb`

> **Data sintetis** (dibuat dengan script generator, seed 42), bukan data riil salon. Hasil analisis tidak boleh diklaim sebagai kondisi riil.

## Ringkasan
- Periode 2026-05-01 s/d 2026-10-31 · 3,258 transaksi · 3,533 item · 251 pelanggan (termasuk 1 dummy "Pelanggan Umum")
- Total omzet: Rp 202,487,000 · rata-rata tiket: Rp 62,151

## File
| File | Isi | Pengguna |
|---|---|---|
| transaksi_bersih.csv | 1 baris = 1 item layanan (sudah join master) | Feri, Full-stack, Khansa |
| demand_harian_kategori.csv | tanggal x kategori, ada kolom split train/test | Devi (forecasting) |
| agregat_harian.csv | omzet & transaksi per hari | dashboard |
| customer_bersih.csv | profil pelanggan, kunjungan dihitung ulang | RFM / segmentasi |
| cleaning_log.csv | catatan semua masalah & tindakan cleaning | dokumentasi / audit |
| kamus_data_bersih.csv | definisi kolom | semua |

## Langkah cleaning
Lihat `cleaning_log.csv` (ringkasan di bawah).

| tabel | masalah | sebelum | sesudah | tindakan |
|---|---|---|---|---|
| staff | kolom active berisi boolean campur (True/'t'/'1'/'TRUE') | 5 nilai unik | 2 nilai unik (bool) | dinormalisasi ke boolean |
| treatment | judul treatment punya spasi berlebih | 8 | 0 | strip() |
| treatment | baris 'Transaksi Buku' (category_id 14-19) bukan menu riil | 9 | 0 | diberi flag is_legacy, dikeluarkan dari analisis menu |
| customer | format telepon campur (+62, 62, strip, spasi) | 251 string unik | semua berformat 08xxxxxxxxxx | hapus non-digit, ganti prefix 62 -> 0 |
| customer | kapitalisasi/spasi nama tidak konsisten | campur | Title Case, tanpa spasi tepi | strip + title() |
| customer | format birth_date campur (YYYY-MM-DD & dd-mm-YYYY) | 25 | 0 | parse dua format -> datetime |
| customer | tanggal lahir tidak masuk akal (usia <10 atau >90 th) | 2 | 0 | diubah menjadi NaT (tidak ditebak) |
| customer | member terdaftar ganda (telepon sama) | 3 | 0 | baris duplikat dihapus, customer_id di transaksi di-remap ke id kanonik |
| customer_transaction | baris duplikat persis (ekspor ganda) | 26 | 0 | drop_duplicates() |
| customer_transaction_item | baris duplikat persis (ekspor ganda) | 21 | 0 | drop_duplicates() |
| customer_transaction | format tanggal campur (dd/mm/YYYY HH:MM vs ISO) | 65 | 0 | parse per format |
| customer_transaction | tahun salah (2025, di luar periode) | 4 | 0 | tahun dikoreksi ke 2026 (ASUMSI) |
| customer_transaction | penulisan payment_method tidak konsisten | 14 variasi | 3 nilai | strip, upper, mapping TUNAI->CASH & TF->TRANSFER |
| customer_transaction | notes kapital semua / spasi berlebih | campur | lowercase, tanpa spasi tepi | strip + lower |
| customer_transaction | voucher_discount_amount null (tabel voucher kosong) | 33 | 0 | diisi 0 |
| customer_transaction_item | treatment_type kosong / huruf kecil | 99 | 0 | upper(); kosong diinferensi dari treatment_id / package_id |
| customer_transaction_item | treatment_id yatim (tidak ada di master treatment) | 10 | 0 | treatment_id -> NA + flag treatment_tidak_dikenal (dikeluarkan dari analisis treatment) |
| customer_transaction_item | price kosong atau 0 | 25 | 0 | single-item: total trx; paket: harga paket; lainnya: median harga treatment |
| customer_transaction | actual_price kosong | 23 | 0 | diganti SUM(price item) - voucher |
| customer_transaction | actual_price negatif | 3 | 0 | diganti SUM(price item) - voucher |
| customer_transaction | actual_price outlier >=5x dari jumlah item | 13 | 0 | diganti SUM(price item) - voucher |
| customer_transaction | actual_price tidak cocok jumlah item (lainnya) | 1 | 0 | diganti SUM(price item) - voucher |
| customer_transaction | employee_id kosong / yatim (id 99) | 19 | 0 | yatim -> NaN, lalu diisi stylist item pertama pada transaksi tsb |
| customer_transaction_item | employee_id item kosong | 4 | 0 | diisi stylist transaksi induk |
| customer | total_visit_count / visit_count tidak konsisten (visit_count > total) | 25 | 0 | dihitung ulang dari transaksi bersih (visit_count = kunjungan Okt 2026) |

## Asumsi
- Tahun 2025 pada tanggal dikoreksi menjadi 2026 (id transaksi berurutan sesuai waktu).
- `actual_price` dianggap benar jika sama dengan SUM(harga item) - voucher; selain itu diganti nilai tersebut.
- Harga item kosong/0 diisi: total transaksi (single-item), harga paket, atau median harga treatment.
- Tanggal lahir tidak masuk akal tidak ditebak, dikosongkan. Tanggal lahir kosong lainnya dibiarkan (sah).
- Member duplikat diidentifikasi dari nomor telepon yang sama.

## Keterbatasan (WAJIB dibaca pengguna data)
1. Sebelum 2026-06-16 transaksi = digitalisasi buku lama: 1 trx = 1 item, pelanggan dummy, treatment id 55-63 ("Transaksi Buku"). Analisis menu/kategori/member hanya valid mulai 2026-06-16 (`is_legacy_batch=False`).
2. Kolom `jam` hanya valid jika `jam_valid=True`; jangan dipakai untuk analisis jam sibuk pada batch legacy.
3. Komisi paket belum punya aturan, jadi `komisi_rp` kosong untuk PACKAGE (menunggu keputusan Feri / task 2.2).
4. Pola permintaan hanya mengandung efek akhir pekan, tren naik kecil, dan noise. Akurasi forecasting tidak mencerminkan kondisi riil.
5. `treatment_tidak_dikenal=True`: treatment_id tidak ada di master; dikeluarkan dari analisis treatment.

## Cara pakai untuk model
Gunakan `split` pada `demand_harian_kategori.csv` (30 hari terakhir = test); jangan mengacak baris.

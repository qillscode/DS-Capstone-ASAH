# Kamus Data (dataset bersih)

## transaksi_bersih

| kolom | tipe | deskripsi | aturan_catatan |
|---|---|---|---|
| item_id | int | ID item transaksi (PK) | unik |
| transaction_id | int | ID header transaksi | FK -> transaksi |
| tanggal | date | Tanggal transaksi | 2026-05-01..2026-10-31 |
| jam | string HH:MM:SS | Jam transaksi | HANYA valid jika jam_valid=True |
| jam_valid | bool | Apakah jam bisa dipakai analisis | False pada batch digitalisasi buku lama |
| hari | string | Nama hari (Inggris) |  |
| bulan | string YYYY-MM | Periode bulan |  |
| is_weekend | bool | Sabtu/Minggu |  |
| is_legacy_batch | bool | Transaksi hasil input buku lama | notes mengandung 'buku lama'; pelanggan dummy, 1 trx = 1 item |
| customer_id | int | ID pelanggan | FK -> customer_bersih; 1 = Pelanggan Umum |
| customer_name | string | Nama pelanggan | sintetis |
| employee_id_item | Int64 | ID stylist pengerja item | FK -> staff |
| stylist | string | Nama stylist |  |
| treatment_type | string | SINGLE atau PACKAGE |  |
| treatment_id | Int64 | ID treatment (SINGLE) | NA jika PACKAGE atau tidak dikenal |
| treatment_title | string | Nama treatment | 'Transaksi Buku - ...' = legacy, bukan menu |
| treatment_package_id | Int64 | ID paket (PACKAGE) |  |
| paket_title | string | Nama paket bundling |  |
| kategori_layanan | string | Kategori analitik | Rambut/Badan/Facial Acne/Facial Brightening/PAKET/LEGACY/TIDAK DIKENAL |
| price | float (Rp) | Harga item | > 0 |
| komisi_persen | float | Persentase komisi stylist dari master treatment | 0/5/10/15; NA untuk paket |
| komisi_rp | float (Rp) | price x komisi_persen/100 | NA untuk PACKAGE (aturan komisi paket belum didefinisikan) |
| payment_method | string | CASH / QRIS / TRANSFER |  |
| notes | string | Catatan transaksi (lowercase) |  |
| price_fixed | bool | Harga item hasil imputasi |  |
| actual_price_dikoreksi | bool | Total transaksi induk dikoreksi saat cleaning |  |
| treatment_tidak_dikenal | bool | SINGLE tapi treatment_id tidak ada di master | jangan dipakai untuk analisis menu |

## demand_harian_kategori

| kolom | tipe | deskripsi | aturan_catatan |
|---|---|---|---|
| tanggal | date | Tanggal | periode non-legacy; grid lengkap (hari tanpa transaksi = 0) |
| kategori_layanan | string | Kategori layanan / PAKET |  |
| jumlah_item | int | Jumlah item terjual | target forecasting |
| omzet | float (Rp) | Total harga item |  |
| is_weekend | bool | Sabtu/Minggu | fitur |
| split | string | train / test | split berbasis waktu (30 hari terakhir = test) |

## agregat_harian

| kolom | tipe | deskripsi | aturan_catatan |
|---|---|---|---|
| tanggal | date | Tanggal | seluruh periode |
| n_transaksi | int | Jumlah transaksi |  |
| omzet | float (Rp) | Total actual_price |  |
| rata_rata_tiket | float (Rp) | omzet / n_transaksi |  |
| n_stylist | int | Jumlah stylist unik bertugas |  |
| hari | string | Nama hari |  |
| is_weekend | bool | Sabtu/Minggu |  |
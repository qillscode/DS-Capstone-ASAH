# Spesifikasi Final Formula Komisi Stylist & Aturan Bisnis (SCRUM-19 — v2.0)

**Proyek:** Sistem POS & Analytics Salon Muslimah Shafwah (`shafwah_be`)  
**Tim:** Capstone Asah 2026 — A26-CS082  
**PIC Data Science:** Feri Adiansah  
**Handover Target:** Backend Implementation (`SCRUM-20` — Raffi) & Product/PM Alignment (Anaf)  
**Status Dokumen:** **FINAL v2.0 (Siap Upload Jira SCRUM-19 & Implementasi Backend SCRUM-20)**  
**Dataset Simulasi Acuan:** `transaksi_bersih_v2.csv` (Data sintetis periode 1 Mei – 31 Okt 2026: 3.258 transaksi unik, 3.533 item layanan, total omzet Rp 202.487.000; periode menu aktif 16 Jun – 31 Okt 2026: 2.464 transaksi unik, 2.739 item, omzet Rp 161.149.000)  
**Skrip Reproduksi & Verifikasi:** `simulasi_komisi_scrum19.py` (seluruh angka pada dokumen ini dihasilkan dan diverifikasi melalui eksekusi Python dengan *assertion suite* 100% lulus)

---

## 1. Ringkasan Pembaruan dari v1.0 ke v2.0 Final

Berdasarkan hasil audit terhadap artefak v1.0, kamus data PostgreSQL (`shafwah_kamus_data_db (1).pdf`), buku menu fisik Salon Muslimah Shafwah, serta Project Plan Tim A26-CS082, dilakukan 5 pembaruan krusial:

| Aspek | Versi Lama (v1.0 — Working Assumption) | Versi Final (v2.0 — Production-Ready) |
| :--- | :--- | :--- |
| **Sumber Dataset** | `transaksi_bersih.csv` (v1) | `transaksi_bersih_v2.csv` (v2 — perbaikan 1.105 pemetaan `customer_id`/`customer_name` dan tipe integer ID) |
| **Formula Paket Bundling (`PACKAGE`)** | Flat 10% untuk semua paket (`ROUND(price * 0.10)`) | **Hybrid Dinamis (Allocated Price / Pro-Rata)** berbasis relasi `treatment_package` & `treatment_package_items` tanpa hardcode |
| **Kelengkapan Kolom `komisi_rp`** | 107 baris `PACKAGE` dan 10 baris `TIDAK DIKENAL` masih `NaN` di kolom `komisi_rp` | **0 `NaN`** di kolom `komisi_rp` untuk seluruh 3.523 transaksi valid (dan 10 baris unknown ditahan Rp 0 dengan status `HOLD_UNKNOWN_TREATMENT`) |
| **Pemisahan Katalog** | Hanya membahas Paket Shafwah 1–6 | Pemisahan tegas antara **(A) Data Simulasi Sintetis (`Paket Shafwah 1–6`)** dan **(B) Katalog Buku Menu Asli (`Paket Hair 1–2` & `Paket Rileks 1–4`)** untuk sinkronisasi UAT |
| **Aturan Produksi & Edge Cases** | 5 aturan dasar (belum mencakup VOID, snapshot, override audit log, extra charge rambut, hybrid bundling) | Lengkap sesuai Project Plan A26-CS082 + dilengkapi file aturan khusus AI coding agent (`commission-rules.md`) |

---

## 2. Aturan Bisnis & Formula Resmi Perhitungan Komisi

### 2.1 Tarif Kategori Komisi — Layanan Satuan (`treatment_type = 'SINGLE'`)

Persentase komisi **wajib dibaca dinamis per menu (`treatment.staff_commission_value`)** berdasarkan `treatment_id`, bukan di-hardcode di kode aplikasi.

$$\text{Komisi Item (Rp)} = \text{ROUND\_HALF\_UP}\!\left(\text{final\_price} \times \frac{\text{staff\_commission\_value}}{100}\right)$$

| Kode | Kategori / Kelompok Layanan | Tarif Default | Cakupan Menu di `shafwah_be` | Catatan Implementasi |
| :--- | :--- | :---: | :--- | :--- |
| **CAT-01** | **Body / Lulur / Full Body Massage** | **15%** | 4 menu badan tenaga besar: *Lulur (Body Scrub)*, *Full Body Massage*, *Masker Badan*, *Bleaching Badan* | Baca dari `treatment.staff_commission_value` |
| **CAT-02** | **Rambut / Totok Wajah / Ratus / Sauna / Lainnya** | **10%** | 20 menu Perawatan Rambut, 2 menu Totok Aura Wajah, 7 menu Perawatan Badan ringan-menengah (*Pijat Tangan*, *Ratus V*, *Kerik Badan*, *Mani-Pedi*, *Body Steam/Sauna*), serta **Extra Charge Ukuran Rambut (S/M/L/XL)** | Extra charge rambut di luar paket dihitung sebagai item layanan rambut (10%) |
| **CAT-03** | **Facial** | **5%** | 4 menu *Perawatan Facial Acne* + 8 menu *Perawatan Facial Brightening & Anti Aging* (biaya bahan/alat tinggi) | Totok Aura Wajah di kategori Facial tetap 10% karena dibaca per `treatment_id` |
| **CAT-04** | **Non-Komisi (Default)** | **0%** | *Makeup Simple/Wisuda*, *Sewa Busana / Baju Kartinian*, serta Penjualan Produk ritel (default) | **WAJIB tetap dinamis/configurable** di kolom DB; dilarang hardcode permanen `0` |
| **CAT-05** | **Data Legacy ("Transaksi Buku")** | Historis (`0/5/10/15%`) | `category_id IN (14, 15, 16, 17, 18, 19)` / `treatment_id` 55–63 (790 item valid + 4 unknown pada 1 Mei – 15 Jun 2026) | **Wajib ditandai terpisah** (`is_legacy_batch=True`) dan **dikecualikan dari analisis menu aktif** (`WHERE category_id NOT IN (14..19)`) |

---

### 2.2 Rumus Paket Bundling — Hybrid (`Allocated Price` / `Pro-Rata`)

> [!IMPORTANT]
> **DILARANG KERAS** melakukan *hardcode* nama paket (seperti `"Paket Shafwah 1"` atau `"Paket Rileks 2"`), harga paket, ataupun angka rasio konstan (seperti `0.75`) di kode backend maupun frontend. Seluruh komponen paket **wajib** dibaca secara dinamis dari tabel `treatment_package` dan `treatment_package_items` yang berelasi ke `treatment`.

Engine perhitungan paket mendukung **2 mode dinamis** dalam satu fungsi terpadu:

1. **Mode A — `ALLOCATED_PRICE` (Alokasi Harga Spesifik per Item, sesuai Buku Menu Fisik):**
   Digunakan apabila seluruh item penyusun paket pada `treatment_package_items` memiliki nilai `allocated_price` yang tidak null **dan** jumlahnya persis sama dengan harga paket ($\sum \text{allocated\_price}_i = \text{Harga Paket}$, ekuivalen $\text{Rasio} = 1{,}00$):
   $$\text{Komisi Item}_i = \text{ROUND\_HALF\_UP}\!\left(\text{allocated\_price}_i \times \frac{\text{Komisi\%}_i}{100}\right)$$
   $$\text{Total Komisi Paket} = \sum_{i=1}^{n} \text{Komisi Item}_i$$

2. **Mode B — `PRO_RATA` (Fallback Harga Normal Satuan, sesuai Dataset Sintetis & Paket Tanpa Alokasi Manual):**
   Digunakan apabila item di dalam paket tidak memiliki alokasi manual (atau total alokasi belum ditetapkan), sehingga menggunakan harga normal satuan (`original_price`) tiap item:
   $$\text{Rasio Paket} = \frac{\text{Harga Paket}}{\sum_{i=1}^{n} \text{Harga Asli Item}_i}$$
   $$\text{Komisi Item}_i = \text{ROUND\_HALF\_UP}\!\left(\text{Harga Asli Item}_i \times \text{Rasio Paket} \times \frac{\text{Komisi\%}_i}{100}\right)$$
   $$\text{Total Komisi Paket} = \sum_{i=1}^{n} \text{Komisi Item}_i$$

3. **Standar Pembulatan Seragam (Cross-Platform Parity):**
   Seluruh pembulatan nominal rupiah wajib menggunakan **standard half-up integer rounding** (angka `.5` dibulatkan ke atas menuju integer terdekat), setara dengan `Math.round(x)` di Node.js dan `Decimal.quantize(Decimal("1"), rounding=ROUND_HALF_UP)` di Python.
   *Catatan teknis penting:* Jangan gunakan fungsi built-in `round()` di Python (yang memakai *banker's rounding / round-half-to-even*), karena pada kasus seperti **Paket Shafwah 5** (`Rp 4.062,5`), `round()` Python menghasilkan `4062` sedangkan `Math.round()` Node.js menghasilkan `4063`.

---

### 2.3 Aturan Skenario Khusus & Integritas Data (Sesuai Project Plan A26-CS082)

| Kode | Skenario | Aturan Bisnis Wajib |
| :--- | :--- | :--- |
| **RULE-03** | **Transaksi Campuran (`PACKAGE` + `SINGLE` / Extra Charge)** | Hitung komisi **per baris item (`customer_transaction_item`) secara independen**, lalu jumlahkan per `employee_id`. Item `SINGLE` atau *extra charge* ukuran rambut (`S/M/L/XL`) **TIDAK BOLEH** terkena rasio diskon paket. |
| **RULE-04** | **Promo Ulang Tahun Member & Voucher Diskon (`voucher_discount_amount > 0`)** | Potongan voucher / promo ulang tahun sepenuhnya **ditanggung salon sebagai biaya promosi**. Komisi stylist **tetap dihitung dari harga normal item/paket (`customer_transaction_item.price`) SEBELUM potongan voucher**. |
| **RULE-05A** | **Tipe Harga `Fixed` / `Option` / `Range`** | Komisi selalu dihitung dari **harga final yang dipilih atau diinput kasir** pada saat transaksi (`customer_transaction_item.price`), baik untuk tarif tetap, bertingkat (S/M/L/XL), maupun rentang (mis. Coloring, Bleaching, Smoothing). |
| **RULE-05B** | **Transaksi Multi-Stylist (1 Struk > 1 Stylist)** | Tidak ada pembagian rata antar-stylist. Setiap baris item mengkreditkan komisi ke `employee_id` stylist yang mengeksekusi item tersebut (`SUM(komisi_rp) GROUP BY employee_id`). |
| **RULE-06A** | **Immutable Snapshot saat Pembayaran** | Saat transaksi diselesaikan (*paid*), sistem **wajib menyimpan snapshot** persentase komisi (`commission_rate_snapshot`), nominal komisi (`commission_amount_snapshot`), metode hitung, dan breakdown komponen paket (JSON) pada `customer_transaction_item`. Perubahan harga/tarif master di masa depan **tidak boleh mengubah** komisi historis. |
| **RULE-06B** | **Transaksi `VOID` / Dibatalkan** | Setiap transaksi berstatus `VOID` menghasilkan **komisi = Rp 0** untuk seluruh item di dalamnya dan otomatis dikecualikan dari rekap `staff_payroll`. |
| **RULE-06C** | **Data Anomali (`treatment_tidak_dikenal = True`)** | Jika ditemukan baris dengan `treatment_id` kosong/yatim, sistem dilarang menebak tarif atau *crash*. Komisi otomatis ditahan **Rp 0** dengan status `HOLD_UNKNOWN_TREATMENT` hingga direview manual. |
| **RULE-06D** | **Manual Override + Audit Log** | Owner / SuperAdmin dapat melakukan penyesuaian manual (*manual override*) komisi jika ada kasus khusus lapangan, **wajib disertai Audit Log** yang mencatat minimal: `reason` (alasan wajib diisi), `old_value`, `new_value`, `actor_id`, dan `timestamp`. |

---

## 3. Bagian A — Hasil Simulasi Data Sintetis (`Paket Shafwah 1–6`)

> [!NOTE]
> Bagian ini menggunakan dataset sintetis **`transaksi_bersih_v2.csv`** (periode Mei–Okt 2026) dengan tetap mempertahankan nama asli **`Paket Shafwah 1` s/d `Paket Shafwah 6`** agar 100% kompatibel dengan seluruh pipeline tim Data Science/AI (forecasting, RFM, dan dashboard). Seluruh angka di bawah ini diambil langsung dari eksekusi `simulasi_komisi_scrum19.py`.

### 3.1 Sumber Harga Satuan & Tarif Item Penyusun (Ditarik Dinamis dari Baris `SINGLE` CSV)

Hasil verifikasi Python memastikan bahwa untuk seluruh 9 item penyusun 6 Paket Shafwah pada `transaksi_bersih_v2.csv`, nilai **min = median = mode** (harga standar/S-M tunggal):

| `treatment_id` | Nama Treatment (Ejaan Persis CSV) | Kategori Layanan | Harga Satuan Normal | Tarif Komisi | Jumlah Observasi (`SINGLE`) |
| :---: | :--- | :--- | :---: | :---: | :---: |
| 10 | `Creambath B` | Perawatan Rambut | Rp 50.000 *(S/M; opsi L: 55k)* | 10% | 114 |
| 12 | `Hair Spa B` | Perawatan Rambut | Rp 65.000 *(S/M; opsi L: 75k)* | 10% | 79 |
| 20 | `Ratus V` | Perawatan Badan | Rp 40.000 | 10% | 31 |
| 22 | `Lulur (Body Scrub)` | Perawatan Badan | Rp 85.000 | 15% | 53 |
| 24 | `Full Body Massage` | Perawatan Badan | Rp 85.000 | 15% | 49 |
| 36 | `Totok Aura Wajah` | Perawatan Facial Brightening & Anti Aging | Rp 50.000 | 10% | 39 |
| 38 | `Facial Whitening` | Perawatan Facial Brightening & Anti Aging | Rp 95.000 | 5% | 63 |
| 39 | `Facial Detox Glow` | Perawatan Facial Brightening & Anti Aging | Rp 125.000 | 5% | 49 |
| 40 | `Facial Oxy Glow` | Perawatan Facial Brightening & Anti Aging | Rp 125.000 | 5% | 41 |

### 3.2 Rincian Perhitungan Pro-Rata 6 Paket Sintetis (`Paket Shafwah 1–6`)

| ID | Nama Paket | Qty | Harga Paket | Total Harga Asli | Rasio Paket | Rincian Komisi per Item (`ROUND_HALF_UP`) | Komisi / Paket | Tarif Efektif | Subtotal Komisi (6 Bln) |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: |
| 2 | **Paket Shafwah 1** | 24 | Rp 150.000 | Rp 170.000 | `0,882353` | Lulur (15%): Rp 11.250 + Full Body Massage (15%): Rp 11.250 | **Rp 22.500** | 15,00% | Rp 540.000 |
| 3 | **Paket Shafwah 2** | 17 | Rp 185.000 | Rp 195.000 | `0,948718` | Creambath B (10%): Rp 4.744 + Totok Aura Wajah (10%): Rp 4.744 + Facial Whitening (5%): Rp 4.506 | **Rp 13.994** | 7,56% | Rp 237.898 |
| 4 | **Paket Shafwah 3** | 17 | Rp 190.000 | Rp 220.000 | `0,863636` | Creambath B (10%): Rp 4.318 + Lulur (15%): Rp 11.011 + Full Body Massage (15%): Rp 11.011 | **Rp 26.340** | 13,86% | Rp 447.780 |
| 5 | **Paket Shafwah 4** | 13 | Rp 195.000 | Rp 200.000 | `0,975000` | Hair Spa B (10%): Rp 6.338 + Ratus V (10%): Rp 3.900 + Facial Whitening (5%): Rp 4.631 | **Rp 14.869** | 7,63% | Rp 193.297 |
| 6 | **Paket Shafwah 5** | 17 | Rp 195.000 | Rp 300.000 | `0,650000` | Totok Aura Wajah (10%): Rp 3.250 + Facial Detox Glow (5%): Rp 4.063 + Facial Oxy Glow (5%): Rp 4.063 | **Rp 11.376** | 5,83% | Rp 193.392 |
| 7 | **Paket Shafwah 6** | 19 | Rp 250.000 | Rp 270.000 | `0,925926` | Creambath B (10%): Rp 4.630 + Ratus V (10%): Rp 3.704 + Lulur (15%): Rp 11.806 + Facial Whitening (5%): Rp 4.398 | **Rp 24.538** | 9,82% | Rp 466.222 |
| — | **TOTAL PAKET** | **107** | **Rp 20.575.000** | — | — | — | — | **10,10%** | **Rp 2.078.589** |

### 3.3 Perbandingan Dampak Opsi Tarif Paket (107 Item Paket, Omzet Paket Rp 20.575.000)

| Opsi Formula Paket | Komisi Paket (6 Bln) | Tarif Efektif Paket | Total Komisi Salon (6 Bln) | Rasio thd Omzet Total (Rp 202.487.000) | Evaluasi Bisnis |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Flat 5% | Rp 1.028.750 | 5,00% | Rp 16.968.250 | 8,38% | Merugikan kapster paket badan (15%) |
| Flat 10% *(v1.0 Lama)* | Rp 2.057.500 | 10,00% | Rp 17.997.000 | 8,89% | Tidak mencerminkan bobot tenaga/bahan per item |
| **Hybrid Pro-Rata *(v2.0 FINAL)*** | **Rp 2.078.589** | **10,10%** | **Rp 18.018.089** | **8,90%** | **Adil per layanan & beban biaya salon stabil (+Rp 21.089 / 6 bln vs Flat 10%)** |
| Flat 15% | Rp 3.086.250 | 15,00% | Rp 19.025.750 | 9,40% | Beban biaya tertinggi, terlalu besar untuk paket facial |

### 3.4 Rekap Simulasi Komisi per Stylist (Periode Mei – Oktober 2026)

Data di bawah ini memisahkan secara transparan komponen **Menu Aktif (`is_legacy_batch=False`)** dan **Legacy Buku Lama (`is_legacy_batch=True`)** sesuai aturan pengecualian data legacy:

| Stylist | Status | Trx Unik | Total Item | Sgl Aktif | Paket | Legacy | Hold Unk | Omzet Total (6 Bln) | Komisi Sgl Aktif | Komisi Paket (Pro-Rata) | Komisi Legacy | **Total Komisi (6 Bln)** | Selisih vs v1 (Flat 10%) | Efektif % | Rata-rata / Bln |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Ningsih** | ACTIVE | 752 | 792 | 576 | 30 | 182 | 4 | Rp 45.543.000 | Rp 2.640.650 | Rp 551.614 | Rp 872.450 | **Rp 4.064.714** | +Rp 2.114 | 8,93% | Rp 677.452 |
| **Eli** | ACTIVE | 759 | 821 | 625 | 17 | 178 | 1 | Rp 44.477.000 | Rp 2.875.050 | Rp 291.041 | Rp 762.400 | **Rp 3.928.491** | -Rp 43.459 | 8,83% | Rp 654.749 |
| **Yuni** | ACTIVE | 654 | 704 | 540 | 20 | 142 | 2 | Rp 40.936.000 | Rp 2.594.600 | Rp 419.337 | Rp 651.500 | **Rp 3.665.437** | +Rp 34.337 | 8,95% | Rp 610.906 |
| **Dhiza** | ACTIVE | 653 | 694 | 516 | 22 | 155 | 1 | Rp 39.717.000 | Rp 2.406.700 | Rp 446.211 | Rp 705.750 | **Rp 3.558.661** | +Rp 20.711 | 8,96% | Rp 593.110 |
| **Prapti** | ACTIVE | 481 | 494 | 369 | 18 | 105 | 2 | Rp 30.559.000 | Rp 1.814.450 | Rp 370.386 | Rp 505.200 | **Rp 2.690.036** | +Rp 7.386 | 8,80% | Rp 448.339 |
| *Tika (dummy)* | DUMMY_LEGACY | 20 | 20 | 0 | 0 | 20 | 0 | Rp 703.000 | Rp 0 | Rp 0 | Rp 68.050 | Rp 68.050 | Rp 0 | 9,68% | Rp 11.342 |
| *Siti (dummy)* | DUMMY_LEGACY | 8 | 8 | 0 | 0 | 8 | 0 | Rp 552.000 | Rp 0 | Rp 0 | Rp 42.700 | Rp 42.700 | Rp 0 | 7,74% | Rp 7.117 |
| **TOTAL SALON** | — | **3.258*** | **3.533** | **2.626** | **107** | **790** | **10** | **Rp 202.487.000** | **Rp 12.331.450** | **Rp 2.078.589** | **Rp 3.608.050** | **Rp 18.018.089** | **+Rp 21.089** | **8,90%** | **Rp 3.003.015** |

*\*Catatan: Jumlah transaksi unik salon (3.258) lebih kecil dari penjumlahan transaksi per stylist karena terdapat 67 transaksi multi-stylist (1 struk dikerjakan oleh >1 stylist).*

**Ringkasan Khusus Periode Menu Aktif (`is_legacy_batch = False`, 16 Jun – 31 Okt 2026 — mengecualikan Transaksi Buku & stylist dummy):**
- **Total Omzet Menu Aktif:** Rp 161.149.000 (2.464 transaksi unik; 2.739 item: 2.626 SINGLE valid + 107 PACKAGE + 6 UNKNOWN hold)
- **Total Komisi Menu Aktif:** **Rp 14.410.039** (SINGLE aktif Rp 12.331.450 + PACKAGE Pro-Rata Rp 2.078.589; rasio efektif **8,94%** dari omzet menu aktif)
  - Ningsih: Rp 3.192.264 (omzet aktif Rp 35.786.000 — 8,92%)
  - Eli: Rp 3.166.091 (omzet aktif Rp 35.618.000 — 8,89%)
  - Yuni: Rp 3.013.937 (omzet aktif Rp 33.521.000 — 8,99%)
  - Dhiza: Rp 2.852.911 (omzet aktif Rp 31.792.000 — 8,97%)
  - Prapti: Rp 2.184.836 (omzet aktif Rp 24.432.000 — 8,94%)

---

## 4. Bagian B — Validasi Katalog Buku Menu Asli Salon & Rencana Sinkronisasi UAT

Berdasarkan verifikasi langsung terhadap **Buku Menu Fisik Salon Muslimah Shafwah** (Paket Hair 1–2 & Paket Rileks 1–4), seluruh paket fisik menggunakan alokasi harga spesifik per komponen yang jumlahnya sama persis dengan harga paket (**Mode `ALLOCATED_PRICE`**, Rasio = `1,00`).

### 4.1 Perhitungan Komisi 6 Paket Buku Menu Asli (Terverifikasi via Python)

| Kode | Nama Paket Buku Menu Asli | Harga Paket | Mode & Rasio | Rincian Alokasi Harga & Tarif per Item | Komisi / Item | **Total Komisi Paket** | Tarif Efektif |
| :---: | :--- | :---: | :---: | :--- | :---: | :---: | :---: |
| **PKG-MENU-01** | **Paket Hair 1** | Rp 100.000 | `ALLOCATED` (`1,00`) | Cuci + Gunting + Hair Tonik + Hair Serum + Blow Dry + Catok (M/L) [Rp 100.000 @ 10%] | Rp 10.000 | **Rp 10.000** | 10,00% |
| **PKG-MENU-02** | **Paket Hair 2** | Rp 80.000 | `ALLOCATED` (`1,00`) | Cuci + Hair Tonik + Hair Serum + Blow Dry + Catok (M/L) [Rp 80.000 @ 10%] | Rp 8.000 | **Rp 8.000** | 10,00% |
| **PKG-MENU-03** | **Paket Rileks 1** | Rp 155.000 | `ALLOCATED` (`1,00`) | Full Body Massage + Lulur [Rp 155.000 @ 15%] | Rp 23.250 | **Rp 23.250** | 15,00% |
| **PKG-MENU-04** | **Paket Rileks 2** | Rp 200.000 | `ALLOCATED` (`1,00`) | • Full Body Massage + Lulur [Rp 150.000 @ 15%]<br>• Creambath B S/M [Rp 50.000 @ 10%] | Rp 22.500<br>Rp 5.000 | **Rp 27.500** | 13,75% |
| **PKG-MENU-05** | **Paket Rileks 3** | Rp 195.000 | `ALLOCATED` (`1,00`) | • Sauna Rempah [Rp 40.000 @ 10%]<br>• Hair Mask Natural S/M [Rp 65.000 @ 10%]<br>• Gunting Rambut [Rp 25.000 @ 10%]<br>• Totok Wajah & Masker Wajah [Rp 65.000 @ 10%] | Rp 4.000<br>Rp 6.500<br>Rp 2.500<br>Rp 6.500 | **Rp 19.500** | 10,00% |
| **PKG-MENU-06** | **Paket Rileks 4** | Rp 295.000 | `ALLOCATED` (`1,00`) | • Hairspa B S/M [Rp 60.000 @ 10%]<br>• Full Body Massage [Rp 90.000 @ 15%]<br>• Ratus [Rp 25.000 @ 10%]<br>• Totok Wajah & Masker Wajah [Rp 65.000 @ 10%]<br>• Catok & Vit M/L [Rp 55.000 @ 10%] | Rp 6.000<br>Rp 13.500<br>Rp 2.500<br>Rp 6.500<br>Rp 5.500 | **Rp 34.000** | 11,53% |

**Catatan Penting Buku Menu — Extra Charge Ukuran Rambut (`S / M / L / XL`):**
> *"Size Rambut di luar paket, dikenakan charge sesuai ukuran rambut."*
- Apabila pelanggan mengambil **Paket Hair 1/2** (cakupan M/L) atau **Paket Rileks 2/3/4** (cakupan S/M) namun berambut panjang/tebal (`L`/`XL`) sehingga dikenakan biaya tambahan (mis. Extra Charge Rambut Rp 20.000), kasir menambahkan extra charge tersebut sebagai **baris item `SINGLE` terpisah** (kategori layanan rambut, tarif **10%** = Rp 2.000).
- Extra charge tersebut **tidak boleh** dimasukkan ke dalam penyebut rasio paket (RULE-03).

### 4.2 Perbandingan & Rencana Sinkronisasi Katalog Sintetis vs Buku Menu Asli Sebelum UAT

| Aspek | Katalog Sintetis (`Paket Shafwah 1–6`) | Katalog Buku Menu Asli (`Paket Hair 1–2`, `Paket Rileks 1–4`) |
| :--- | :--- | :--- |
| **Status Saat Ini di DB `shafwah_be`** | Terdaftar di tabel `treatment_package` (ID 2–7) & dipakai pada dataset sintetis tim DS/AI | Belum tersinkronisasi penuh ke tabel produksi `treatment_package` & `treatment_package_items` |
| **Mode Formula Engine** | `PRO_RATA` (`allocated_price = NULL`) | `ALLOCATED_PRICE` (`SUM(allocated_price) = price`, rasio `1,00`) |
| **Kebijakan Data Science** | **TIDAK BOLEH DITIMPA** di `transaksi_dengan_komisi.csv` maupun dataset sintetis | Divalidasi terpisah pada `simulasi_komisi_scrum19.py` & `aturan_formula_komisi.csv` |

**Rencana Aksi Sinkronisasi Katalog Menjelang UAT (PIC: Raffi & Anaf bersama Owner Ibu Suprapti):**
1. **Migrasi Skema (`SCRUM-20`):** Tambahkan kolom opsional `allocated_price DOUBLE PRECISION NULL` pada tabel `treatment_package_items` sehingga satu engine Hybrid yang sama otomatis menangani paket lama (Pro-Rata) maupun paket buku menu asli (Allocated Price).
2. **Isolasi Lingkungan Data:** Pertahankan seed `Paket Shafwah 1–6` khusus pada environment *staging/analytics* tim DS/AI.
3. **Seed Katalog Produksi / UAT:** Nonaktifkan (`active = false`) paket dummy `Paket Shafwah 1–6` di database produksi (jangan `DELETE` jika sudah terikat histori transaksi agar integritas FK terjaga), lalu masukkan 6 paket resmi (`Paket Hair 1–2`, `Paket Rileks 1–4`) beserta `allocated_price`-nya dan item menu *Extra Charge Ukuran Rambut* (komisi 10%).
4. **Verifikasi UAT:** Jalankan minimal 8 skenario test case bersama kasir & Ibu Suprapti (ke-6 paket buku menu asli, transaksi campuran paket + extra charge rambut + voucher ultah, serta skenario VOID & manual override).

---

## 5. Panduan Teknis Implementasi Backend (`SCRUM-20` — Node.js / PostgreSQL)

### 5.1 Rekomendasi Migrasi Skema PostgreSQL (`shafwah_be`)

```sql
-- 1. Dukung alokasi harga spesifik per item di dalam paket (Hybrid Bundling)
ALTER TABLE treatment_package_items
  ADD COLUMN IF NOT EXISTS allocated_price DOUBLE PRECISION NULL;

-- 2. Simpan snapshot komisi & breakdown pada baris item transaksi (Immutable Snapshot)
ALTER TABLE customer_transaction_item
  ADD COLUMN IF NOT EXISTS commission_rate_snapshot DOUBLE PRECISION NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS commission_amount_snapshot INTEGER NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS commission_method VARCHAR(40) NOT NULL DEFAULT 'SINGLE_RATE',
  ADD COLUMN IF NOT EXISTS commission_breakdown_json JSONB NULL,
  ADD COLUMN IF NOT EXISTS commission_status VARCHAR(40) NOT NULL DEFAULT 'VALID';

-- 3. Dukung status transaksi (PAID / VOID) pada header transaksi
ALTER TABLE customer_transaction
  ADD COLUMN IF NOT EXISTS status VARCHAR(20) NOT NULL DEFAULT 'PAID';

-- 4. Audit Log wajib untuk Manual Override Komisi oleh Owner/SuperAdmin
CREATE TABLE IF NOT EXISTS commission_override_audit_log (
  id BIGSERIAL PRIMARY KEY,
  transaction_item_id BIGINT NOT NULL REFERENCES customer_transaction_item(id),
  old_commission_amount INTEGER NOT NULL,
  new_commission_amount INTEGER NOT NULL,
  reason TEXT NOT NULL CHECK (length(trim(reason)) > 0),
  actor_employee_id BIGINT NOT NULL REFERENCES employee(id),
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
```

### 5.2 Referensi Pseudocode / Implementasi Node.js (Zero Hardcode)

```js
/**
 * Engine Komisi Hybrid Salon Muslimah Shafwah (SCRUM-20)
 * - Pembulatan seragam: Math.round() (standard half-up untuk nilai non-negatif)
 * - ZERO hardcode nama paket, harga, atau rasio
 */

function calculateSingleLineCommission({ finalPrice, commissionRatePct, isVoid, isUnknown }) {
  if (isVoid) {
    return { amount: 0, effectiveRatePct: 0, method: 'VOID_ZERO', status: 'VOID', breakdown: null };
  }
  if (isUnknown || commissionRatePct == null) {
    return { amount: 0, effectiveRatePct: 0, method: 'HOLD_UNKNOWN', status: 'HOLD_UNKNOWN_TREATMENT', breakdown: null };
  }
  const amount = Math.round(finalPrice * (commissionRatePct / 100));
  return {
    amount,
    effectiveRatePct: Number(commissionRatePct),
    method: 'SINGLE_RATE',
    status: 'VALID',
    breakdown: null,
  };
}

function calculatePackageLineCommission({ packagePrice, packageItems, isVoid }) {
  if (isVoid) {
    return { amount: 0, effectiveRatePct: 0, method: 'VOID_ZERO', status: 'VOID', breakdown: [] };
  }
  if (!Array.isArray(packageItems) || packageItems.length === 0) {
    throw new Error('treatment_package_items cannot be empty for PACKAGE line item');
  }

  // Cek apakah semua item memiliki allocated_price yang totalnya == packagePrice
  const hasAllAllocated = packageItems.every((it) => it.allocatedPrice != null);
  const sumAllocated = hasAllAllocated
    ? packageItems.reduce((acc, it) => acc + Number(it.allocatedPrice), 0)
    : 0;

  const useAllocated = hasAllAllocated && Math.abs(sumAllocated - packagePrice) < 1e-6;

  let ratio = 1.0;
  let method = 'PACKAGE_ALLOCATED_PRICE';

  if (!useAllocated) {
    method = 'PACKAGE_PRO_RATA';
    const sumOriginal = packageItems.reduce((acc, it) => acc + Number(it.originalPrice), 0);
    if (sumOriginal <= 0) {
      throw new Error('Total originalPrice of package items must be > 0');
    }
    ratio = packagePrice / sumOriginal;
  }

  let totalCommission = 0;
  const breakdown = packageItems.map((it) => {
    const rate = Number(it.commissionRatePct);
    const basis = useAllocated ? Number(it.allocatedPrice) : Number(it.originalPrice) * ratio;
    const itemCommission = Math.round(basis * (rate / 100));
    totalCommission += itemCommission;
    return {
      treatmentId: it.treatmentId ?? null,
      title: it.title,
      basisPrice: Number(basis.toFixed(2)),
      commissionRatePct: rate,
      commissionAmount: itemCommission,
    };
  });

  const effectiveRatePct =
    packagePrice > 0 ? Number(((totalCommission / packagePrice) * 100).toFixed(2)) : 0;

  return {
    amount: totalCommission,
    effectiveRatePct,
    ratio: Number(ratio.toFixed(6)),
    method,
    status: 'VALID',
    breakdown,
  };
}

/**
 * Perhitungan tingkat transaksi (mendukung campuran PACKAGE + SINGLE, Multi-Stylist, Voucher, VOID).
 * PERHATIAN: voucherDiscountAmount TIDAK boleh mengurangi basis komisi item!
 */
function calculateTransactionCommissions({ lineItems, isVoid = false }) {
  return lineItems.map((line) => {
    const result =
      line.treatmentType === 'PACKAGE'
        ? calculatePackageLineCommission({
            packagePrice: line.price,
            packageItems: line.packageItems,
            isVoid,
          })
        : calculateSingleLineCommission({
            finalPrice: line.price,
            commissionRatePct: line.commissionRatePct,
            isVoid,
            isUnknown: line.isUnknown,
          });

    return {
      transactionItemId: line.id,
      employeeId: line.employeeId,
      ...result,
    };
  });
}
```

### 5.3 Integrasi ke Modul Payroll (`staff_payroll`)

Total komisi bulanan per stylist ditarik dari kolom snapshot pada `customer_transaction_item` dengan memfilter transaksi non-VOID:
```sql
SELECT
  cti.employee_id AS staff_id,
  COALESCE(SUM(cti.commission_amount_snapshot), 0) AS total_commission_rp
FROM customer_transaction_item cti
JOIN customer_transaction ct ON ct.id = cti.transaction_id
WHERE ct.status <> 'VOID'
  AND TO_CHAR(ct.date, 'YYYY-MM') = $1 -- contoh: '2026-10'
GROUP BY cti.employee_id;
```
Komponen `total_commission_rp` kemudian dijumlahkan ke gaji bulanan bersama `base_salary`, `daily_salary * work_days`, `friday_bonus_amount` (bila aktif), `target_bonus_amount`, `quarterly_reward`, dan `staff_payroll_bonus`, lalu dikurangi `staff_payroll_deduction` (kasbon/potongan).

---

## 6. Daftar Artefak Final Siap Upload Jira SCRUM-19

| No | Nama File | Deskripsi & Fungsi | Target Pengguna |
| :---: | :--- | :--- | :--- |
| 1 | **`simulasi_komisi_scrum19.py`** | Skrip Python zero-dependency dengan engine Hybrid dinamis, generator 3 CSV, dan *assertion test suite* lengkap (6 Paket Shafwah, 6 Paket Buku Menu Asli, 0 NaN, rekonsiliasi stylist, transaksi campuran, voucher, VOID) | Data Science, QA, Backend |
| 2 | **`transaksi_dengan_komisi.csv`** | Dataset transaksi lengkap dari `transaksi_bersih_v2.csv` (3.533 baris) dengan kolom `komisi_rp` & `komisi_persen` terisi penuh (**0 NaN** di seluruh baris `PACKAGE` & `SINGLE` valid) + kolom audit (`metode_komisi`, `rasio_paket`, `status_komisi`, `rincian_komisi_paket`) | Tim DS/AI, Audit Jira |
| 3 | **`rekap_simulasi_komisi_stylist.csv`** | Rekapitulasi per stylist (jumlah transaksi, jumlah item aktif/paket/legacy/hold, omzet total & menu aktif, komisi satuan/paket/legacy/total, tarif efektif, rata-rata bulanan) | PM (Anaf), Owner, Frontend Dashboard |
| 4 | **`aturan_formula_komisi.csv`** | Tabel master tarif kategori SINGLE, aturan bisnis/edge cases, serta pemetaan & hasil hitung 6 Paket Sintetis dan 6 Paket Buku Menu Asli | Backend (Raffi), PM (Anaf), QA |
| 5 | **`aturan_formula_komisi_stylist_scrum_19.md`** | Dokumen spesifikasi bisnis & teknis final v2.0 untuk audit Jira SCRUM-19 dan handover SCRUM-20 (dokumen ini) | Seluruh Tim & Mentor |
| 6 | **`commission-rules.md`** | File aturan singkat & tegas (Bahasa Inggris) siap tempel ke `AGENTS.md` / `.agent/rules/` di repo Full-Stack agar AI coding agent milik Raffi & Anaf tidak melanggar satu pun aturan komisi | Full-Stack (Raffi & Anaf) + AI Coding Agents |

# Spesifikasi Desain Metrik & Logika Visualisasi Tren Omzet serta Rasio Bayar (SCRUM-26)

**Proyek:** Sistem POS & Analytics Salon Muslimah Shafwah (`shafwah_be`)  
**Epic:** `SCRUM-10` — Dashboard Analitik Finansial & Kinerja Stylist  
**Tim:** Capstone Asah 2026 — A26-CS082  
**PIC Data Science:** Feri Adiansah  
**Handover Target:** Backend (`SCRUM-16` — Raffi: Query SQL & REST API) & Frontend (`SCRUM-30` — Anaf: Komponen Grafik Recharts Dashboard Owner)  
**Sinkronisasi Pipeline:** Selaras 100% dengan `SCRUM-25` (Pipeline Agregasi Multi-Periode) & `SCRUM-19` (Engine Komisi Hybrid v2.0 Final)  
**Status Dokumen:** **FINAL v1.0 (Siap Review & Upload Jira SCRUM-26)**  
**Dataset Acuan:** `transaksi_dengan_komisi.csv` (output terverifikasi `SCRUM-19` — 3.258 transaksi unik, 3.533 item, 0 NaN pada `komisi_rp`, periode 1 Mei – 31 Okt 2026)  
**Skrip Reproduksi & Verifikasi:** `analisis_visualisasi_omzet_bayar_scrum26.py` (zero external dependency, seluruh *assertion suite* & rekonsiliasi `SCRUM-25` lulus 100%)

> **Catatan Kualitas Dataset (Wajib Dicantumkan untuk Stakeholder/AI Insight):**  
> Dataset Mei–Okt 2026 ini merupakan **data sintetis** (hasil generator `SCRUM-18`, seed 42) yang menggabungkan batch digitalisasi buku lama (1 Mei – 15 Jun 2026, `is_legacy_batch=True`) dan pola menu aktif (16 Jun – 31 Okt 2026, `is_legacy_batch=False`). Seluruh angka di bawah digunakan sebagai *golden reference* validasi logika visualisasi, bukan klaim kondisi riil salon.

---

## 1. Tujuan & Arsitektur 4 Komponen Visualisasi Dashboard Owner

Dokumen ini merancang metrik bisnis, aturan agregasi, logika interaksi grafik Recharts, query SQL PostgreSQL, serta kontrak REST API untuk **4 komponen utama Dashboard Analitik Owner**:

1. **KPI Summary Cards + Period-over-Period Delta**
   - Menampilkan 5 kartu utama: **Omzet Bersih (Rp)**, **Pendapatan Setelah Komisi (Rp)**, **Total Transaksi**, **Rata-rata Tiket / AOV (Rp)**, dan **Porsi Cashless (%)** (QRIS + Transfer), masing-masing dilengkapi *badge* pertumbuhan (`+%` hijau / `-%` merah) dibandingkan periode sebelumnya dengan panjang hari sama.
2. **Grafik Tren Omzet & Pendapatan Waktu Riil (`ComposedChart` / `AreaChart`)**
   - Menampilkan seri **Omzet Bersih**, **Pendapatan Setelah Komisi**, dan garis tren halus **Moving Average 7-Hari (`MA-7`)** dalam resolusi dinamis (`daily` / `weekly` / `monthly` / `custom`), dilengkapi *toggle* perbandingan periode sebelumnya, pola Hari dalam Minggu (*Weekday vs Weekend*), serta pola Jam Sibuk (khusus transaksi `jam_valid=True`).
3. **Grafik Perbandingan Rasio Metode Bayar (`Donut Chart` + `100% Stacked Bar`)**
   - Membandingkan porsi **Tunai (`CASH`)** vs **QRIS (`QRIS`)** vs **Transfer Bank (`TRANSFER`)**, dilengkapi *toggle* basis pengukuran (**Nominal Rp** vs **Jumlah Transaksi**), indikator ringkas **Rasio Cashless (`QRIS + TRANSFER`)**, AOV per metode bayar, dan keterkaitan langsung ke fitur Tutup Kasir / `cash_reconciliation` (`SCRUM-52`).
4. **Grafik Top Treatment & Kategori Terlaris (`Horizontal Bar Chart`)**
   - Menampilkan peringkat **Top 10 Treatment / Paket Terlaris** dengan *toggle* pengurutan **`Berdasarkan Omzet (Rp)`** vs **`Berdasarkan Volume (Order)`**, *filter* tipe **`Semua` / `Satuan (SINGLE)` / `Paket (PACKAGE)`**, kurva/label kontribusi kumulatif **Pareto (%)**, serta ringkasan **5 Kategori Layanan Aktif**.

---

## 2. Aturan Desain Metrik, Kualitas Data & Sinkronisasi `SCRUM-25`

Seluruh logika `SCRUM-26` mematuhi aturan baku `SCRUM-25` tanpa *breaking change*, ditambah aturan spesifik visualisasi berikut:

| Aspek | Aturan Wajib (`DO NOT VIOLATE`) |
| :--- | :--- |
| **Zona Waktu & Status** | Seluruh filter tanggal dan `DATE_TRUNC` wajib menggunakan **`Asia/Jakarta` (WIB, UTC+7)** dan menyaring **`ct.status <> 'VOID'`**. |
| **Anti Double-Count `JOIN`** | Agregasi metode bayar & jumlah transaksi dilakukan pada level header `customer_transaction` (atau CTE `item_agg` terpisah), bukan langsung `SUM(ct.actual_price)` setelah `JOIN` ke `customer_transaction_item`. |
| **Filter Data Legacy (`excludeLegacy`)** | - **Tren Omzet & Rasio Bayar:** mendukung toggle `excludeLegacy` (`true` sebagai default tampilan operasional; `false` untuk melihat historis penuh termasuk 1 Mei – 15 Jun 2026). Jika rentang pilihan mengandung data legacy, tampilkan *info banner* non-destruktif.<br>- **Top Treatment & Kategori:** **wajib** mengecualikan `category_id IN (14,15,16,17,18,19)` (*Transaksi Buku*). |
| **Handling `treatment_tidak_dikenal`** | Item yatim (`treatment_id IS NULL` pada tipe `SINGLE` atau tidak ada di master `treatment`) **dikecualikan dari papan peringkat Top Treatment**, tetapi jumlah & nominalnya **wajib dilaporkan di `meta.excludedUnknown`** agar total tetap 100% rekonsiliasi dengan total omzet periode (di dataset aktif: 6 item = Rp 337.000; Rp 160.812.000 terpetakan + Rp 337.000 unknown = Rp 161.149.000). |
| **Validitas Jam Sibuk (`jam_valid`)** | Grafik distribusi per jam **hanya boleh** mengagregasi transaksi dengan timestamp kasir riil (`is_legacy_batch = False` / `notes NOT ILIKE '%buku lama%'`). Dilarang keras memakai data batch-input buku lama. |
| **Pembulatan Persentase 100,00%** | Untuk grafik proporsi (*Donut Chart*, *100% Stacked Bar*, *Category Share*), gunakan **Largest Remainder Method (Hamilton)** dengan 2 angka desimal agar jumlah label persentase **selalu tepat 100,00%** (tidak 99,99% atau 100,01%). |
| **Pembulatan Rupiah & Safe Division** | Seluruh nilai rupiah dibulatkan dengan **`ROUND_HALF_UP`** (`Math.round()` di JS / `ROUND(x::numeric, 0)` di PostgreSQL). Jika pembagi = `0` (periode kosong), kembalikan `0` / `0.00` (bukan `NaN` / `Infinity`). |
| **Sinkronisasi dengan `SCRUM-25`** | **Tidak ada perubahan skema/angka pada `SCRUM-25`**. Total harian, bulanan, dan custom range di `SCRUM-26` telah diuji 100% identik (`0` rupiah selisih) terhadap `agregat_finansial_harian.csv` dan `agregat_finansial_bulanan.csv` dari `SCRUM-25`. |

---

## 3. Kamus Metrik Visualisasi `SCRUM-26`

| Kategori | Nama Metrik | Formula / Definisi | Kegunaan Visualisasi |
| :--- | :--- | :--- | :--- |
| **Tren Omzet** | `ma7_omzet_rp` | `ROUND(AVG(omzet_harian) OVER (6 hari lalu .. hari ini))` | Garis tren halus untuk meredam fluktuasi harian (*noise*) dan memperjelas arah pertumbuhan |
| **Tren Omzet** | `omzet_kumulatif_bulan_rp` | Akumulasi `SUM(omzet_harian)` sejak tanggal 1 bulan berjalan (MTD) | Memantau progres capaian omzet terhadap target bulanan owner |
| **Tren Omzet** | `growth_dod_persen` / `period_delta_persen` | `((nilai_t - nilai_{t-1}) / nilai_{t-1}) * 100` | Badge persentase kenaikan/penurunan pada KPI Cards & tooltip |
| **Tren Omzet** | `weekend_uplift_persen` | `((avg_omzet_weekend - avg_omzet_weekday) / avg_omzet_weekday) * 100` | Dasar penjadwalan shift stylist & promo hari kerja sepi |
| **Rasio Bayar** | `porsi_omzet_{cash\|qris\|transfer}_persen` | Largest Remainder `SUM(actual_price by method) / SUM(actual_price) * 100` | Proporsi nominal uang masuk pada Donut Chart & 100% Stacked Bar |
| **Rasio Bayar** | `porsi_trx_{cash\|qris\|transfer}_persen` | Largest Remainder `COUNT(DISTINCT id by method) / COUNT(DISTINCT id) * 100` | Proporsi frekuensi transaksi (toggle "Nominal" vs "Transaksi") |
| **Rasio Bayar** | `porsi_cashless_persen` | `porsi_qris_persen + porsi_transfer_persen` | Indikator adopsi pembayaran digital & risiko selisih kas tunai |
| **Rasio Bayar** | `aov_{method}_rp` | `ROUND(omzet_method_rp / trx_method, 0)` | Mendeteksi metode bayar mana yang memiliki nilai belanja per struk tertinggi |
| **Top Treatment** | `rank_by_revenue` & `rank_by_volume` | Urutan deterministik: Omzet DESC (tie: Qty DESC, Nama ASC) & sebaliknya | Mendukung toggle cepat "Terlaris (Omzet)" vs "Terbanyak (Order)" |
| **Top Treatment** | `porsi_omzet_persen` & `kumulatif_omzet_persen` | Share masing-masing layanan terhadap total menu aktif terpetakan & kurva kumulatif Pareto | Identifikasi layanan unggulan (*hero treatments*) yang menopang mayoritas omzet |

---

## 4. Hasil Validasi Data Aktual (Mei – Okt 2026) & Temuan Bisnis Kunci

Seluruh tabel berikut dihasilkan langsung oleh `analisis_visualisasi_omzet_bayar_scrum26.py` dan lulus 100% *assertion suite*.

### 4.1 Validasi Tren Omzet & Pola Waktu (`visualisasi_tren_omzet_harian.csv` & `visualisasi_pola_waktu_dan_kategori.csv`)

- **Rekonsiliasi penuh dengan `SCRUM-25`:** 184 hari kalender (`2026-05-01` s/d `2026-10-31`), total omzet **Rp 202.487.000** (Menu Aktif 16 Jun – 31 Okt = **Rp 161.149.000**), total komisi **Rp 18.018.089**, pendapatan setelah komisi **Rp 184.468.911**.
- **Simulasi KPI Comparison (`2026-10-01` s/d `2026-10-15` vs `2026-09-16` s/d `2026-09-30`, Menu Aktif):**
  - Omzet Bersih: **Rp 16.126.000** vs Rp 16.189.000 (**-0,39%**)
  - Pendapatan Setelah Komisi: **Rp 14.747.452** vs Rp 14.780.460 (**-0,22%**)
  - Total Transaksi: **255 trx** vs 243 trx (**+4,94%**)
  - Rata-rata Tiket (AOV): **Rp 63.239** vs Rp 66.621 (**-5,08%**)
  - Porsi Cashless: **41,14%** vs 40,76% (**+0,38 pp**)
- **Pola Hari Kerja vs Akhir Pekan (Menu Aktif, 138 hari):**
  - **Weekday (Senin–Jumat, 99 hari):** rata-rata **Rp 1.016.960 / hari** (15,5 trx/hari). Terendah: **Jumat** (Rp 982.600/hari) & **Rabu** (Rp 983.500/hari).
  - **Weekend (Sabtu–Minggu, 39 hari):** rata-rata **Rp 1.550.513 / hari** (23,8 trx/hari) — **+52,47% lebih tinggi** daripada hari kerja! Puncak harian: **Minggu** (Rp 1.580.632/hari) & **Sabtu** (Rp 1.521.900/hari).
- **Pola Jam Operasional Valid (`jam_valid=True`, 2.464 transaksi / 2.739 item):**
  - Terdapat **2 gelombang jam sibuk (bimodal)**:
    1. **Puncak Pagi–Siang (`10:00–12:59`)**: menyumbang **34,84%** omzet harian (puncak di `10:00–10:59`: Rp 20.030.000 / 12,43% & `11:00–11:59`: Rp 19.853.000 / 12,32%).
    2. **Puncak Sore (`15:00–17:59`)**: menyumbang **31,80%** omzet harian (puncak di `15:00–15:59`: Rp 18.139.000 / 11,26%).
  - **Jam Lengah (*Off-Peak*):** `13:00–14:59` (istirahat siang, total 10,62%) dan `19:00–20:59` (menjelang tutup, total 9,04%) — cocok untuk rekomendasi promo *happy hour*.

### 4.2 Rasio Metode Pembayaran (`visualisasi_rasio_pembayaran_bulanan.csv`)

| Periode | Total Omzet (Rp) | CASH (%) | QRIS (%) | TRANSFER (%) | **Cashless (%)** | AOV CASH (Rp) | AOV QRIS (Rp) | AOV TRANSFER (Rp) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2026-05** *(Legacy)* | 28.217.000 | 59,34% | 31,61% | 9,05% | 40,66% | 54.013 | 50.966 | 51.080 |
| **2026-06** *(Campuran)* | 32.435.000 | 62,83% | 28,79% | 8,38% | 37,17% | 63.887 | 56.594 | 52.250 |
| **2026-07** *(Aktif)* | 35.896.000 | 60,41% | 31,36% | 8,23% | 39,59% | 65.915 | 68.640 | 68.674 |
| **2026-08** *(Aktif)* | 38.392.000 | 61,44% | 27,37% | 11,19% | 38,56% | 64.802 | 57.736 | 78.109 |
| **2026-09** *(Aktif)* | 32.421.000 | 61,31% | 30,92% | 7,77% | 38,69% | 66.705 | 65.084 | 51.429 |
| **2026-10** *(Aktif)* | 35.126.000 | 57,65% | 32,62% | 9,73% | **42,35%** | 63.284 | 62.951 | 72.723 |
| **TOTAL ALL (Mei–Okt)** | **202.487.000** | **60,51%** | **30,37%** | **9,12%** | **39,49%** | **63.158** | **60.178** | **62.358** |
| **TOTAL MENU AKTIF** | **161.149.000** | **60,26%** | **30,40%** | **9,34%** | **39,74%** | **66.064** | **63.213** | **68.699** |

**Temuan Kunci Rasio Bayar:**
- **CASH masih dominan (~60,3% omzet / 59,7% transaksi)**, sehingga integrasi nominal `CASH` harian ke modul **Tutup Kasir (`cash_reconciliation`)** menjadi sangat krusial untuk mencegah selisih fisik kas.
- **Pembayaran Non-Tunai (Cashless = QRIS + TRANSFER) mencapai ~39,7%** pada menu aktif dan menyentuh puncaknya di **Oktober 2026 sebesar 42,35%** (QRIS 32,62% + Transfer 9,73%).
- **AOV Transfer tertinggi pada periode menu aktif (Rp 68.699/trx)** dibanding CASH (Rp 66.064) dan QRIS (Rp 63.213), menandakan pelanggan cenderung memakai Transfer Bank untuk transaksi paket/layanan bernilai tinggi.

### 4.3 Top 10 Treatment Terlaris & Breakdown Kategori (`visualisasi_top_treatment_aktif.csv`)

Cakupan: **53 layanan menu aktif terpetakan** (47 `SINGLE` + 6 `PACKAGE`), total **2.733 order** senilai **Rp 160.812.000** *(mengecualikan 6 item orphan `treatment_tidak_dikenal` senilai Rp 337.000 agar peringkat bersih)*.

#### A. Top 10 Berdasarkan Kontribusi Omzet (`sortBy=revenue`)
| Rank Omzet | Rank Vol | Tipe | Nama Layanan | Kategori | Order | Omzet (Rp) | Share Omzet | Kumulatif (Pareto) |
| :---: | :---: | :---: | :--- | :--- | :---: | :---: | :---: | :---: |
| **1** | #1 | SINGLE | Cuci Blow Dry | Perawatan Rambut | 294 | 7.350.000 | 4,57% | 4,57% |
| **2** | #9 | SINGLE | Creambath A Plus Pijat Bahu Dada | Perawatan Rambut | 102 | 6.515.000 | 4,05% | 8,62% |
| **3** | #15 | SINGLE | Facial Detox Glow | Facial Brightening & Anti Aging | 49 | 6.125.000 | 3,81% | 12,43% |
| **4** | #11 | SINGLE | Facial Whitening | Facial Brightening & Anti Aging | 63 | 5.985.000 | 3,72% | 16,15% |
| **5** | #6 | SINGLE | Creambath B | Perawatan Rambut | 114 | 5.895.000 | 3,67% | **19,82%** |
| **6** | #10 | SINGLE | Hair Spa B | Perawatan Rambut | 79 | 5.485.000 | 3,41% | 23,23% |
| **7** | #21 | SINGLE | Facial Oxy Glow | Facial Brightening & Anti Aging | 41 | 5.125.000 | 3,19% | 26,42% |
| **8** | #39 | PACKAGE | Paket Shafwah 6 | PAKET | 19 | 4.750.000 | 2,95% | 29,37% |
| **9** | #31 | SINGLE | Cat Rambut | Perawatan Rambut | 27 | 4.650.000 | 2,89% | 32,26% |
| **10** | #2 | SINGLE | Gunting rambut | Perawatan Rambut | 229 | 4.580.000 | 2,85% | **35,11%** |

#### B. Perbedaan Penting: Top Volume vs Top Revenue (Alasan Wajib Ada Toggle!)
- **Top 5 Volume (`sortBy=volume`):** `Cuci Blow Dry` (294), `Gunting rambut` (229), `Cuci` (196), `Blow` (150), `Gunting Cuci Blow Dry` (129).
- Perhatikan layanan seperti **`Cuci`** (#3 Volume, 196 order, tapi hanya #45 Omzet = Rp 1.372.000) dan **`Blow`** (#4 Volume, 150 order, #47 Omzet = Rp 1.200.000) merupakan *traffic driver* berharga ekonomis, sedangkan **`Facial Detox Glow`** (#15 Volume, tapi #3 Omzet = Rp 6.125.000) dan **`Paket Shafwah 6`** (#39 Volume, tapi #8 Omzet = Rp 4.750.000) adalah *high-value revenue driver*. Karena itu, **toggle `Omzet (Rp)` vs `Jumlah Order` wajib disediakan** agar owner dapat membedakan layanan penarik kunjungan vs layanan pendongkrak omzet.

#### C. Breakdown 5 Kategori Layanan Aktif
| No | Kategori Layanan | Order | Omzet (Rp) | Porsi Omzet | Komisi Stylist (Rp) |
| :---: | :--- | :---: | :---: | :---: | :---: |
| 1 | **Perawatan Rambut** | 1.831 | 70.852.000 | **44,06%** | 7.085.200 |
| 2 | **Perawatan Facial Brightening & Anti Aging** | 317 | 35.710.000 | **22,21%** | 1.996.750 |
| 3 | **Perawatan Badan** | 362 | 23.185.000 | **14,42%** | 2.725.000 |
| 4 | **PAKET** *(Paket Shafwah 1–6)* | 107 | 20.575.000 | **12,79%** | 2.078.589 |
| 5 | **Perawatan Facial Acne** | 116 | 10.490.000 | **6,52%** | 524.500 |
| — | **Total Menu Aktif Terpetakan** | **2.733** | **160.812.000** | **100,00%** | **14.410.039** |

---

## 5. Spesifikasi Komponen Visualisasi Recharts untuk Frontend (`SCRUM-30` — Anaf)

### 5.1 Pemetaan Jenis Grafik, Sumbu & Palet Semantik

| Panel Dashboard | Komponen Recharts | Konfigurasi Sumbu, Seri & Interaksi | Palet Warna Disarankan |
| :--- | :--- | :--- | :--- |
| **1. Tren Omzet Waktu Riil** | `<ComposedChart>` (Area + Line) dalam `<ResponsiveContainer width="100%" height={320}>` | - **XAxis:** `periode` (`1 Okt`, `W40`, `Okt 2026`). Auto-hide label pada mobile (`interval="preserveStartEnd"`).<br>- **YAxis:** format ringkas Indonesia (`Rp 2,5 jt`, `Rp 800 rb`).<br>- **Series 1 (`Area`):** `omzetBersihRp` (fill gradient lembut).<br>- **Series 2 (`Line`):** `pendapatanSetelahKomisiRp` (opsional toggle).<br>- **Series 3 (`Line`, `strokeDasharray="5 5"`):** `ma7OmzetRp` (tampil saat granularity=`daily`/`custom` $\ge 7$ hari).<br>- **Tooltip Kustom:** Tanggal & Hari (ID), Omzet Bersih, Komisi, Net Setelah Komisi, MA-7, Jumlah Transaksi, dan DoD/MoM %. | - Omzet Bersih: `#0F766E` (*Teal 700*)<br>- Net Stlh Komisi: `#2563EB` (*Blue 600*)<br>- Garis MA-7: `#D97706` (*Amber 600*, dashed) |
| **2A. Rasio Metode Bayar (Proporsi)** | `<PieChart>` + `<Pie innerRadius="60%" outerRadius="85%">` (Donut) | - **Center Label:** Total Omzet (atau Total Trx saat toggle transaksi aktif) + badge kecil `Cashless XX,X%`.<br>- **Toggle:** `Nominal (Rp)` \| `Transaksi (Trx)`.<br>- **Legend Interaktif:** menampilkan Nominal, Persentase (sum = 100,00%), dan AOV per metode bayar. | - `CASH`: `#10B981` (*Emerald 500*)<br>- `QRIS`: `#6366F1` (*Indigo 500*)<br>- `TRANSFER`: `#F59E0B` (*Amber 500*) |
| **2B. Evolusi Metode Bayar** | `<BarChart>` (`stackOffset="expand"` / 100% Stacked Bar) | - **XAxis:** Bulan (`Mei`–`Okt`) atau Minggu.<br>- **YAxis:** `0%` s/d `100%`.<br>- Memudahkan owner melihat apakah tren *cashless* meningkat dari bulan ke bulan. | Sama dengan palet Donut (`CASH` / `QRIS` / `TRANSFER`) |
| **3. Top 10 Treatment Terlaris** | `<BarChart layout="vertical">` | - **YAxis (`type="category"`):** Nama treatment (truncate $\ge 26$ karakter + tooltip penuh, `width={160}`).<br>- **XAxis (`type="number"`):** Omzet (Rp) atau Jumlah Order.<br>- **Toggle:** `Berdasarkan Omzet` \| `Berdasarkan Order` + chip filter `Semua` / `Satuan` / `Paket`.<br>- **Label Ujung Bar:** menampilkan nilai + `porsiOmzetPersen%` (mis. `Rp 7,35 jt (4,6%)`). | - `SINGLE`: `#0D9488` (*Teal 600*)<br>- `PACKAGE`: `#8B5CF6` (*Violet 500*) — pembeda visual instan paket bundling |
| **4. Pola Hari & Jam Sibuk** *(Tab Sekunder)* | `<BarChart>` vertikal | - **Hari dalam Minggu:** Highlight warna aksen pada **Sabtu & Minggu** (+52,47% uplift).<br>- **Jam Operasional:** Bar `09:00`–`20:00` (otomatis menyembunyikan data legacy dengan keterangan *"Khusus transaksi POS waktu riil"*). | - Weekday: `#94A3B8` (*Slate 400*)<br>- Weekend / Peak Hour: `#0F766E` (*Teal 700*) |

### 5.2 Aturan Format, Edge-Case UI & Pembaruan Waktu Riil

1. **Formatting Konsisten (`id-ID`):**
   - Tooltip & KPI Card: `Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 })` -> `Rp 35.126.000`.
   - Sumbu Y & label bar kompak: `< 1.000.000` -> `Rp 850 rb`; `>= 1.000.000` -> `Rp 7,35 jt`.
2. **Penanganan Edge-Case UX:**
   - **Empty State (0 transaksi di rentang tanggal):** Jangan render grafik kosong patah; tampilkan ilustrasi ringan *"Belum ada transaksi pada rentang tanggal ini"* + tombol reset ke *"30 Hari Terakhir"*.
   - **Single-Day Filter (`startDate == endDate`):** Pada grafik Tren Omzet, otomatis ubah sumbu X dari harian ke **per jam (`09:00`–`20:00`)** agar "tren pendapatan waktu riil hari ini" tetap informatif di hari berjalan!
   - **Banner Legacy:** Jika `meta.containsLegacyData === true`, tampilkan chip info: *"Rentang ini mencakup data buku lama (1 Mei–15 Jun). Jam sibuk & Top Treatment hanya menghitung menu POS aktif."*
3. **Mekanisme Waktu Riil (*Real-Time Refresh*):**
   - Dashboard melakukan *auto-revalidation* (React Query / SWR `refetchInterval: 60_000` untuk rentang yang mencakup hari ini) serta *cache invalidation* instan (`queryClient.invalidateQueries(['analytics'])`) setiap kali kasir menyelesaikan transaksi baru atau melakukan `VOID`.

---

## 6. Handover Teknis Backend (`SCRUM-16` — Raffi: SQL PostgreSQL & Kontrak REST API)

Seluruh endpoint di bawah melengkapi `GET /api/v1/analytics/financial-summary` dari `SCRUM-25` dan memanfaatkan 5 indeks PostgreSQL yang sama (`idx_ct_date_status`, `idx_cti_transaction_id`, `idx_cti_employee_id`, `idx_cti_treatment_id`, `idx_finance_expense_date`).

### 6.1 Endpoint 1 — Tren Omzet & Moving Average (`GET /api/v1/analytics/revenue-trend`)

**Query Params:** `granularity=daily|weekly|monthly|custom`, `startDate`, `endDate`, `excludeLegacy=true|false`, `comparePrevious=true|false`

```sql
WITH
params AS (
  SELECT
    $1::date    AS start_d,
    $2::date    AS end_d,
    $3::boolean AS exclude_legacy
),
calendar AS (
  SELECT gs::date AS tanggal
  FROM params p,
  LATERAL generate_series(p.start_d::timestamp, p.end_d::timestamp, '1 day'::interval) gs
),
item_agg AS (
  SELECT
    cti.transaction_id,
    COUNT(cti.id) AS jumlah_item,
    SUM(cti.price) AS gross_item_price,
    SUM(cti.commission_amount_snapshot) AS total_komisi_rp,
    BOOL_OR(t.category_id IN (14, 15, 16, 17, 18, 19)) AS is_legacy_trx
  FROM customer_transaction_item cti
  LEFT JOIN treatment t ON t.id = cti.treatment_id
  GROUP BY cti.transaction_id
),
daily_raw AS (
  SELECT
    (ct.date AT TIME ZONE 'Asia/Jakarta')::date AS tanggal,
    COUNT(DISTINCT ct.id) AS jumlah_transaksi,
    COALESCE(SUM(ia.jumlah_item), 0) AS jumlah_item,
    ROUND(COALESCE(SUM(ct.actual_price), 0)::numeric, 0) AS omzet_bersih_rp,
    COALESCE(SUM(ia.total_komisi_rp), 0) AS total_komisi_stylist_rp,
    ROUND(COALESCE(SUM(ct.actual_price) FILTER (WHERE ct.payment_method IN ('QRIS', 'TRANSFER')), 0)::numeric, 0) AS omzet_cashless_rp,
    BOOL_OR(COALESCE(ia.is_legacy_trx, false)) AS mengandung_data_legacy
  FROM customer_transaction ct
  JOIN item_agg ia ON ia.transaction_id = ct.id
  CROSS JOIN params p
  WHERE ct.status <> 'VOID'
    AND (ct.date AT TIME ZONE 'Asia/Jakarta')::date BETWEEN p.start_d AND p.end_d
    AND (NOT p.exclude_legacy OR COALESCE(ia.is_legacy_trx, false) = false)
  GROUP BY 1
),
daily_filled AS (
  SELECT
    c.tanggal,
    COALESCE(dr.jumlah_transaksi, 0) AS jumlah_transaksi,
    COALESCE(dr.jumlah_item, 0) AS jumlah_item,
    COALESCE(dr.omzet_bersih_rp, 0) AS omzet_bersih_rp,
    COALESCE(dr.total_komisi_stylist_rp, 0) AS total_komisi_stylist_rp,
    COALESCE(dr.omzet_bersih_rp, 0) - COALESCE(dr.total_komisi_stylist_rp, 0) AS pendapatan_setelah_komisi_rp,
    COALESCE(dr.omzet_cashless_rp, 0) AS omzet_cashless_rp,
    COALESCE(dr.mengandung_data_legacy, false) AS mengandung_data_legacy
  FROM calendar c
  LEFT JOIN daily_raw dr ON dr.tanggal = c.tanggal
)
SELECT
  tanggal,
  jumlah_transaksi,
  jumlah_item,
  omzet_bersih_rp,
  total_komisi_stylist_rp,
  pendapatan_setelah_komisi_rp,
  ROUND(AVG(omzet_bersih_rp) OVER (ORDER BY tanggal ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)::numeric, 0) AS ma7_omzet_rp,
  SUM(omzet_bersih_rp) OVER (PARTITION BY date_trunc('month', tanggal) ORDER BY tanggal) AS omzet_kumulatif_bulan_rp,
  CASE WHEN omzet_bersih_rp = 0 THEN 0
       ELSE ROUND((omzet_cashless_rp / omzet_bersih_rp * 100)::numeric, 2)
  END AS porsi_cashless_persen,
  mengandung_data_legacy
FROM daily_filled
ORDER BY tanggal ASC;
```

> **Catatan Mode Hari Ini (`startDate == endDate`):** Ketika pengguna memilih 1 hari saja (misal "Hari Ini"), backend cukup melakukan `GROUP BY EXTRACT(HOUR FROM ct.date AT TIME ZONE 'Asia/Jakarta')` dengan `generate_series(9, 20)` untuk menampilkan tren omzet waktu riil per jam.

### 6.2 Endpoint 2 — Rasio Metode Pembayaran (`GET /api/v1/analytics/payment-ratio`)

```sql
WITH
params AS (
  SELECT $1::date AS start_d, $2::date AS end_d, $3::boolean AS exclude_legacy
),
legacy_flag AS (
  SELECT
    cti.transaction_id,
    BOOL_OR(t.category_id IN (14, 15, 16, 17, 18, 19)) AS is_legacy_trx
  FROM customer_transaction_item cti
  LEFT JOIN treatment t ON t.id = cti.treatment_id
  GROUP BY cti.transaction_id
),
valid_trx AS (
  SELECT
    ct.id,
    UPPER(TRIM(ct.payment_method)) AS payment_method,
    ct.actual_price
  FROM customer_transaction ct
  JOIN legacy_flag lf ON lf.transaction_id = ct.id
  CROSS JOIN params p
  WHERE ct.status <> 'VOID'
    AND (ct.date AT TIME ZONE 'Asia/Jakarta')::date BETWEEN p.start_d AND p.end_d
    AND (NOT p.exclude_legacy OR COALESCE(lf.is_legacy_trx, false) = false)
),
methods(payment_method) AS (
  VALUES ('CASH'), ('QRIS'), ('TRANSFER')
)
SELECT
  m.payment_method,
  COUNT(vt.id) AS jumlah_transaksi,
  ROUND(COALESCE(SUM(vt.actual_price), 0)::numeric, 0) AS total_omzet_rp,
  CASE WHEN COUNT(vt.id) = 0 THEN 0
       ELSE ROUND((SUM(vt.actual_price) / COUNT(vt.id))::numeric, 0)
  END AS rata_rata_tiket_rp
FROM methods m
LEFT JOIN valid_trx vt ON vt.payment_method = m.payment_method
GROUP BY m.payment_method
ORDER BY CASE m.payment_method WHEN 'CASH' THEN 1 WHEN 'QRIS' THEN 2 ELSE 3 END;
```
*(Backend lalu menghitung `porsiOmzetPersen` & `porsiTransaksiPersen` menggunakan Largest Remainder Method agar jumlah tepat `100.00%`.)*

### 6.3 Endpoint 3 — Top Treatment & Kategori Terlaris (`GET /api/v1/analytics/top-treatments`)

**Query Params:** `startDate`, `endDate`, `sortBy=revenue|volume` (default: `revenue`), `type=ALL|SINGLE|PACKAGE` (default: `ALL`), `limit=10` (max `50`)

```sql
WITH
params AS (
  SELECT $1::date AS start_d, $2::date AS end_d, $3::text AS filter_type
),
base_items AS (
  SELECT
    cti.id AS item_id,
    cti.transaction_id,
    UPPER(COALESCE(cti.treatment_type, CASE WHEN cti.treatment_package_id IS NOT NULL THEN 'PACKAGE' ELSE 'SINGLE' END)) AS treatment_type,
    CASE WHEN cti.treatment_package_id IS NOT NULL THEN cti.treatment_package_id ELSE cti.treatment_id END AS item_ref_id,
    COALESCE(tp.title, t.title) AS nama_layanan,
    CASE WHEN cti.treatment_package_id IS NOT NULL THEN 'PAKET' ELSE tc.title END AS kategori_layanan,
    cti.price,
    COALESCE(cti.commission_amount_snapshot, 0) AS komisi_rp,
    (t.category_id IN (14, 15, 16, 17, 18, 19)) AS is_legacy,
    (cti.treatment_package_id IS NULL AND t.id IS NULL) AS is_unknown
  FROM customer_transaction_item cti
  JOIN customer_transaction ct ON ct.id = cti.transaction_id
  LEFT JOIN treatment t ON t.id = cti.treatment_id
  LEFT JOIN treatment_category tc ON tc.id = t.category_id
  LEFT JOIN treatment_package tp ON tp.id = cti.treatment_package_id
  CROSS JOIN params p
  WHERE ct.status <> 'VOID'
    AND (ct.date AT TIME ZONE 'Asia/Jakarta')::date BETWEEN p.start_d AND p.end_d
),
mapped_active AS (
  SELECT *
  FROM base_items bi, params p
  WHERE COALESCE(bi.is_legacy, false) = false
    AND bi.is_unknown = false
    AND (p.filter_type = 'ALL' OR bi.treatment_type = p.filter_type)
),
totals AS (
  SELECT COALESCE(SUM(price), 0) AS grand_omzet, COUNT(*) AS grand_qty FROM mapped_active
)
SELECT
  ma.treatment_type,
  ma.item_ref_id,
  ma.nama_layanan,
  ma.kategori_layanan,
  COUNT(*) AS jumlah_order,
  COUNT(DISTINCT ma.transaction_id) AS jumlah_transaksi_unik,
  ROUND(SUM(ma.price)::numeric, 0) AS omzet_rp,
  SUM(ma.komisi_rp) AS total_komisi_rp,
  ROUND(AVG(ma.price)::numeric, 0) AS harga_rata_rata_rp,
  CASE WHEN t.grand_omzet = 0 THEN 0 ELSE ROUND((SUM(ma.price) / t.grand_omzet * 100)::numeric, 2) END AS porsi_omzet_persen,
  CASE WHEN t.grand_qty = 0 THEN 0 ELSE ROUND((COUNT(*)::numeric / t.grand_qty * 100)::numeric, 2) END AS porsi_volume_persen
FROM mapped_active ma
CROSS JOIN totals t
GROUP BY ma.treatment_type, ma.item_ref_id, ma.nama_layanan, ma.kategori_layanan, t.grand_omzet, t.grand_qty
ORDER BY omzet_rp DESC, jumlah_order DESC, ma.nama_layanan ASC
LIMIT 10;
```

### 6.4 Contoh Payload JSON Terpadu (`GET /api/v1/analytics/dashboard-overview`)

Contoh payload aktual berbasis hasil validasi rentang **Menu Aktif (`2026-06-16` s/d `2026-10-31`, `excludeLegacy=true`)**:

```json
{
  "meta": {
    "timezone": "Asia/Jakarta",
    "startDate": "2026-06-16",
    "endDate": "2026-10-31",
    "excludeLegacy": true,
    "containsLegacyData": false,
    "excludedUnknownItems": 6,
    "excludedUnknownOmzetRp": 337000
  },
  "kpi": {
    "omzetBersihRp": 161149000,
    "totalKomisiStylistRp": 14410039,
    "pendapatanSetelahKomisiRp": 146738961,
    "jumlahTransaksi": 2464,
    "jumlahItem": 2739,
    "rataRataTiketRp": 65401,
    "porsiCashlessPersen": 39.74,
    "weekendUpliftPersen": 52.47
  },
  "paymentRatio": {
    "cashlessPersen": 39.74,
    "items": [
      { "method": "CASH", "omzetRp": 97114000, "porsiOmzetPersen": 60.26, "transaksi": 1470, "porsiTransaksiPersen": 59.66, "aovRp": 66064 },
      { "method": "QRIS", "omzetRp": 48990000, "porsiOmzetPersen": 30.40, "transaksi": 775, "porsiTransaksiPersen": 31.45, "aovRp": 63213 },
      { "method": "TRANSFER", "omzetRp": 15045000, "porsiOmzetPersen": 9.34, "transaksi": 219, "porsiTransaksiPersen": 8.89, "aovRp": 68699 }
    ]
  },
  "topTreatments": {
    "sortBy": "revenue",
    "type": "ALL",
    "top5OmzetSharePersen": 19.82,
    "top10OmzetSharePersen": 35.11,
    "items": [
      { "rank": 1, "type": "SINGLE", "nama": "Cuci Blow Dry", "kategori": "Perawatan Rambut", "order": 294, "omzetRp": 7350000, "porsiOmzetPersen": 4.57 },
      { "rank": 2, "type": "SINGLE", "nama": "Creambath A Plus Pijat Bahu Dada", "kategori": "Perawatan Rambut", "order": 102, "omzetRp": 6515000, "porsiOmzetPersen": 4.05 },
      { "rank": 3, "type": "SINGLE", "nama": "Facial Detox Glow", "kategori": "Perawatan Facial Brightening & Anti Aging", "order": 49, "omzetRp": 6125000, "porsiOmzetPersen": 3.81 }
    ]
  }
}
```

---

## 7. Daftar Artefak Final Siap Upload Jira `SCRUM-26`

| No | Nama File | Isi & Kegunaan |
| :---: | :--- | :--- |
| 1 | **`spesifikasi_visualisasi_omzet_bayar_scrum_26.md`** | Dokumen spesifikasi desain metrik, logika visualisasi Recharts, hasil validasi data, query SQL PostgreSQL, dan kontrak REST API (dokumen ini). |
| 2 | **`analisis_visualisasi_omzet_bayar_scrum26.py`** | Skrip Python zero-dependency pembentuk 4 dataset visualisasi + *assertion test suite* lengkap (rekonsiliasi 100% terhadap `SCRUM-25` & `SCRUM-19`). |
| 3 | **`visualisasi_tren_omzet_harian.csv`** | 184 baris tren omzet harian (`2026-05-01` s/d `2026-10-31`) lengkap dengan `ma7_omzet_rp`, `omzet_kumulatif_bulan_rp`, `growth_dod_persen`, dan `porsi_cashless_persen`. |
| 4 | **`visualisasi_rasio_pembayaran_bulanan.csv`** | 8 baris rasio metode bayar (`2026-05` s/d `2026-10` + `TOTAL_ALL_MEI_OKT` + `TOTAL_MENU_AKTIF`) lengkap dengan porsi nominal, porsi transaksi (tepat 100,00%), `cashless_persen`, dan AOV per metode bayar. |
| 5 | **`visualisasi_top_treatment_aktif.csv`** | 53 baris peringkat lengkap seluruh layanan & paket aktif terpetakan (`rank_by_revenue`, `rank_by_volume`, harga rata-rata/min/max, komisi, dan persentase Pareto kumulatif). |
| 6 | **`visualisasi_pola_waktu_dan_kategori.csv`** | 24 baris agregasi breakdown 5 kategori aktif, pola 7 hari dalam minggu (Weekday vs Weekend), dan 12 slot jam operasional valid (`09:00`–`20:59`, `jam_valid=True`). |

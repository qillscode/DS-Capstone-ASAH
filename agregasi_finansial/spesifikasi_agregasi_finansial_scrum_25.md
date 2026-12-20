# Spesifikasi Pipeline Agregasi Data Finansial Multi-Periode (SCRUM-25)

**Proyek:** Sistem POS & Analytics Salon Muslimah Shafwah (`shafwah_be`)  
**Epic:** `SCRUM-10` — Dashboard Analitik Finansial & Kinerja  
**Tim:** Capstone Asah 2026 — A26-CS082  
**PIC Data Science:** Feri Adiansah  
**Handover Target:** Backend (`SCRUM-16` — Raffi: Skema DB, Indexing & REST API) & Frontend/PM (Anaf: Dashboard Owner)  
**Status Dokumen:** **FINAL v1.0 (Siap Upload Jira SCRUM-25 & Membuka Blokir Backend SCRUM-16)**  
**Dataset Acuan:** `transaksi_dengan_komisi.csv` (output terverifikasi `SCRUM-19` — 3.258 transaksi unik, 3.533 item, 0 NaN pada `komisi_rp`, periode 1 Mei – 31 Okt 2026)  
**Skrip Reproduksi & Verifikasi:** `pipeline_agregasi_finansial_scrum25.py` (seluruh angka & invariansi antar-periode terverifikasi 100% lulus *assertion suite*)

---

## 1. Tujuan & Ruang Lingkup

Dokumen ini menetapkan standar agregasi data finansial Salon Muslimah Shafwah ke **5 dimensi waktu** untuk sajian Dashboard Owner dan implementasi REST API Backend (`SCRUM-16`):

1. **Harian (`daily`)** — format kunci `YYYY-MM-DD`, dengan *zero-filling* untuk tanggal kalender tanpa transaksi.
2. **Mingguan (`weekly`)** — standar **ISO-8601 Week** (`YYYY-Www`, dimulai **Senin** s/d **Minggu**), dengan *zero-filling*.
3. **Bulanan (`monthly`)** — format `YYYY-MM`, dilengkapi pertumbuhan **Month-over-Month (MoM %)**.
4. **Tahunan (`yearly`)** — format `YYYY`.
5. **Filter Tanggal Kustom (`custom`)** — rentang bebas `startDate` s/d `endDate` inklusif, menghasilkan ringkasan KPI agregat, breakdown metode bayar, breakdown kategori layanan, serta deret harian (*daily time series*) yang *zero-filled*.

---

## 2. Aturan Standar Waktu, Kualitas Data & Konsistensi Bisnis

| Aspek | Aturan Wajib (`DO NOT VIOLATE`) |
| :--- | :--- |
| **Zona Waktu (Timezone)** | Seluruh pengelompokan tanggal (`DATE_TRUNC` / filter `startDate`–`endDate`) **wajib menggunakan WIB (`Asia/Jakarta`, UTC+7)** agar transaksi malam hari tidak berpindah hari karena konversi UTC. |
| **Invariansi Multi-Periode** | Total omzet, total komisi, total transaksi, dan total item pada agregasi `daily`, `weekly`, `monthly`, dan `yearly` dalam rentang yang sama **wajib 100% identik** (tanpa *double-counting* saat `JOIN` antara header `customer_transaction` dan detail `customer_transaction_item`). |
| **Anti Double-Count `JOIN`** | Karena 1 transaksi dapat memiliki $>1$ item (`254` transaksi multi-item di dataset), agregasi tingkat transaksi (`actual_price`, `voucher_discount_amount`, `COUNT(DISTINCT transaction_id)`) **wajib dipisah via CTE** dari agregasi tingkat item (`SUM(price)`, `SUM(commission_amount_snapshot)`). |
| **Zero-Filling Gap Periode** | Hari/minggu/bulan tanpa transaksi (mis. salon tutup) tetap wajib dikembalikan bernilai `0` menggunakan `generate_series()` agar grafik *line/bar chart* di frontend tidak putus. |
| **Pengecualian `VOID`** | Seluruh query agregasi finansial di produksi **wajib menyaring `ct.status <> 'VOID'`**. |
| **Pengecualian Data Legacy** | Data digitalisasi buku lama (`category_id IN (14..19)` / `is_legacy_batch = True`, 1 Mei – 15 Jun 2026) ditandai dengan flag `mengandung_data_legacy` dan mendukung parameter filter `excludeLegacy=true` (disarankan **aktif secara default** untuk analisis kategori/menu aktif). **Dilarang** mengagregasi jam sibuk (*hourly*) pada data legacy karena `jam_valid = False`. |
| **Pembulatan Seragam** | Seluruh nilai rupiah dibulatkan ke integer terdekat menggunakan **standard half-up rounding** (`ROUND_HALF_UP` di Python / `Math.round()` di Node.js / `ROUND(x::numeric, 0)` di PostgreSQL). |

---

## 3. Kamus Metrik Finansial Dashboard

| Nama Metrik | Rumus / Sumber di `shafwah_be` | Keterangan Bisnis |
| :--- | :--- | :--- |
| `jumlah_transaksi` | `COUNT(DISTINCT ct.id)` | Jumlah struk kasir valid (non-VOID) pada periode terkait |
| `jumlah_item` | `COUNT(cti.id)` | Total baris pengerjaan layanan (`SINGLE` + `PACKAGE`) |
| `omzet_kotor_rp` | `SUM(cti.price)` | Total pendapatan bruto layanan sebelum potongan voucher |
| `total_voucher_diskon_rp` | `SUM(ct.voucher_discount_amount)` | Total biaya promosi / voucher ultah yang ditanggung salon *(di dataset sintetis saat ini = Rp 0)* |
| `omzet_bersih_rp` | `SUM(ct.actual_price)` (`= omzet_kotor_rp - total_voucher_diskon_rp`) | Total uang riil yang dibayar pelanggan ke kasir |
| `total_komisi_stylist_rp` | `SUM(cti.commission_amount_snapshot)` | Akumulasi hak komisi stylist dari engine Hybrid `SCRUM-19` |
| `pendapatan_setelah_komisi_rp` | `omzet_bersih_rp - total_komisi_stylist_rp` | Pendapatan bersih salon setelah dikurangi beban komisi stylist |
| `rasio_komisi_persen` | `ROUND(total_komisi_stylist_rp / omzet_kotor_rp * 100, 2)` | Rasio efisiensi beban komisi terhadap omzet |
| `rata_rata_tiket_rp` (AOV) | `ROUND(omzet_bersih_rp / jumlah_transaksi, 0)` | Rata-rata nilai belanja per struk transaksi (`0` jika transaksi = 0) |
| `total_pengeluaran_rp` *(Produksi)* | `SUM(finance_expense.amount)` per periode | Total beban operasional (perlengkapan, sewa, listrik, gaji) untuk menghitung estimasi **Laba Operasional (`pendapatan_setelah_komisi_rp - total_pengeluaran_rp`)** |
| `omzet_cash_rp` / `qris` / `transfer` | Breakdown `SUM(actual_price)` per `payment_method` | Memudahkan rekonsiliasi laci kasir (`cash_reconciliation`) & mutasi rekening |
| `growth_omzet_persen` | `((omzet_t - omzet_{t-1}) / omzet_{t-1}) * 100` | Pertumbuhan period-over-period (DoD / WoW / MoM / YoY) |

---

## 4. Hasil Validasi Pipeline pada Data Aktual (Mei – Okt 2026)

Seluruh angka di bawah ini dihasilkan langsung oleh eksekusi `pipeline_agregasi_finansial_scrum25.py` dan telah lolos uji invariansi (`SUM(daily) == SUM(weekly) == SUM(monthly) == SUM(yearly)`).

### 4.1 Tabel Agregasi Bulanan (`agregat_finansial_bulanan.csv`)

| Bulan | Trx Unik | Item | Omzet Kotor (Rp) | Komisi Stylist (Rp) | Net Setelah Komisi (Rp) | Rasio Komisi | Rata-rata Tiket (Rp) | Growth MoM | CASH (Rp) | QRIS (Rp) | TRANSFER (Rp) | Mengandung Legacy? |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2026-05** | 535 | 535 | 28.217.000 | 2.444.950 | 25.772.050 | 8,66% | 52.742 | — | 16.744.000 | 8.919.000 | 2.554.000 | Ya *(100% buku lama)* |
| **2026-06** | 536 | 558 | 32.435.000 | 2.892.389 | 29.542.611 | 8,92% | 60.513 | +14,95% | 20.380.000 | 9.338.000 | 2.717.000 | Ya *(1–15 Jun legacy)* |
| **2026-07** | 536 | 597 | 35.896.000 | 3.255.217 | 32.640.783 | 9,07% | 66.970 | +10,67% | 21.686.000 | 11.257.000 | 2.953.000 | Tidak *(Menu aktif)* |
| **2026-08** | 601 | 672 | 38.392.000 | 3.405.180 | 34.986.820 | 8,87% | 63.880 | +6,95% | 23.588.000 | 10.508.000 | 4.296.000 | Tidak *(Menu aktif)* |
| **2026-09** | 501 | 555 | 32.421.000 | 2.883.386 | 29.537.614 | 8,89% | 64.713 | -15,55% | 19.878.000 | 10.023.000 | 2.520.000 | Tidak *(Menu aktif)* |
| **2026-10** | 549 | 616 | 35.126.000 | 3.136.967 | 31.989.033 | 8,93% | 63.982 | +8,34% | 20.251.000 | 11.457.000 | 3.418.000 | Tidak *(Menu aktif)* |
| **TOTAL 2026** | **3.258** | **3.533** | **202.487.000** | **18.018.089** | **184.468.911** | **8,90%** | **62.151** | — | **122.527.000** | **61.502.000** | **18.458.000** | — |

### 4.2 Ringkasan Dimensi Lain & Hasil Uji Filter

- **Agregasi Tahunan (`agregat_finansial_tahunan.csv` — 2026):**
  - Total Omzet: **Rp 202.487.000** | Total Komisi: **Rp 18.018.089** (8,90%) | Pendapatan Setelah Komisi: **Rp 184.468.911** | AOV: **Rp 62.151**.
  - Komposisi Metode Pembayaran: **CASH** Rp 122.527.000 (**60,51%**, 1.940 trx), **QRIS** Rp 61.502.000 (**30,37%**, 1.022 trx), **TRANSFER** Rp 18.458.000 (**9,12%**, 296 trx).
- **Agregasi Harian (`agregat_finansial_harian.csv` — 184 hari kalender, 100% rekonsiliasi dengan `agregat_harian.csv`):**
  - Hari Tertinggi: **2026-06-21 (Minggu)** — Rp 2.652.000 (30 transaksi).
  - Hari Terendah: **2026-09-08 (Selasa)** — Rp 345.000 (10 transaksi).
- **Agregasi Mingguan (`agregat_finansial_mingguan.csv` — 27 minggu ISO, `2026-W18` s/d `2026-W44`):**
  - Minggu Tertinggi: **`2026-W35` (24–30 Agt 2026)** — Rp 10.295.000 (156 transaksi).
- **Uji Filter `exclude_legacy = True` (Menu Aktif Only, 16 Jun – 31 Okt 2026):**
  - 2.464 transaksi unik | 2.739 item | Omzet **Rp 161.149.000** | Komisi **Rp 14.410.039** (8,94%) | Net Setelah Komisi **Rp 146.738.961** | AOV **Rp 65.401**.
- **Uji Filter Tanggal Kustom (`2026-10-01` s/d `2026-10-15`, `exclude_legacy = True`):**
  - 15 hari kalender | 255 transaksi | 283 item | Omzet **Rp 16.126.000** | Komisi **Rp 1.378.548** (8,55%) | Net **Rp 14.747.452** | AOV **Rp 63.239**.
- **Uji Zero-Filling Rentang Kosong (`2026-11-01` s/d `2026-11-05`):**
  - Mengembalikan 5 baris harian bernilai `0` tanpa `NaN` dan tanpa *division-by-zero* pada AOV/rasio.

---

## 5. Handover Teknis untuk Backend `SCRUM-16` (Raffi — PostgreSQL & REST API)

### 5.1 Rekomendasi Database Indexes (`shafwah_be`)

Agar query agregasi multi-periode dan filter tanggal kustom tetap cepat ($< 50\text{ ms}$) seiring pertumbuhan data transaksi, tambahkan indeks berikut pada migrasi PostgreSQL (`SCRUM-16`):

```sql
-- 1. Filter rentang tanggal & status transaksi (paling sering dipakai dashboard)
CREATE INDEX IF NOT EXISTS idx_ct_date_status
  ON customer_transaction (date, status);

-- 2. Join item ke transaksi induk & agregasi per stylist / kategori
CREATE INDEX IF NOT EXISTS idx_cti_transaction_id
  ON customer_transaction_item (transaction_id);

CREATE INDEX IF NOT EXISTS idx_cti_employee_id
  ON customer_transaction_item (employee_id);

CREATE INDEX IF NOT EXISTS idx_cti_treatment_id
  ON customer_transaction_item (treatment_id);

-- 3. Agregasi beban operasional untuk kartu Laba Bersih / Cashflow
CREATE INDEX IF NOT EXISTS idx_finance_expense_date
  ON finance_expense (date);
```

### 5.2 Query SQL PostgreSQL Multi-Periode (Anti Double-Count & Zero-Fill)

Query terpadu berikut mendukung parameter `$1` (`granularity`: `'day' | 'week' | 'month' | 'year'`), `$2` (`start_date`), `$3` (`end_date`), dan `$4` (`exclude_legacy` boolean):

```sql
WITH
params AS (
  SELECT
    $1::text    AS gran,           -- 'day', 'week', 'month', 'year'
    $2::date    AS start_d,        -- contoh: '2026-10-01'
    $3::date    AS end_d,          -- contoh: '2026-10-31'
    $4::boolean AS exclude_legacy  -- true/false
),
-- 1. Zero-filled kalender bucket periode (WIB)
period_series AS (
  SELECT
    gs::date AS period_start
  FROM params p,
  LATERAL generate_series(
    date_trunc(p.gran, p.start_d::timestamp),
    date_trunc(p.gran, p.end_d::timestamp),
    ('1 ' || p.gran)::interval
  ) AS gs
),
-- 2. Agregasi item-level dulu agar TIDAK double-count header transaksi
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
-- 3. Gabungkan ke header transaksi non-VOID dalam timezone Asia/Jakarta
trx_bucketed AS (
  SELECT
    date_trunc((SELECT gran FROM params), ct.date AT TIME ZONE 'Asia/Jakarta')::date AS period_start,
    ct.id AS transaction_id,
    ct.customer_id,
    ct.actual_price,
    ct.voucher_discount_amount,
    ct.payment_method,
    ia.jumlah_item,
    ia.gross_item_price,
    ia.total_komisi_rp
  FROM customer_transaction ct
  JOIN item_agg ia ON ia.transaction_id = ct.id
  CROSS JOIN params p
  WHERE ct.status <> 'VOID'
    AND (ct.date AT TIME ZONE 'Asia/Jakarta')::date BETWEEN p.start_d AND p.end_d
    AND (NOT p.exclude_legacy OR COALESCE(ia.is_legacy_trx, false) = false)
),
-- 4. Agregasi pengeluaran operasional per periode (untuk Laba Operasional)
expense_bucketed AS (
  SELECT
    date_trunc((SELECT gran FROM params), fe.date::timestamp)::date AS period_start,
    COALESCE(SUM(fe.amount), 0) AS total_pengeluaran_rp
  FROM finance_expense fe
  CROSS JOIN params p
  WHERE fe.date BETWEEN p.start_d AND p.end_d
  GROUP BY 1
)
SELECT
  ps.period_start,
  COUNT(DISTINCT tb.transaction_id) AS jumlah_transaksi,
  COALESCE(SUM(tb.jumlah_item), 0) AS jumlah_item,
  COUNT(DISTINCT tb.customer_id) AS jumlah_pelanggan_unik,
  ROUND(COALESCE(SUM(tb.gross_item_price), 0)::numeric, 0) AS omzet_kotor_rp,
  ROUND(COALESCE(SUM(tb.voucher_discount_amount), 0)::numeric, 0) AS total_voucher_diskon_rp,
  ROUND(COALESCE(SUM(tb.actual_price), 0)::numeric, 0) AS omzet_bersih_rp,
  COALESCE(SUM(tb.total_komisi_rp), 0) AS total_komisi_stylist_rp,
  ROUND(COALESCE(SUM(tb.actual_price), 0)::numeric, 0) - COALESCE(SUM(tb.total_komisi_rp), 0) AS pendapatan_setelah_komisi_rp,
  ROUND(COALESCE(eb.total_pengeluaran_rp, 0)::numeric, 0) AS total_pengeluaran_rp,
  CASE
    WHEN COUNT(DISTINCT tb.transaction_id) = 0 THEN 0
    ELSE ROUND((SUM(tb.actual_price) / COUNT(DISTINCT tb.transaction_id))::numeric, 0)
  END AS rata_rata_tiket_rp,
  ROUND(COALESCE(SUM(tb.actual_price) FILTER (WHERE tb.payment_method = 'CASH'), 0)::numeric, 0) AS omzet_cash_rp,
  ROUND(COALESCE(SUM(tb.actual_price) FILTER (WHERE tb.payment_method = 'QRIS'), 0)::numeric, 0) AS omzet_qris_rp,
  ROUND(COALESCE(SUM(tb.actual_price) FILTER (WHERE tb.payment_method = 'TRANSFER'), 0)::numeric, 0) AS omzet_transfer_rp
FROM period_series ps
LEFT JOIN trx_bucketed tb ON tb.period_start = ps.period_start
LEFT JOIN expense_bucketed eb ON eb.period_start = ps.period_start
GROUP BY ps.period_start, eb.total_pengeluaran_rp
ORDER BY ps.period_start ASC;
```

### 5.3 Kontrak REST API Dashboard (`SCRUM-16` -> Frontend)

**Endpoint:** `GET /api/v1/analytics/financial-summary`

**Query Parameters:**
- `granularity`: `daily` | `weekly` | `monthly` | `yearly` | `custom` (default: `monthly`)
- `startDate`: `YYYY-MM-DD` (wajib jika `granularity=custom`; validasi `startDate <= endDate`, maksimal rentang 366 hari untuk `daily`)
- `endDate`: `YYYY-MM-DD`
- `excludeLegacy`: `true` | `false` (default: `true` untuk tampilan menu aktif)

**Contoh Respons JSON (berdasarkan hasil aktual uji `2026-10-01` s/d `2026-10-15`):**
```json
{
  "meta": {
    "granularity": "custom",
    "timezone": "Asia/Jakarta",
    "startDate": "2026-10-01",
    "endDate": "2026-10-15",
    "excludeLegacy": true,
    "totalBuckets": 15
  },
  "summary": {
    "jumlahTransaksi": 255,
    "jumlahItem": 283,
    "omzetKotorRp": 16126000,
    "totalVoucherDiskonRp": 0,
    "omzetBersihRp": 16126000,
    "totalKomisiStylistRp": 1378548,
    "pendapatanSetelahKomisiRp": 14747452,
    "rasioKomisiPersen": 8.55,
    "rataRataTiketRp": 63239,
    "paymentBreakdown": {
      "CASH": 9491000,
      "QRIS": 5003000,
      "TRANSFER": 1632000
    }
  },
  "series": [
    {
      "periode": "2026-10-01",
      "jumlahTransaksi": 12,
      "omzetBersihRp": 802000,
      "totalKomisiStylistRp": 61700,
      "pendapatanSetelahKomisiRp": 740300
    }
  ]
}
```

---

## 6. Daftar Artefak Final Siap Upload Jira SCRUM-25

| No | Nama File | Isi & Kegunaan |
| :---: | :--- | :--- |
| 1 | **`spesifikasi_agregasi_finansial_scrum_25.md`** | Dokumen spesifikasi lengkap, kamus metrik, hasil validasi, rekomendasi index PostgreSQL, query SQL siap pakai, dan kontrak REST API (dokumen ini). |
| 2 | **`pipeline_agregasi_finansial_scrum25.py`** | Skrip Python zero-dependency untuk agregasi 5 dimensi (daily/weekly/monthly/yearly/custom) + *assertion test suite*. |
| 3 | **`agregat_finansial_harian.csv`** | Agregasi harian (184 hari kalender, Mei–Okt 2026, lengkap dengan komisi & breakdown metode bayar). |
| 4 | **`agregat_finansial_mingguan.csv`** | Agregasi mingguan ISO-8601 (27 minggu, `2026-W18` s/d `2026-W44`, termasuk growth WoW). |
| 5 | **`agregat_finansial_bulanan.csv`** | Agregasi bulanan (6 bulan, `2026-05` s/d `2026-10`, termasuk growth MoM). |
| 6 | **`agregat_finansial_tahunan.csv`** | Agregasi tahunan (`2026`). |

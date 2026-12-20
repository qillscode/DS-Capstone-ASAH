# Spesifikasi Pengembangan Metrik Leaderboard Produktivitas & Kinerja Stylist (SCRUM-27)

**Proyek:** Sistem POS & Analytics Salon Muslimah Shafwah (`shafwah_be`)  
**Epic:** `SCRUM-10` — Dashboard Analitik Finansial & Kinerja Stylist  
**Tim:** Capstone Asah 2026 — A26-CS082  
**PIC Data Science:** Feri Adiansah  
**Handover Target:** Backend (`SCRUM-16` — Raffi), Frontend (`SCRUM-30`/`SCRUM-47`/`SCRUM-48` — Anaf), & AI Insight (`SCRUM-29`/`SCRUM-35` — Khansa, khususnya aturan **`INS-05`**)  
**Sinkronisasi Lintas Tiket:** Selaras 100% dengan `SCRUM-19` (Komisi Hybrid v2.0), `SCRUM-21` (`kb_internal.json` & `aturan_insight.json`), `SCRUM-25` (Agregasi Multi-Periode), `SCRUM-26` (Visualisasi Omzet & Rasio Bayar), serta `SCRUM-47`/`SCRUM-48` (Komisi & Penggajian Stylist)  
**Status Dokumen:** **FINAL v1.0 (Siap Review Owner/PIC Sebelum Upload Jira SCRUM-27)**  
**Dataset Acuan:** `transaksi_dengan_komisi.csv` (output terverifikasi `SCRUM-19` — 3.258 transaksi unik, 3.533 item, 0 NaN pada `komisi_rp`, periode 1 Mei – 31 Okt 2026)  
**Skrip Reproduksi & Verifikasi:** `analisis_leaderboard_stylist_scrum27.py` (zero external dependency, seluruh *assertion suite* & rekonsiliasi `SCRUM-19`/`SCRUM-25` lulus 100%)

> **Catatan Data Sintetis (Wajib Sesuai `KI05-003` & `README_data_bersih.md`):**  
> Seluruh angka simulasi di dokumen ini berasal dari **dataset sintetis** (`SCRUM-18`, seed 42), bukan kinerja riil karyawan Salon Muslimah Shafwah. Angka dipakai sebagai *golden reference* pengujian logika leaderboard, penggajian, dan aturan *Smart Insight* `INS-05`.

---

## 1. Tujuan & Keselarasan dengan Kebutuhan UMKM (Ibu Suprapti)

Berdasarkan konteks Project Plan Tim A26-CS082, skema basis data `shafwah_be`, `kb_internal.json` (`SCRUM-21`), serta implementasi halaman `/komisi` (`SCRUM-47`) dan `/penggajian` (`SCRUM-48`), **Leaderboard Produktivitas & Kinerja Stylist** dirancang menjawab 4 kebutuhan nyata Owner (Ibu Suprapti):

1. **Transparansi Kontribusi Omzet & Volume Layanan:** Menampilkan peringkat kapster berdasarkan **Total Omzet (Rp)**, **Total Item Treatment Dikerjakan**, dan **Produktivitas Harian (`Rp/hari kerja`)** dengan dukungan transaksi multi-stylist (1 struk dikerjakan $>1$ stylist dihitung per baris item, **tidak dibagi rata** — `RULE-05B`).
2. **Integrasi Langsung ke Penggajian & Insentif (`staff_payroll` & `SCRUM-48`):** Menyediakan metrik operasional yang menjadi komponen gaji bulanan Ibu Suprapti:
   - **`hari_kerja_aktif`** (`COUNT(DISTINCT tanggal)` bertransaksi — baseline otomatis `work_days` sebelum disesuaikan absen *fingerprint*).
   - **`hari_jumat_aktif`** (dasar insentif kehadiran hari Jumat / `friday_bonus_enabled`).
   - **`total_komisi_rp`** (100% identik dengan engine Hybrid `SCRUM-19` & halaman `/komisi` `SCRUM-47`).
   - **`progres_target_omzet_persen`** (dibandingkan dinamis terhadap `staff_payroll_setting.target_revenue` per staf untuk meraih `target_bonus_amount`).
3. **Deteksi Ketimpangan Beban Kerja Tanpa *False Alarm* (`INS-05` — `SCRUM-21`):**
   - Aturan `INS-05` di `aturan_insight.json` menetapkan peringatan apabila kontribusi omzet seorang stylist menyimpang **$\ge 25\%$** dari rata-rata tim, dengan catatan wajib: `butuh_konfirmasi: "status pemilik sebagai stylist"`.
   - Karena **Ibu Prapti (Pemilik Salon)** ikut melayani pelanggan bersama 4 kapster reguler (`Ningsih`, `Eli`, `Yuni`, `Dhiza`), leaderboard menyediakan parameter **`excludeOwnerFromBalanceCheck=true`** agar benchmark ketimpangan beban tidak memicu *false alarm* akibat porsi kerja pemilik yang memang lebih fleksibel.
4. **Pemetaan Spesialisasi & Upsell Paket:** Menampilkan matriks kategori layanan per stylist (Rambut, Facial Brightening, Badan, Paket, Facial Acne) serta **rasio upsell paket (%)** untuk membantu penjadwalan shift dan pembinaan keterampilan tim.

---

## 2. Aturan Kualitas Data & Integritas Bisnis (`DO NOT VIOLATE`)

| Aspek | Aturan Wajib |
| :--- | :--- |
| **Sumber Atribusi Stylist** | Atribusi omzet, item, dan komisi **WAJIB** menggunakan `customer_transaction_item.employee_id` (stylist pengeksekusi per baris item), **BUKAN** `customer_transaction.employee_id` (kasir/stylist utama header), agar 67 transaksi multi-stylist tidak salah kredit (`RULE-05B` `SCRUM-19`). |
| **Pengecualian Stylist Dummy (`KI05-004`)** | Stylist tidak aktif / dummy legacy (`Tika (dummy)` & `Siti (dummy)` — 28 item, Rp 1.255.000 pada Mei–15 Jun) **WAJIB dikeluarkan dari papan peringkat** (`staff.active = true`), namun nominalnya tetap dilaporkan di `meta.excludedDummyStylists` agar rekonsiliasi 100% terhadap total omzet historis `Rp 202.487.000`. |
| **Pengecualian `VOID` & Timezone** | Wajib menyaring `ct.status <> 'VOID'` dan mengelompokkan tanggal / `work_days` dalam **`Asia/Jakarta` (WIB, UTC+7)** agar konsisten dengan `SCRUM-25` & `SCRUM-26`. |
| **Filter Data Legacy (`excludeLegacy`)** | Default **`excludeLegacy=true`** (Menu Aktif 16 Jun–31 Okt 2026) untuk analisis produktivitas & spesialisasi kategori. Mendukung `excludeLegacy=false` untuk rekap historis penuh. |
| **Penanganan `treatment_tidak_dikenal`** | Tetap dihitung dalam `total_omzet_rp` dan `total_treatment_item` stylist (dengan `komisi_rp = 0` dan flag `item_unknown_hold` sesuai `SCRUM-19`), namun dikecualikan dari matriks spesialisasi 5 kategori aktif (6 item aktif = Rp 337.000). |
| **Benchmark `INS-05` (Owner vs Reguler)** | Evaluasi ketimpangan beban ($\pm 25\%$) memisahkan stylist dengan peran pemilik (`is_owner_stylist = true` / `staff.role = 'All'` atau flag `is_owner`) dari rata-rata tim kapster reguler (`min_stylist_aktif >= 3`). |
| **Pembulatan & Persentase 100,00%** | Nilai rupiah memakai **`ROUND_HALF_UP`**. Porsi kontribusi tim (`porsi_omzet_tim_persen`, `porsi_treatment_tim_persen`, dan porsi kategori per stylist) memakai **Largest Remainder Method** agar jumlahnya selalu tepat **100,00%**. |

---

## 3. Kamus Metrik Leaderboard Stylist

| Nama Metrik | Rumus / Sumber di `shafwah_be` | Kegunaan Bisnis |
| :--- | :--- | :--- |
| `total_omzet_rp` | `SUM(cti.price)` per `cti.employee_id` | Total kontribusi pendapatan yang dihasilkan stylist |
| `porsi_omzet_tim_persen` | Largest Remainder `omzet_stylist / SUM(omzet_tim) * 100` | Proporsi kontribusi stylist terhadap total omzet tim |
| `total_treatment_item` | `COUNT(cti.id)` per `cti.employee_id` | Total tindakan layanan (satuan + paket) yang dikerjakan |
| `total_komisi_rp` | `SUM(cti.commission_amount_snapshot)` | Hak komisi stylist (sinkron 100% dengan `SCRUM-19` & `SCRUM-47`) |
| `tarif_komisi_efektif_persen` | `ROUND(total_komisi_rp / total_omzet_rp * 100, 2)` | Indikator campuran layanan (semakin tinggi → semakin banyak layanan badan/paket 15%) |
| `rasio_upsell_paket_persen` | `ROUND(item_paket / total_treatment_item * 100, 2)` | Kemampuan stylist/penjualan mengarahkan pelanggan ke paket bundling bernilai tinggi |
| `hari_kerja_aktif` | `COUNT(DISTINCT (ct.date AT TIME ZONE 'Asia/Jakarta')::date)` | Baseline otomatis `staff_payroll.work_days` (sebelum koreksi absen *fingerprint*) |
| `hari_jumat_aktif` | `COUNT(DISTINCT tanggal)` saat `EXTRACT(ISODOW) = 5` | Verifikasi kehadiran hari Jumat (`friday_bonus_enabled` di `SCRUM-48`) |
| `omzet_per_hari_kerja_rp` | `ROUND(total_omzet_rp / hari_kerja_aktif, 0)` | Metrik produktivitas paling adil (menetralisir perbedaan jumlah hari masuk/cuti) |
| `rata_rata_nilai_treatment_rp` | `ROUND(total_omzet_rp / total_treatment_item, 0)` | Nilai rata-rata per pengerjaan layanan |
| `deviasi_kapster_reguler_persen` | `(omzet_stylist - avg_omzet_reguler) / avg_omzet_reguler * 100` | Input langsung aturan Smart Insight **`INS-05`** (ambang peringatan `±25%`) |
| `progres_target_omzet_persen` | `ROUND(omzet_bulanan / staff_payroll_setting.target_revenue * 100, 2)` | Progress bar pencapaian bonus target omzet bulanan (`SCRUM-48`) |

---

## 4. Hasil Validasi Data Aktual (Mei – Okt 2026) & Temuan Bisnis Kunci

Seluruh angka di bawah ini dihasilkan oleh `analisis_leaderboard_stylist_scrum27.py` dan telah teruji **100% identik (0 rupiah selisih)** dengan `rekap_simulasi_komisi_stylist.csv` (`SCRUM-19`) serta total omzet `SCRUM-25` & `SCRUM-26`.

### 4.1 Papan Peringkat Stylist — Menu Aktif (`leaderboard_stylist_menu_aktif.csv`, 16 Jun – 31 Okt 2026)

| Rank Omzet | Rank Item | Rank Rp/Hari | Stylist | Peran | Omzet Aktif (Rp) | Porsi Tim | Komisi (Rp) | Total Item | Paket (Upsell%) | Hari Kerja (Jumat) | Omzet / Hari (Rp) | Deviasi vs 4 Reguler | Status `INS-05` |
| :---: | :---: | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **#1** | #2 | #2 | **Ningsih** | Stylist | **35.786.000** | 22,21% | 3.192.264 | 609 | **30 (4,93%)** | 138 (20) | 259.319 | +4,70% | `BALANCED` |
| **#2** | **#1** | **#1** | **Eli** | Stylist | **35.618.000** | 22,10% | 3.166.091 | **643** | 17 (2,64%) | 134 (19) | **265.806** | +4,21% | `BALANCED` |
| **#3** | #3 | #3 | **Yuni** | Stylist | **33.521.000** | 20,80% | 3.013.937 | 561 | 20 (3,57%) | 138 (20) | 242.906 | -1,93% | `BALANCED` |
| **#4** | #4 | #4 | **Dhiza** | Stylist | **31.792.000** | 19,73% | 2.852.911 | 539 | 22 (4,08%) | 136 (20) | 233.765 | -6,98% | `BALANCED` |
| **#5** | #5 | #5 | **Prapti** | Owner / All | **24.432.000** | 15,16% | 2.184.836 | 387 | 18 (4,65%) | 127 (20) | 192.378 | *(Owner)* | `OWNER_EXEMPT` |
| — | — | — | **TOTAL** | **5 Aktif** | **161.149.000** | **100,00%** | **14.410.039** | **2.739** | **107 (3,91%)** | — | — | — | — |

**Temuan Utama Leaderboard:**
1. **Peringkat #1 Omzet ≠ Peringkat #1 Produktivitas Harian:**
   - **Ningsih** unggul tipis di **Total Omzet** (`Rp 35.786.000`, selisih hanya +Rp 168.000 di atas Eli) berkat performa **upsell paket tertinggi** (30 paket = **26,71%** seluruh omzet paket salon).
   - **Eli** unggul di **Total Item Dikerjakan** (`643` item) sekaligus **Produktivitas per Hari Kerja tertinggi** (`Rp 265.806/hari`, 4,80 item/hari) meski hari kerjanya 4 hari lebih sedikit dari Ningsih (`134` vs `138` hari).
   - Oleh karena itu, tampilan Leaderboard **wajib menyediakan toggle urutan**: **`Total Omzet`** | **`Total Treatment`** | **`Omzet / Hari Kerja`**.
2. **Validasi Kritis Aturan `INS-05` (`evaluasi_beban_stylist_ins05.csv`):**
   - Jika **Ibu Prapti (Owner)** ikut digabung ke dalam rata-rata tim 5 orang, aturan `INS-05` (ambang ±25%) memicu **5 peringatan** dalam 6 bulan — **4 di antaranya adalah *FALSE ALARM***: Prapti di Agt (`-27,99%`), Sep (`-36,43%`), Okt (`-32,13%`), **serta Eli di Okt (`+26,19%`)** yang terdistorsi karena rata-rata tim tertarik turun oleh porsi kerja pemilik!
   - Ketika benchmark dievaluasi khusus pada **4 kapster reguler (`excludeOwnerFromBalanceCheck=true`)**, deviasi Eli di Okt sebenarnya hanya **`+16,81%`** (sehat), dan **0 peringatan muncul sepanjang 4 bulan menu aktif penuh (Jul–Okt 2026)**. Satu-satunya peringatan nyata terjadi di bulan transisi **`2026-06`** (`Ningsih +29,92%`).
   - **Rekomendasi untuk `SCRUM-29`/`SCRUM-35` (Khansa):** Tambahkan flag `exclude_owner: true` pada `aturan_insight.json` (`INS-05`) untuk menutup status `butuh_konfirmasi: "status pemilik sebagai stylist"`.

### 4.2 Spesialisasi Kategori per Stylist (`spesialisasi_kategori_stylist.csv`, Menu Aktif Terpetakan)

| Stylist | Perawatan Rambut | Facial Brightening | Perawatan Badan | PAKET | Facial Acne | Keunggulan Utama *(Share Tertinggi di Kategori)* |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Ningsih** | Rp 15,25 jt (42,8%) | **Rp 8,49 jt (23,8%)** | Rp 4,75 jt (13,3%) | **Rp 5,50 jt (15,4%)** | Rp 1,66 jt (4,6%) | **#1 PAKET (26,7%)** & **#1 Facial Brightening (23,8%)** |
| **Eli** | **Rp 16,61 jt (46,7%)** | Rp 8,04 jt (22,6%) | Rp 5,34 jt (15,0%) | Rp 3,35 jt (9,4%) | Rp 2,25 jt (6,3%) | **#1 Perawatan Rambut (23,4%)** |
| **Yuni** | Rp 14,36 jt (43,0%) | Rp 7,53 jt (22,5%) | **Rp 5,53 jt (16,5%)** | Rp 3,85 jt (11,5%) | Rp 2,18 jt (6,5%) | **#1 Perawatan Badan (23,8%)** |
| **Dhiza** | Rp 13,39 jt (42,2%) | Rp 7,07 jt (22,3%) | Rp 4,42 jt (13,9%) | Rp 4,26 jt (13,4%) | **Rp 2,61 jt (8,2%)** | **#1 Facial Acne (24,9%)** |
| **Prapti** | Rp 11,24 jt (46,0%) | Rp 4,60 jt (18,8%) | Rp 3,16 jt (12,9%) | Rp 3,63 jt (14,9%) | Rp 1,81 jt (7,4%) | Pemilik — kontribusi fleksibel lintas kategori |

### 4.3 Tren Omzet Bulanan per Stylist (`leaderboard_stylist_bulanan.csv`)

| Bulan | #1 Bulanan | Ningsih | Eli | Yuni | Dhiza | Prapti *(Owner)* |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **2026-05** *(Legacy)* | Dhiza | 5.909.000 | 6.054.000 | 4.941.000 | **6.062.000** | 4.191.000 |
| **2026-06** *(Campuran)* | Ningsih | **8.602.000** | 6.957.000 | 5.755.000 | 5.169.000 | 5.757.000 |
| **2026-07** *(Aktif)* | Yuni | 7.381.000 | 7.181.000 | **7.593.000** | 7.549.000 | 6.192.000 |
| **2026-08** *(Aktif)* | Ningsih | **9.274.000** | 8.694.000 | 7.731.000 | 7.164.000 | 5.529.000 |
| **2026-09** *(Aktif)* | Ningsih | **7.682.000** | 6.726.000 | 7.587.000 | 6.304.000 | 4.122.000 |
| **2026-10** *(Aktif)* | Eli | 6.695.000 | **8.865.000** | 7.329.000 | 7.469.000 | 4.768.000 |

---

## 5. Spesifikasi Komponen Visualisasi Recharts untuk Frontend (`SCRUM-30` — Anaf)

1. **Panel 1 — Leaderboard Ranking Cards & Horizontal Bar (`<BarChart layout="vertical">`):**
   - **Toggle Urutan:** `Total Omzet (Rp)` | `Total Treatment` | `Produktivitas (Rp/Hari)` | `Komisi (Rp)`.
   - **Toggle Filter:** `Sertakan Pemilik (Prapti)` (default: `on` untuk transparansi total, tapi dengan badge khusus **`Owner`** dan dikecualikan dari kalkulasi peringatan ketimpangan `INS-05`).
   - **Elemen per Baris:** Peringkat (#1–#5), Nama + Badge Peran, Bar Omzet + Label Nilai & Share Tim (%), Sub-info kompak (`609 item • 138 hari • 30 paket`), Progress Bar **Target Omzet Bulanan** (bila `target_revenue > 0` di `staff_payroll_setting`), serta tombol pintas **"Lihat Slip Komisi → `/komisi?staffId=...`"** (`SCRUM-47`).
2. **Panel 2 — Komposisi Kategori per Stylist (`100% Stacked Horizontal Bar`):**
   - Memudahkan Owner melihat spesialisasi tiap kapster tanpa tabel rumit (tooltip menunjukkan nominal Rp & jumlah item tiap kategori).
3. **Panel 3 — Tren Performa Bulanan (`Multi-Line Chart`):**
   - Garis omzet 5 stylist per bulan + garis referensi horizontal putus-putus (**Rata-rata Tim Reguler** dan/atau **Target Omzet Bulanan**).
4. **Panel 4 — Indikator Keseimbangan Beban (`INS-05 Deviation Diverging Bar`):**
   - Menampilkan deviasi `%` tiap kapster reguler dari rata-rata tim (`0%`) dengan garis ambang merah putus-putus di **`-25%`** dan **`+25%`**, sehingga Owner langsung melihat apakah pembagian jadwal & pelanggan sudah adil.

---

## 6. Handover Teknis Backend (`SCRUM-16` — Raffi: SQL PostgreSQL & Kontrak REST API)

### 6.1 Endpoint REST API — `GET /api/v1/analytics/stylist-leaderboard`

**Query Parameters:**
- `startDate` & `endDate` (`YYYY-MM-DD`, WIB `Asia/Jakarta`)
- `sortBy`: `revenue` | `items` | `daily_productivity` | `commission` (default: `revenue`)
- `excludeLegacy`: `true` | `false` (default: `true`)
- `includeOwner`: `true` | `false` (default: `true`; jika `true`, pemilik tetap tampil dengan flag `isOwnerStylist: true` namun tidak memicu *false alarm* `INS-05`)
- `month` *(opsional, `YYYY-MM`)*: jika diisi, backend otomatis melakukan `LEFT JOIN staff_payroll_setting` untuk menghitung `targetRevenueRp` & `targetProgressPersen`.

### 6.2 Query SQL PostgreSQL Siap Pakai (Anti Double-Count & Multi-Stylist Safe)

```sql
WITH
params AS (
  SELECT
    $1::date    AS start_d,
    $2::date    AS end_d,
    $3::boolean AS exclude_legacy
),
valid_items AS (
  SELECT
    cti.id AS item_id,
    cti.transaction_id,
    (ct.date AT TIME ZONE 'Asia/Jakarta')::date AS trx_date,
    EXTRACT(ISODOW FROM (ct.date AT TIME ZONE 'Asia/Jakarta')) AS iso_dow,
    cti.employee_id AS staff_id,
    s.name AS stylist,
    COALESCE(s.role, 'Stylist') AS staff_role,
    COALESCE(s.active, true) AS staff_active,
    ct.customer_id,
    UPPER(COALESCE(cti.treatment_type, CASE WHEN cti.treatment_package_id IS NOT NULL THEN 'PACKAGE' ELSE 'SINGLE' END)) AS treatment_type,
    cti.price,
    COALESCE(cti.commission_amount_snapshot, 0) AS komisi_rp,
    COALESCE(t.category_id IN (14, 15, 16, 17, 18, 19), false) AS is_legacy,
    (cti.treatment_package_id IS NULL AND t.id IS NULL) AS is_unknown
  FROM customer_transaction_item cti
  JOIN customer_transaction ct ON ct.id = cti.transaction_id
  JOIN staff s ON s.id = cti.employee_id
  LEFT JOIN treatment t ON t.id = cti.treatment_id
  CROSS JOIN params p
  WHERE ct.status <> 'VOID'
    AND (ct.date AT TIME ZONE 'Asia/Jakarta')::date BETWEEN p.start_d AND p.end_d
    AND COALESCE(s.active, true) = true
    AND (NOT p.exclude_legacy OR COALESCE(t.category_id IN (14, 15, 16, 17, 18, 19), false) = false)
),
per_staff AS (
  SELECT
    vi.staff_id,
    vi.stylist,
    vi.staff_role,
    COUNT(vi.item_id) AS total_treatment_item,
    COUNT(vi.item_id) FILTER (WHERE vi.treatment_type = 'PACKAGE') AS item_paket,
    COUNT(vi.item_id) FILTER (WHERE vi.is_unknown) AS item_unknown_hold,
    COUNT(DISTINCT vi.transaction_id) AS jumlah_transaksi_terlibat,
    COUNT(DISTINCT vi.customer_id) FILTER (WHERE vi.customer_id <> 1) AS jumlah_member_unik,
    COUNT(DISTINCT vi.trx_date) AS hari_kerja_aktif,
    COUNT(DISTINCT vi.trx_date) FILTER (WHERE vi.iso_dow = 5) AS hari_jumat_aktif,
    COUNT(DISTINCT vi.trx_date) FILTER (WHERE vi.iso_dow IN (6, 7)) AS hari_weekend_aktif,
    ROUND(COALESCE(SUM(vi.price), 0)::numeric, 0) AS total_omzet_rp,
    COALESCE(SUM(vi.komisi_rp), 0) AS total_komisi_rp
  FROM valid_items vi
  GROUP BY vi.staff_id, vi.stylist, vi.staff_role
),
team_stats AS (
  SELECT
    COALESCE(SUM(total_omzet_rp), 0) AS grand_omzet_rp,
    AVG(total_omzet_rp) FILTER (WHERE LOWER(staff_role) <> 'all') AS avg_omzet_reguler_rp
  FROM per_staff
)
SELECT
  ps.staff_id,
  ps.stylist,
  ps.staff_role,
  (LOWER(ps.staff_role) = 'all') AS is_owner_stylist,
  ps.total_omzet_rp,
  ps.total_komisi_rp,
  ps.total_omzet_rp - ps.total_komisi_rp AS pendapatan_salon_setelah_komisi_rp,
  ps.total_treatment_item,
  ps.item_paket,
  ps.item_unknown_hold,
  ps.jumlah_transaksi_terlibat,
  ps.jumlah_member_unik,
  ps.hari_kerja_aktif,
  ps.hari_jumat_aktif,
  ps.hari_weekend_aktif,
  CASE WHEN ps.hari_kerja_aktif = 0 THEN 0
       ELSE ROUND((ps.total_omzet_rp / ps.hari_kerja_aktif)::numeric, 0)
  END AS omzet_per_hari_kerja_rp,
  COALESCE(sps.target_revenue, 0) AS target_revenue_rp,
  CASE WHEN COALESCE(sps.target_revenue, 0) = 0 THEN NULL
       ELSE ROUND((ps.total_omzet_rp / sps.target_revenue * 100)::numeric, 2)
  END AS progres_target_omzet_persen,
  CASE WHEN ts.avg_omzet_reguler_rp IS NULL OR ts.avg_omzet_reguler_rp = 0 THEN 0
       ELSE ROUND(((ps.total_omzet_rp - ts.avg_omzet_reguler_rp) / ts.avg_omzet_reguler_rp * 100)::numeric, 2)
  END AS deviasi_kapster_reguler_persen
FROM per_staff ps
CROSS JOIN team_stats ts
LEFT JOIN staff_payroll_setting sps ON sps.staff_id = ps.staff_id
ORDER BY ps.total_omzet_rp DESC, ps.total_treatment_item DESC, ps.stylist ASC;
```

---

## 7. Daftar Artefak Final Siap Upload Jira `SCRUM-27`

| No | Nama File | Isi & Kegunaan |
| :---: | :--- | :--- |
| 1 | **`spesifikasi_leaderboard_stylist_scrum_27.md`** | Dokumen spesifikasi lengkap, kamus metrik, validasi `INS-05`, panduan UI Recharts, query SQL PostgreSQL, dan kontrak REST API (dokumen ini). |
| 2 | **`analisis_leaderboard_stylist_scrum27.py`** | Skrip Python zero-dependency pembentuk 4 dataset leaderboard + *assertion test suite* (100% rekonsiliasi terhadap `SCRUM-19`, `SCRUM-25`, `SCRUM-26`). |
| 3 | **`leaderboard_stylist_menu_aktif.csv`** | 5 baris ringkasan papan peringkat 5 stylist aktif (`16 Jun–31 Okt 2026`), lengkap dengan 3 jenis ranking, omzet, komisi, hari kerja, hari Jumat, upsell paket, dan status `INS-05`. |
| 4 | **`leaderboard_stylist_bulanan.csv`** | 30 baris performa bulanan (`6 bulan × 5 stylist aktif`), termasuk pertumbuhan MoM%, hari kerja, hari Jumat, dan simulasi progres target omzet bulanan (`SCRUM-48`). |
| 5 | **`spesialisasi_kategori_stylist.csv`** | 25 baris matriks kontribusi 5 stylist × 5 kategori menu aktif terpetakan (`Rp 160.812.000`, 100,00% per stylist). |
| 6 | **`evaluasi_beban_stylist_ins05.csv`** | 30 baris evaluasi bulanan aturan `INS-05` (`SCRUM-21`), membandingkan mode 5 stylist vs mode 4 kapster reguler untuk membuktikan pencegahan *false alarm* peran pemilik. |

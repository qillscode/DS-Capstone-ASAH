# Ringkasan Pengujian Integritas Data & Validasi Finansial (Task 4.1)
Tim A26-CS082 · PIC: Aqilla Zeba Fakhira · Dataset sintetis periode 1 Mei - 31 Okt 2026

**Hasil: 25 lulus, 1 gagal, 0 belum diuji.**

## Angka acuan (hasil perhitungan independen)
- Total omzet: Rp 202,487,000
- Jumlah transaksi: 3,258 · item layanan: 3,533
- Rata-rata tiket: Rp 62,151
- Total komisi stylist (aturan owner, paket per komponen, alokasi proporsional): Rp 18,018,089 (8.90% dari omzet)

## Rincian pengujian

| kode | aspek | skenario | hasil_aktual | status |
|---|---|---|---|---|
| A-01 | Keunikan primary key | Periksa duplikasi item_id dan transaction_id+item | 0 duplikat | LULUS |
| A-02 | Relasi stylist | Setiap employee_id pada item harus ada di master staff | 0 baris yatim | LULUS |
| A-03 | Relasi treatment & paket | treatment_id / package_id harus ada di master | 0 treatment, 0 paket yatim | LULUS |
| A-04 | Relasi pelanggan | customer_id harus ada di master pelanggan | 0 baris yatim | LULUS |
| A-05 | Domain nilai | payment_method & treatment_type hanya berisi nilai yang sah | payment=['CASH', 'QRIS', 'TRANSFER'], type=['PACKAGE', 'SINGLE'] | LULUS |
| A-06 | Kelengkapan kolom wajib | Kolom kunci tidak boleh kosong | 0 nilai kosong {} | LULUS |
| A-07 | Rentang tanggal | Semua transaksi berada dalam periode dataset (1 Mei - 31 Okt 2026) | 0 baris di luar periode | LULUS |
| A-08 | Kewajaran harga | Harga item harus > 0 dan tidak melebihi batas wajar (Rp 1 juta) | 0 harga <= 0, 0 harga > 1 juta | LULUS |
| A-09 | Konsistensi kunjungan | visit_count tidak boleh melebihi total_visit_count | 0 pelanggan inkonsisten | LULUS |
| A-10 | Duplikasi pelanggan | Tidak ada nomor telepon ganda setelah deduplikasi | 0 telepon ganda | LULUS |
| B-01 | Total omzet | Jumlahkan seluruh harga item dan bandingkan dengan total per transaksi | Rp 202,487,000 (selisih Rp 0) | LULUS |
| B-02 | Agregasi harian | Hitung ulang omzet & jumlah transaksi per hari, bandingkan dengan agregat_harian.csv | 0 hari beda omzet, 0 hari beda jumlah transaksi | LULUS |
| B-03 | Kelengkapan kalender | Setiap tanggal dalam periode harus ada di agregat harian | 0 tanggal hilang | LULUS |
| B-04 | Rata-rata tiket | omzet / jumlah transaksi, dicek terhadap rata-rata di agregat harian | Rp 62,151 | LULUS |
| B-05 | Rasio metode pembayaran | Porsi CASH/QRIS/TRANSFER dijumlahkan harus 100% | {'CASH': 59.5, 'QRIS': 31.4, 'TRANSFER': 9.1} | LULUS |
| C-01 | Batas komisi satuan | Komisi item satuan tidak boleh melebihi 15% dari harga | 0 item melanggar | LULUS |
| C-02 | Komisi paket per komponen | Komisi paket dihitung per treatment, hasilnya > 0 dan <= 15% harga paket | rentang Rp 11,376 - Rp 26,340 | LULUS |
| C-03 | Penanganan treatment tidak dikenal | Item dengan treatment tidak dikenal harus berkomisi Rp 0 dan ditandai | 10 item, komisi maksimum Rp 0 | LULUS |
| C-04 | Kesesuaian komisi satuan dengan hasil tim | Bandingkan komisi SINGLE hasil hitung ulang dengan output SCRUM-19 | 0 dari 3426 item berbeda | LULUS |
| C-05 | Kesesuaian komisi paket dengan hasil tim | Bandingkan komisi PACKAGE hasil hitung ulang (per treatment, pro-rata) dengan output tim | 0 dari 107 item paket berbeda; selisih total Rp 0 | LULUS |
| C-05b | Total komisi vs hasil tim | Bandingkan total komisi seluruh item dengan output tim | notebook Rp 18,018,089 vs tim Rp 18,018,089 (selisih Rp 0) | LULUS |
| C-05c | Sensitivitas mode pembulatan | Hitung komisi paket dengan banker's rounding lalu bandingkan dengan ROUND_HALF_UP | 17 item berbeda jika mode pembulatan tidak disamakan (selisih Rp 34) | LULUS |
| C-06 | Rekap komisi per stylist | Jumlah komisi seluruh stylist harus sama dengan total komisi keseluruhan | Rp 18,018,089 | LULUS |
| D-total_omzet | Rekonsiliasi dengan sistem | Bandingkan total_omzet pada sistem dengan hasil perhitungan notebook | sistem 202,487,000 vs acuan 202,487,000 (selisih 0) | LULUS |
| D-jumlah_transaksi | Rekonsiliasi dengan sistem | Bandingkan jumlah_transaksi pada sistem dengan hasil perhitungan notebook | sistem 3,258 vs acuan 3,258 (selisih 0) | LULUS |
| D-total_komisi | Rekonsiliasi dengan sistem | Bandingkan total_komisi pada sistem dengan hasil perhitungan notebook | sistem 17,997,000 vs acuan 18,018,089 (selisih -21,089) | GAGAL |

## Catatan
- Komisi dihitung ulang secara independen dari master data, lalu dicocokkan dengan hasil perhitungan tim (SCRUM-19).
- Temuan pembulatan: `round()` bawaan Python memakai banker's rounding, sedangkan spesifikasi tim dan `Math.round()` di backend memakai ROUND_HALF_UP. Pada Paket Shafwah 5 selisihnya Rp 2 per transaksi. Notebook ini sudah disamakan ke ROUND_HALF_UP; backend perlu memakai mode yang sama agar angka payroll identik.
- Metode alokasi harga paket ke tiap komponen (proporsional) belum dikonfirmasi owner; parameter dapat diubah di notebook.
- Rekonsiliasi dengan backend: omzet dan jumlah transaksi cocok persis. Total komisi berbeda Rp 21.089 karena backend masih memakai tarif paket flat 10% (asumsi lama), bukan perhitungan per treatment di dalam paket sesuai aturan pemilik. Selisihnya berasal seluruhnya dari 107 item paket. Dilaporkan ke backend untuk diperbaiki lalu diuji ulang.
- Seluruh angka berasal dari data sintetis, sehingga memvalidasi kebenaran perhitungan, bukan kondisi bisnis riil.

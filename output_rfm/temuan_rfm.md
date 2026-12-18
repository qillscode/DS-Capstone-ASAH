# Temuan RFM & Segmentasi (SINTETIS)

- Terdapat 250 member aktif pada 2026-06-16 s/d 2026-10-31 (data sintetis).
- Segmen Champions berisi 49 member (19.6%) dan menyumbang 33.7% total belanja member.
- Segmen At Risk berisi 40 member (dulu sering datang, kini menjauh): kandidat pengingat/promo personal.
- Segmen Potensial berisi 31 member (masih aktif tetapi jarang): kandidat program loyalitas untuk menaikkan frekuensi.
- Median jarak antar kunjungan member sekitar 17 hari.
- Porsi transaksi member naik dari 32.1% (2026-07) menjadi 52.1% (2026-10) (hasil desain generator, bukan temuan perilaku).
- Hari kunjungan member terbanyak: Sabtu.
- Rata-rata tiket member Rp 64,632 vs pelanggan umum Rp 65,924.

## Ringkasan per segmen

| segmen | n_member | rata_recency_hari | rata_frekuensi | rata_monetary | total_monetary | median_jarak_kunjungan_hari | persen_member | persen_spend_member |
|---|---|---|---|---|---|---|---|---|
| Champions | 49 | 4.4 | 6.5 | 442938.8 | 21704000.0 | 15.0 | 19.6 | 33.7 |
| Loyal | 72 | 10.5 | 4.6 | 292972.2 | 21094000.0 | 20.0 | 28.8 | 32.8 |
| Potensial | 31 | 7.6 | 1.9 | 122000.0 | 3782000.0 | 33.0 | 12.4 | 5.9 |
| At Risk | 40 | 36.0 | 4.6 | 291250.0 | 11650000.0 | 20.2 | 16.0 | 18.1 |
| Tidak Aktif | 58 | 48.6 | 1.5 | 105913.8 | 6143000.0 | 36.0 | 23.2 | 9.5 |

## Catatan & keterbatasan

- Data sintetis; angka bukan kondisi riil salon.
- Pola kunjungan member (jarak antar kunjungan, frekuensi) dihasilkan oleh asumsi generator (bobot loyalitas acak + jeda minimal 10 hari), bukan perilaku pelanggan riil.
- Kenaikan porsi transaksi member per bulan adalah hasil desain generator (porsi member sengaja dinaikkan tiap bulan), bukan temuan perilaku.
- Ambang segmen RFM adalah kesepakatan tim, bukan standar baku.
- Jam transaksi tidak dipakai; analisis waktu hanya level tanggal/hari.

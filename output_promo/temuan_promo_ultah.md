# Temuan Promo Ulang Tahun (SIMULASI, DATA SINTETIS)

- Dari 250 member, hanya 173 (69%) punya tanggal lahir; sisanya tidak bisa mendapat promo ulang tahun. Saran: tanggal lahir wajib diisi saat registrasi member di POS.
- Pada 27 member dengan masa promo teramati penuh, 85% berkunjung dalam masa promo (mode 30_hari); total diskon simulasi Rp 285,200.
- Dengan tafsir bulan kalender, peluang berkunjung 72% dan total diskon simulasi Rp 240,200: tafsir 'berlaku 1 bulan' memengaruhi biaya, jadi perlu konfirmasi owner.
- Promo impas jika menghasilkan sekitar 0.20 kunjungan tambahan per member (≈5.5 kunjungan di 27 member teramati); di bawah itu, diskon lebih besar dari omzet tambahan.
- PERINGATAN: hanya 27 dari 173 member yang masa promonya teramati penuh, sehingga p_kunjungan dan biaya sangat tidak stabil (sampel kecil).
- Bulan dengan member berulang tahun terbanyak: bulan ke-5 (21 member).

## Ringkasan simulasi

| mode | n_member_teramati | n_berkunjung_dalam_jendela | p_kunjungan | total_diskon_rp | rata_diskon_per_pemakai | kunjungan_tambahan_impas | kunjungan_tambahan_impas_per_member |
|---|---|---|---|---|---|---|---|
| 30_hari | 27 | 23 | 0.852 | 285200 | 12400 | 5.5 | 0.2 |
| bulan_kalender | 32 | 23 | 0.719 | 240200 | 10443 | 4.6 | 0.15 |

## Skenario break-even

| kunjungan_tambahan_per_member | omzet_tambahan_bersih | biaya_diskon | selisih |
|---|---|---|---|
| 0.0 | 0 | 285200 | -285200 |
| 0.1 | 139604 | 285200 | -145596 |
| 0.2 | 279208 | 285200 | -5992 |
| 0.3 | 418812 | 285200 | 133612 |
| 0.5 | 698020 | 285200 | 412820 |

## Catatan & keterbatasan

- Data sintetis; angka bukan kondisi riil salon.
- Sampel member dengan masa promo teramati penuh kecil; hasil belum stabil.
- Simulasi mengasumsikan perilaku kunjungan tidak berubah akibat promo; dampak sebab-akibat promo tidak bisa diukur karena promo belum pernah berjalan.
- Yang dihitung omzet, bukan laba (tidak ada data biaya/margin).
- Pola kunjungan member berasal dari asumsi generator data sintetis.
- Tafsir 'berlaku 1 bulan' belum final; default 30 hari sejak ulang tahun.

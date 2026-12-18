# Aturan promo ulang tahun (spesifikasi untuk POS)
- Pelanggan layak promo bila: ada birth_date, dan tanggal transaksi berada dalam masa berlaku.
- Masa berlaku (default, perlu konfirmasi owner): 30 hari sejak tanggal ulang tahun (tanggal ulang tahun s/d +29 hari).
  Alternatif bila owner menghendaki: seluruh bulan kalender ulang tahun.
- Diskon 20% untuk semua treatment/paket, tanpa minimal belanja.
- Sekali pakai per tahun: setelah dipakai, voucher status USED (tidak muncul lagi sampai ulang tahun berikutnya).
- Notifikasi muncul di layar kasir saat pelanggan dipilih dan memenuhi syarat.
- Padanan skema DB: voucher_template (PERCENTAGE, 20, minimum_transaction=0, validity_days=30, applies_to_all=true);
  member_voucher.status ACTIVE/USED/EXPIRED, expires_at = tanggal ulang tahun + 30 hari.
- Edge case: lahir 29 Februari -> dihitung 28 Februari pada tahun non-kabisat; member tanpa birth_date tidak mendapat voucher.

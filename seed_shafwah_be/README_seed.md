# Seed data shafwah_be (dataset sintetis v2)

Urutan impor (ikuti urutan ini agar foreign key tidak gagal):
1. treatment_category.csv
2. treatment.csv            (FK: category_id)
3. treatment_package.csv    (FK: category_id)
4. treatment_package_items.csv (FK: package_id, treatment_id)
5. staff.csv
6. customer.csv
7. customer_transaction.csv      (FK: customer_id, employee_id)
8. customer_transaction_item.csv (FK: transaction_id, treatment_id / treatment_package_id, employee_id)

Catatan:
- Data SINTETIS, bukan transaksi nyata salon. Jangan dipakai di database produksi.
- Periode 1 Mei - 31 Okt 2026: 3,258 transaksi, 3,533 item, 251 pelanggan (id 1 = Pelanggan Umum / non-member).
- actual_price pada header = SUM(price item) - voucher. voucher_discount_amount seluruhnya 0 (promo belum berjalan).
- treatment id 55-63 ("Transaksi Buku", category_id 14-19) adalah hasil digitalisasi buku lama (1 Mei - 15 Jun),
  bukan menu aktif. Kecualikan dari analisis menu: WHERE category_id NOT IN (14..19).
- 10 item bertipe SINGLE tidak punya treatment_id (treatment tidak dikenal); komisinya ditahan Rp 0.
- Beberapa pelanggan tidak punya birth_date (kosong); itu kondisi yang memang diuji untuk promo ulang tahun.

Angka acuan untuk dicocokkan setelah seeding (hasil perhitungan notebook pengujian):
- Total omzet          : Rp 202,487,000
- Jumlah transaksi     : 3,258
- Jumlah item layanan  : 3,533
- Rata-rata tiket      : Rp 62,151
- Total komisi stylist : Rp 18.018.089  (aturan SCRUM-19, paket pro-rata, ROUND_HALF_UP)

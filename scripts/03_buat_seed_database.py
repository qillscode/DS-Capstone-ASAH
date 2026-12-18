"""Membuat data seed untuk database shafwah_be dari dataset bersih (v2)."""
import numpy as np, pandas as pd
from pathlib import Path
IN, RAW, OUT = Path("output_bersih"), Path("shafwah_synthetic"), Path("seed_shafwah_be"); OUT.mkdir(exist_ok=True)

trx  = pd.read_csv(IN/"transaksi_bersih.csv", parse_dates=["tanggal"])
cust = pd.read_csv(IN/"customer_bersih.csv")

# ---------- master (versi bersih) ----------
cat = pd.read_csv(RAW/"treatment_category.csv")[["id","title","sub_title"]]
tre = pd.read_csv(RAW/"treatment.csv")
tre["title"] = tre.title.str.strip()
tre = tre[["id","active","price_type","prices","title","category_id","staff_commission_type","staff_commission_value"]]
stf = pd.read_csv(RAW/"staff.csv")
stf["active"] = stf.active.astype(str).str.strip().str.lower().isin(["true","t","1"])
stf = stf[["id","active","name","phone_number","role"]]
pkg  = pd.read_csv(RAW/"treatment_package.csv")[["id","active","price","title","category_id"]]
pkgi = pd.read_csv(RAW/"treatment_package_items.csv")[["package_id","treatment_id"]]

# ---------- customer ----------
cu = cust.rename(columns={"customer_id":"id"})
cu["last_visit_date"] = pd.to_datetime(cu.last_visit_date).dt.strftime("%Y-%m-%d %H:%M:%S")
cu["birth_date"] = pd.to_datetime(cu.birth_date, errors="coerce").dt.strftime("%Y-%m-%d")
cu = cu[["id","name","phone_number","address","birth_date","last_visit_date","total_visit_count","visit_count"]]

# ---------- transaksi (header) ----------
hdr = (trx.assign(dt=pd.to_datetime(trx.tanggal.dt.strftime("%Y-%m-%d") + " " + trx.jam))
         .groupby("transaction_id")
         .agg(actual_price=("price","sum"), date=("dt","first"), notes=("notes","first"),
              payment_method=("payment_method","first"), customer_id=("customer_id","first"),
              employee_id=("employee_id_item","first")).reset_index().rename(columns={"transaction_id":"id"}))
hdr["voucher_discount_amount"] = 0.0
hdr["date"] = hdr.date.dt.strftime("%Y-%m-%d %H:%M:%S")
hdr["employee_id"] = hdr.employee_id.astype("Int64")
hdr = hdr[["id","date","actual_price","voucher_discount_amount","payment_method","notes","customer_id","employee_id"]]

# ---------- item ----------
it = trx.rename(columns={"item_id":"id"})[["id","transaction_id","treatment_type","treatment_id",
                                           "treatment_package_id","price","employee_id_item"]].copy()
it = it.rename(columns={"employee_id_item":"employee_id"})
for c in ["treatment_id","treatment_package_id","employee_id"]: it[c] = it[c].astype("Int64")

for nama, d in [("treatment_category",cat),("treatment",tre),("treatment_package",pkg),
                ("treatment_package_items",pkgi),("staff",stf),("customer",cu),
                ("customer_transaction",hdr),("customer_transaction_item",it)]:
    d.to_csv(OUT/f"{nama}.csv", index=False)
    print(f"{nama:28s} {len(d):>6,} baris")

readme = f"""# Seed data shafwah_be (dataset sintetis v2)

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
- Periode 1 Mei - 31 Okt 2026: {hdr.id.nunique():,} transaksi, {len(it):,} item, {len(cu)} pelanggan (id 1 = Pelanggan Umum / non-member).
- actual_price pada header = SUM(price item) - voucher. voucher_discount_amount seluruhnya 0 (promo belum berjalan).
- treatment id 55-63 ("Transaksi Buku", category_id 14-19) adalah hasil digitalisasi buku lama (1 Mei - 15 Jun),
  bukan menu aktif. Kecualikan dari analisis menu: WHERE category_id NOT IN (14..19).
- {int(it.treatment_id.isna().sum() - (it.treatment_type=='PACKAGE').sum())} item bertipe SINGLE tidak punya treatment_id (treatment tidak dikenal); komisinya ditahan Rp 0.
- Beberapa pelanggan tidak punya birth_date (kosong); itu kondisi yang memang diuji untuk promo ulang tahun.

Angka acuan untuk dicocokkan setelah seeding (hasil perhitungan notebook pengujian):
- Total omzet          : Rp {hdr.actual_price.sum():,.0f}
- Jumlah transaksi     : {hdr.id.nunique():,}
- Jumlah item layanan  : {len(it):,}
- Rata-rata tiket      : Rp {hdr.actual_price.mean():,.0f}
- Total komisi stylist : Rp 18.018.089  (aturan SCRUM-19, paket pro-rata, ROUND_HALF_UP)
"""
(OUT/"README_seed.md").write_text(readme, encoding="utf-8")
print("\n", readme)

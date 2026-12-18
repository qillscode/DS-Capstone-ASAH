"""
Patch v2: hanya mengganti penugasan customer_id (member) agar frekuensi/jarak kunjungan realistis.
Kolom transaksi lain (tanggal, treatment, harga, stylist, pembayaran) TIDAK diubah.
Jalankan setelah generate_shafwah_synthetic.py. Butuh: shafwah_synthetic/ dan transaksi_bersih.csv v1 (hanya untuk membaca tanggal bersih).
"""
import random, numpy as np, pandas as pd
from pathlib import Path
rng = np.random.default_rng(2026); random.seed(2026)
D = Path("shafwah_synthetic"); N_MEM = 250
LEGACY_END, END = pd.Timestamp("2026-06-15"), pd.Timestamp("2026-10-31")

tx = pd.read_csv(D/"customer_transaction.csv")
clean = pd.read_csv("v1_transaksi_bersih.csv", parse_dates=["tanggal"]).drop_duplicates("transaction_id").set_index("transaction_id")
tx["tgl"] = tx.id.map(clean.tanggal); tx["jam"] = tx.id.map(clean.jam)
u = tx.drop_duplicates("id").sort_values("id").set_index("id")
member_tx = u[u.customer_id > 1].sort_values(["tgl"], kind="stable")   # transaksi yang tetap berstatus 'member' (jumlah & tanggal sama dgn v1)

FN=["Aisyah","Nur","Siti","Rina","Dewi","Fitri","Laila","Maya","Putri","Annisa","Sari","Rahma","Intan","Wulan","Yulia","Salsa","Nadia","Zahra","Khadijah","Amelia","Ratna","Lestari","Dina","Eka","Hana","Indah","Mega","Nabila","Rizka","Tia"]
LN=["Rahmawati","Handayani","Safitri","Lestari","Permata","Kusuma","Wulandari","Ananda","Pratiwi","Utami","Fauziah","Maharani","Oktaviani","Azzahra","Syahputri"]
AREA=["Bojonggede","Citayam","Cilebut","Kemang, Bogor","Pabuaran","Waringin Jaya","Susukan","Rawa Panjang"]
span = (pd.Timestamp("2026-10-20") - LEGACY_END).days
mem = pd.DataFrame({"id": range(2, N_MEM+2),
    "joined": [LEGACY_END + pd.Timedelta(days=int(1 + span*rng.beta(1, 1.6))) for _ in range(N_MEM)],
    "loy": rng.lognormal(0, .5, N_MEM)})
phones=set(); 
def newphone():
    while True:
        p="08"+random.choice(["12","57","81","96","38"])+"".join(map(str,rng.integers(0,10,8)))
        if p not in phones: phones.add(p); return p
mem["name"]=[f"{random.choice(FN)} {random.choice(LN)}" for _ in range(N_MEM)]
mem["phone"]=[newphone() for _ in range(N_MEM)]
mem["address"]=[random.choice(AREA)+" (dummy)" for _ in range(N_MEM)]
mem["birth"]=[pd.Timestamp(year=int(rng.integers(1978,2010)),month=int(rng.integers(1,13)),day=int(rng.integers(1,28))) for _ in range(N_MEM)]

# penugasan berurutan menurut waktu: cooldown 10 hari, boost kunjungan pertama
last = {i: None for i in mem.id}; visited = set(); assign = {}
ids = mem.id.values; joined = mem.joined.values; loy = mem.loy.values
for tid, r in member_tx.iterrows():
    d = np.datetime64(r.tgl)
    ok = joined <= d
    if not ok.any(): ok = joined <= joined.min()+np.timedelta64(400,"D")   # jaga-jaga
    w = loy * ok
    for k, i in enumerate(ids):
        if not ok[k]: continue
        if i not in visited: w[k] *= 4
        elif (r.tgl - last[i]).days < 10: w[k] *= .1
    c = int(rng.choice(ids, p=w/w.sum())); assign[tid] = c; last[c] = r.tgl; visited.add(c)
tx.loc[tx.customer_id > 1, "customer_id"] = tx.loc[tx.customer_id > 1, "id"].map(assign)
tx.drop(columns=["tgl","jam"]).to_csv(D/"customer_transaction.csv", index=False)

# tabel customer (bersih -> kotor), mengikuti pola generator v1
u2 = tx.drop_duplicates("id").copy(); u2["tgl"] = u2.id.map(clean.tanggal); u2["dt"] = u2.id.map(clean.tanggal).dt.strftime("%Y-%m-%d") + " " + u2.id.map(clean.jam)
cnt = u2.groupby("customer_id").size(); lastv = u2.groupby("customer_id").dt.max(); octv = u2[u2.tgl >= "2026-10-01"].groupby("customer_id").size()
rows=[dict(id=1,address="-",last_visit_date=lastv[1],name="Pelanggan Umum / Non Member",phone_number="-",total_visit_count=int(cnt[1]),visit_count=int(octv.get(1,0)),birth_date=None)]
for _, m in mem.iterrows():
    rows.append(dict(id=int(m.id),address=m.address,last_visit_date=lastv.get(m.id),name=m["name"],phone_number=m.phone,
        total_visit_count=int(cnt.get(m.id,0)),visit_count=int(octv.get(m.id,0)),birth_date=str(m.birth.date())))
CU = pd.DataFrame(rows); L=[]
def ph(p): return p if p=="-" else random.choice([p,"+62"+p[1:],"62"+p[1:],p[:4]+"-"+p[4:8]+"-"+p[8:]," "+p])
CU.loc[1:,"phone_number"]=CU.loc[1:,"phone_number"].map(ph); L.append(("customer.phone_number",len(CU)-1,"Format campur: 08xx, +62, 62, dengan strip, spasi awal"))
i=CU.sample(frac=.12,random_state=3).index; CU.loc[i,"name"]=CU.loc[i,"name"].map(lambda s:random.choice([s.upper(),s.lower(),"  "+s+"  "])); L.append(("customer.name",len(i),"Kapitalisasi/spasi tidak konsisten"))
i=CU.iloc[1:].sample(frac=.3,random_state=5).index; CU.loc[i,"birth_date"]=None; L.append(("customer.birth_date (missing)",len(i),"Tanggal lahir kosong (promo ultah tak bisa diterapkan)"))
i=CU.iloc[1:].dropna(subset=["birth_date"]).sample(frac=.15,random_state=6).index; CU.loc[i,"birth_date"]=pd.to_datetime(CU.loc[i,"birth_date"]).dt.strftime("%d-%m-%Y"); L.append(("customer.birth_date (format campur)",len(i),"dd-mm-YYYY vs YYYY-MM-DD"))
CU.loc[CU.index[5],"birth_date"]="2024-03-10"; CU.loc[CU.index[9],"birth_date"]="1890-01-01"; L.append(("customer.birth_date (tidak masuk akal)",2,"Usia 2 th & >100 th"))
i=CU.iloc[1:].sample(frac=.1,random_state=8).index; CU.loc[i,"visit_count"]=CU.loc[i,"total_visit_count"]+int(rng.integers(1,4)); L.append(("customer.visit_count > total_visit_count",len(i),"Inkonsistensi hitungan kunjungan"))
dupc=CU.iloc[1:].sample(3,random_state=11).copy(); dupc["id"]=range(int(CU.id.max())+1,int(CU.id.max())+4); dupc["name"]=dupc["name"].str.strip().str.title().str.replace("a","aa",n=1)
dupc[["total_visit_count","visit_count"]]=0; CU=pd.concat([CU,dupc],ignore_index=True); L.append(("customer (orang duplikat)",3,"Orang sama terdaftar 2x (nama typo, telepon sama) -> perlu deduplikasi/record linkage"))
CU.to_csv(D/"customer.csv", index=False)
lg = pd.read_csv(D/"_log_kotoran_disuntikkan.csv"); lg = lg[~lg.lokasi.str.startswith("customer.") & ~lg.lokasi.str.startswith("customer (")]
pd.concat([lg, pd.DataFrame(L, columns=lg.columns)]).to_csv(D/"_log_kotoran_disuntikkan.csv", index=False)
f = u2[u2.customer_id>1].groupby("customer_id").size()
print("member:", len(f), "| kunjungan/member median", f.median(), "max", f.max(), "| member 1x:", int((f==1).sum()))

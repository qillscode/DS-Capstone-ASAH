"""
Generator data sintetis Salon Muslimah Shafwah (skema mengikuti shafwah_be).
Sengaja dibuat 'kotor' (dirty) untuk latihan data wrangling.
Jalankan: python generate_shafwah_synthetic.py   (seed tetap -> hasil reproducible)
"""
import json, random
import numpy as np, pandas as pd
from pathlib import Path

SEED = 42
rng = np.random.default_rng(SEED); random.seed(SEED)
OUT = Path("shafwah_synthetic"); OUT.mkdir(exist_ok=True)

START, END = pd.Timestamp("2026-05-01"), pd.Timestamp("2026-10-31")   # 6 bulan
LEGACY_END = pd.Timestamp("2026-06-15")   # sebelum ini = digitalisasi buku lama (1 trx = 1 item, jam seragam, dummy customer)
log = []   # catatan 'kotoran' yang disuntikkan

# ---------------------------------------------------------------- MASTER: kategori
cat = pd.DataFrame([
 (1,"Perawatan Rambut","Layanan pemotongan, penataan, pencucian, perawatan intensif, dan pewarnaan rambut.",None),
 (2,"Perawatan Badan","Layanan pemijatan tubuh, relaksasi lulur, ratus, mandi uap, dan perawatan kuku.",None),
 (3,"Perawatan Facial Acne","Perawatan wajah khusus pencegahan serta penanganan jerawat, komedo, dan iritasi kulit.",None),
 (4,"Perawatan Facial Brightening & Anti Aging","Perawatan wajah pencerahan, peremajaan sel kulit, pengencangan, dan facial glow.","Free HF + PDT Light"),
 (5,"Paket Bundling Hemat Shafwah","Paket gabungan layanan (ASUMSI: id kategori paket)","Free Ice Tea / Hot Tea"),
 (14,"Transaksi Buku - Komisi 10%","Legacy",None),(15,"Transaksi Buku - Komisi 15%","Legacy",None),
 (16,"Transaksi Buku - Komisi 5%","Legacy",None),(17,"Transaksi Buku - Komisi 0%","Legacy",None),
 (18,"Transaksi Buku - Komisi 10% (B)","Legacy",None),(19,"Transaksi Buku - Komisi 15% (B)","Legacy",None),
], columns=["id","title","sub_title","notes"])

# ---------------------------------------------------------------- MASTER: treatment (dari katalog)
# (id, title, price_type, prices, category, komisi, bobot_populer)
T = [
(1,"Gunting rambut","Fixed",[20000],1,10,12),(2,"Gunting Blow Dry","Fixed",[25000],1,10,5),
(3,"Gunting Cuci Blow Dry","Fixed",[35000],1,10,6),(4,"Poni","Fixed",[15000],1,10,6),
(5,"Cuci Blow Dry","Fixed",[25000],1,10,14),(6,"Curly / Blow Tarik","Range",[50000,75000],1,10,2),
(7,"Catok + Vitamin","Option",[40000,55000,75000],1,10,3),(8,"Creambath Anak (2-7 tahun)","Option",[40000,50000],1,10,2),
(9,"Creambath A Plus Pijat Bahu Dada","Option",[60000,65000,70000],1,10,5),(10,"Creambath B","Option",[50000,55000],1,10,6),
(11,"Hair Spa A, Plus Pijat Bahu Dada","Option",[70000,75000,80000],1,10,3),(12,"Hair Spa B","Option",[65000,75000],1,10,4),
(13,"Hair Mask Natural Non Pijat","Option",[60000,65000,75000],1,10,2),(14,"Hair Mask Keratin/Matrix Non Pijat","Option",[100000,110000,125000],1,10,1.5),
(15,"Cat Rambut","Range",[90000,300000],1,10,1.5),(16,"Bleaching Rambut","Range",[150000,350000],1,10,.3),
(17,"Smoothing (Offer Tebal, Panjang + 100)","Range",[250000,500000],1,10,.8),(18,"Therapy Oxygen Rambut","Range",[150000,200000],1,10,.8),
(19,"Pijat Tangan","Fixed",[15000],2,10,4),(20,"Ratus V","Fixed",[40000],2,10,2),(21,"Kerik Badan","Fixed",[30000],2,10,2),
(22,"Lulur (Body Scrub)","Fixed",[85000],2,15,3),(23,"Masker Badan","Fixed",[80000],2,15,1.5),(24,"Full Body Massage","Fixed",[85000],2,15,3),
(25,"Bleaching Badan","Fixed",[100000],2,15,.5),(26,"Pedicure + Spa Kaki + Vitamin Kuku","Fixed",[80000],2,10,1.5),
(27,"Manicure + Massage Jari + Vitamin Kuku","Fixed",[60000],2,10,1.5),(28,"Paket Manicure + Pedicure + Vit","Fixed",[130000],2,10,1),
(29,"Body Steam/Sauna (+ Rempah 10k)","Fixed",[35000],2,10,1.5),(30,"Makeup Simple/Wisuda, Mulai dari","Fixed",[200000],2,0,.4),
(31,"Menyewakan Baju Kartinian, Mulai Dari","Fixed",[80000],2,0,.3),
(32,"Only Mask Acne","Fixed",[45000],3,5,1.5),(33,"Facial Acne, Tea Tree Oil","Fixed",[95000],3,5,2),
(34,"Facial Oxy Acne","Fixed",[125000],3,5,1.5),(35,"Facial Laser IPL Acne","Fixed",[150000],3,5,1),
(36,"Totok Aura Wajah","Fixed",[50000],4,10,2),(37,"Paket Masker + Totok Aura Wajah","Fixed",[65000],4,10,1.5),
(38,"Facial Whitening","Fixed",[95000],4,5,3),(39,"Facial Detox Glow","Fixed",[125000],4,5,2),(40,"Facial Oxy Glow","Fixed",[125000],4,5,2),
(41,"Facial Microdermabrasi","Fixed",[125000],4,5,1.5),(42,"Facial IPL Rejuve","Fixed",[150000],4,5,1),(43,"Facial RF/Lifting","Fixed",[150000],4,5,1),
(44,"Facial Dermapen + Soft Peel","Fixed",[185000],4,5,.8),(45,"Facial CC Glow","Fixed",[240000],4,5,.5),
(46,"Cuci","Fixed",[7000],1,10,10),(47,"Blow","Fixed",[8000],1,10,7),
]
# baris legacy 55-63 (ASUMSI: komisi per baris karena dokumen hanya menyebut 'Komisi X%')
LEG = [(55,"Transaksi Buku - Komisi 10%",14,10),(56,"Transaksi Buku - Komisi 10% (2)",14,10),(57,"Transaksi Buku - Komisi 15%",15,15),
       (58,"Transaksi Buku - Komisi 5%",16,5),(59,"Transaksi Buku - Komisi 5% (2)",16,5),(60,"Transaksi Buku - Komisi 0%",17,0),
       (61,"Transaksi Buku - Komisi 10% (3)",18,10),(62,"Transaksi Buku - Komisi 10% (4)",18,10),(63,"Transaksi Buku - Komisi 15% (2)",19,15)]
rows=[]
for i,t,pt,pr,c,k,w in T: rows.append((i,True,pt,json.dumps([float(x) for x in pr]),t,c,"PERCENTAGE",float(k)))
for i,t,c,k in LEG: rows.append((i,True,"Range","[]",t,c,"PERCENTAGE",float(k)))
treat = pd.DataFrame(rows,columns=["id","active","price_type","prices","title","category_id","staff_commission_type","staff_commission_value"])
Tinfo = {r[0]:dict(title=r[1],pt=r[2],pr=r[3],cat=r[4],k=r[5],w=r[6]) for r in T}
leg_by_k = {}
for i,t,c,k in LEG: leg_by_k.setdefault(k,[]).append(i)

pkg = pd.DataFrame([(2,True,150000.0,"Paket Shafwah 1",5),(3,True,185000.0,"Paket Shafwah 2",5),(4,True,190000.0,"Paket Shafwah 3",5),
                    (5,True,195000.0,"Paket Shafwah 4",5),(6,True,195000.0,"Paket Shafwah 5",5),(7,True,250000.0,"Paket Shafwah 6",5)],
                   columns=["id","active","price","title","category_id"])
PK = {2:[22,24],3:[10,36,38],4:[10,22,24],5:[12,20,38],6:[36,39,40],7:[10,20,22,38]}
pkg_items = pd.DataFrame([(p,t) for p,ts in PK.items() for t in ts],columns=["package_id","treatment_id"])

# ---------------------------------------------------------------- staff
staff = pd.DataFrame([
 (1,True,"Eli","081200000001","Stylist"),(2,True,"Ningsih","081200000002","Stylist"),(3,True,"Dhiza","081200000003","Stylist"),
 (4,True,"Prapti","081200000004","All"),(5,True,"Yuni","081200000005","Stylist"),
 (6,False,"Siti (dummy)","081200000006","Stylist"),(7,False,"Tika (dummy)","081200000007","Stylist")],
 columns=["id","active","name","phone_number","role"])
S_ID=[1,2,3,4,5,6,7]; S_W=np.array([.24,.22,.19,.13,.18,.02,.02])

# ---------------------------------------------------------------- customer (member sintetis)
FN=["Aisyah","Nur","Siti","Rina","Dewi","Fitri","Laila","Maya","Putri","Annisa","Sari","Rahma","Intan","Wulan","Yulia","Salsa","Nadia","Zahra","Khadijah","Amelia","Ratna","Lestari","Dina","Eka","Hana","Indah","Mega","Nabila","Rizka","Tia"]
LN=["Rahmawati","Handayani","Safitri","Lestari","Permata","Kusuma","Wulandari","Ananda","Pratiwi","Utami","Fauziah","Maharani","Oktaviani","Azzahra","Syahputri"]
AREA=["Bojonggede","Citayam","Cilebut","Kemang, Bogor","Pabuaran","Waringin Jaya","Susukan","Rawa Panjang"]
N_MEM=70
mem=[]
for i in range(N_MEM):
    name=f"{random.choice(FN)} {random.choice(LN)}"
    join=LEGACY_END+pd.Timedelta(days=int(rng.integers(0,(END-LEGACY_END).days-10)))
    bd = pd.Timestamp(year=int(rng.integers(1978,2010)),month=int(rng.integers(1,13)),day=int(rng.integers(1,28)))
    mem.append(dict(id=i+2,name=name,phone="08"+random.choice(["12","57","81","96","38"])+"".join(map(str,rng.integers(0,10,8))),
        address=random.choice(AREA)+" (dummy)",birth=bd,joined=join,loy=float(rng.lognormal(0,.9)),favcat=int(rng.choice([1,2,3,4],p=[.45,.2,.15,.2]))))
MEM=pd.DataFrame(mem)

# ---------------------------------------------------------------- transaksi
def pick_price(tid):
    t=Tinfo[tid]
    if t["pt"]=="Fixed": return float(t["pr"][0])
    if t["pt"]=="Option": return float(random.choices(t["pr"],weights=list(range(len(t["pr"]),0,-1)))[0])
    lo,hi=t["pr"]; v=lo+(hi-lo)*rng.beta(1.3,2.5); return float(int(round(v/5000.0)*5000))
tids=[t[0] for t in T]; tw=np.array([Tinfo[i]["w"] for i in tids],float); tw/=tw.sum()
def pick_treatment(favcat=None):
    w=tw.copy()
    if favcat is not None: w=w*np.array([3.0 if Tinfo[i]["cat"]==favcat else 1.0 for i in tids]); w/=w.sum()
    return int(rng.choice(tids,p=w))
BATCH_TIMES=["00:00:00","15:14:07","15:14:52","20:31:10"]
def rand_time():
    h=int(rng.choice(range(9,21),p=np.array([6,10,11,9,5,5,9,10,9,6,4,3])/87)); return f"{h:02d}:{int(rng.integers(0,60)):02d}:{int(rng.integers(0,60)):02d}"

tx,items=[],[]; tid=iid=0
days=pd.date_range(START,END)
for d in days:
    legacy = d<=LEGACY_END
    mi=(d.year-START.year)*12+d.month-START.month
    base=(22 if d.dayofweek>=5 else 15)*(1+.015*mi)
    n=int(rng.poisson(base))
    for _ in range(n):
        tid+=1; legacy_batch=legacy
        member=None
        if not legacy and rng.random()<min(.55,.25+.05*mi):
            pool=MEM[MEM.joined<=d]
            if len(pool): member=pool.sample(1,weights=pool.loy,random_state=int(rng.integers(1e9))).iloc[0]
        cid=int(member.id) if member is not None else 1
        emp=int(rng.choice(S_ID,p=S_W/S_W.sum()))
        if not legacy and emp in (6,7): emp=int(rng.choice([1,2,3,4,5]))
        nitems = 1 if legacy else int(rng.choice([1,2,3],p=[.9,.09,.01]))
        its=[]
        if (not legacy) and rng.random()<.04:
            p=int(rng.choice(list(PK))); its.append(("PACKAGE",None,p,float(pkg.set_index("id").loc[p,"price"]),emp))
        else:
            used=set()
            for _k in range(nitems):
                t=pick_treatment(int(member.favcat) if member is not None else None)
                while t in used: t=pick_treatment()
                used.add(t); price=pick_price(t); e=emp if rng.random()<.85 else int(rng.choice([1,2,3,4,5]))
                if legacy_batch:
                    k=Tinfo[t]["k"]; t=int(random.choice(leg_by_k[k]))
                its.append(("SINGLE",t,None,price,e))
        total=sum(i[3] for i in its)
        if legacy_batch:
            k=treat.set_index("id").loc[its[0][1],"staff_commission_value"]
            note=f"Input transaksi buku lama - komisi {int(k)}%"; hhmm=random.choice(BATCH_TIMES) if rng.random()<.9 else rand_time()
        else:
            note=random.choices([None,"Walk-in","Reservasi WA","Reservasi GMaps"],weights=[.78,.1,.08,.04])[0]; hhmm=rand_time()
        pay=random.choices(["CASH","QRIS","TRANSFER"],weights=[.6,.3,.1])[0]
        tx.append(dict(id=tid,actual_price=total,date=f"{d.date()} {hhmm}",notes=note,payment_method=pay,customer_id=cid,employee_id=emp,voucher_discount_amount=0.0))
        for ty,t,p,pr,e in its:
            iid+=1; items.append(dict(id=iid,price=pr,treatment_type=ty,treatment_id=t,treatment_package_id=p,transaction_id=tid,employee_id=e))
TX=pd.DataFrame(tx); IT=pd.DataFrame(items)

# ---------------------------------------------------------------- customer table (hitung dari TX bersih)
cnt=TX.groupby("customer_id").size(); last=TX.groupby("customer_id")["date"].max()
octv=TX[TX.date.str.startswith("2026-10")].groupby("customer_id").size()
cust=[dict(id=1,address="-",last_visit_date=last[1],name="Pelanggan Umum / Non Member",phone_number="-",total_visit_count=int(cnt[1]),visit_count=int(octv.get(1,0)),birth_date=None)]
for _,m in MEM.iterrows():
    cust.append(dict(id=int(m.id),address=m.address,last_visit_date=last.get(m.id,None),name=m["name"],phone_number=m.phone,
        total_visit_count=int(cnt.get(m.id,0)),visit_count=int(octv.get(m.id,0)),birth_date=str(m.birth.date())))
CU=pd.DataFrame(cust)

# =============================================================== INJEKSI KOTORAN
def note(name,n,desc): log.append((name,int(n),desc))

# --- customer_transaction
def sample_idx(df,frac): return df.sample(frac=frac,random_state=int(rng.integers(1e9))).index
i=sample_idx(TX,.15); TX.loc[i,"payment_method"]=TX.loc[i,"payment_method"].map(lambda s:random.choice([s.lower(),s.title(),s+" ",{"TRANSFER":"TF","QRIS":"Qris","CASH":"Tunai"}[s]]))
note("customer_transaction.payment_method",len(i),"Variasi penulisan: huruf kecil/Title/spasi/singkatan (cash, Qris, 'TRANSFER ', TF, Tunai)")
i=sample_idx(TX,.007); TX.loc[i,"actual_price"]=np.nan; note("customer_transaction.actual_price (missing)",len(i),"Nilai kosong -> bisa direkonstruksi dari SUM(item.price)")
i=sample_idx(TX,.004); TX.loc[i,"actual_price"]=TX.loc[i,"actual_price"]*10; note("customer_transaction.actual_price (outlier x10)",len(i),"Salah ketik nol berlebih")
i=sample_idx(TX,.001); TX.loc[i,"actual_price"]=-TX.loc[i,"actual_price"].abs(); note("customer_transaction.actual_price (negatif)",len(i),"Nilai negatif tidak valid")
i=sample_idx(TX,.02); TX.loc[i,"date"]=pd.to_datetime(TX.loc[i,"date"]).dt.strftime("%d/%m/%Y %H:%M"); note("customer_transaction.date (format campur)",len(i),"Format dd/mm/YYYY HH:MM bercampur dengan YYYY-MM-DD HH:MM:SS")
i=sample_idx(TX,.0012); TX.loc[i,"date"]=TX.loc[i,"date"].str.replace("2026","2025",n=1); note("customer_transaction.date (tahun salah)",len(i),"Tahun 2025 di luar periode data")
i=sample_idx(TX,.005); TX.loc[i,"employee_id"]=np.nan; note("customer_transaction.employee_id (missing)",len(i),"Stylist tidak tercatat (sesuai keluhan interview: nama terapis tidak lengkap) -> bisa diisi dari item")
i=sample_idx(TX,.001); TX.loc[i,"employee_id"]=99; note("customer_transaction.employee_id (orphan FK)",len(i),"employee_id=99 tidak ada di tabel staff")
i=sample_idx(TX[TX.notes.notna()],.05); TX.loc[i,"notes"]=TX.loc[i,"notes"].map(lambda s:"  "+s.upper()+" "); note("customer_transaction.notes",len(i),"Kapital semua + spasi berlebih")
TX["voucher_discount_amount"]=TX["voucher_discount_amount"].astype(float)
i=sample_idx(TX,.01); TX.loc[i,"voucher_discount_amount"]=np.nan; note("customer_transaction.voucher_discount_amount (null)",len(i),"Harusnya default 0 (tabel voucher kosong di DB)")
dup=TX.sample(frac=.008,random_state=7); TX=pd.concat([TX,dup]).sort_values("id",kind="stable").reset_index(drop=True); note("customer_transaction (duplikat baris persis)",len(dup),"Baris identik (id sama) akibat ekspor ganda")

# --- customer_transaction_item
i=sample_idx(IT,.004); IT.loc[i,"price"]=np.nan; note("customer_transaction_item.price (missing)",len(i),"Harga kosong -> bisa diisi dari katalog / actual_price")
i=sample_idx(IT,.003); IT.loc[i,"price"]=0.0; note("customer_transaction_item.price (nol)",len(i),"Harga 0 tidak wajar")
i=sample_idx(IT,.02); IT.loc[i,"treatment_type"]=IT.loc[i,"treatment_type"].str.lower(); note("customer_transaction_item.treatment_type (case)",len(i),"'single'/'package' huruf kecil")
i=sample_idx(IT,.008); IT.loc[i,"treatment_type"]=np.nan; note("customer_transaction_item.treatment_type (null)",len(i),"Tipe kosong -> inferensi dari treatment_id/package_id")
i=sample_idx(IT[IT.treatment_id.notna()],.003); IT.loc[i,"treatment_id"]=random.choice([48,49,50,51,52,53,54]); note("customer_transaction_item.treatment_id (orphan FK)",len(i),"id 48-54 tidak ada di master treatment")
i=sample_idx(IT,.001); IT.loc[i,"employee_id"]=np.nan; note("customer_transaction_item.employee_id (null)",len(i),"Stylist item kosong")
dup=IT.sample(frac=.006,random_state=9); IT=pd.concat([IT,dup]).sort_values("id",kind="stable").reset_index(drop=True); note("customer_transaction_item (duplikat baris persis)",len(dup),"Baris identik")

# --- customer
def ph(p):
    if p=="-": return p
    return random.choice([p,"+62"+p[1:],"62"+p[1:],p[:4]+"-"+p[4:8]+"-"+p[8:]," "+p])
CU.loc[1:,"phone_number"]=CU.loc[1:,"phone_number"].map(ph); note("customer.phone_number",len(CU)-1,"Format campur: 08xx, +62, 62, dengan strip, spasi awal")
i=CU.sample(frac=.12,random_state=3).index; CU.loc[i,"name"]=CU.loc[i,"name"].map(lambda s:random.choice([s.upper(),s.lower(),"  "+s+"  "])); note("customer.name",len(i),"Kapitalisasi/spasi tidak konsisten")
i=CU.iloc[1:].sample(frac=.3,random_state=5).index; CU.loc[i,"birth_date"]=None; note("customer.birth_date (missing)",len(i),"Tanggal lahir kosong (promo ultah tak bisa diterapkan)")
i=CU.iloc[1:].dropna(subset=["birth_date"]).sample(frac=.15,random_state=6).index; CU.loc[i,"birth_date"]=pd.to_datetime(CU.loc[i,"birth_date"]).dt.strftime("%d-%m-%Y"); note("customer.birth_date (format campur)",len(i),"dd-mm-YYYY vs YYYY-MM-DD")
CU.loc[CU.index[5],"birth_date"]="2024-03-10"; CU.loc[CU.index[9],"birth_date"]="1890-01-01"; note("customer.birth_date (tidak masuk akal)",2,"Usia 2 th & >100 th")
i=CU.iloc[1:].sample(frac=.1,random_state=8).index; CU.loc[i,"visit_count"]=CU.loc[i,"total_visit_count"]+int(rng.integers(1,4)); note("customer.visit_count > total_visit_count",len(i),"Inkonsistensi hitungan kunjungan")
dupc=CU.iloc[1:].sample(3,random_state=11).copy(); dupc["id"]=range(int(CU.id.max())+1,int(CU.id.max())+4); dupc["name"]=dupc["name"].str.strip().str.title().str.replace("a","aa",n=1)
dupc[["total_visit_count","visit_count"]]=0; CU=pd.concat([CU,dupc],ignore_index=True); note("customer (orang duplikat)",3,"Orang sama terdaftar 2x (nama typo, telepon sama) -> perlu deduplikasi/record linkage")

# --- staff
i=staff.sample(3,random_state=1).index; staff["active"]=staff["active"].astype(object); staff.loc[i,"active"]=["t","1","TRUE"]; note("staff.active",3,"Boolean campur: True/'t'/'1'/'TRUE'")

# ---------------------------------------------------------------- simpan
cat.to_csv(OUT/"treatment_category.csv",index=False); treat.assign(title=treat.title.where(treat.id%7!=0,treat.title+" ")).to_csv(OUT/"treatment.csv",index=False)
pkg.to_csv(OUT/"treatment_package.csv",index=False); pkg_items.to_csv(OUT/"treatment_package_items.csv",index=False)
staff.to_csv(OUT/"staff.csv",index=False); CU.to_csv(OUT/"customer.csv",index=False)
TX.to_csv(OUT/"customer_transaction.csv",index=False); IT.to_csv(OUT/"customer_transaction_item.csv",index=False)
pd.DataFrame(log,columns=["lokasi","jumlah_baris","keterangan"]).to_csv(OUT/"_log_kotoran_disuntikkan.csv",index=False)
print("tx",len(TX),"items",len(IT),"cust",len(CU))

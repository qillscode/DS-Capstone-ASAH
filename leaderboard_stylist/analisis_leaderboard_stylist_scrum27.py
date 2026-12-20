#!/usr/bin/env python3
"""
Pengembangan Metrik Leaderboard Produktivitas & Kinerja Stylist
Proyek Capstone Asah 2026 — Tim A26-CS082 — Sistem POS Salon Muslimah Shafwah
Tiket Jira: SCRUM-27 (Epic SCRUM-10 | Handover ke Backend SCRUM-16, Frontend SCRUM-30 & AE INS-05)

Keselarasan Lintas Tiket & Aturan UMKM (Ibu Suprapti):
1. Membaca `transaksi_dengan_komisi.csv` (SCRUM-19 v2.0 Final, 3.533 item, 0 NaN) dan
   merekonsiliasi 100% terhadap `rekap_simulasi_komisi_stylist.csv` (SCRUM-19) & `SCRUM-25`/`SCRUM-26`.
2. Mematuhi aturan `KI05-004` (`SCRUM-21` `kb_internal.json`): stylist dummy (`Tika (dummy)`,
   `Siti (dummy)`) dikecualikan dari papan peringkat dan dilaporkan transparan di `meta`.
3. Mematuhi aturan `INS-05` (`SCRUM-21` `aturan_insight.json`): deteksi ketimpangan beban kerja
   stylist (deviasi >= 25% dari rata-rata tim) mendukung mode `include_owner=True` (5 stylist)
   dan `include_owner=False` (4 kapster reguler, memisahkan peran Ibu Prapti sebagai pemilik salon).
4. Terhubung langsung dengan komponen payroll (`SCRUM-48` & `staff_payroll_setting`):
   - `hari_kerja_aktif` (baseline otomatis `work_days` sebelum koreksi fingerprint)
   - `hari_jumat_aktif` (dasar evaluasi `friday_bonus_enabled`)
   - `progres_target_omzet_persen` (evaluasi terhadap `staff_payroll_setting.target_revenue`)
   - `total_komisi_rp` (100% identik engine Hybrid `SCRUM-19`)
5. Menghasilkan 4 file CSV siap visualisasi + menjalankan Assertion Test Suite 100% PASS.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent
HUNDRED = Decimal("100")

OUT_LEADERBOARD_AKTIF_CSV = BASE_DIR / "leaderboard_stylist_menu_aktif.csv"
OUT_LEADERBOARD_BULANAN_CSV = BASE_DIR / "leaderboard_stylist_bulanan.csv"
OUT_SPESIALISASI_KATEGORI_CSV = BASE_DIR / "spesialisasi_kategori_stylist.csv"
OUT_EVALUASI_BEBAN_INS05_CSV = BASE_DIR / "evaluasi_beban_stylist_ins05.csv"

# Profil peran berdasarkan kamus data (`staff`) & konteks UMKM (Ibu Suprapti = Prapti)
OWNER_STYLIST_NAMES = {"Prapti"}
DUMMY_STYLIST_NAMES = {"Tika (dummy)", "Siti (dummy)"}

# Ambang resmi INS-05 dari `SCRUM-21/aturan_insight.json`
INS05_DEVIATION_THRESHOLD_PCT = Decimal("25.00")
INS05_MIN_ACTIVE_STYLISTS = 3

# Contoh baseline simulasi target omzet bulanan (untuk demonstrasi metrik payroll SCRUM-48;
# di produksi WAJIB dibaca dinamis dari `staff_payroll_setting.target_revenue` per staff_id!)
SIMULATION_MONTHLY_TARGET_RP = 7_500_000


def _resolve_input(filename: str, fallback_rel: str) -> Path:
    local = BASE_DIR / filename
    if local.exists():
        return local
    fallback = (BASE_DIR / fallback_rel).resolve()
    if fallback.exists():
        return fallback
    raise FileNotFoundError(f"File input tidak ditemukan: {filename}")


def round_half_up(value: Decimal | int | float | str) -> int:
    dec = value if isinstance(value, Decimal) else Decimal(str(value))
    return int(dec.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def round_dec(value: Decimal | int | float | str, places: str = "0.01") -> Decimal:
    dec = value if isinstance(value, Decimal) else Decimal(str(value))
    return dec.quantize(Decimal(places), rounding=ROUND_HALF_UP)


def round_pct(numerator: int | Decimal, denominator: int | Decimal) -> Decimal:
    den = Decimal(denominator)
    if den == 0:
        return Decimal("0.00")
    return (Decimal(numerator) / den * HUNDRED).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def largest_remainder_pcts(values: list[int], decimals: int = 2) -> list[Decimal]:
    total = sum(values)
    scale = Decimal(10) ** decimals
    q = Decimal(1) / scale
    if total == 0:
        return [Decimal("0").quantize(q) for _ in values]
    total_units = int(HUNDRED * scale)
    exact = [Decimal(v) * Decimal(total_units) / Decimal(total) for v in values]
    floors = [int(x) for x in exact]
    remainders = [exact[i] - floors[i] for i in range(len(values))]
    deficit = total_units - sum(floors)
    order = sorted(range(len(values)), key=lambda i: (-remainders[i], -values[i], i))
    for i in order[:deficit]:
        floors[i] += 1
    return [(Decimal(u) / scale).quantize(q) for u in floors]


def load_transactions(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            rows.append(
                {
                    "item_id": r["item_id"],
                    "transaction_id": r["transaction_id"],
                    "tanggal": date.fromisoformat(r["tanggal"]),
                    "bulan": r["bulan"],
                    "hari": r["hari"],
                    "is_weekend": r["is_weekend"] == "True",
                    "is_legacy_batch": r["is_legacy_batch"] == "True",
                    "customer_id": r["customer_id"],
                    "employee_id": int(r["employee_id_item"]),
                    "stylist": r["stylist"].strip(),
                    "treatment_type": r["treatment_type"].strip().upper(),
                    "kategori_layanan": r["kategori_layanan"].strip(),
                    "price_rp": int(Decimal(r["price"])),
                    "komisi_rp": int(Decimal(r["komisi_rp"])),
                    "treatment_tidak_dikenal": r["treatment_tidak_dikenal"] == "True",
                }
            )
    return rows


# =============================================================================
# 1. LEADERBOARD PRODUKTIVITAS & KINERJA STYLIST (PERIODE MENU AKTIF / KUSTOM)
# =============================================================================
def build_stylist_leaderboard(
    rows: list[dict[str, Any]],
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    exclude_legacy: bool = True,
    exclude_dummy: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    scoped = [
        r
        for r in rows
        if (start_date is None or r["tanggal"] >= start_date)
        and (end_date is None or r["tanggal"] <= end_date)
        and (not exclude_legacy or not r["is_legacy_batch"])
    ]

    excluded_dummy_rows = [r for r in scoped if r["stylist"] in DUMMY_STYLIST_NAMES]
    active_rows = [r for r in scoped if (not exclude_dummy or r["stylist"] not in DUMMY_STYLIST_NAMES)]

    # Identifikasi transaksi multi-stylist (1 struk dikerjakan >1 stylist, RULE-05B)
    trx_stylists: dict[str, set[str]] = defaultdict(set)
    for r in active_rows:
        trx_stylists[r["transaction_id"]].add(r["stylist"])
    multi_stylist_trx_ids = {tid for tid, sset in trx_stylists.items() if len(sset) > 1}

    agg: dict[str, dict[str, Any]] = {}
    for r in active_rows:
        name = r["stylist"]
        if name not in agg:
            agg[name] = {
                "employee_id": r["employee_id"],
                "trx_ids": set(),
                "multi_trx_ids": set(),
                "member_ids": set(),
                "days": set(),
                "fridays": set(),
                "weekends": set(),
                "total_item": 0,
                "item_single": 0,
                "item_paket": 0,
                "item_legacy": 0,
                "item_unknown_hold": 0,
                "omzet_rp": 0,
                "komisi_rp": 0,
                "omzet_paket_rp": 0,
                "cat_rev": defaultdict(int),
            }
        st = agg[name]
        st["trx_ids"].add(r["transaction_id"])
        if r["transaction_id"] in multi_stylist_trx_ids:
            st["multi_trx_ids"].add(r["transaction_id"])
        if r["customer_id"] != "1":
            st["member_ids"].add(r["customer_id"])
        st["days"].add(r["tanggal"])
        if r["hari"] == "Friday":
            st["fridays"].add(r["tanggal"])
        if r["is_weekend"]:
            st["weekends"].add(r["tanggal"])

        st["total_item"] += 1
        st["omzet_rp"] += r["price_rp"]
        st["komisi_rp"] += r["komisi_rp"]

        if r["treatment_tidak_dikenal"]:
            st["item_unknown_hold"] += 1
        elif r["is_legacy_batch"]:
            st["item_legacy"] += 1
        elif r["treatment_type"] == "PACKAGE":
            st["item_paket"] += 1
            st["omzet_paket_rp"] += r["price_rp"]
        else:
            st["item_single"] += 1

        if not r["is_legacy_batch"] and not r["treatment_tidak_dikenal"]:
            st["cat_rev"][r["kategori_layanan"]] += r["price_rp"]

    # Sort deterministik berdasarkan omzet DESC, item DESC, nama ASC
    by_rev = sorted(agg.items(), key=lambda x: (-x[1]["omzet_rp"], -x[1]["total_item"], x[0]))
    by_item = sorted(agg.items(), key=lambda x: (-x[1]["total_item"], -x[1]["omzet_rp"], x[0]))
    by_daily = sorted(
        agg.items(),
        key=lambda x: (
            -(Decimal(x[1]["omzet_rp"]) / Decimal(len(x[1]["days"])) if x[1]["days"] else Decimal(0)),
            -x[1]["omzet_rp"],
            x[0],
        ),
    )

    rank_item_map = {k: i for i, (k, _) in enumerate(by_item, 1)}
    rank_daily_map = {k: i for i, (k, _) in enumerate(by_daily, 1)}

    omzet_list = [v["omzet_rp"] for _, v in by_rev]
    item_list = [v["total_item"] for _, v in by_rev]
    omzet_shares = largest_remainder_pcts(omzet_list, decimals=2)
    item_shares = largest_remainder_pcts(item_list, decimals=2)

    n_all = len(by_rev)
    avg_omzet_all = Decimal(sum(omzet_list)) / Decimal(n_all) if n_all else Decimal(0)
    non_owner_vals = [v["omzet_rp"] for k, v in by_rev if k not in OWNER_STYLIST_NAMES]
    avg_omzet_non_owner = (
        Decimal(sum(non_owner_vals)) / Decimal(len(non_owner_vals)) if non_owner_vals else Decimal(0)
    )

    results: list[dict[str, Any]] = []
    for idx, ((name, st), omz_pct, itm_pct) in enumerate(zip(by_rev, omzet_shares, item_shares), 1):
        is_owner = name in OWNER_STYLIST_NAMES
        wd = len(st["days"])
        omz = st["omzet_rp"]
        kom = st["komisi_rp"]
        itm = st["total_item"]

        omz_per_day = round_half_up(Decimal(omz) / Decimal(wd)) if wd else 0
        itm_per_day = str(round_dec(Decimal(itm) / Decimal(wd), "0.01")) if wd else "0.00"
        avg_item_val = round_half_up(Decimal(omz) / Decimal(itm)) if itm else 0

        dev_all = (
            round_dec((Decimal(omz) - avg_omzet_all) / avg_omzet_all * HUNDRED, "0.01")
            if avg_omzet_all > 0
            else Decimal("0.00")
        )
        dev_non_owner = (
            round_dec((Decimal(omz) - avg_omzet_non_owner) / avg_omzet_non_owner * HUNDRED, "0.01")
            if avg_omzet_non_owner > 0
            else Decimal("0.00")
        )

        # Status keseimbangan beban kerja (INS-05)
        if is_owner:
            ins05_status = "OWNER_EXEMPT"
        elif abs(dev_non_owner) >= INS05_DEVIATION_THRESHOLD_PCT:
            ins05_status = "ALERT_OVERLOAD" if dev_non_owner > 0 else "ALERT_UNDERLOAD"
        else:
            ins05_status = "BALANCED"

        top_cat = max(st["cat_rev"].items(), key=lambda x: x[1])[0] if st["cat_rev"] else "-"

        results.append(
            {
                "rank_by_omzet": idx,
                "rank_by_treatment": rank_item_map[name],
                "rank_by_produktivitas_harian": rank_daily_map[name],
                "employee_id": st["employee_id"],
                "stylist": name,
                "peran_operasional": "Owner / All" if is_owner else "Stylist",
                "is_owner_stylist": is_owner,
                "total_omzet_rp": omz,
                "porsi_omzet_tim_persen": str(omz_pct),
                "total_komisi_rp": kom,
                "pendapatan_salon_setelah_komisi_rp": omz - kom,
                "tarif_komisi_efektif_persen": str(round_pct(kom, omz)),
                "total_treatment_item": itm,
                "porsi_treatment_tim_persen": str(itm_pct),
                "item_single_aktif": st["item_single"],
                "item_paket": st["item_paket"],
                "item_legacy": st["item_legacy"],
                "item_unknown_hold": st["item_unknown_hold"],
                "rasio_upsell_paket_persen": str(round_pct(st["item_paket"], itm)),
                "jumlah_transaksi_terlibat": len(st["trx_ids"]),
                "transaksi_multi_stylist": len(st["multi_trx_ids"]),
                "jumlah_member_unik_dilayani": len(st["member_ids"]),
                "hari_kerja_aktif": wd,
                "hari_jumat_aktif": len(st["fridays"]),
                "hari_weekend_aktif": len(st["weekends"]),
                "omzet_per_hari_kerja_rp": omz_per_day,
                "treatment_per_hari_kerja": itm_per_day,
                "rata_rata_nilai_treatment_rp": avg_item_val,
                "kategori_unggulan": top_cat,
                "deviasi_tim_5_orang_persen": str(dev_all),
                "deviasi_kapster_reguler_persen": str(dev_non_owner),
                "status_keseimbangan_ins05": ins05_status,
            }
        )

    meta = {
        "exclude_legacy": exclude_legacy,
        "exclude_dummy": exclude_dummy,
        "total_active_stylists": len(results),
        "total_omzet_active_stylists_rp": sum(omzet_list),
        "total_komisi_active_stylists_rp": sum(r["total_komisi_rp"] for r in results),
        "total_items_active_stylists": sum(item_list),
        "total_unique_salon_trx": len({r["transaction_id"] for r in active_rows}),
        "total_multi_stylist_trx": len(multi_stylist_trx_ids),
        "excluded_dummy_items": len(excluded_dummy_rows),
        "excluded_dummy_omzet_rp": sum(r["price_rp"] for r in excluded_dummy_rows),
        "avg_omzet_all_5_rp": round_half_up(avg_omzet_all),
        "avg_omzet_reguler_4_rp": round_half_up(avg_omzet_non_owner),
    }
    return results, meta


# =============================================================================
# 2. TREN BULANAN PER STYLIST + EVALUASI PAYROLL TARGET & INS-05 PER BULAN
# =============================================================================
def build_monthly_stylist_performance(
    rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Menghasilkan:
    - Tabel bulanan per stylist (Mei–Okt 2026, mengecualikan dummy), lengkap dengan
      `hari_kerja_aktif` (`work_days`), `hari_jumat_aktif`, growth MoM %, rank bulanan,
      serta simulasi progres terhadap `target_revenue` (`SCRUM-48`).
    - Tabel evaluasi ketimpangan beban kerja `INS-05` per bulan (membandingkan
      mode `semua_5_stylist` vs `kapster_reguler_4_orang`).
    """
    non_dummy = [r for r in rows if r["stylist"] not in DUMMY_STYLIST_NAMES]
    months = sorted({r["bulan"] for r in non_dummy})
    stylists = sorted({r["stylist"] for r in non_dummy})

    by_m_s: dict[tuple[str, str], dict[str, Any]] = {}
    for ym in months:
        for s in stylists:
            by_m_s[(ym, s)] = {
                "omzet": 0, "komisi": 0, "items": 0, "pkg": 0,
                "trx": set(), "days": set(), "fridays": set(), "has_legacy": False,
            }

    for r in non_dummy:
        cell = by_m_s[(r["bulan"], r["stylist"])]
        cell["omzet"] += r["price_rp"]
        cell["komisi"] += r["komisi_rp"]
        cell["items"] += 1
        if r["treatment_type"] == "PACKAGE":
            cell["pkg"] += 1
        cell["trx"].add(r["transaction_id"])
        cell["days"].add(r["tanggal"])
        if r["hari"] == "Friday":
            cell["fridays"].add(r["tanggal"])
        if r["is_legacy_batch"]:
            cell["has_legacy"] = True

    monthly_out: list[dict[str, Any]] = []
    ins05_out: list[dict[str, Any]] = []
    prev_omzet: dict[str, int] = {}

    for ym in months:
        m_items = [(s, by_m_s[(ym, s)]) for s in stylists]
        m_sorted = sorted(m_items, key=lambda x: (-x[1]["omzet"], -x[1]["items"], x[0]))
        omz_vals = [v["omzet"] for _, v in m_sorted]
        shares = largest_remainder_pcts(omz_vals, decimals=2)

        avg_5 = Decimal(sum(omz_vals)) / Decimal(len(omz_vals))
        reg_vals = [v["omzet"] for s, v in m_sorted if s not in OWNER_STYLIST_NAMES]
        avg_4 = Decimal(sum(reg_vals)) / Decimal(len(reg_vals))

        for rank, ((s, c), share_pct) in enumerate(zip(m_sorted, shares), 1):
            is_owner = s in OWNER_STYLIST_NAMES
            wd = len(c["days"])
            omz = c["omzet"]
            prev = prev_omzet.get(s)
            mom = (
                str(round_dec((Decimal(omz - prev) / Decimal(prev)) * HUNDRED, "0.01"))
                if prev and prev > 0
                else ""
            )
            dev5 = round_dec((Decimal(omz) - avg_5) / avg_5 * HUNDRED, "0.01")
            dev4 = round_dec((Decimal(omz) - avg_4) / avg_4 * HUNDRED, "0.01")
            target_pct = round_pct(omz, SIMULATION_MONTHLY_TARGET_RP)

            monthly_out.append(
                {
                    "bulan": ym,
                    "rank_bulanan": rank,
                    "stylist": s,
                    "is_owner_stylist": is_owner,
                    "total_omzet_rp": omz,
                    "porsi_omzet_bulan_persen": str(share_pct),
                    "total_komisi_rp": c["komisi"],
                    "total_treatment_item": c["items"],
                    "item_paket": c["pkg"],
                    "jumlah_transaksi_terlibat": len(c["trx"]),
                    "hari_kerja_aktif": wd,
                    "hari_jumat_aktif": len(c["fridays"]),
                    "omzet_per_hari_kerja_rp": round_half_up(Decimal(omz) / Decimal(wd)) if wd else 0,
                    "growth_mom_persen": mom,
                    "deviasi_5_stylist_persen": str(dev5),
                    "deviasi_4_kapster_reguler_persen": str(dev4),
                    "simulasi_progres_target_7_5jt_persen": str(target_pct),
                    "mengandung_data_legacy": c["has_legacy"],
                }
            )

            # Evaluasi INS-05 untuk setiap stylist di bulan ini
            ins05_out.append(
                {
                    "bulan": ym,
                    "stylist": s,
                    "peran": "Owner / All" if is_owner else "Stylist Reguler",
                    "omzet_rp": omz,
                    "rata_rata_5_stylist_rp": round_half_up(avg_5),
                    "deviasi_mode_5_stylist_persen": str(dev5),
                    "trigger_ins05_mode_5": abs(dev5) >= INS05_DEVIATION_THRESHOLD_PCT,
                    "rata_rata_4_reguler_rp": round_half_up(avg_4),
                    "deviasi_mode_4_reguler_persen": "" if is_owner else str(dev4),
                    "trigger_ins05_mode_4_reguler": False if is_owner else (abs(dev4) >= INS05_DEVIATION_THRESHOLD_PCT),
                    "rekomendasi_insight": (
                        "Pengecualian peran pemilik (konfirmasi owner) agar tidak memicu false alarm INS-05"
                        if is_owner and abs(dev5) >= INS05_DEVIATION_THRESHOLD_PCT
                        else ("Tinjau jadwal/pembagian pelanggan (deviasi >= 25%)" if (not is_owner and abs(dev4) >= INS05_DEVIATION_THRESHOLD_PCT) else "Beban kerja seimbang (dalam batas ±25%)")
                    ),
                }
            )
            prev_omzet[s] = omz

    return monthly_out, ins05_out


# =============================================================================
# 3. SPESIALISASI KATEGORI PER STYLIST (MENU AKTIF TERPETAKAN)
# =============================================================================
def build_stylist_category_matrix(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    active_known = [
        r
        for r in rows
        if not r["is_legacy_batch"]
        and not r["treatment_tidak_dikenal"]
        and r["stylist"] not in DUMMY_STYLIST_NAMES
    ]
    stylists = ["Ningsih", "Eli", "Yuni", "Dhiza", "Prapti"]
    cats = [
        "Perawatan Rambut",
        "Perawatan Facial Brightening & Anti Aging",
        "Perawatan Badan",
        "PAKET",
        "Perawatan Facial Acne",
    ]

    agg = defaultdict(lambda: {"qty": 0, "omzet": 0, "komisi": 0})
    st_tot = defaultdict(int)
    cat_tot = defaultdict(int)
    for r in active_known:
        k = (r["stylist"], r["kategori_layanan"])
        agg[k]["qty"] += 1
        agg[k]["omzet"] += r["price_rp"]
        agg[k]["komisi"] += r["komisi_rp"]
        st_tot[r["stylist"]] += r["price_rp"]
        cat_tot[r["kategori_layanan"]] += r["price_rp"]

    out: list[dict[str, Any]] = []
    for s in stylists:
        cat_omz = [agg[(s, c)]["omzet"] for c in cats]
        pcts = largest_remainder_pcts(cat_omz, decimals=2)
        for c, pct in zip(cats, pcts):
            v = agg[(s, c)]
            out.append(
                {
                    "stylist": s,
                    "kategori_layanan": c,
                    "jumlah_item": v["qty"],
                    "omzet_rp": v["omzet"],
                    "komisi_rp": v["komisi"],
                    "porsi_dalam_stylist_persen": str(pct),
                    "porsi_dalam_kategori_persen": str(round_pct(v["omzet"], cat_tot[c])),
                }
            )
    return out


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    assert rows, f"Tidak ada baris untuk ditulis ke {path.name}"
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_all() -> None:
    tx_path = _resolve_input("transaksi_dengan_komisi.csv", "../jira_refs/scrum19/transaksi_dengan_komisi.csv")
    ref_s19_path = _resolve_input("rekap_simulasi_komisi_stylist.csv", "../jira_refs/scrum19/rekap_simulasi_komisi_stylist.csv")

    tx_rows = load_transactions(tx_path)
    assert len(tx_rows) == 3533

    # 1. Generate 4 output CSV
    lb_active, meta_active = build_stylist_leaderboard(tx_rows, exclude_legacy=True, exclude_dummy=True)
    lb_all, meta_all = build_stylist_leaderboard(tx_rows, exclude_legacy=False, exclude_dummy=True)
    monthly_perf, ins05_eval = build_monthly_stylist_performance(tx_rows)
    cat_matrix = build_stylist_category_matrix(tx_rows)

    write_csv(OUT_LEADERBOARD_AKTIF_CSV, lb_active)
    write_csv(OUT_LEADERBOARD_BULANAN_CSV, monthly_perf)
    write_csv(OUT_SPESIALISASI_KATEGORI_CSV, cat_matrix)
    write_csv(OUT_EVALUASI_BEBAN_INS05_CSV, ins05_eval)

    # =========================================================================
    # ASSERTION TEST SUITE (WAJIB LULUS 100%)
    # =========================================================================

    # Test 1: Rekonsiliasi 100% dengan `rekap_simulasi_komisi_stylist.csv` (SCRUM-19)
    with ref_s19_path.open("r", encoding="utf-8-sig", newline="") as f:
        ref_s19 = {r["stylist"]: r for r in csv.DictReader(f)}

    assert len(lb_active) == 5
    for row in lb_active:
        ref = ref_s19[row["stylist"]]
        assert row["total_omzet_rp"] == int(ref["omzet_menu_aktif_rp"]), f"Mismatch active omzet {row['stylist']}"
        assert row["total_komisi_rp"] == int(ref["komisi_menu_aktif_rp"]), f"Mismatch active komisi {row['stylist']}"
        assert row["jumlah_transaksi_terlibat"] == int(ref["jumlah_transaksi_aktif"])

    for row in lb_all:
        ref = ref_s19[row["stylist"]]
        assert row["total_omzet_rp"] == int(ref["total_omzet_rp"])
        assert row["total_komisi_rp"] == int(ref["total_komisi_rp"])
        assert row["total_treatment_item"] == int(ref["total_item"])

    # Test 2: Rekonsiliasi Grand Total Menu Aktif & Historis Penuh (0 Rupiah Selisih vs SCRUM-25/26)
    assert meta_active["total_omzet_active_stylists_rp"] == 161149000
    assert meta_active["total_komisi_active_stylists_rp"] == 14410039
    assert meta_active["total_items_active_stylists"] == 2739
    assert meta_active["excluded_dummy_items"] == 0

    assert meta_all["total_omzet_active_stylists_rp"] + meta_all["excluded_dummy_omzet_rp"] == 202487000
    assert meta_all["excluded_dummy_items"] == 28
    assert meta_all["excluded_dummy_omzet_rp"] == 1255000

    # Test 3: Sum Persentase Tim == 100.00% (Largest Remainder)
    assert sum(Decimal(r["porsi_omzet_tim_persen"]) for r in lb_active) == Decimal("100.00")
    assert sum(Decimal(r["porsi_treatment_tim_persen"]) for r in lb_active) == Decimal("100.00")

    # Test 4: Rekonsiliasi Bulanan (Sum 6 bulan == total 5 stylist aktif = 201.232.000)
    assert len(monthly_perf) == 30  # 6 bulan x 5 stylist aktif
    assert sum(r["total_omzet_rp"] for r in monthly_perf) == 201232000
    assert sum(r["total_komisi_rp"] for r in monthly_perf) == 17907339  # 18.018.089 - 68.050 - 42.700

    # Test 5: Rekonsiliasi Matriks Spesialisasi Kategori (== 160.812.000 menu aktif terpetakan)
    assert len(cat_matrix) == 25  # 5 stylist x 5 kategori
    assert sum(r["omzet_rp"] for r in cat_matrix) == 160812000
    assert sum(r["jumlah_item"] for r in cat_matrix) == 2733
    for s in ["Ningsih", "Eli", "Yuni", "Dhiza", "Prapti"]:
        s_pct = sum(Decimal(r["porsi_dalam_stylist_persen"]) for r in cat_matrix if r["stylist"] == s)
        assert s_pct == Decimal("100.00"), f"{s}: cat pct sum={s_pct}"

    # Test 6: Validasi INS-05 (5 trigger di mode 5 termasuk 4 false alarm karena peran owner,
    # vs hanya 1 trigger nyata di mode 4 kapster reguler pada bulan transisi 2026-06 Ningsih;
    # 0 trigger pada seluruh bulan menu aktif penuh Jul–Okt 2026!)
    triggers_mode5 = [r for r in ins05_eval if r["trigger_ins05_mode_5"]]
    triggers_mode4 = [r for r in ins05_eval if r["trigger_ins05_mode_4_reguler"]]
    assert len(triggers_mode5) == 5, f"Expected 5 triggers in mode 5, got {len(triggers_mode5)}"
    assert len(triggers_mode4) == 1, f"Expected 1 trigger in mode 4, got {len(triggers_mode4)}"
    assert triggers_mode4[0]["bulan"] == "2026-06" and triggers_mode4[0]["stylist"] == "Ningsih"
    full_active_triggers = [r for r in triggers_mode4 if r["bulan"] >= "2026-07"]
    assert len(full_active_triggers) == 0

    # Test 7: Empty range safety (tidak crash / division-by-zero)
    empty_lb, empty_meta = build_stylist_leaderboard(
        tx_rows, start_date=date(2026, 11, 1), end_date=date(2026, 11, 5), exclude_legacy=True
    )
    assert empty_lb == [] and empty_meta["total_omzet_active_stylists_rp"] == 0

    # =========================================================================
    # CETAK RINGKASAN KE STDOUT
    # =========================================================================
    print("=" * 96)
    print("SEMUA ASSERTION TEST LULUS 100% — SCRUM-27 LEADERBOARD PRODUKTIVITAS & KINERJA STYLIST")
    print("=" * 96)

    print("\n[1] LEADERBOARD MENU AKTIF (16 Jun – 31 Okt 2026, 5 Stylist Aktif)")
    print(
        f"{'#Omz':>4} {'#Itm':>4} {'#Day':>4} {'Stylist':<10} {'Peran':<11} {'Omzet (Rp)':>11} {'Share%':>7} "
        f"{'Komisi (Rp)':>10} {'Item':>5} {'Pkg':>4} {'Hari':>4} {'Jum':>3} {'Rp/Hari':>9} {'Dev4%':>7} {'INS-05'}"
    )
    for r in lb_active:
        print(
            f"{r['rank_by_omzet']:>4} {r['rank_by_treatment']:>4} {r['rank_by_produktivitas_harian']:>4} "
            f"{r['stylist']:<10} {r['peran_operasional']:<11} {r['total_omzet_rp']:>11,} "
            f"{r['porsi_omzet_tim_persen']:>6}% {r['total_komisi_rp']:>10,} {r['total_treatment_item']:>5} "
            f"{r['item_paket']:>4} {r['hari_kerja_aktif']:>4} {r['hari_jumat_aktif']:>3} "
            f"{r['omzet_per_hari_kerja_rp']:>9,} {r['deviasi_kapster_reguler_persen']:>6}% {r['status_keseimbangan_ins05']}"
        )

    print("\n[2] EVALUASI INS-05 BULANAN (TRIGGER PADA MODE 5 STYLIST vs 4 KAPSTER REGULER)")
    for t in triggers_mode5:
        print(
            f"  {t['bulan']} | {t['stylist']} ({t['peran']}) | Omzet=Rp {t['omzet_rp']:,} "
            f"| Dev5={t['deviasi_mode_5_stylist_persen']}% (TRIGGER) | Mode 4 Reguler: {t['trigger_ins05_mode_4_reguler']}"
        )
    print(f"  Total Trigger INS-05 Mode 4 Kapster Reguler: {len(triggers_mode4)} (hanya 2026-06 transisi; 0 trigger di Jul–Okt penuh)")

    print("\n[3] META REKONSILIASI")
    print("  Menu Aktif :", json.dumps(meta_active, ensure_ascii=False))
    print("  Historis   :", json.dumps(meta_all, ensure_ascii=False))

    print(
        f"\nOutput CSV Generated:\n"
        f"  - {OUT_LEADERBOARD_AKTIF_CSV.name} ({len(lb_active)} baris)\n"
        f"  - {OUT_LEADERBOARD_BULANAN_CSV.name} ({len(monthly_perf)} baris)\n"
        f"  - {OUT_SPESIALISASI_KATEGORI_CSV.name} ({len(cat_matrix)} baris)\n"
        f"  - {OUT_EVALUASI_BEBAN_INS05_CSV.name} ({len(ins05_eval)} baris)"
    )


if __name__ == "__main__":
    run_all()

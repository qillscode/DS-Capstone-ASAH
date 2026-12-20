#!/usr/bin/env python3
"""
Desain Metrik & Logika Visualisasi Tren Omzet, Rasio Metode Bayar & Top Treatment
Proyek Capstone Asah 2026 — Tim A26-CS082 — Sistem POS Salon Muslimah Shafwah
Tiket Jira: SCRUM-26 (Blocks SCRUM-25 | Handover ke Backend SCRUM-16 & Frontend SCRUM-30)

Fitur Utama:
1. Membaca `transaksi_dengan_komisi.csv` (output terverifikasi SCRUM-19, 3.533 item, 0 NaN)
   dan merekonsiliasi penuh terhadap agregasi `SCRUM-25`.
2. Menghasilkan 4 dataset siap visualisasi Recharts:
   - `visualisasi_tren_omzet_harian.csv`     : Tren omzet harian + MA-7 + MTD + DoD% + Cashless%
   - `visualisasi_rasio_pembayaran_bulanan.csv` : Rasio CASH vs QRIS vs TRANSFER per bulan & agregat
   - `visualisasi_top_treatment_aktif.csv`   : Ranking Top Treatment (by Revenue & Volume) + Pareto%
   - `visualisasi_pola_waktu_dan_kategori.csv` : Breakdown kategori aktif, hari dalam minggu, & jam valid
3. Pembulatan seragam: standard half-up (`ROUND_HALF_UP`), serta metode Largest Remainder
   untuk memastikan total persentase Donut/Stacked Chart selalu tepat 100.00%.
4. Assertion test suite lengkap (zero external dependency) — wajib lulus 100%.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent
HUNDRED = Decimal("100")

# Lokasi file input (mendukung eksekusi langsung di folder Jira maupun struktur workspace)
def _resolve_input(filename: str, fallback_rel: str) -> Path:
    local = BASE_DIR / filename
    if local.exists():
        return local
    fallback = (BASE_DIR / fallback_rel).resolve()
    if fallback.exists():
        return fallback
    raise FileNotFoundError(f"File input tidak ditemukan: {filename} (checked {local} and {fallback})")


OUT_TREN_HARIAN_CSV = BASE_DIR / "visualisasi_tren_omzet_harian.csv"
OUT_RASIO_BAYAR_CSV = BASE_DIR / "visualisasi_rasio_pembayaran_bulanan.csv"
OUT_TOP_TREATMENT_CSV = BASE_DIR / "visualisasi_top_treatment_aktif.csv"
OUT_POLA_WAKTU_KAT_CSV = BASE_DIR / "visualisasi_pola_waktu_dan_kategori.csv"

DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DAY_ID_MAP = {
    "Monday": "Senin",
    "Tuesday": "Selasa",
    "Wednesday": "Rabu",
    "Thursday": "Kamis",
    "Friday": "Jumat",
    "Saturday": "Sabtu",
    "Sunday": "Minggu",
}
PAYMENT_METHODS = ("CASH", "QRIS", "TRANSFER")


def round_half_up(value: Decimal | int | float | str) -> int:
    dec = value if isinstance(value, Decimal) else Decimal(str(value))
    return int(dec.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def round_pct(numerator: int | Decimal, denominator: int | Decimal) -> Decimal:
    den = Decimal(denominator)
    if den == 0:
        return Decimal("0.00")
    return (Decimal(numerator) / den * HUNDRED).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def calc_growth_pct(current: int, previous: int | None) -> str:
    if previous is None or previous == 0:
        return ""
    val = ((Decimal(current - previous) / Decimal(previous)) * HUNDRED).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return str(val)


def largest_remainder_pcts(values: list[int], decimals: int = 2) -> list[Decimal]:
    """
    Membagi persentase ke beberapa kategori agar jumlahnya SELALU tepat 100.00%
    (Hamilton / Largest Remainder Method) sehingga label Donut & 100% Stacked Bar konsisten.
    """
    total = sum(values)
    scale = Decimal(10) ** decimals
    q = Decimal(1) / scale
    if total == 0:
        return [Decimal("0").quantize(q) for _ in values]

    total_units = int(HUNDRED * scale)  # 10000 untuk 2 desimal
    exact = [Decimal(v) * Decimal(total_units) / Decimal(total) for v in values]
    floors = [int(x) for x in exact]
    remainders = [exact[i] - floors[i] for i in range(len(values))]

    deficit = total_units - sum(floors)
    # Urutkan berdasarkan sisa terbesar (tie-breaker: nilai terbesar, lalu indeks terkecil)
    order = sorted(range(len(values)), key=lambda i: (-remainders[i], -values[i], i))
    for i in order[:deficit]:
        floors[i] += 1

    return [(Decimal(u) / scale).quantize(q) for u in floors]


def load_transactions(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            d = date.fromisoformat(r["tanggal"])
            jam_str = (r.get("jam") or "00:00:00").strip()
            jam_int = int(jam_str.split(":")[0]) if ":" in jam_str else 0
            rows.append(
                {
                    "item_id": r["item_id"],
                    "transaction_id": r["transaction_id"],
                    "tanggal": d,
                    "bulan": r["bulan"],
                    "jam": jam_str,
                    "jam_int": jam_int,
                    "jam_valid": r["jam_valid"] == "True",
                    "hari": r["hari"],
                    "is_weekend": r["is_weekend"] == "True",
                    "is_legacy_batch": r["is_legacy_batch"] == "True",
                    "customer_id": r["customer_id"],
                    "stylist": r["stylist"],
                    "treatment_type": r["treatment_type"].strip().upper(),
                    "treatment_id": r["treatment_id"].strip(),
                    "treatment_title": r["treatment_title"].strip(),
                    "treatment_package_id": r["treatment_package_id"].strip(),
                    "paket_title": r["paket_title"].strip(),
                    "kategori_layanan": r["kategori_layanan"].strip(),
                    "price_rp": int(Decimal(r["price"])),
                    "komisi_rp": int(Decimal(r["komisi_rp"])),
                    "payment_method": r["payment_method"].strip().upper(),
                    "treatment_tidak_dikenal": r["treatment_tidak_dikenal"] == "True",
                }
            )
    return rows


# =============================================================================
# 1. VISUALISASI TREN OMZET HARIAN (DENGAN MA-7, MTD, DoD%, & CASHLESS%)
# =============================================================================
def build_daily_revenue_trend(
    rows: list[dict[str, Any]],
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    exclude_legacy: bool = False,
) -> list[dict[str, Any]]:
    filtered = [
        r
        for r in rows
        if (start_date is None or r["tanggal"] >= start_date)
        and (end_date is None or r["tanggal"] <= end_date)
        and (not exclude_legacy or not r["is_legacy_batch"])
    ]
    if start_date is None or end_date is None:
        if not filtered:
            return []
        min_d = min(r["tanggal"] for r in filtered) if start_date is None else start_date
        max_d = max(r["tanggal"] for r in filtered) if end_date is None else end_date
    else:
        min_d, max_d = start_date, end_date

    # Zero-fill kalender lengkap
    buckets: dict[date, dict[str, Any]] = {}
    cur = min_d
    while cur <= max_d:
        buckets[cur] = {
            "trx_ids": set(),
            "jumlah_item": 0,
            "omzet_kotor_rp": 0,
            "komisi_rp": 0,
            "omzet_cash_rp": 0,
            "omzet_qris_rp": 0,
            "omzet_transfer_rp": 0,
            "has_legacy": False,
        }
        cur += timedelta(days=1)

    for r in filtered:
        b = buckets[r["tanggal"]]
        b["trx_ids"].add(r["transaction_id"])
        b["jumlah_item"] += 1
        b["omzet_kotor_rp"] += r["price_rp"]
        b["komisi_rp"] += r["komisi_rp"]
        if r["is_legacy_batch"]:
            b["has_legacy"] = True
        pm = r["payment_method"]
        if pm == "CASH":
            b["omzet_cash_rp"] += r["price_rp"]
        elif pm == "QRIS":
            b["omzet_qris_rp"] += r["price_rp"]
        elif pm == "TRANSFER":
            b["omzet_transfer_rp"] += r["price_rp"]
        else:
            raise ValueError(f"Metode bayar tidak dikenal: {pm}")

    sorted_dates = sorted(buckets.keys())
    series: list[dict[str, Any]] = []
    omzet_window: list[int] = []
    prev_omzet: int | None = None
    cur_month: str | None = None
    mtd_omzet = 0

    for d in sorted_dates:
        b = buckets[d]
        omzet = b["omzet_kotor_rp"]
        komisi = b["komisi_rp"]
        net = omzet - komisi
        n_trx = len(b["trx_ids"])
        aov = round_half_up(Decimal(omzet) / Decimal(n_trx)) if n_trx > 0 else 0

        # Moving average 7 hari (rolling window 1..7 hari terakhir)
        omzet_window.append(omzet)
        if len(omzet_window) > 7:
            omzet_window.pop(0)
        ma7 = round_half_up(Decimal(sum(omzet_window)) / Decimal(len(omzet_window)))

        # Akumulasi Month-to-Date (MTD)
        ym = f"{d.year}-{d.month:02d}"
        if ym != cur_month:
            cur_month = ym
            mtd_omzet = 0
        mtd_omzet += omzet

        cashless_rp = b["omzet_qris_rp"] + b["omzet_transfer_rp"]
        day_en = d.strftime("%A")

        series.append(
            {
                "tanggal": d.isoformat(),
                "bulan": ym,
                "hari": DAY_ID_MAP[day_en],
                "is_weekend": d.weekday() >= 5,
                "jumlah_transaksi": n_trx,
                "jumlah_item": b["jumlah_item"],
                "omzet_kotor_rp": omzet,
                "total_komisi_stylist_rp": komisi,
                "pendapatan_setelah_komisi_rp": net,
                "rata_rata_tiket_rp": aov,
                "ma7_omzet_rp": ma7,
                "omzet_kumulatif_bulan_rp": mtd_omzet,
                "growth_dod_persen": calc_growth_pct(omzet, prev_omzet),
                "omzet_cash_rp": b["omzet_cash_rp"],
                "omzet_qris_rp": b["omzet_qris_rp"],
                "omzet_transfer_rp": b["omzet_transfer_rp"],
                "omzet_cashless_rp": cashless_rp,
                "porsi_cashless_persen": str(round_pct(cashless_rp, omzet)),
                "mengandung_data_legacy": b["has_legacy"],
            }
        )
        prev_omzet = omzet

    return series


# =============================================================================
# 2. VISUALISASI RASIO METODE PEMBAYARAN (BULANAN + TOTAL ALL + TOTAL AKTIF)
# =============================================================================
def _summarize_payment_slice(periode_label: str, subset: list[dict[str, Any]]) -> dict[str, Any]:
    rev = {pm: 0 for pm in PAYMENT_METHODS}
    trx = {pm: set() for pm in PAYMENT_METHODS}
    items = {pm: 0 for pm in PAYMENT_METHODS}

    for r in subset:
        pm = r["payment_method"]
        rev[pm] += r["price_rp"]
        trx[pm].add(r["transaction_id"])
        items[pm] += 1

    tot_rev = sum(rev.values())
    trx_counts = [len(trx[pm]) for pm in PAYMENT_METHODS]
    tot_trx = sum(trx_counts)

    rev_pcts = largest_remainder_pcts([rev[pm] for pm in PAYMENT_METHODS], decimals=2)
    trx_pcts = largest_remainder_pcts(trx_counts, decimals=2)

    cashless_rp = rev["QRIS"] + rev["TRANSFER"]
    cashless_trx = len(trx["QRIS"]) + len(trx["TRANSFER"])
    cashless_rev_pct = rev_pcts[1] + rev_pcts[2]
    cashless_trx_pct = trx_pcts[1] + trx_pcts[2]

    aov_cash = round_half_up(Decimal(rev["CASH"]) / Decimal(trx_counts[0])) if trx_counts[0] else 0
    aov_qris = round_half_up(Decimal(rev["QRIS"]) / Decimal(trx_counts[1])) if trx_counts[1] else 0
    aov_tf = round_half_up(Decimal(rev["TRANSFER"]) / Decimal(trx_counts[2])) if trx_counts[2] else 0

    return {
        "periode": periode_label,
        "total_omzet_rp": tot_rev,
        "total_transaksi": tot_trx,
        "omzet_cash_rp": rev["CASH"],
        "omzet_qris_rp": rev["QRIS"],
        "omzet_transfer_rp": rev["TRANSFER"],
        "omzet_cashless_rp": cashless_rp,
        "porsi_omzet_cash_persen": str(rev_pcts[0]),
        "porsi_omzet_qris_persen": str(rev_pcts[1]),
        "porsi_omzet_transfer_persen": str(rev_pcts[2]),
        "porsi_omzet_cashless_persen": str(cashless_rev_pct),
        "trx_cash": trx_counts[0],
        "trx_qris": trx_counts[1],
        "trx_transfer": trx_counts[2],
        "trx_cashless": cashless_trx,
        "porsi_trx_cash_persen": str(trx_pcts[0]),
        "porsi_trx_qris_persen": str(trx_pcts[1]),
        "porsi_trx_transfer_persen": str(trx_pcts[2]),
        "porsi_trx_cashless_persen": str(cashless_trx_pct),
        "aov_cash_rp": aov_cash,
        "aov_qris_rp": aov_qris,
        "aov_transfer_rp": aov_tf,
        "mengandung_data_legacy": any(r["is_legacy_batch"] for r in subset),
    }


def build_payment_ratio_table(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_month: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_month[r["bulan"]].append(r)

    out: list[dict[str, Any]] = []
    for ym in sorted(by_month.keys()):
        out.append(_summarize_payment_slice(ym, by_month[ym]))

    out.append(_summarize_payment_slice("TOTAL_ALL_MEI_OKT", rows))
    active_rows = [r for r in rows if not r["is_legacy_batch"]]
    out.append(_summarize_payment_slice("TOTAL_MENU_AKTIF", active_rows))
    return out


# =============================================================================
# 3. VISUALISASI TOP TREATMENT & PAKET TERLARIS (MENU AKTIF & TERPETAKAN)
# =============================================================================
def build_top_treatments(
    rows: list[dict[str, Any]],
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    treatment_type_filter: str = "ALL",  # ALL | SINGLE | PACKAGE
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    scoped = [
        r
        for r in rows
        if (start_date is None or r["tanggal"] >= start_date)
        and (end_date is None or r["tanggal"] <= end_date)
        and not r["is_legacy_batch"]
    ]
    unknown_items = [r for r in scoped if r["treatment_tidak_dikenal"]]
    known_items = [r for r in scoped if not r["treatment_tidak_dikenal"]]

    if treatment_type_filter in ("SINGLE", "PACKAGE"):
        known_items = [r for r in known_items if r["treatment_type"] == treatment_type_filter]

    agg: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for r in known_items:
        if r["treatment_type"] == "PACKAGE":
            ref_id = r["treatment_package_id"]
            title = r["paket_title"]
        else:
            ref_id = r["treatment_id"]
            title = r["treatment_title"]
        key = (r["treatment_type"], ref_id, title, r["kategori_layanan"])
        if key not in agg:
            agg[key] = {
                "qty": 0,
                "trx_ids": set(),
                "omzet_rp": 0,
                "komisi_rp": 0,
                "min_price": r["price_rp"],
                "max_price": r["price_rp"],
            }
        st = agg[key]
        st["qty"] += 1
        st["trx_ids"].add(r["transaction_id"])
        st["omzet_rp"] += r["price_rp"]
        st["komisi_rp"] += r["komisi_rp"]
        st["min_price"] = min(st["min_price"], r["price_rp"])
        st["max_price"] = max(st["max_price"], r["price_rp"])

    tot_rev = sum(v["omzet_rp"] for v in agg.values())
    tot_qty = sum(v["qty"] for v in agg.values())

    # Urutan deterministik berdasarkan omzet DESC, lalu qty DESC, lalu nama ASC
    by_rev = sorted(agg.items(), key=lambda x: (-x[1]["omzet_rp"], -x[1]["qty"], x[0][2]))
    by_vol = sorted(agg.items(), key=lambda x: (-x[1]["qty"], -x[1]["omzet_rp"], x[0][2]))
    vol_rank_map = {k: idx for idx, (k, _) in enumerate(by_vol, 1)}

    results: list[dict[str, Any]] = []
    cum_rev = 0
    for rev_rank, (k, st) in enumerate(by_rev, 1):
        t_type, ref_id, title, cat = k
        cum_rev += st["omzet_rp"]
        avg_price = round_half_up(Decimal(st["omzet_rp"]) / Decimal(st["qty"])) if st["qty"] else 0
        results.append(
            {
                "rank_by_revenue": rev_rank,
                "rank_by_volume": vol_rank_map[k],
                "treatment_type": t_type,
                "item_ref_id": ref_id,
                "nama_layanan": title,
                "kategori_layanan": cat,
                "jumlah_order": st["qty"],
                "jumlah_transaksi_unik": len(st["trx_ids"]),
                "omzet_rp": st["omzet_rp"],
                "total_komisi_rp": st["komisi_rp"],
                "pendapatan_setelah_komisi_rp": st["omzet_rp"] - st["komisi_rp"],
                "harga_rata_rata_rp": avg_price,
                "harga_min_rp": st["min_price"],
                "harga_max_rp": st["max_price"],
                "porsi_omzet_persen": str(round_pct(st["omzet_rp"], tot_rev)),
                "kumulatif_omzet_persen": str(round_pct(cum_rev, tot_rev)),
                "porsi_volume_persen": str(round_pct(st["qty"], tot_qty)),
            }
        )

    meta = {
        "total_active_items": len(scoped),
        "total_active_omzet_rp": sum(r["price_rp"] for r in scoped),
        "mapped_items": len(known_items),
        "mapped_omzet_rp": tot_rev,
        "excluded_unknown_items": len(unknown_items),
        "excluded_unknown_omzet_rp": sum(r["price_rp"] for r in unknown_items),
        "unique_treatments": len(results),
    }
    return results, meta


# =============================================================================
# 4. POLA WAKTU (HARI & JAM VALID) + BREAKDOWN KATEGORI AKTIF
# =============================================================================
def build_time_and_category_patterns(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    active_rows = [r for r in rows if not r["is_legacy_batch"]]
    active_known = [r for r in active_rows if not r["treatment_tidak_dikenal"]]
    valid_hour_rows = [r for r in rows if r["jam_valid"]]

    out: list[dict[str, Any]] = []

    # 4A. Breakdown 5 Kategori Aktif
    cat_agg: dict[str, dict[str, Any]] = defaultdict(lambda: {"qty": 0, "trx": set(), "rev": 0, "komisi": 0})
    for r in active_known:
        c = cat_agg[r["kategori_layanan"]]
        c["qty"] += 1
        c["trx"].add(r["transaction_id"])
        c["rev"] += r["price_rp"]
        c["komisi"] += r["komisi_rp"]

    cats_sorted = sorted(cat_agg.items(), key=lambda x: (-x[1]["rev"], x[0]))
    cat_pcts = largest_remainder_pcts([v["rev"] for _, v in cats_sorted], decimals=2)
    for (cat_name, v), pct in zip(cats_sorted, cat_pcts):
        out.append(
            {
                "dimensi": "KATEGORI_AKTIF",
                "kunci": cat_name,
                "urutan": len(out) + 1,
                "jumlah_hari_observasi": 138,
                "jumlah_transaksi": len(v["trx"]),
                "jumlah_item": v["qty"],
                "total_omzet_rp": v["rev"],
                "rata_rata_omzet_per_hari_rp": round_half_up(Decimal(v["rev"]) / Decimal(138)),
                "total_komisi_rp": v["komisi"],
                "porsi_omzet_persen": str(pct),
                "catatan_validitas": "Menu aktif terpetakan (16 Jun–31 Okt 2026, exclude legacy & unknown)",
            }
        )

    # 4B. Pola Hari dalam Minggu (Menu Aktif)
    dow_agg: dict[str, dict[str, Any]] = defaultdict(lambda: {"days": set(), "trx": set(), "qty": 0, "rev": 0, "komisi": 0})
    for r in active_rows:
        b = dow_agg[r["hari"]]
        b["days"].add(r["tanggal"])
        b["trx"].add(r["transaction_id"])
        b["qty"] += 1
        b["rev"] += r["price_rp"]
        b["komisi"] += r["komisi_rp"]

    dow_pcts = largest_remainder_pcts([dow_agg[d]["rev"] for d in DAY_ORDER], decimals=2)
    for idx, (day_en, pct) in enumerate(zip(DAY_ORDER, dow_pcts), 1):
        v = dow_agg[day_en]
        n_days = len(v["days"])
        out.append(
            {
                "dimensi": "HARI_DALAM_MINGGU_AKTIF",
                "kunci": DAY_ID_MAP[day_en],
                "urutan": idx,
                "jumlah_hari_observasi": n_days,
                "jumlah_transaksi": len(v["trx"]),
                "jumlah_item": v["qty"],
                "total_omzet_rp": v["rev"],
                "rata_rata_omzet_per_hari_rp": round_half_up(Decimal(v["rev"]) / Decimal(n_days)) if n_days else 0,
                "total_komisi_rp": v["komisi"],
                "porsi_omzet_persen": str(pct),
                "catatan_validitas": "Periode menu aktif (16 Jun–31 Okt 2026)",
            }
        )

    # 4C. Distribusi Jam Operasional (WAJIB jam_valid=True saja)
    hr_agg: dict[int, dict[str, Any]] = defaultdict(lambda: {"trx": set(), "qty": 0, "rev": 0, "komisi": 0})
    for r in valid_hour_rows:
        h = hr_agg[r["jam_int"]]
        h["trx"].add(r["transaction_id"])
        h["qty"] += 1
        h["rev"] += r["price_rp"]
        h["komisi"] += r["komisi_rp"]

    hours_sorted = sorted(hr_agg.keys())
    hr_pcts = largest_remainder_pcts([hr_agg[h]["rev"] for h in hours_sorted], decimals=2)
    for hr, pct in zip(hours_sorted, hr_pcts):
        v = hr_agg[hr]
        out.append(
            {
                "dimensi": "JAM_OPERASIONAL_VALID",
                "kunci": f"{hr:02d}:00-{hr:02d}:59",
                "urutan": hr,
                "jumlah_hari_observasi": 138,
                "jumlah_transaksi": len(v["trx"]),
                "jumlah_item": v["qty"],
                "total_omzet_rp": v["rev"],
                "rata_rata_omzet_per_hari_rp": round_half_up(Decimal(v["rev"]) / Decimal(138)),
                "total_komisi_rp": v["komisi"],
                "porsi_omzet_persen": str(pct),
                "catatan_validitas": "Hanya transaksi jam_valid=True (non-legacy); dilarang pakai data buku lama",
            }
        )

    return out


def build_period_comparison_kpi(
    rows: list[dict[str, Any]],
    current_start: date,
    current_end: date,
    *,
    exclude_legacy: bool = True,
) -> dict[str, Any]:
    """
    Menghitung KPI periode berjalan vs periode sebelumnya dengan panjang hari sama
    (untuk badge delta hijau/merah pada KPI cards Dashboard Owner).
    """
    span_days = (current_end - current_start).days + 1
    prev_end = current_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)

    def _calc(s: date, e: date) -> dict[str, Any]:
        sub = [
            r
            for r in rows
            if s <= r["tanggal"] <= e and (not exclude_legacy or not r["is_legacy_batch"])
        ]
        omzet = sum(r["price_rp"] for r in sub)
        komisi = sum(r["komisi_rp"] for r in sub)
        trx = len({r["transaction_id"] for r in sub})
        cashless = sum(r["price_rp"] for r in sub if r["payment_method"] in ("QRIS", "TRANSFER"))
        return {
            "start_date": s.isoformat(),
            "end_date": e.isoformat(),
            "omzet_bersih_rp": omzet,
            "total_komisi_stylist_rp": komisi,
            "pendapatan_setelah_komisi_rp": omzet - komisi,
            "jumlah_transaksi": trx,
            "jumlah_item": len(sub),
            "rata_rata_tiket_rp": round_half_up(Decimal(omzet) / Decimal(trx)) if trx else 0,
            "porsi_cashless_persen": str(round_pct(cashless, omzet)),
        }

    cur = _calc(current_start, current_end)
    prev = _calc(prev_start, prev_end)
    return {
        "current": cur,
        "previous": prev,
        "delta": {
            "omzet_growth_persen": calc_growth_pct(cur["omzet_bersih_rp"], prev["omzet_bersih_rp"]),
            "transaksi_growth_persen": calc_growth_pct(cur["jumlah_transaksi"], prev["jumlah_transaksi"]),
            "aov_growth_persen": calc_growth_pct(cur["rata_rata_tiket_rp"], prev["rata_rata_tiket_rp"]),
            "net_after_komisi_growth_persen": calc_growth_pct(
                cur["pendapatan_setelah_komisi_rp"], prev["pendapatan_setelah_komisi_rp"]
            ),
            "cashless_pp_delta": str(
                (Decimal(cur["porsi_cashless_persen"]) - Decimal(prev["porsi_cashless_persen"])).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
            ),
        },
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    assert rows, f"Tidak ada baris untuk ditulis ke {path.name}"
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_all() -> None:
    tx_path = _resolve_input("transaksi_dengan_komisi.csv", "../jira_refs/scrum19/transaksi_dengan_komisi.csv")
    scrum25_daily_path = _resolve_input("agregat_finansial_harian.csv", "../jira_refs/scrum25/agregat_finansial_harian.csv")

    tx_rows = load_transactions(tx_path)
    assert len(tx_rows) == 3533, f"Expected 3533 rows, got {len(tx_rows)}"

    # 1. Generate 4 output CSV
    daily_trend = build_daily_revenue_trend(tx_rows)
    payment_ratio = build_payment_ratio_table(tx_rows)
    top_treatments, top_meta = build_top_treatments(tx_rows)
    time_cat_patterns = build_time_and_category_patterns(tx_rows)

    write_csv(OUT_TREN_HARIAN_CSV, daily_trend)
    write_csv(OUT_RASIO_BAYAR_CSV, payment_ratio)
    write_csv(OUT_TOP_TREATMENT_CSV, top_treatments)
    write_csv(OUT_POLA_WAKTU_KAT_CSV, time_cat_patterns)

    # =========================================================================
    # ASSERTION TEST SUITE (WAJIB LULUS 100%)
    # =========================================================================

    # Test 1: Rekonsiliasi 100% Tren Harian dengan SCRUM-25 (`agregat_finansial_harian.csv`)
    with scrum25_daily_path.open("r", encoding="utf-8-sig", newline="") as f:
        ref_s25 = list(csv.DictReader(f))
    assert len(daily_trend) == len(ref_s25) == 184
    for r_new, r_ref in zip(daily_trend, ref_s25):
        assert r_new["tanggal"] == r_ref["periode"]
        assert r_new["omzet_kotor_rp"] == int(r_ref["omzet_kotor_rp"])
        assert r_new["total_komisi_stylist_rp"] == int(r_ref["total_komisi_stylist_rp"])
        assert r_new["pendapatan_setelah_komisi_rp"] == int(r_ref["pendapatan_setelah_komisi_rp"])
        assert r_new["jumlah_transaksi"] == int(r_ref["jumlah_transaksi"])
        assert r_new["omzet_cash_rp"] + r_new["omzet_qris_rp"] + r_new["omzet_transfer_rp"] == r_new["omzet_kotor_rp"]
        assert r_new["omzet_cashless_rp"] == r_new["omzet_qris_rp"] + r_new["omzet_transfer_rp"]

    # Test 2: Validasi MA-7 dan MTD pada tanggal sampel
    first_7_avg = round_half_up(Decimal(sum(d["omzet_kotor_rp"] for d in daily_trend[:7])) / Decimal(7))
    assert daily_trend[6]["ma7_omzet_rp"] == first_7_avg
    oct_rows = [d for d in daily_trend if d["bulan"] == "2026-10"]
    assert oct_rows[-1]["omzet_kumulatif_bulan_rp"] == sum(d["omzet_kotor_rp"] for d in oct_rows) == 35126000

    # Test 3: Invariansi Rasio Pembayaran (Sum Rp, Sum Trx, dan Sum Persen == 100.00%)
    for row in payment_ratio:
        assert row["omzet_cash_rp"] + row["omzet_qris_rp"] + row["omzet_transfer_rp"] == row["total_omzet_rp"]
        assert row["trx_cash"] + row["trx_qris"] + row["trx_transfer"] == row["total_transaksi"]
        pct_rev_sum = (
            Decimal(row["porsi_omzet_cash_persen"])
            + Decimal(row["porsi_omzet_qris_persen"])
            + Decimal(row["porsi_omzet_transfer_persen"])
        )
        pct_trx_sum = (
            Decimal(row["porsi_trx_cash_persen"])
            + Decimal(row["porsi_trx_qris_persen"])
            + Decimal(row["porsi_trx_transfer_persen"])
        )
        assert pct_rev_sum == Decimal("100.00"), f"{row['periode']}: rev pct sum = {pct_rev_sum}"
        assert pct_trx_sum == Decimal("100.00"), f"{row['periode']}: trx pct sum = {pct_trx_sum}"

    monthly_pm_rows = [r for r in payment_ratio if r["periode"].startswith("2026-")]
    total_all_pm = next(r for r in payment_ratio if r["periode"] == "TOTAL_ALL_MEI_OKT")
    total_act_pm = next(r for r in payment_ratio if r["periode"] == "TOTAL_MENU_AKTIF")
    assert sum(r["total_omzet_rp"] for r in monthly_pm_rows) == total_all_pm["total_omzet_rp"] == 202487000
    assert total_act_pm["total_omzet_rp"] == 161149000
    assert total_act_pm["total_transaksi"] == 2464

    # Test 4: Rekonsiliasi Top Treatment (Menu Aktif Terpetakan + Unknown == Total Menu Aktif)
    assert top_meta["total_active_omzet_rp"] == 161149000
    assert top_meta["mapped_omzet_rp"] + top_meta["excluded_unknown_omzet_rp"] == 161149000
    assert top_meta["mapped_items"] + top_meta["excluded_unknown_items"] == 2739
    assert top_meta["excluded_unknown_items"] == 6
    assert top_meta["excluded_unknown_omzet_rp"] == 337000
    assert sum(t["omzet_rp"] for t in top_treatments) == top_meta["mapped_omzet_rp"] == 160812000
    assert sum(t["jumlah_order"] for t in top_treatments) == top_meta["mapped_items"] == 2733
    assert top_treatments[-1]["kumulatif_omzet_persen"] == "100.00"
    assert all("Transaksi Buku" not in t["nama_layanan"] for t in top_treatments)
    # Pastikan urutan ranking omzet monoton non-naik
    for i in range(len(top_treatments) - 1):
        assert top_treatments[i]["omzet_rp"] >= top_treatments[i + 1]["omzet_rp"]

    # Test 5: Filter Type SINGLE vs PACKAGE
    single_only, _ = build_top_treatments(tx_rows, treatment_type_filter="SINGLE")
    pkg_only, _ = build_top_treatments(tx_rows, treatment_type_filter="PACKAGE")
    assert len(pkg_only) == 6
    assert sum(t["omzet_rp"] for t in single_only) + sum(t["omzet_rp"] for t in pkg_only) == 160812000

    # Test 6: Pola Kategori, Hari & Jam Operasional Valid
    kat_rows = [r for r in time_cat_patterns if r["dimensi"] == "KATEGORI_AKTIF"]
    dow_rows = [r for r in time_cat_patterns if r["dimensi"] == "HARI_DALAM_MINGGU_AKTIF"]
    hr_rows = [r for r in time_cat_patterns if r["dimensi"] == "JAM_OPERASIONAL_VALID"]

    assert sum(r["total_omzet_rp"] for r in kat_rows) == 160812000
    assert sum(Decimal(r["porsi_omzet_persen"]) for r in kat_rows) == Decimal("100.00")
    assert sum(r["total_omzet_rp"] for r in dow_rows) == 161149000
    assert sum(Decimal(r["porsi_omzet_persen"]) for r in dow_rows) == Decimal("100.00")
    assert sum(r["total_omzet_rp"] for r in hr_rows) == 161149000
    assert sum(r["jumlah_item"] for r in hr_rows) == 2739
    assert sum(Decimal(r["porsi_omzet_persen"]) for r in hr_rows) == Decimal("100.00")

    # Test 7: Uji Perbandingan Periode (1–15 Okt vs 16–30 Sep 2026) & Empty Range Safety
    kpi_cmp = build_period_comparison_kpi(tx_rows, date(2026, 10, 1), date(2026, 10, 15), exclude_legacy=True)
    assert kpi_cmp["current"]["omzet_bersih_rp"] == 16126000
    assert kpi_cmp["previous"]["start_date"] == "2026-09-16"
    assert kpi_cmp["previous"]["end_date"] == "2026-09-30"

    empty_trend = build_daily_revenue_trend(tx_rows, start_date=date(2026, 11, 1), end_date=date(2026, 11, 5), exclude_legacy=True)
    assert len(empty_trend) == 5 and all(d["omzet_kotor_rp"] == 0 and d["ma7_omzet_rp"] == 0 for d in empty_trend)

    # =========================================================================
    # CETAK RINGKASAN KE STDOUT
    # =========================================================================
    print("=" * 92)
    print("SEMUA ASSERTION TEST LULUS 100% — SCRUM-26 METRIK & LOGIKA VISUALISASI OMZET & RASIO BAYAR")
    print("=" * 92)

    print("\n[1] KPI COMPARISON SAMPLE (1–15 Okt 2026 vs 16–30 Sep 2026, Menu Aktif)")
    print(json.dumps(kpi_cmp, indent=2, ensure_ascii=False))

    print("\n[2] RASIO METODE PEMBAYARAN (BULANAN + TOTAL)")
    print(f"{'Periode':<18} {'Omzet (Rp)':>12} {'CASH%':>7} {'QRIS%':>7} {'TF%':>7} {'Cashless%':>10} {'AOV Cash':>9} {'AOV QRIS':>9} {'AOV TF':>9}")
    for r in payment_ratio:
        print(
            f"{r['periode']:<18} {r['total_omzet_rp']:>12,} "
            f"{r['porsi_omzet_cash_persen']:>6}% {r['porsi_omzet_qris_persen']:>6}% "
            f"{r['porsi_omzet_transfer_persen']:>6}% {r['porsi_omzet_cashless_persen']:>9}% "
            f"{r['aov_cash_rp']:>9,} {r['aov_qris_rp']:>9,} {r['aov_transfer_rp']:>9,}"
        )

    print("\n[3] TOP 10 TREATMENT TERLARIS BERDASARKAN OMZET (MENU AKTIF TERPETAKAN)")
    print(f"{'#':>2} {'Vol#':>4} {'Tipe':<7} {'Nama Layanan':<36} {'Qty':>4} {'Omzet (Rp)':>11} {'Share%':>7} {'Cum%':>7}")
    for t in top_treatments[:10]:
        print(
            f"{t['rank_by_revenue']:>2} {t['rank_by_volume']:>4} {t['treatment_type']:<7} "
            f"{t['nama_layanan']:<36} {t['jumlah_order']:>4} {t['omzet_rp']:>11,} "
            f"{t['porsi_omzet_persen']:>6}% {t['kumulatif_omzet_persen']:>6}%"
        )

    print("\n[4] TOP 10 TREATMENT TERLARIS BERDASARKAN VOLUME ORDER (MENU AKTIF TERPETAKAN)")
    by_vol_top10 = sorted(top_treatments, key=lambda x: x["rank_by_volume"])[:10]
    for t in by_vol_top10:
        print(
            f"{t['rank_by_volume']:>2} (Rev#{t['rank_by_revenue']:>2}) {t['nama_layanan']:<36} "
            f"Qty={t['jumlah_order']:>3} ({t['porsi_volume_persen']:>5}%) | Omzet=Rp {t['omzet_rp']:>10,}"
        )

    print("\n[5] PARETO CONCENTRATION & META REKONSILIASI")
    top5_share = top_treatments[4]["kumulatif_omzet_persen"]
    top10_share = top_treatments[9]["kumulatif_omzet_persen"]
    top15_share = top_treatments[14]["kumulatif_omzet_persen"]
    print(f"  Unique Menu Aktif Terpetakan : {top_meta['unique_treatments']} layanan (47 SINGLE + 6 PACKAGE)")
    print(f"  Top 5 Share Omzet            : {top5_share}% | Top 10 Share: {top10_share}% | Top 15 Share: {top15_share}%")
    print(f"  Excluded Unknown (Orphan ID) : {top_meta['excluded_unknown_items']} item (Rp {top_meta['excluded_unknown_omzet_rp']:,})")

    print(
        f"\nOutput CSV Generated:\n"
        f"  - {OUT_TREN_HARIAN_CSV.name} ({len(daily_trend)} baris)\n"
        f"  - {OUT_RASIO_BAYAR_CSV.name} ({len(payment_ratio)} baris)\n"
        f"  - {OUT_TOP_TREATMENT_CSV.name} ({len(top_treatments)} baris)\n"
        f"  - {OUT_POLA_WAKTU_KAT_CSV.name} ({len(time_cat_patterns)} baris)"
    )


if __name__ == "__main__":
    run_all()

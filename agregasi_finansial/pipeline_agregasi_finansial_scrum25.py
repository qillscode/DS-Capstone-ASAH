#!/usr/bin/env python3
"""
Pipeline Agregasi Data Finansial Multi-Periode (Hari / Minggu / Bulan / Tahun / Custom)
Proyek Capstone Asah 2026 — Tim A26-CS082 — Sistem POS Salon Muslimah Shafwah
Tiket Jira: SCRUM-25 (Blocks Backend SCRUM-16)

Fitur Utama:
1. Membaca `transaksi_dengan_komisi.csv` (output terverifikasi SCRUM-19, 0 NaN).
2. Mengagregasi metrik finansial & operasional ke 5 dimensi:
   - Harian (`daily` -> YYYY-MM-DD, dengan zero-filling hari tanpa transaksi)
   - Mingguan (`weekly` -> ISO Week YYYY-Www, Senin-Minggu, dengan zero-filling)
   - Bulanan (`monthly` -> YYYY-MM, dengan pertumbuhan MoM %)
   - Tahunan (`yearly` -> YYYY)
   - Filter Tanggal Kustom (`custom_range(start_date, end_date, exclude_legacy=...)`)
3. Pembulatan seragam: standard half-up integer rounding (`ROUND_HALF_UP`), setara `Math.round()` Node.js.
4. Assertion test suite untuk memastikan 100% invariansi antar-periode, konsistensi metode bayar,
   rekonsiliasi dengan `agregat_harian.csv`, serta validasi filter kustom & exclude_legacy.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent
INPUT_TX_CSV = BASE_DIR / "transaksi_dengan_komisi.csv"
REF_AGREGAT_HARIAN_CSV = BASE_DIR / "agregat_harian.csv"

OUT_HARIAN_CSV = BASE_DIR / "agregat_finansial_harian.csv"
OUT_MINGGUAN_CSV = BASE_DIR / "agregat_finansial_mingguan.csv"
OUT_BULANAN_CSV = BASE_DIR / "agregat_finansial_bulanan.csv"
OUT_TAHUNAN_CSV = BASE_DIR / "agregat_finansial_tahunan.csv"

HUNDRED = Decimal("100")


def round_half_up(value: Decimal | int | float | str) -> int:
    dec = value if isinstance(value, Decimal) else Decimal(str(value))
    return int(dec.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def round_pct(numerator: int, denominator: int) -> str:
    if denominator == 0:
        return "0.00"
    val = (Decimal(numerator) / Decimal(denominator) * HUNDRED).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return str(val)


def calc_growth_pct(current: int, previous: int | None) -> str:
    if previous is None or previous == 0:
        return ""
    val = ((Decimal(current - previous) / Decimal(previous)) * HUNDRED).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return str(val)


def load_transactions(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            d = date.fromisoformat(r["tanggal"])
            rows.append(
                {
                    "item_id": r["item_id"],
                    "transaction_id": r["transaction_id"],
                    "tanggal": d,
                    "hari": r["hari"],
                    "is_weekend": r["is_weekend"] == "True",
                    "is_legacy_batch": r["is_legacy_batch"] == "True",
                    "customer_id": r["customer_id"],
                    "stylist": r["stylist"],
                    "treatment_type": r["treatment_type"],
                    "kategori_layanan": r["kategori_layanan"],
                    "price_rp": int(Decimal(r["price"])),
                    "komisi_rp": int(Decimal(r["komisi_rp"])),
                    "payment_method": r["payment_method"].strip().upper(),
                    "treatment_tidak_dikenal": r["treatment_tidak_dikenal"] == "True",
                }
            )
    return rows


def get_period_bounds(d: date, granularity: str) -> tuple[str, date, date]:
    if granularity == "daily":
        return d.isoformat(), d, d
    if granularity == "weekly":
        iso_year, iso_week, _ = d.isocalendar()
        week_start = d - timedelta(days=d.weekday())  # Monday
        week_end = week_start + timedelta(days=6)     # Sunday
        return f"{iso_year}-W{iso_week:02d}", week_start, week_end
    if granularity == "monthly":
        month_start = date(d.year, d.month, 1)
        if d.month == 12:
            month_end = date(d.year, 12, 31)
        else:
            month_end = date(d.year, d.month + 1, 1) - timedelta(days=1)
        return f"{d.year}-{d.month:02d}", month_start, month_end
    if granularity == "yearly":
        return f"{d.year}", date(d.year, 1, 1), date(d.year, 12, 31)
    raise ValueError(f"Granularity tidak didukung: {granularity}")


def generate_period_keys(start_d: date, end_d: date, granularity: str) -> list[tuple[str, date, date]]:
    """Menghasilkan seluruh bucket periode secara berurutan (untuk zero-filling gap)."""
    seen: dict[str, tuple[date, date]] = {}
    cur = start_d
    while cur <= end_d:
        key, p_start, p_end = get_period_bounds(cur, granularity)
        if key not in seen:
            seen[key] = (p_start, p_end)
        cur += timedelta(days=1)
    return [(k, v[0], v[1]) for k, v in sorted(seen.items(), key=lambda x: x[1][0])]


def _new_bucket() -> dict[str, Any]:
    return {
        "trx_ids": set(),
        "customer_ids": set(),
        "stylists": set(),
        "jumlah_item": 0,
        "item_single_aktif": 0,
        "item_paket": 0,
        "item_legacy": 0,
        "item_unknown": 0,
        "omzet_kotor_rp": 0,
        "total_komisi_stylist_rp": 0,
        "omzet_single_aktif_rp": 0,
        "omzet_paket_rp": 0,
        "omzet_legacy_rp": 0,
        "omzet_unknown_rp": 0,
        "omzet_cash_rp": 0,
        "omzet_qris_rp": 0,
        "omzet_transfer_rp": 0,
        "trx_cash": set(),
        "trx_qris": set(),
        "trx_transfer": set(),
        "has_legacy": False,
    }


def aggregate_financials(
    rows: list[dict[str, Any]],
    *,
    granularity: str,
    start_date: date | None = None,
    end_date: date | None = None,
    exclude_legacy: bool = False,
    fill_gaps: bool = True,
) -> list[dict[str, Any]]:
    """
    Agregasi finansial multi-periode dengan dukungan filter tanggal kustom,
    toggle `exclude_legacy`, dan zero-filling gap periode.
    """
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

    buckets: dict[str, dict[str, Any]] = defaultdict(_new_bucket)
    bounds_map: dict[str, tuple[date, date]] = {}

    if fill_gaps and min_d <= max_d:
        for key, p_start, p_end in generate_period_keys(min_d, max_d, granularity):
            buckets[key] = _new_bucket()
            bounds_map[key] = (p_start, p_end)

    for r in filtered:
        key, p_start, p_end = get_period_bounds(r["tanggal"], granularity)
        bounds_map[key] = (p_start, p_end)
        b = buckets[key]

        b["trx_ids"].add(r["transaction_id"])
        b["customer_ids"].add(r["customer_id"])
        b["stylists"].add(r["stylist"])
        b["jumlah_item"] += 1
        b["omzet_kotor_rp"] += r["price_rp"]
        b["total_komisi_stylist_rp"] += r["komisi_rp"]

        if r["is_legacy_batch"]:
            b["has_legacy"] = True

        if r["treatment_tidak_dikenal"]:
            b["item_unknown"] += 1
            b["omzet_unknown_rp"] += r["price_rp"]
        elif r["is_legacy_batch"]:
            b["item_legacy"] += 1
            b["omzet_legacy_rp"] += r["price_rp"]
        elif r["treatment_type"] == "PACKAGE":
            b["item_paket"] += 1
            b["omzet_paket_rp"] += r["price_rp"]
        else:
            b["item_single_aktif"] += 1
            b["omzet_single_aktif_rp"] += r["price_rp"]

        pm = r["payment_method"]
        if pm == "CASH":
            b["omzet_cash_rp"] += r["price_rp"]
            b["trx_cash"].add(r["transaction_id"])
        elif pm == "QRIS":
            b["omzet_qris_rp"] += r["price_rp"]
            b["trx_qris"].add(r["transaction_id"])
        elif pm == "TRANSFER":
            b["omzet_transfer_rp"] += r["price_rp"]
            b["trx_transfer"].add(r["transaction_id"])
        else:
            raise ValueError(f"Metode bayar tidak dikenal: {pm}")

    sorted_keys = sorted(bounds_map.keys(), key=lambda k: bounds_map[k][0])
    results: list[dict[str, Any]] = []
    prev_omzet: int | None = None

    for key in sorted_keys:
        p_start, p_end = bounds_map[key]
        b = buckets[key]
        n_trx = len(b["trx_ids"])
        omzet = b["omzet_kotor_rp"]
        komisi = b["total_komisi_stylist_rp"]
        net_after_komisi = omzet - komisi
        aov = round_half_up(Decimal(omzet) / Decimal(n_trx)) if n_trx > 0 else 0
        omzet_menu_aktif = b["omzet_single_aktif_rp"] + b["omzet_paket_rp"]

        row_out: dict[str, Any] = {
            "periode": key,
            "tanggal_mulai": p_start.isoformat(),
            "tanggal_akhir": p_end.isoformat(),
            "jumlah_transaksi": n_trx,
            "jumlah_item": b["jumlah_item"],
            "item_single_aktif": b["item_single_aktif"],
            "item_paket": b["item_paket"],
            "item_legacy": b["item_legacy"],
            "item_unknown": b["item_unknown"],
            "jumlah_pelanggan_unik": len(b["customer_ids"]),
            "jumlah_stylist_aktif": len(b["stylists"]),
            "omzet_kotor_rp": omzet,
            "total_komisi_stylist_rp": komisi,
            "pendapatan_setelah_komisi_rp": net_after_komisi,
            "rasio_komisi_persen": round_pct(komisi, omzet),
            "rata_rata_tiket_rp": aov,
            "omzet_menu_aktif_rp": omzet_menu_aktif,
            "omzet_single_aktif_rp": b["omzet_single_aktif_rp"],
            "omzet_paket_rp": b["omzet_paket_rp"],
            "omzet_legacy_rp": b["omzet_legacy_rp"],
            "omzet_unknown_rp": b["omzet_unknown_rp"],
            "omzet_cash_rp": b["omzet_cash_rp"],
            "omzet_qris_rp": b["omzet_qris_rp"],
            "omzet_transfer_rp": b["omzet_transfer_rp"],
            "trx_cash": len(b["trx_cash"]),
            "trx_qris": len(b["trx_qris"]),
            "trx_transfer": len(b["trx_transfer"]),
            "growth_omzet_persen": calc_growth_pct(omzet, prev_omzet),
            "mengandung_data_legacy": b["has_legacy"],
        }

        if granularity == "daily":
            row_out["hari"] = p_start.strftime("%A")
            row_out["is_weekend"] = p_start.weekday() >= 5

        results.append(row_out)
        prev_omzet = omzet

    return results


def summarize_custom_range(
    rows: list[dict[str, Any]],
    start_date: date,
    end_date: date,
    *,
    exclude_legacy: bool = False,
) -> dict[str, Any]:
    """
    Menghasilkan payload ringkasan KPI + deret harian untuk Filter Tanggal Kustom
    (ekuivalen respons endpoint REST API `GET /api/v1/analytics/financial-summary?granularity=custom`).
    """
    daily_series = aggregate_financials(
        rows,
        granularity="daily",
        start_date=start_date,
        end_date=end_date,
        exclude_legacy=exclude_legacy,
        fill_gaps=True,
    )
    filtered = [
        r
        for r in rows
        if start_date <= r["tanggal"] <= end_date
        and (not exclude_legacy or not r["is_legacy_batch"])
    ]
    total_trx = len({r["transaction_id"] for r in filtered})
    total_item = len(filtered)
    total_omzet = sum(r["price_rp"] for r in filtered)
    total_komisi = sum(r["komisi_rp"] for r in filtered)
    aov = round_half_up(Decimal(total_omzet) / Decimal(total_trx)) if total_trx > 0 else 0

    by_category: dict[str, dict[str, int]] = defaultdict(lambda: {"items": 0, "omzet_rp": 0, "komisi_rp": 0})
    for r in filtered:
        cat = r["kategori_layanan"]
        by_category[cat]["items"] += 1
        by_category[cat]["omzet_rp"] += r["price_rp"]
        by_category[cat]["komisi_rp"] += r["komisi_rp"]

    return {
        "filter": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "exclude_legacy": exclude_legacy,
            "total_calendar_days": len(daily_series),
        },
        "summary": {
            "jumlah_transaksi": total_trx,
            "jumlah_item": total_item,
            "jumlah_pelanggan_unik": len({r["customer_id"] for r in filtered}),
            "omzet_kotor_rp": total_omzet,
            "total_komisi_stylist_rp": total_komisi,
            "pendapatan_setelah_komisi_rp": total_omzet - total_komisi,
            "rasio_komisi_persen": round_pct(total_komisi, total_omzet),
            "rata_rata_tiket_rp": aov,
            "omzet_cash_rp": sum(d["omzet_cash_rp"] for d in daily_series),
            "omzet_qris_rp": sum(d["omzet_qris_rp"] for d in daily_series),
            "omzet_transfer_rp": sum(d["omzet_transfer_rp"] for d in daily_series),
        },
        "breakdown_kategori": dict(by_category),
        "daily_series": daily_series,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    assert rows, f"Tidak ada baris untuk ditulis ke {path.name}"
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_pipeline() -> None:
    tx_rows = load_transactions(INPUT_TX_CSV)
    assert len(tx_rows) == 3533, f"Expected 3533 rows, got {len(tx_rows)}"

    # 1. Generate 4 dimensi agregasi (seluruh periode 2026-05-01 s/d 2026-10-31)
    daily = aggregate_financials(tx_rows, granularity="daily", fill_gaps=True)
    weekly = aggregate_financials(tx_rows, granularity="weekly", fill_gaps=True)
    monthly = aggregate_financials(tx_rows, granularity="monthly", fill_gaps=True)
    yearly = aggregate_financials(tx_rows, granularity="yearly", fill_gaps=True)

    write_csv(OUT_HARIAN_CSV, daily)
    write_csv(OUT_MINGGUAN_CSV, weekly)
    write_csv(OUT_BULANAN_CSV, monthly)
    write_csv(OUT_TAHUNAN_CSV, yearly)

    # =========================================================================
    # ASSERTION TEST SUITE (WAJIB LULUS 100%)
    # =========================================================================

    # Test 1: Jumlah bucket periode akurat
    assert len(daily) == 184, f"Expected 184 calendar days (May-Oct 2026), got {len(daily)}"
    assert len(monthly) == 6, f"Expected 6 months, got {len(monthly)}"
    assert len(yearly) == 1, f"Expected 1 year (2026), got {len(yearly)}"

    # Test 2: Invariansi Multi-Periode (Daily == Weekly == Monthly == Yearly == Raw)
    raw_omzet = sum(r["price_rp"] for r in tx_rows)
    raw_komisi = sum(r["komisi_rp"] for r in tx_rows)
    raw_trx = len({r["transaction_id"] for r in tx_rows})

    for name, dataset in [
        ("daily", daily),
        ("weekly", weekly),
        ("monthly", monthly),
        ("yearly", yearly),
    ]:
        s_omzet = sum(x["omzet_kotor_rp"] for x in dataset)
        s_komisi = sum(x["total_komisi_stylist_rp"] for x in dataset)
        s_net = sum(x["pendapatan_setelah_komisi_rp"] for x in dataset)
        s_item = sum(x["jumlah_item"] for x in dataset)
        s_trx = sum(x["jumlah_transaksi"] for x in dataset)

        assert s_omzet == raw_omzet == 202487000, f"{name}: omzet mismatch ({s_omzet})"
        assert s_komisi == raw_komisi == 18018089, f"{name}: komisi mismatch ({s_komisi})"
        assert s_net == raw_omzet - raw_komisi, f"{name}: net revenue mismatch"
        assert s_item == 3533, f"{name}: item count mismatch"
        assert s_trx == raw_trx == 3258, f"{name}: trx count mismatch ({s_trx})"

        # Invariansi per baris: metode bayar & breakdown menu
        for row in dataset:
            pm_sum = row["omzet_cash_rp"] + row["omzet_qris_rp"] + row["omzet_transfer_rp"]
            assert pm_sum == row["omzet_kotor_rp"], f"{name} {row['periode']}: payment method sum mismatch"
            cat_sum = (
                row["omzet_single_aktif_rp"]
                + row["omzet_paket_rp"]
                + row["omzet_legacy_rp"]
                + row["omzet_unknown_rp"]
            )
            assert cat_sum == row["omzet_kotor_rp"], f"{name} {row['periode']}: menu breakdown mismatch"
            assert row["pendapatan_setelah_komisi_rp"] == (
                row["omzet_kotor_rp"] - row["total_komisi_stylist_rp"]
            )

    # Test 3: Rekonsiliasi 100% dengan `agregat_harian.csv` (Aqilla)
    if REF_AGREGAT_HARIAN_CSV.exists():
        with REF_AGREGAT_HARIAN_CSV.open("r", encoding="utf-8-sig", newline="") as f:
            ref_daily = list(csv.DictReader(f))
        assert len(ref_daily) == len(daily)
        for ref_r, new_r in zip(ref_daily, daily):
            assert ref_r["tanggal"] == new_r["periode"]
            assert int(ref_r["n_transaksi"]) == new_r["jumlah_transaksi"]
            assert int(Decimal(ref_r["omzet"])) == new_r["omzet_kotor_rp"]

    # Test 4: Filter Tanggal Kustom + Zero-Filling Hari Kosong + Exclude Legacy
    # 4a) Periode menu aktif saja (exclude_legacy=True)
    active_only = summarize_custom_range(
        tx_rows, date(2026, 5, 1), date(2026, 10, 31), exclude_legacy=True
    )
    assert active_only["summary"]["omzet_kotor_rp"] == 161149000
    assert active_only["summary"]["total_komisi_stylist_rp"] == 14410039
    assert active_only["summary"]["jumlah_transaksi"] == 2464
    assert active_only["summary"]["jumlah_item"] == 2739

    # 4b) Rentang kustom 15 hari (1 Okt - 15 Okt 2026)
    custom_oct = summarize_custom_range(
        tx_rows, date(2026, 10, 1), date(2026, 10, 15), exclude_legacy=True
    )
    assert custom_oct["filter"]["total_calendar_days"] == 15
    assert sum(d["omzet_kotor_rp"] for d in custom_oct["daily_series"]) == custom_oct["summary"]["omzet_kotor_rp"]

    # 4c) Zero-filling tanggal tanpa transaksi (1 Nov - 5 Nov 2026 -> 5 baris nol, tanpa crash)
    empty_range = summarize_custom_range(
        tx_rows, date(2026, 11, 1), date(2026, 11, 5), exclude_legacy=True
    )
    assert empty_range["filter"]["total_calendar_days"] == 5
    assert empty_range["summary"]["omzet_kotor_rp"] == 0
    assert empty_range["summary"]["rata_rata_tiket_rp"] == 0
    assert all(d["omzet_kotor_rp"] == 0 for d in empty_range["daily_series"])

    # =========================================================================
    # CETAK RINGKASAN HASIL KE STDOUT
    # =========================================================================
    print("=" * 88)
    print("SEMUA ASSERTION TEST LULUS 100% — SCRUM-25 PIPELINE AGREGASI FINANSIAL MULTI-PERIODE")
    print("=" * 88)

    print("\n[1] RINGKASAN AGREGASI BULANAN (2026-05 s/d 2026-10)")
    print(
        f"{'Bulan':<9} {'Trx':>5} {'Item':>5} {'Omzet Kotor':>13} {'Komisi':>11} {'Net Stlh Kom':>13} "
        f"{'Kom%':>6} {'AOV':>8} {'MoM%':>8} {'CASH':>11} {'QRIS':>11} {'TF':>11} {'Legacy?'}"
    )
    for m in monthly:
        mom = (m["growth_omzet_persen"] + "%") if m["growth_omzet_persen"] else "—"
        print(
            f"{m['periode']:<9} {m['jumlah_transaksi']:>5} {m['jumlah_item']:>5} "
            f"{m['omzet_kotor_rp']:>13,} {m['total_komisi_stylist_rp']:>11,} "
            f"{m['pendapatan_setelah_komisi_rp']:>13,} {m['rasio_komisi_persen']+'%':>6} "
            f"{m['rata_rata_tiket_rp']:>8,} {mom:>8} "
            f"{m['omzet_cash_rp']:>11,} {m['omzet_qris_rp']:>11,} {m['omzet_transfer_rp']:>11,} "
            f"{str(m['mengandung_data_legacy'])}"
        )

    print("\n[2] RINGKASAN AGREGASI TAHUNAN (2026)")
    y = yearly[0]
    print(
        f"  Tahun {y['periode']} | Trx={y['jumlah_transaksi']:,} | Item={y['jumlah_item']:,} | "
        f"Omzet=Rp {y['omzet_kotor_rp']:,} | Komisi=Rp {y['total_komisi_stylist_rp']:,} ({y['rasio_komisi_persen']}%) | "
        f"Net Setelah Komisi=Rp {y['pendapatan_setelah_komisi_rp']:,} | AOV=Rp {y['rata_rata_tiket_rp']:,}"
    )
    print(
        f"  Metode Bayar: CASH=Rp {y['omzet_cash_rp']:,} ({y['trx_cash']} trx) | "
        f"QRIS=Rp {y['omzet_qris_rp']:,} ({y['trx_qris']} trx) | "
        f"TRANSFER=Rp {y['omzet_transfer_rp']:,} ({y['trx_transfer']} trx)"
    )

    print("\n[3] RINGKASAN PERIODE MINGGUAN & HARIAN")
    print(f"  Total Bucket Harian   : {len(daily)} hari ({daily[0]['periode']} s/d {daily[-1]['periode']})")
    top_day = max(daily, key=lambda x: x["omzet_kotor_rp"])
    low_day = min(daily, key=lambda x: x["omzet_kotor_rp"])
    print(f"    - Hari Tertinggi    : {top_day['periode']} ({top_day['hari']}) -> Rp {top_day['omzet_kotor_rp']:,} ({top_day['jumlah_transaksi']} trx)")
    print(f"    - Hari Terendah     : {low_day['periode']} ({low_day['hari']}) -> Rp {low_day['omzet_kotor_rp']:,} ({low_day['jumlah_transaksi']} trx)")
    print(f"  Total Bucket Mingguan : {len(weekly)} minggu ISO ({weekly[0]['periode']} s/d {weekly[-1]['periode']})")
    top_wk = max(weekly, key=lambda x: x["omzet_kotor_rp"])
    print(f"    - Minggu Tertinggi  : {top_wk['periode']} ({top_wk['tanggal_mulai']}..{top_wk['tanggal_akhir']}) -> Rp {top_wk['omzet_kotor_rp']:,} ({top_wk['jumlah_transaksi']} trx)")

    print("\n[4] UJI FILTER TANGGAL KUSTOM (2026-10-01 s/d 2026-10-15, exclude_legacy=True)")
    cs = custom_oct["summary"]
    print(
        f"  Trx={cs['jumlah_transaksi']:,} | Item={cs['jumlah_item']:,} | Omzet=Rp {cs['omzet_kotor_rp']:,} | "
        f"Komisi=Rp {cs['total_komisi_stylist_rp']:,} ({cs['rasio_komisi_persen']}%) | "
        f"Net=Rp {cs['pendapatan_setelah_komisi_rp']:,} | AOV=Rp {cs['rata_rata_tiket_rp']:,}"
    )

    print("\n[5] UJI EXCLUDE LEGACY (MENU AKTIF ONLY, 16 Jun - 31 Okt 2026)")
    ao = active_only["summary"]
    print(
        f"  Trx={ao['jumlah_transaksi']:,} | Item={ao['jumlah_item']:,} | Omzet=Rp {ao['omzet_kotor_rp']:,} | "
        f"Komisi=Rp {ao['total_komisi_stylist_rp']:,} ({ao['rasio_komisi_persen']}%) | "
        f"Net=Rp {ao['pendapatan_setelah_komisi_rp']:,} | AOV=Rp {ao['rata_rata_tiket_rp']:,}"
    )

    print(
        f"\nOutput CSV Generated: {OUT_HARIAN_CSV.name}, {OUT_MINGGUAN_CSV.name}, "
        f"{OUT_BULANAN_CSV.name}, {OUT_TAHUNAN_CSV.name}"
    )


if __name__ == "__main__":
    run_pipeline()

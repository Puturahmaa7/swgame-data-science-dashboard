import pandas as pd
import streamlit as st
from src.components.ui import charts
from src.components.ui import components
from src.data import formatting
from src.insights import time as time_insights
from src.data.analysis_config import BRANCHES, GABUNGAN
from src.components.ui.insight_box import render_built

DESCRIPTION = "Distribusi transaksi berdasarkan hari dan jam pemesanan."

DAY_NAMES = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


def _hour_order(active_hours):
    hours = sorted(set(active_hours))
    if len(hours) < 2:
        return hours
    gaps = [((hours[(i + 1) % len(hours)] - h) % 24, hours[(i + 1) % len(hours)]) for i, h in enumerate(hours)]
    start = max(gaps)[1]
    return sorted(hours, key=lambda h: (h - start) % 24)


def _period(view):
    if view.date_range:
        return view.date_range
    return (pd.Timestamp(view.row["periodStart"]).date(), pd.Timestamp(view.row["periodEnd"]).date())


def _from_detail(view):
    detail = view.result.get("detail")
    if not isinstance(detail, dict) or not isinstance(detail.get("sales"), list):
        return None

    sales = pd.DataFrame(detail["sales"])
    if not {"branchName", "businessDate", "hour", "dayName"}.issubset(sales.columns):
        return None

    sales["businessDate"] = pd.to_datetime(sales["businessDate"], errors="coerce").dt.date
    sales = sales.dropna(subset=["businessDate", "hour"])

    start, end = _period(view)
    sales = sales[sales["businessDate"].between(start, end)]
    if not view.gabungan:
        sales = sales[sales["branchName"] == view.branch]
    if sales.empty:
        return {"empty": True}

    sales["hour"] = sales["hour"].astype(int)
    occurrences = (
        pd.Series(pd.date_range(start, end).dayofweek)
        .map(dict(enumerate(DAY_NAMES)))
        .value_counts()
        .reindex(DAY_NAMES)
        .replace(0, pd.NA)
    )

    names = [b for b in BRANCHES if b in set(sales["branchName"])]
    day_count = sales.groupby(["dayName", "branchName"]).size().unstack(fill_value=0)
    day_count = day_count.reindex(index=DAY_NAMES, columns=names, fill_value=0)
    day_count[GABUNGAN] = day_count.sum(axis=1)
    avg_day = day_count.div(occurrences, axis=0).astype(float).fillna(0)

    hours = _hour_order(sales["hour"].unique())
    hour_count = sales.groupby(["hour", "branchName"]).size().unstack(fill_value=0)
    hour_count = hour_count.reindex(index=hours, columns=names, fill_value=0)
    hour_count[GABUNGAN] = hour_count.sum(axis=1)
    hour_pct = hour_count / hour_count.sum(axis=0) * 100

    heat = {}
    for name in names:
        part = sales[sales["branchName"] == name]
        grid = part.groupby(["dayName", "hour"]).size().unstack(fill_value=0)
        grid = grid.reindex(index=DAY_NAMES, columns=hours, fill_value=0)
        grid = grid.div(occurrences, axis=0).astype(float).fillna(0)
        heat[name] = grid

    return {
        "names": names,
        "avg_day": avg_day,
        "hour_pct": hour_pct,
        "hours": hours,
        "heat": heat,
        "total": int(len(sales)),
        "late": int(sales["hour"].isin([0, 1]).sum()),
        "early": int(sales["hour"].between(2, 9).sum()),
        "scoped": True,
    }


def _from_saved(view):
    q = view.q(3)
    avg_day = pd.DataFrame.from_dict(q["rataRataTransaksiPerKemunculanHari"], orient="index").astype(float)
    hour_pct = pd.DataFrame.from_dict(q["persenTransaksiPerJam"], orient="index").astype(float)
    hour_pct.index = [int(h) for h in hour_pct.index]
    avg_day = avg_day.reindex(DAY_NAMES)
    names = [b for b in BRANCHES if b in avg_day.columns]
    if not view.gabungan:
        names = [b for b in names if b == view.branch]
    return {
        "names": names,
        "avg_day": avg_day,
        "hour_pct": hour_pct,
        "hours": list(hour_pct.index),
        "heat": {},
        "total": int(view.meta.get("sumberData", {}).get("jumlahTransaksiPeriode") or 0),
        "late": int(q.get("transaksiPukul0001") or 0),
        "early": int(q.get("transaksiPukul0209") or 0),
        "scoped": view.gabungan,
    }


def render(view):
    components.page_intro(DESCRIPTION, view)

    if view is None:
        st.info("Belum ada hasil analisis. Gunakan Perbarui data untuk menjalankan analisis pertama.")
        return

    data = _from_detail(view)
    if data is None:
        data = _from_saved(view)
    if data.get("empty"):
        st.info("Tidak ada transaksi pada filter yang dipilih.")
        return

    names = data["names"]
    scope = GABUNGAN if view.gabungan else view.branch
    avg_day, hour_pct = data["avg_day"], data["hour_pct"]
    if scope not in avg_day.columns:
        scope = names[0]

    busiest = avg_day[scope].idxmax()
    quietest = avg_day[scope].idxmin()
    peak_hour = hour_pct[scope].idxmax()
    late_share = data["late"] / data["total"] * 100 if data["total"] else None

    if view.gabungan and len(names) > 1:
        peaks = "; ".join(f"{b} pukul {int(hour_pct[b].idxmax()):02d}.00" for b in names)
    else:
        peaks = f"{formatting.pct(hour_pct[scope].max(), 1)} dari seluruh transaksi"

    components.kpi_grid(
        [
            ("Hari tersibuk", busiest, f"Rata-rata {formatting.num(avg_day.loc[busiest, scope], 1)} transaksi per hari", False),
            ("Hari tersepi", quietest, f"Rata-rata {formatting.num(avg_day.loc[quietest, scope], 1)} transaksi per hari", False),
            ("Jam puncak", f"{int(peak_hour):02d}.00", peaks, False),
            (
                "Transaksi pukul 00.00–01.59",
                formatting.num(data["late"]),
                f"{formatting.pct(late_share, 1)} dari seluruh transaksi" if late_share is not None else None,
                False,
            ),
        ]
    )

    colors = [components.branch_color(b, i) for i, b in enumerate(names)]

    with components.card("time-day"):
        components.card_title(
            "Rata-rata transaksi per hari dalam seminggu",
            "Dihitung per kemunculan hari, sehingga hari yang lebih sering muncul pada periode tidak tampak lebih ramai.",
        )
        long = avg_day[names].reset_index(names="Hari").melt(id_vars="Hari", var_name="Cabang", value_name="Rata")
        charts.grouped_bars(
            long, x="Hari", series="Cabang", value="Rata",
            order_x=DAY_NAMES, order_series=names, colors=colors,
            x_title="Hari dalam seminggu", y_title="Rata-rata transaksi per hari (transaksi)",
            tooltip_value=lambda v: formatting.num(v, 1), label_fn=lambda v: formatting.num(v, 1),
        )
        ranks = "; ".join(
            f"{b}: tersibuk pada hari {avg_day[b].idxmax()}, tersepi pada hari {avg_day[b].idxmin()}" for b in names
        )
        charts.note(ranks)

    with components.card("time-hour"):
        components.card_title(
            "Distribusi transaksi berdasarkan jam",
            "Persentase transaksi cabang pada setiap jam, berurutan dari jam buka. Angka menunjukkan jam dengan transaksi terbanyak.",
        )
        labels = [f"{int(h):02d}" for h in data["hours"]]
        rows = []
        for index, name in enumerate(names):
            for hour, label in zip(data["hours"], labels):
                value = float(hour_pct.loc[hour, name])
                rows.append({"Jam": label, "Cabang": name, "Persen": value})
        charts.lines(
            pd.DataFrame(rows), x="Jam", series="Cabang", value="Persen",
            order_x=labels, order_series=names, colors=colors,
            x_title="Jam transaksi (WITA)", y_title="Persentase transaksi cabang (%)",
            label_fn=lambda v: f"{formatting.num(v, 1)}%", value_format=".0f",
        )

    if data["heat"]:
        with components.card("time-heat"):
            components.card_title(
                "Kepadatan transaksi menurut hari dan jam",
                "Batas warna sama untuk kedua cabang, sehingga kepekatan dapat dibandingkan langsung."
                if len(data["heat"]) > 1
                else "Warna makin pekat berarti rata-rata transaksi per hari makin banyak.",
            )
            vmax = max(float(grid.to_numpy().max()) for grid in data["heat"].values()) or 1.0
            schemes = {"Bedugul": "blues", "Nangka": "oranges"}
            for index, name in enumerate(names):
                grid = data["heat"][name]
                frame = (
                    grid.rename(columns=lambda h: f"{int(h):02d}")
                    .reset_index(names="Hari")
                    .melt(id_vars="Hari", var_name="Jam", value_name="Rata")
                )
                charts.heatmap(
                    frame, x="Jam", y="Hari", value="Rata",
                    order_x=labels, order_y=DAY_NAMES,
                    scheme=schemes.get(name, "greys"), vmax=vmax, title=name,
                )

    render_built(time_insights.build, view, data, key="time-insights")
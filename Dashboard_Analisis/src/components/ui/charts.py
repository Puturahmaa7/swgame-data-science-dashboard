from __future__ import annotations
import html
import altair as alt
import pandas as pd
import streamlit as st
from src.data import formatting

INK = "#172033"
MUTED = "#5b6578"
GRID = "#e6e9ef"
NEUTRAL_DARK = "#3b4a66"
NEUTRAL_LIGHT = "#8b95a7"

STATUS_COLORS = {
    "bad": "#b42318",
    "warn": "#b7791f",
    "ok": "#2a8f6b",
}


def month_label(value):
    text = str(value)
    return formatting.bulan_label(text) if len(text) == 7 and text[4] == "-" else text


def juta_label(value):
    return f"{formatting.num(value, 1)} jt"


def axis_caption(x_title=None, y_title=None):
    parts = []
    if x_title:
        parts.append(f"Sumbu horizontal: {html.escape(x_title)}")
    if y_title:
        parts.append(f"Sumbu vertikal: {html.escape(y_title)}")
    if parts:
        st.markdown(f'<p class="sw-axis">{" · ".join(parts)}</p>', unsafe_allow_html=True)


def hbars(rows, max_value=None, marker=None, heading=None, empty_text="Tidak ada data.",
          y_title=None, x_title=None):
    if not rows:
        st.caption(empty_text)
        return

    top = max_value
    if top is None:
        top = max([r["value"] or 0 for r in rows] + ([marker] if marker else []) + [1e-9])
    top = top or 1e-9

    longest_text = max(len(str(r["text"])) for r in rows)
    scale = max(38.0, min(80.0, 100.0 - (longest_text * 1.8 + 4)))
    label_px = min(max(len(str(r["label"])) for r in rows) * 7.8 + 8, 240)
    style = f'style="--lw:{label_px:.0f}px"'

    body = ""
    if y_title:
        body += (
            f'<div class="hb-row hb-colhead" {style}>'
            f'<div class="hb-axis-y">{html.escape(y_title)}</div><div></div></div>'
        )
    for row in rows:
        value = max(row["value"] or 0, 0)
        width = min(value / top * scale, scale)
        mark = ""
        if marker:
            mark = f'<div class="hb-marker" style="left:{marker / top * scale:.2f}%"></div>'
        escaped = html.escape(str(row["text"]))
        if marker and width >= 22:
            text_html = f'<div class="hb-text inside" style="width:{width:.2f}%">{escaped}</div>'
        else:
            text_html = f'<div class="hb-text" style="left:{width:.2f}%">{escaped}</div>'
        body += (
            f'<div class="hb-row" {style}>'
            f'<div class="hb-label" title="{html.escape(str(row["label"]))}">{html.escape(str(row["label"]))}</div>'
            '<div class="hb-track">'
            f'<div class="hb-bar" style="width:{width:.2f}%;background:{row["color"]}"></div>'
            f"{text_html}{mark}</div></div>"
        )
    if x_title:
        body += (
            f'<div class="hb-row hb-xrow" {style}><div></div>'
            f'<div class="hb-axis-x">{html.escape(x_title)}</div></div>'
        )

    head = f'<p class="hb-head">{html.escape(heading)}</p>' if heading else ""
    st.markdown(head + body, unsafe_allow_html=True)


def legend(items):
    spans = "".join(
        f'<span><span class="sw-dot" style="background:{color}"></span>{html.escape(name)}</span>'
        for name, color in items
    )
    st.markdown(f'<div class="sw-legend-inline">{spans}</div>', unsafe_allow_html=True)


def note(text):
    st.markdown(f'<p class="sw-note">{html.escape(text)}</p>', unsafe_allow_html=True)


def stacked_rows(rows, x_title=None, y_title=None):
    out = ""
    for title, segments in rows:
        total = sum(max(v, 0) for _, v, _, _ in segments) or 1
        cells = ""
        for name, value, color, text_color in segments:
            share = max(value, 0) / total * 100
            if share >= 14:
                label = f"{formatting.pct(share, 1)} ({formatting.num(value)})"
            elif share >= 5:
                label = formatting.pct(share, 1)
            else:
                label = ""
            cells += (
                f'<div style="width:{share:.2f}%;background:{color};color:{text_color}" '
                f'title="{html.escape(name)}: {formatting.pct(share, 1)} ({formatting.num(value)})">{html.escape(label)}</div>'
            )
        out += f'<p class="sw-row-title">{html.escape(title)}</p><div class="sw-stack">{cells}</div>'
    st.markdown(out, unsafe_allow_html=True)
    axis_caption(x_title, y_title)


def diverging_rows(rows, left_label="kurang", right_label="lebih", x_title=None, y_title=None):
    peak = max(
        [abs(left) for _, left, _ in rows]
        + [sum(v for v, _, _ in parts) for _, _, parts in rows]
        + [1e-9]
    )
    out = ""
    for title, left, parts in rows:
        left_w = abs(left) / peak * 100
        left_text = formatting.rupiah_ringkas(abs(left)) if left_w >= 14 else ""
        left_html = (
            f'<div style="width:{left_w:.2f}%;background:{STATUS_COLORS["bad"]};color:#ffffff" '
            f'title="Stok {left_label}: {formatting.rupiah(abs(left))}">{html.escape(left_text)}</div>'
        )
        right_html = ""
        for value, color, text in parts:
            width = value / peak * 100
            inner = formatting.rupiah_ringkas(value) if width >= 14 else ""
            text_color = INK if color == "#b4a9f0" else "#ffffff"
            right_html += (
                f'<div style="width:{width:.2f}%;background:{color};color:{text_color}" '
                f'title="{html.escape(text)}">{html.escape(inner)}</div>'
            )
        out += (
            f'<p class="sw-row-title">{html.escape(title)}</p>'
            f'<div class="sw-split"><div class="neg">{left_html}</div><div class="pos">{right_html}</div></div>'
        )
    st.markdown(out, unsafe_allow_html=True)
    axis_caption(x_title, y_title)


def _style(chart, height):
    return (
        chart.properties(height=height, padding={"left": 4, "right": 12, "top": 16, "bottom": 4})
        .configure(background="transparent")
        .configure_view(stroke=None)
        .configure_axis(
            gridColor=GRID,
            labelColor=MUTED,
            titleColor=MUTED,
            labelFontSize=12,
            titleFontSize=12,
            titleFontWeight=500,
            titlePadding=12,
            labelFont="sans-serif",
            titleFont="sans-serif",
        )
        .configure_legend(labelColor=INK, labelFontSize=13, labelFont="sans-serif")
    )


def grouped_bars(frame, x, series, value, order_x, order_series, colors, y_title,
                 x_title=None, height=300, value_format=",.0f", tooltip_value=None, label_fn=None):
    if frame.empty:
        st.caption("Tidak ada data.")
        return

    if not hasattr(alt, "XOffset"):
        wide = frame.pivot(index=x, columns=series, values=value).reindex(order_x)
        st.bar_chart(wide, color=list(colors), stack=False, height=height,
                     x_label=x_title or x, y_label=y_title)
        return

    data = frame.copy()
    data["_nilai"] = data[value].map(tooltip_value or formatting.rupiah)
    data["_teks"] = data[value].map(label_fn or (lambda v: formatting.num(v, 1)))

    x_axis = alt.Axis(labelAngle=0, domain=False, ticks=False, labelPadding=8)
    bars = (
        alt.Chart(data)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X(f"{x}:N", sort=order_x, title=x_title, axis=x_axis),
            xOffset=alt.XOffset(f"{series}:N", sort=order_series),
            y=alt.Y(f"{value}:Q", title=y_title, axis=alt.Axis(format=value_format, tickCount=5)),
            color=alt.Color(
                f"{series}:N",
                scale=alt.Scale(domain=list(order_series), range=list(colors)),
                legend=alt.Legend(orient="top", title=None, symbolType="square"),
            ),
            tooltip=[alt.Tooltip(f"{x}:N"), alt.Tooltip(f"{series}:N"), alt.Tooltip("_nilai:N", title="Nilai")],
        )
    )
    labels = (
        alt.Chart(data)
        .mark_text(dy=-8, fontSize=11, color=INK)
        .encode(
            x=alt.X(f"{x}:N", sort=order_x),
            xOffset=alt.XOffset(f"{series}:N", sort=order_series),
            y=alt.Y(f"{value}:Q"),
            text="_teks:N",
        )
    )
    st.altair_chart(_style(bars + labels, height), width="stretch", theme=None)


def lines(
    frame,
    x,
    series,
    value,
    order_x,
    order_series,
    colors,
    y_title,
    x_title=None,
    label_fn=None,
    height=300,
    value_format=",.0f",
    tooltip=None,
):
    if frame.empty:
        st.caption("Tidak ada data.")
        return

    data = frame.reset_index(drop=True).copy()
    data["_teks"] = ""

    if label_fn:
        peaks = data.groupby(series)[value].idxmax()
        data.loc[peaks, "_teks"] = data.loc[peaks, value].map(label_fn)

    tooltip_fields = [
        alt.Tooltip(f"{x}:N", title="Bulan"),
        alt.Tooltip(
            "Cabang:N" if "Cabang" in data.columns else f"{series}:N",
            title="Cabang",
        ),
        alt.Tooltip(
            f"{value}:Q",
            format=",.1f",
            title=y_title,
        ),
    ]

    if tooltip:
        for item in tooltip:
            if item["field"] in (x, series, value):
                continue

            tooltip_type = item.get("type", "nominal")[0].upper()

            tooltip_kwargs = {}

            if item.get("title") is not None:
                tooltip_kwargs["title"] = item["title"]

            if item.get("format") is not None:
                tooltip_kwargs["format"] = item["format"]

            tooltip_fields.append(
                alt.Tooltip(
                    f"{item['field']}:{tooltip_type}",
                    **tooltip_kwargs,
                )
            )

    base = alt.Chart(data).encode(
        x=alt.X(
            f"{x}:N",
            sort=order_x,
            title=x_title,
            axis=alt.Axis(
                labelAngle=0,
                domain=False,
                ticks=False,
                labelPadding=8,
            ),
        ),
        y=alt.Y(
            f"{value}:Q",
            title=y_title,
            scale=alt.Scale(zero=True),
            axis=alt.Axis(
                format=value_format,
                tickCount=5,
            ),
        ),
        color=alt.Color(
            f"{series}:N",
            scale=alt.Scale(
                domain=list(order_series),
                range=list(colors),
            ),
            legend=alt.Legend(
                orient="top",
                title=None,
                symbolType="stroke",
            ),
        ),
    )

    line = base.mark_line(
        strokeWidth=2,
    )

    points = base.mark_point(
        size=70,
        filled=True,
    ).encode(
        tooltip=tooltip_fields,
    )

    chart = line + points

    if label_fn:
        labels = base.mark_text(
            dy=-12,
            fontSize=11,
            fontWeight=600,
        ).encode(
            text="_teks:N",
            color=alt.value(INK),
        )

        chart = chart + labels

    st.altair_chart(
        _style(chart, height),
        width="stretch",
        theme=None,
    )


def heatmap(frame, x, y, value, order_x, order_y, scheme, vmax, height=230, title=None,
            x_title="Jam transaksi (WITA)", y_title="Hari", legend_title="Rata-rata transaksi per hari",
            top_labels=5):
    if frame.empty:
        st.caption("Tidak ada data.")
        return

    x_enc = alt.X(f"{x}:O", sort=order_x, title=x_title, axis=alt.Axis(labelAngle=0, domain=False, ticks=False))
    y_enc = alt.Y(f"{y}:O", sort=order_y, title=y_title, axis=alt.Axis(domain=False, ticks=False))
    cells = (
        alt.Chart(frame)
        .mark_rect(stroke="#ffffff", strokeWidth=1)
        .encode(
            x=x_enc,
            y=y_enc,
            color=alt.Color(
                f"{value}:Q",
                scale=alt.Scale(scheme=scheme, domain=[0, vmax]),
                legend=alt.Legend(title=legend_title, orient="right"),
            ),
            tooltip=[alt.Tooltip(f"{y}:O", title="Hari"), alt.Tooltip(f"{x}:O", title="Jam"),
                     alt.Tooltip(f"{value}:Q", format=".1f", title="Rata-rata transaksi")],
        )
    )
    chart = cells
    top = frame[frame[value] > 0].nlargest(top_labels, value).copy()
    if not top.empty:
        top["_teks"] = top[value].map(lambda v: formatting.num(v, 1))
        labels = (
            alt.Chart(top)
            .mark_text(
                fontSize=11,
                fontWeight=600,
                color="#ffffff",
            )
            .encode(
                x=alt.X(f"{x}:O", sort=order_x),
                y=alt.Y(f"{y}:O", sort=order_y),
                text="_teks:N",
            )
        )
        chart = cells + labels
    if title:
        chart = chart.properties(title=alt.TitleParams(title, anchor="start", color=INK, fontSize=13))
    st.altair_chart(_style(chart, height), width="stretch", theme=None)


def month_diverging(frame, order_x, height=460):
    if frame.empty:
        st.caption("Tidak ada data.")
        return

    scaled = frame.assign(
        kurang=-frame["kurang"].abs(),
        lebih=frame["lebih"].abs(),
        netto=frame["netto"],
    )

    long = pd.concat(
        [
            scaled.assign(Arah="Kurang", Nilai=scaled["kurang"]),
            scaled.assign(Arah="Lebih", Nilai=scaled["lebih"]),
        ]
    )

    long["Teks"] = long["Nilai"].map(
        lambda v: (
            f"{formatting.num(abs(v) / 1_000, 1)} rb"
            if abs(v) < 1_000_000
            else f"{formatting.num(abs(v) / 1_000_000, 1)} jt"
        )
    )

    long["Tengah"] = long["Nilai"] / 2

    scaled["TeksNetto"] = scaled["netto"].map(
        lambda v: (
            f"Netto {formatting.num(v / 1_000, 1)} rb"
            if abs(v) < 1_000_000
            else f"Netto {formatting.num(v / 1_000_000, 1)} jt"
        )
    )

    x_enc = alt.X(
        "Bulan:N",
        sort=order_x,
        title="Bulan opname",
        axis=alt.Axis(
            labelAngle=0,
            domain=False,
            ticks=False,
            labelPadding=8,
        ),
    )

    bars = alt.Chart(long).mark_bar(size=46).encode(
        x=x_enc,
        y=alt.Y(
            "Nilai:Q",
            title="Nilai selisih",
            axis=alt.Axis(
                labelExpr=(
                    "abs(datum.value) < 1000000 "
                    "? format(datum.value / 1000, '.0f') + ' rb' "
                    ": format(datum.value / 1000000, '.1f') + ' jt'"
                )
            ),
        ),
        color=alt.Color(
            "Arah:N",
            scale=alt.Scale(
                domain=["Kurang", "Lebih"],
                range=[STATUS_COLORS["bad"], "#5b4bd6"],
            ),
            legend=alt.Legend(
                orient="top",
                title=None,
                symbolType="square",
            ),
        ),
        tooltip=[
            alt.Tooltip("Bulan:N"),
            alt.Tooltip("Arah:N"),
            alt.Tooltip("Teks:N", title="Nilai"),
        ],
    )

    inside = alt.Chart(long).mark_text(
        fontSize=11,
        fontWeight=600,
        color="#ffffff",
    ).encode(
        x=alt.X("Bulan:N", sort=order_x),
        y="Tengah:Q",
        text="Teks:N",
    )

    dots = alt.Chart(scaled).mark_point(
        filled=True,
        size=70,
        color=INK,
    ).encode(
        x=alt.X("Bulan:N", sort=order_x),
        y="netto:Q",
        tooltip=[
            alt.Tooltip("Bulan:N"),
            alt.Tooltip("TeksNetto:N", title="Netto"),
        ],
    )

    dot_text = alt.Chart(scaled).mark_text(
        align="left",
        dx=30,
        fontSize=11,
        color=INK,
    ).encode(
        x=alt.X("Bulan:N", sort=order_x),
        y="netto:Q",
        text="TeksNetto:N",
    )

    st.altair_chart(
        _style(bars + inside + dots + dot_text, height),
        width="stretch",
        theme=None,
    )


def dot_matrix(row_labels, columns):
    head = "".join(f'<th scope="col">{html.escape(name)}</th>' for name, _, _ in columns)
    body = ""
    for label in row_labels:
        cells = ""
        for name, color, filled in columns:
            if label in filled:
                cells += (
                    f'<td><span class="sw-dotcell" style="background:{color}" role="img" '
                    f'aria-label="Tidak terjual di {html.escape(name)}"></span></td>'
                )
            else:
                cells += '<td><span class="sw-dotcell" style="background:#e3e7ee" role="img" aria-label="Terjual atau tidak aktif"></span></td>'
        body += f'<tr><th scope="row">{html.escape(label)}</th>{cells}</tr>'
    st.markdown(
        '<div class="sw-table-wrap"><table class="sw-table" style="min-width:320px">'
        f'<thead><tr><th scope="col">Menu</th>{head}</tr></thead><tbody>{body}</tbody></table></div>',
        unsafe_allow_html=True,
    )
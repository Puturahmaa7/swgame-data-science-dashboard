import altair as alt
import streamlit as st

from formatting import format_number

INK = "#172033"
MUTED = "#5b6578"
GRID = "#e6e9ef"
BRANCH_COLORS = {"Bedugul": "#257de0", "Nangka": "#f47230"}
FALLBACK_COLORS = ["#257de0", "#f47230", "#2a8f6b", "#6a4ce2"]


def get_branch_colors(branch_names):
    return [
        BRANCH_COLORS.get(name, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])
        for index, name in enumerate(branch_names)
    ]


def apply_chart_style(chart, height):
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


def show_daily_bars(frame, day_order, branch_names, y_title, height=320):
    """Batang per hari, dikelompokkan per cabang. Kolom frame: Hari, Cabang, Jumlah."""
    if frame.empty:
        st.caption("Tidak ada data.")
        return

    data = frame.assign(Teks=frame["Jumlah"].map(lambda value: format_number(value, 1)))

    x_axis = alt.X(
        "Hari:N", sort=day_order, title=None,
        axis=alt.Axis(labelAngle=0, domain=False, ticks=False, labelPadding=8),
    )
    x_offset = alt.XOffset("Cabang:N", sort=branch_names)
    y_axis = alt.Y("Jumlah:Q", title=y_title, axis=alt.Axis(format=",.1~f", tickCount=5))

    bars = (
        alt.Chart(data)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=x_axis,
            xOffset=x_offset,
            y=y_axis,
            color=alt.Color(
                "Cabang:N",
                scale=alt.Scale(domain=branch_names, range=get_branch_colors(branch_names)),
                legend=alt.Legend(orient="top", title=None, symbolType="square"),
            ),
            tooltip=[
                alt.Tooltip("Hari:N"),
                alt.Tooltip("Cabang:N"),
                alt.Tooltip("Teks:N", title="Jumlah"),
            ],
        )
    )
    labels = (
        alt.Chart(data)
        .mark_text(dy=-8, fontSize=11, color=INK)
        .encode(x=x_axis, xOffset=x_offset, y=alt.Y("Jumlah:Q"), text="Teks:N")
    )

    st.altair_chart(apply_chart_style(bars + labels, height), width="stretch", theme=None)
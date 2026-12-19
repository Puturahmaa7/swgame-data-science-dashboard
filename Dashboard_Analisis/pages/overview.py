from src.components.ui import overview_view
from src.components.ui.page_context import render_custom

render_custom(
    overview_view.render,
    "Ringkasan",
    "Gambaran umum performa F&B dari hasil analisis tersimpan.",
    1,
    [("perCabang", "Performa penjualan per cabang")],
)
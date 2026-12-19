from src.components.ui import menu_view
from src.components.ui.page_context import render_custom

render_custom(
    menu_view.render,
    "Performa Menu",
    "Menu dengan kontribusi pendapatan dan jumlah porsi tertinggi, serta menu aktif tanpa transaksi.",
    2,
    [
        ("top10RevenueGabungan", "10 menu dengan pendapatan tertinggi"),
        ("top10PortionGabungan", "10 menu dengan porsi terjual tertinggi"),
        ("bottom10RevenueGabungan", "10 menu dengan pendapatan terendah"),
        ("top5RevenuePerCabang", "5 menu teratas per cabang"),
        ("menuAktifTanpaTransaksi", "Menu aktif tanpa transaksi"),
    ],
)
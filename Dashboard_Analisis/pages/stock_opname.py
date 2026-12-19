from src.components.ui import opname_view
from src.components.ui.page_context import render_custom

render_custom(
    opname_view.render,
    "Selisih Opname",
    "Perbandingan stok sistem dan stok fisik berdasarkan hasil stock opname.",
    5,
    [
        ("ringkasan", "Ringkasan stock opname per cabang"),
        ("nilaiSelisihPerKategori", "Nilai selisih berdasarkan kategori stok sistem"),
        ("selisihPerBulan", "Nilai selisih per bulan"),
        ("medianPersenKetidaksesuaianStokPositif", "Median persentase ketidaksesuaian stok positif"),
        ("itemSelisihTerbesar10", "10 item dengan nilai selisih terbesar"),
        ("itemBerselisihTanpaHpp", "Item berselisih tanpa HPP"),
    ],
)
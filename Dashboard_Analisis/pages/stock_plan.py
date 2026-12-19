from src.components.ui import stock_plan_view
from src.components.ui.page_context import render_custom

render_custom(
    stock_plan_view.render,
    "Perencanaan Stok",
    "Indikasi kebutuhan bahan untuk tujuh hari ke depan berdasarkan rata-rata pemakaian historis. Bukan purchase order.",
    4,
    [
        ("kekurangan7HariIdr", "Estimasi nilai kekurangan kebutuhan tujuh hari"),
        ("bahanPerluPerhatian", "Daftar bahan yang perlu diperhatikan"),
        ("top10BahanPemakaianNilai", "Bahan dengan nilai pemakaian tertinggi"),
    ],
)
from src.components.ui import ingredient_view
from src.components.ui.page_context import render_custom

render_custom(
    ingredient_view.render,
    "Bahan Baku",
    "Pemakaian bahan, nilai persediaan, status stok, dan estimasi kebutuhan tujuh hari.",
    4,
    [
        ("nilaiBulanan", "Nilai stok masuk, pemakaian, dan reject per bulan"),
        ("totalNilaiPerCabang", "Total nilai per cabang"),
        ("top10BahanPemakaianNilai", "10 bahan dengan nilai pemakaian tertinggi"),
        ("jumlahBahanPerStatusStok", "Jumlah bahan berdasarkan status stok"),
        ("kekurangan7HariIdr", "Estimasi nilai kekurangan kebutuhan tujuh hari"),
        ("bahanPerluPerhatian", "Bahan yang perlu diperhatikan"),
    ],
)
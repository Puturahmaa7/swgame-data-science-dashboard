from src.components.ui import time_view
from src.components.ui.page_context import render_custom

render_custom(
    time_view.render,
    "Pola Waktu",
    "Distribusi transaksi berdasarkan hari dan jam pemesanan.",
    3,
    [
        ("rataRataTransaksiPerKemunculanHari", "Rata-rata transaksi per hari"),
        ("persenTransaksiPerJam", "Persentase transaksi per jam"),
        ("jamPuncak", "Jam puncak per cabang"),
        ("persenJamPuncak", "Persentase transaksi pada jam puncak"),
        ("transaksiPukul0001", "Transaksi pukul 00.00–01.59"),
        ("transaksiPukul0209", "Transaksi pukul 02.00–09.59"),
    ],
)
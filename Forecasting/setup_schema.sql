CREATE SCHEMA IF NOT EXISTS forecasting;

-- 1. forecast_run: satu baris untuk setiap kali forecast dijalankan. Menjadi "induk" yang mengikat semua hasil dalam satu eksekusi.
CREATE TABLE IF NOT EXISTS forecasting.forecast_run (
  run_id        uuid PRIMARY KEY,             -- ID unik eksekusi
  run_at        timestamptz DEFAULT now(),    -- kapan forecast dijalankan
  data_start    date,                         -- tanggal pertama data yang dipakai
  data_end      date,                         -- tanggal terakhir data yang dipakai
  horizon_days  int DEFAULT 7,                -- jumlah hari yang diprediksi
  model_note    text                          -- catatan run, mis. "TARGET_KECUKUPAN=0.90; model per kelompok: Teratur=SES, ...; 8 lipatan backtest; sidik=..." (sidik = penanda isi run, mencegah run identik tersimpan dua kali)
);

-- 2. forecast_item: hasil utama, satu baris per cabang x bahan. Inilah yang ditampilkan di dashboard Streamlit.
CREATE TABLE IF NOT EXISTS forecasting.forecast_item (
  item_id          bigserial PRIMARY KEY,
  run_id           uuid REFERENCES forecasting.forecast_run(run_id) ON DELETE CASCADE,
  branch           text,                      -- CBG1 / CBG2
  ingredient_id    int,                       -- id bahan dari tabel Ingredient
  ingredient_name  text,
  base_unit        text,                      -- PCS / GRAM (dan satuan lain yang ada di tabel Ingredient)
  model_used       text,                      -- Naif musiman / WMA / SES / Holt-Winters / Nol (Nol = bahan tanpa penjualan)
  target_start     date,                      -- awal periode yang diprediksi
  target_end       date,                      -- akhir periode yang diprediksi
  forecast_qty     numeric,                   -- prediksi total pemakaian 7 hari
  safety_stock     numeric,                   -- stok pengaman (penyangga): yang lebih besar antara cadangan dari backtest dan minStock
  current_stock    numeric,                   -- stok awal saat forecast dibuat (dihitung dari StockMovement, stok negatif dianggap 0)
  buy_qty          numeric,                   -- jumlah yang perlu dibeli (sudah dibulatkan ke atas sesuai kelipatan satuan)
  status           text                       -- Beli / Stok cukup / Tidak dibeli (tanpa penjualan)
);

CREATE INDEX IF NOT EXISTS idx_forecast_item_run_branch
  ON forecasting.forecast_item (run_id, branch);

-- 3. forecast_backtest: nilai akurasi tiap model hasil backtesting. Dipakai untuk membuktikan pemilihan metode forecasting.
CREATE TABLE IF NOT EXISTS forecasting.forecast_backtest (
  run_id         uuid REFERENCES forecasting.forecast_run(run_id) ON DELETE CASCADE,
  branch         text,
  ingredient_id  int,
  model          text,                        -- Naif musiman / WMA / SES / Holt-Winters
  mae            numeric,                     -- rata-rata selisih absolut (per minggu uji, dalam satuan bahan)
  rmse           numeric,                     -- akar rata-rata kuadrat selisih (per minggu uji, dalam satuan bahan)
  wape           numeric,                     -- selisih absolut total / total aktual (0.91 = 91%)
  bias           numeric                      -- kecenderungan terlalu tinggi (+) atau rendah (-), relatif terhadap total aktual
);

CREATE INDEX IF NOT EXISTS idx_forecast_backtest_run
  ON forecasting.forecast_backtest (run_id, branch);

-- 4. forecast_snapshot: ringkasan JSON per run, mengikuti pola analytics.analytics_snapshot supaya dashboard bisa membacanya sama.
CREATE TABLE IF NOT EXISTS forecasting.forecast_snapshot (
  snapshot_id    bigserial PRIMARY KEY,
  run_id         uuid REFERENCES forecasting.forecast_run(run_id) ON DELETE CASCADE,
  snapshot_type  text,                        -- parameter / model_terpilih / stok_pengaman (satu baris per run), rekomendasi_detail / tebakan_harian (satu baris per cabang)
  branch         text,                        -- CBG1 / CBG2; kosong (NULL) untuk parameter, model_terpilih, dan stok_pengaman
  payload        jsonb                        -- isi ringkasan dalam JSON
);

CREATE INDEX IF NOT EXISTS idx_forecast_snapshot_run
  ON forecasting.forecast_snapshot (run_id, snapshot_type, branch);

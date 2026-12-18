CREATE SCHEMA IF NOT EXISTS forecasting;

-- 1. forecast_run: satu baris untuk setiap kali forecast dijalankan. Menjadi "induk" yang mengikat semua hasil dalam satu eksekusi.
CREATE TABLE IF NOT EXISTS forecasting.forecast_run (
  run_id        uuid PRIMARY KEY,             -- ID unik eksekusi
  run_at        timestamptz DEFAULT now(),    -- kapan forecast dijalankan
  data_start    date,                         -- tanggal pertama data yang dipakai
  data_end      date,                         -- tanggal terakhir data yang dipakai
  horizon_days  int DEFAULT 7,                -- jumlah hari yang diprediksi
  model_note    text                          -- catatan metode (mis. "WMA/SES/HW + hybrid")
);

-- 2. forecast_item: hasil utama, satu baris per cabang x bahan. Inilah yang ditampilkan di dashboard Streamlit.
CREATE TABLE IF NOT EXISTS forecasting.forecast_item (
  item_id          bigserial PRIMARY KEY,
  run_id           uuid REFERENCES forecasting.forecast_run(run_id) ON DELETE CASCADE,
  branch           text,                      -- CBG1 / CBG2 
  ingredient_id    int,                       -- id bahan dari tabel Ingredient
  ingredient_name  text,
  base_unit        text,                      -- PCS / GRAM
  model_used       text,                      -- WMA / SES / HW / HYBRID
  target_start     date,                      -- awal periode yang diprediksi
  target_end       date,                      -- akhir periode yang diprediksi
  forecast_qty     numeric,                   -- prediksi total pemakaian 7 hari
  safety_stock     numeric,                   -- stok pengaman
  current_stock    numeric,                   -- stok saat forecast dibuat
  buy_qty          numeric,                   -- jumlah yang perlu dibeli
  status           text                       -- Aman / Segera beli / Kritis
);

CREATE INDEX IF NOT EXISTS idx_forecast_item_run_branch
  ON forecasting.forecast_item (run_id, branch);

-- 3. forecast_backtest: nilai akurasi tiap model hasil backtesting. Dipakai untuk membuktikan pemilihan metode forecasting.
CREATE TABLE IF NOT EXISTS forecasting.forecast_backtest (
  run_id         uuid REFERENCES forecasting.forecast_run(run_id) ON DELETE CASCADE,
  branch         text,
  ingredient_id  int,
  model          text,                        -- WMA / SES / HW / HYBRID / NAIVE
  mae            numeric,                     -- rata-rata selisih absolut
  rmse           numeric,                     -- akar rata-rata kuadrat selisih
  wape           numeric,                     -- selisih absolut total / total aktual
  bias           numeric                      -- kecenderungan terlalu tinggi (+) atau rendah (-)
);

CREATE INDEX IF NOT EXISTS idx_forecast_backtest_run
  ON forecasting.forecast_backtest (run_id, branch);

-- 4. forecast_snapshot: ringkasan JSON per cabang, mengikuti pola analytics.analytics_snapshot supaya dashboard bisa membacanya sama.
CREATE TABLE IF NOT EXISTS forecasting.forecast_snapshot (
  snapshot_id    bigserial PRIMARY KEY,
  run_id         uuid REFERENCES forecasting.forecast_run(run_id) ON DELETE CASCADE,
  snapshot_type  text,                        -- mis. 'stock_forecast'
  branch         text,                        -- ALL / CBG1 / CBG2
  payload        jsonb                        -- isi ringkasan dalam JSON
);

CREATE INDEX IF NOT EXISTS idx_forecast_snapshot_run
  ON forecasting.forecast_snapshot (run_id, snapshot_type, branch);
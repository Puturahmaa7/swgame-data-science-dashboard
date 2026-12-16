import crypto from "crypto";

// =====================================================
// TIPE DATA
// =====================================================

// Membaca nilai worksheet tanpa bergantung langsung pada ExcelJS.
// Loader bertugas mengubah worksheet ExcelJS menjadi SheetReader.
export interface SheetReader {
  name: string;
  rowCount: number;
  get(row: number, col: number): unknown;
}

export interface YMD {
  y: number;
  m: number;
  d: number;
}

export type SaleStatusValue =
  | "LUNAS"
  | "BELUM_LUNAS"
  | "BON_PEGAWAI"
  | "FREE"
  | "FREE_OWNER";

export type PaymentMethodValue = "CASH" | "QRIS";

export interface ParsedItem {
  rowNumber: number;
  menuName: string;
  qty: number;
  lineTotal: number;
  unitPrice: number;
}

export interface ParsedSale {
  sheetName: string;
  firstRow: number;
  lastRow: number;
  staffName: string;
  billingNo: number | null;
  room: string | null;
  hour: number;
  minute: number;
  paidAmount: number;
  paymentMethod: PaymentMethodValue | null;
  status: SaleStatusValue | null;
  statusSource: "EXCEL" | "DERIVED" | "NONE";
  note: string | null;
  total: number;
  items: ParsedItem[];
  contentHash: string;
  occurrence: number;
}

export interface ParsedReject {
  sheetName: string;
  rowNumber: number;
  menuName: string;
  qty: number;
  note: string | null;
  contentHash: string;
  occurrence: number;
}

export interface ParsedSheet {
  sheetName: string;
  date: YMD | null;
  sales: ParsedSale[];
  rejects: ParsedReject[];
  errors: string[];
  warnings: string[];
}

// =====================================================
// KONFIGURASI KOLOM EXCEL
// =====================================================

// Nomor kolom menggunakan indeks 1-based, sesuai posisi di Excel.
const C = {
  STAFF: 2,
  BILLING: 3,
  ROOM: 4,
  MENU: 5,
  QTY: 6,
  TIME: 7,
  PRICE: 8,
  QR: 10,
  CASH: 11,
  NOTE: 12,
  STATUS: 13,
  RJ_MENU: 15,
  RJ_QTY: 16,
  RJ_NOTE: 17,
} as const;

// Data transaksi dimulai dari baris ke-4.
// Kolom A-M digunakan untuk membaca blok transaksi.
const FIRST_DATA_ROW = 4;
const LAST_SALE_COL = 13;

// =====================================================
// NORMALISASI TEKS
// =====================================================

// Menyeragamkan teks agar lebih mudah dibandingkan.
export function normText(v: unknown): string {
  if (v == null) return "";
  return String(v).trim().replace(/\s+/g, " ").toUpperCase();
}

// Mengambil nilai sebagai teks tanpa mengubah kapitalisasi.
const text = (v: unknown): string => {
  if (v == null) return "";
  if (typeof v === "string") return v.trim();
  if (typeof v === "number") return String(v);
  return "";
};

// =====================================================
// PERHITUNGAN ANGKA DAN RUMUS EXCEL
// =====================================================

// Mengubah huruf kolom Excel menjadi nomor kolom.
// Contoh: A = 1, Z = 26, AA = 27.
function colToNum(s: string): number {
  let n = 0;

  for (const ch of s) {
    n = n * 26 + (ch.charCodeAt(0) - 64);
  }

  return n;
}

// Membaca angka dari sel, termasuk rumus yang belum memiliki cached value.
// Rumus yang didukung hanya SUM dan AVERAGE.
class Calc {
  private memo = new Map<string, number | null>();

  constructor(private sheet: SheetReader) {}

  // Menyimpan hasil pembacaan agar sel yang sama tidak dihitung berulang.
  num(row: number, col: number, depth = 0): number | null {
    const key = `${row},${col}`;

    if (this.memo.has(key)) {
      return this.memo.get(key)!;
    }

    const value = this.compute(this.sheet.get(row, col), depth);
    this.memo.set(key, value);

    return value;
  }

  private compute(raw: unknown, depth: number): number | null {
    if (raw == null || raw === "") return null;

    if (typeof raw === "number") {
      return Number.isFinite(raw) ? raw : null;
    }

    if (typeof raw === "string") {
      const value = raw.trim();

      if (value.startsWith("=")) {
        return this.formula(value, depth);
      }

      if (value.startsWith("#")) {
        throw new Error(`Sel berisi error Excel: ${value}`);
      }

      const number = Number(value);
      return value !== "" && Number.isFinite(number) ? number : null;
    }

    if (typeof raw === "object" && !(raw instanceof Date)) {
      const cell = raw as { formula?: unknown; result?: unknown };

      if (typeof cell.result === "number") {
        return cell.result;
      }

      if (typeof cell.formula === "string") {
        return this.formula(cell.formula, depth);
      }
    }

    return null;
  }

  // Menghitung rumus SUM atau AVERAGE dari sel maupun rentang sel.
  private formula(f: string, depth: number): number {
    if (depth > 10) {
      throw new Error(`Rumus terlalu dalam: ${f}`);
    }

    const match = f
      .trim()
      .replace(/^=/, "")
      .match(/^(SUM|AVERAGE)\((.*)\)$/i);

    if (!match) {
      throw new Error(`Rumus tidak didukung: ${f}`);
    }

    const values: number[] = [];

    for (const arg of match[2].split(",")) {
      const range = arg
        .trim()
        .replace(/\$/g, "")
        .match(/^([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?$/i);

      if (!range) {
        throw new Error(`Argumen rumus tidak didukung: ${f}`);
      }

      const col1 = colToNum(range[1].toUpperCase());
      const row1 = Number(range[2]);
      const col2 = colToNum((range[3] ?? range[1]).toUpperCase());
      const row2 = Number(range[4] ?? range[2]);

      for (let row = Math.min(row1, row2); row <= Math.max(row1, row2); row++) {
        for (
          let col = Math.min(col1, col2);
          col <= Math.max(col1, col2);
          col++
        ) {
          const value = this.num(row, col, depth + 1);

          if (value != null) {
            values.push(value);
          }
        }
      }
    }

    const sum = values.reduce((a, b) => a + b, 0);

    if (match[1].toUpperCase() === "SUM") {
      return sum;
    }

    return values.length ? sum / values.length : 0;
  }
}

// =====================================================
// TANGGAL DAN WAKTU
// =====================================================

// Mendukung singkatan nama bulan dalam bahasa Indonesia dan Inggris.
const MONTHS: Record<string, number> = {
  jan: 1,
  feb: 2,
  mar: 3,
  apr: 4,
  mei: 5,
  may: 5,
  jun: 6,
  jul: 7,
  agu: 8,
  aug: 8,
  sep: 9,
  okt: 10,
  oct: 10,
  nov: 11,
  des: 12,
  dec: 12,
};

// Membaca tanggal dari sel A1.
// Format teks yang didukung: "1 Oktober 2026".
export function parseSheetDate(raw: unknown): YMD | null {
  if (raw instanceof Date) {
    return {
      y: raw.getUTCFullYear(),
      m: raw.getUTCMonth() + 1,
      d: raw.getUTCDate(),
    };
  }

  const match = String(raw ?? "")
    .trim()
    .match(/^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$/);

  if (!match) return null;

  const month = MONTHS[match[2].slice(0, 3).toLowerCase()];
  if (!month) return null;

  const ymd = {
    y: Number(match[3]),
    m: month,
    d: Number(match[1]),
  };

  // Memastikan tanggal benar-benar valid.
  const check = new Date(Date.UTC(ymd.y, ymd.m - 1, ymd.d));

  if (check.getUTCMonth() !== ymd.m - 1 || check.getUTCDate() !== ymd.d) {
    return null;
  }

  return ymd;
}

// Membaca waktu dari sel Excel dalam bentuk Date, angka, atau teks.
function parseTime(raw: unknown): { h: number; m: number } | null {
  let totalMinutes: number | null = null;
  const DAY_MS = 86_400_000;

  if (raw instanceof Date) {
    const ms = ((raw.getTime() % DAY_MS) + DAY_MS) % DAY_MS;
    totalMinutes = Math.round(ms / 60_000);
  } else if (typeof raw === "number" && raw >= 0) {
    totalMinutes = Math.round((raw % 1) * 1440);
  } else if (typeof raw === "string") {
    const match = raw.trim().match(/^(\d{1,2})[:.](\d{2})(?::\d{2})?$/);

    if (match) {
      totalMinutes = Number(match[1]) * 60 + Number(match[2]);
    }
  }

  if (totalMinutes == null) return null;

  totalMinutes %= 1440;

  return {
    h: Math.floor(totalMinutes / 60),
    m: totalMinutes % 60,
  };
}

// =====================================================
// HELPER
// =====================================================

// Mengambil nilai unik dan mengabaikan teks kosong.
const distinct = (xs: string[]): string[] => [...new Set(xs.filter(Boolean))];

// Membuat hash singkat untuk mengenali data yang sama.
const sha1 = (s: string): string =>
  crypto.createHash("sha1").update(s).digest("hex").slice(0, 20);

// Menyesuaikan keterangan transaksi Excel dengan status yang digunakan sistem.
function mapStatus(raw: string): SaleStatusValue | null {
  const key = raw
    .toUpperCase()
    .replace(/[\s_]+/g, " ")
    .trim();

  if (key === "LUNAS") return "LUNAS";
  if (key === "BELUM LUNAS") return "BELUM_LUNAS";
  if (key === "BON PEGAWAI" || key === "BON") return "BON_PEGAWAI";
  if (key === "FREE") return "FREE";
  if (key === "FREE OWNER") return "FREE_OWNER";

  return null;
}

// =====================================================
// PARSER SHEET
// =====================================================

// Membaca satu worksheet dan memisahkan data penjualan serta reject.
// Fungsi ini hanya mengolah data Excel dan tidak berinteraksi dengan database.
export function parseSheet(sheet: SheetReader): ParsedSheet {
  const out: ParsedSheet = {
    sheetName: sheet.name,
    date: parseSheetDate(sheet.get(1, 1)),
    sales: [],
    rejects: [],
    errors: [],
    warnings: [],
  };

  // Sheet tanpa tanggal pada A1 bukan sheet transaksi harian.
  if (!out.date) return out;

  const calc = new Calc(sheet);
  const where = (row: number) => `Sheet ${sheet.name} baris ${row}`;

  // Memeriksa apakah seluruh kolom transaksi A-M pada satu baris kosong.
  const isBlank = (row: number): boolean => {
    for (let col = 1; col <= LAST_SALE_COL; col++) {
      const value = sheet.get(row, col);

      if (
        value != null &&
        !(typeof value === "string" && value.trim() === "")
      ) {
        return false;
      }
    }

    return true;
  };

  // ---------------------------------------------------
  // 1. MEMBACA BLOK TRANSAKSI
  // ---------------------------------------------------

  // Satu blok baris berurutan dianggap sebagai satu transaksi.
  // Baris kosong menjadi pemisah antartransaksi.
  const blocks: number[][] = [];
  let currentBlock: number[] = [];

  for (let row = FIRST_DATA_ROW; row <= sheet.rowCount; row++) {
    if (isBlank(row)) {
      if (currentBlock.length) {
        blocks.push(currentBlock);
      }

      currentBlock = [];
    } else {
      currentBlock.push(row);
    }
  }

  if (currentBlock.length) {
    blocks.push(currentBlock);
  }

  const seenSale = new Map<string, number>();

  for (const rows of blocks) {
    const items: ParsedItem[] = [];
    let rowOk = true;

    // Setiap baris dalam blok dibaca sebagai satu item penjualan.
    for (const row of rows) {
      const menuName = normText(sheet.get(row, C.MENU));
      const qty = calc.num(row, C.QTY);
      const price = calc.num(row, C.PRICE);

      if (!menuName || qty == null || qty <= 0 || price == null) {
        out.errors.push(
          `${where(row)}: baris item tidak lengkap (pesanan/jumlah/harga)`,
        );

        rowOk = false;
        continue;
      }

      items.push({
        rowNumber: row,
        menuName,
        qty,
        lineTotal: Math.round(price),
        unitPrice: Math.round((price / qty) * 100) / 100,
      });
    }

    // Transaksi dengan item tidak valid tidak diteruskan.
    if (!rowOk) continue;

    const firstRow = rows[0];
    const lastRow = rows[rows.length - 1];

    // Nama pegawai dalam satu blok transaksi.
    const staffs = distinct(
      rows.map((row) => normText(sheet.get(row, C.STAFF))),
    );

    if (!staffs.length) {
      out.errors.push(`${where(firstRow)}: Nama Pegawai kosong`);
      continue;
    }

    if (staffs.length > 1) {
      out.warnings.push(
        `${where(firstRow)}: blok punya ${staffs.length} nama pegawai (${staffs.join(", ")}), dipakai "${staffs[0]}"`,
      );
    }

    // Nomor billing dapat berupa angka biasa atau teks tambahan.
    const billings = distinct(
      rows.map((row) => text(sheet.get(row, C.BILLING))),
    );

    const billingNo = billings.length
      ? (() => {
          const raw = billings[0].trim();

          // Angka bulat, termasuk -1 untuk lobby dan -2 untuk bon pegawai.
          if (/^-?\d+$/.test(raw)) return Number(raw);

          // Jika bukan angka murni, ambil angka pertama yang ditemukan.
          const match = raw.match(/\d+/);
          return match ? Number(match[0]) : null;
        })()
      : null;

    const billingIsPlain = billings.length === 1 && /^-?\d+$/.test(billings[0]);

    if (!billingIsPlain && billings.length) {
      out.warnings.push(
        `${where(firstRow)}: billing tidak seragam atau bukan angka (${billings.join(" | ")}), dipakai ${billingNo}`,
      );
    }

    // Ruangan yang digunakan dalam transaksi.
    const rooms = distinct(rows.map((row) => text(sheet.get(row, C.ROOM))));

    if (rooms.length > 1) {
      out.warnings.push(
        `${where(firstRow)}: ruangan tidak seragam (${rooms.join(", ")}), dipakai "${rooms[0]}"`,
      );
    }

    // Mengambil waktu pemesanan pertama yang valid.
    const times = rows.map((row) => parseTime(sheet.get(row, C.TIME)));
    const firstTime = times.find((time) => time != null);

    if (!firstTime) {
      out.errors.push(`${where(firstRow)}: Waktu Pemesanan tidak valid`);
      continue;
    }

    if (
      distinct(times.map((time) => (time ? `${time.h}:${time.m}` : "")))
        .length > 1
    ) {
      out.warnings.push(
        `${where(firstRow)}: waktu pemesanan tidak seragam, dipakai ${firstTime.h}:${String(firstTime.m).padStart(2, "0")} (baris pertama)`,
      );
    }

    // -------------------------------------------------
    // PEMBAYARAN
    // -------------------------------------------------

    // Menjumlahkan pembayaran QRIS dan Cash dari seluruh baris transaksi.
    let qris = 0;
    let cash = 0;

    for (const row of rows) {
      qris += calc.num(row, C.QR) ?? 0;
      cash += calc.num(row, C.CASH) ?? 0;
    }

    qris = Math.round(qris);
    cash = Math.round(cash);

    // Satu transaksi hanya boleh menggunakan satu metode pembayaran.
    if (qris > 0 && cash > 0) {
      out.errors.push(
        `${where(firstRow)}: pembayaran campuran (QRIS ${qris}, Cash ${cash}), harus dipisah atau diperbaiki di Excel`,
      );

      continue;
    }

    const paidAmount = qris + cash;

    const paymentMethod: PaymentMethodValue | null =
      qris > 0 ? "QRIS" : cash > 0 ? "CASH" : null;

    // Total transaksi dihitung dari seluruh item, bukan dari kolom Pay.
    const total = items.reduce((sum, item) => sum + item.lineTotal, 0);

    // -------------------------------------------------
    // STATUS TRANSAKSI
    // -------------------------------------------------

    // Keterangan di Excel menjadi acuan utama.
    // Jika kosong, status LUNAS dapat ditentukan dari nominal pembayaran.
    const statusRaw =
      distinct(rows.map((row) => text(sheet.get(row, C.STATUS))))[0] ?? "";

    let status: SaleStatusValue | null = null;
    let statusSource: ParsedSale["statusSource"] = "NONE";

    if (statusRaw) {
      status = mapStatus(statusRaw);

      if (status) {
        statusSource = "EXCEL";
      } else {
        out.warnings.push(
          `${where(firstRow)}: Keterangan "${statusRaw}" tidak dikenal, status dikosongkan`,
        );
      }
    } else if (total > 0 && paidAmount >= total) {
      status = "LUNAS";
      statusSource = "DERIVED";
    }

    // Ketidaksesuaian pembayaran dicatat sebagai peringatan.
    if (paidAmount > 0 && paidAmount !== total) {
      out.warnings.push(
        `${where(firstRow)}: pembayaran ${paidAmount} tidak sama dengan total ${total}`,
      );
    }

    if (status === "LUNAS" && paidAmount < total) {
      out.warnings.push(
        `${where(firstRow)}: status LUNAS tetapi pembayaran ${paidAmount} kurang dari total ${total}`,
      );
    }

    // Menggabungkan catatan dari seluruh baris dalam satu transaksi.
    const noteParts = distinct(rows.map((row) => text(sheet.get(row, C.NOTE))));

    if (!billingIsPlain && billings.length) {
      noteParts.push(`Billing asli: ${billings.join(", ")}`);
    }

    const note = noteParts.length ? noteParts.join("; ") : null;

    // Hash digunakan untuk mengenali transaksi dengan isi yang sama.
    const contentHash = sha1(
      JSON.stringify({
        s: staffs[0],
        b: billings,
        r: rooms[0] ?? null,
        t: `${firstTime.h}:${firstTime.m}`,
        i: items.map((item) => [item.menuName, item.qty, item.lineTotal]),
        p: paidAmount,
        m: paymentMethod,
        k: statusRaw,
        n: note,
      }),
    );

    // occurrence membedakan transaksi yang memiliki isi identik.
    const occurrence = (seenSale.get(contentHash) ?? 0) + 1;
    seenSale.set(contentHash, occurrence);

    out.sales.push({
      sheetName: sheet.name,
      firstRow,
      lastRow,
      staffName: staffs[0],
      billingNo,
      room: rooms[0] ?? null,
      hour: firstTime.h,
      minute: firstTime.m,
      paidAmount,
      paymentMethod,
      status,
      statusSource,
      note,
      total,
      items,
      contentHash,
      occurrence,
    });
  }

  // ---------------------------------------------------
  // 2. MEMBACA DATA REJECT
  // ---------------------------------------------------

  // Data reject berada di kolom O-Q dan dibaca terpisah dari transaksi.
  const seenReject = new Map<string, number>();

  for (let row = FIRST_DATA_ROW; row <= sheet.rowCount; row++) {
    const menuName = normText(sheet.get(row, C.RJ_MENU));

    // Lewati baris kosong dan baris judul tabel reject.
    if (!menuName || menuName === "NAMA MENU") continue;

    const qty = calc.num(row, C.RJ_QTY);

    if (qty == null || qty <= 0) {
      out.errors.push(
        `${where(row)}: reject "${menuName}" tanpa jumlah yang valid`,
      );

      continue;
    }

    const note = text(sheet.get(row, C.RJ_NOTE)) || null;

    // Hash dan occurrence digunakan untuk membedakan data reject yang sama.
    const contentHash = sha1(JSON.stringify([menuName, qty, note]));

    const occurrence = (seenReject.get(contentHash) ?? 0) + 1;
    seenReject.set(contentHash, occurrence);

    out.rejects.push({
      sheetName: sheet.name,
      rowNumber: row,
      menuName,
      qty,
      note,
      contentHash,
      occurrence,
    });
  }

  return out;
}

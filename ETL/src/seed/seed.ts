import { PrismaClient, BaseUnit, Role, MovementType } from "@prisma/client";

import bcrypt from "bcryptjs";

const prisma = new PrismaClient();

const { PCS, GRAM } = BaseUnit;

const DEFAULT_PASSWORD = "password123";

// Data master cabang dan akun pengguna.

const BRANCHES = [
  {
    code: "CBG1",
    name: "Cabang 1 Bedugul",
    address: "Bedugul",
  },
  {
    code: "CBG2",
    name: "Cabang 2 Nangka",
    address: "Nangka",
  },
];

const USERS = [
  {
    username: "owner",
    name: "Owner",
    role: Role.OWNER,
    branches: ["CBG1", "CBG2"],
  },
  {
    username: "karyawan_cabang1",
    name: "Karyawan Cabang 1",
    role: Role.KASIR,
    branches: ["CBG1"],
  },
  {
    username: "karyawan_cabang2",
    name: "Karyawan Cabang 2",
    role: Role.KASIR,
    branches: ["CBG2"],
  },
];

// Daftar bahan baku beserta satuan, stok minimum, dan nama alternatifnya.

const ingredients = [
  { name: "MI GORENG", baseUnit: PCS, minStock: 0, aliases: ["MIE GORENG"] },
  { name: "MI KUAH", baseUnit: PCS, minStock: 0, aliases: ["MIE KUAH"] },
  { name: "EXTRAJOSS", baseUnit: PCS, minStock: 0, aliases: ["EXTRAJOS"] },
  { name: "SOSIS", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "BAKSO", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "KENTANG", baseUnit: GRAM, minStock: 0, aliases: [] },
  { name: "KUKUBIMA", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "TELOR", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "ROTI", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "AHH", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "AQUA", baseUnit: PCS, minStock: 0, aliases: ["AQUAA"] },
  { name: "BENG BENG", baseUnit: PCS, minStock: 0, aliases: [] },
  {
    name: "DRINK BENG BENG",
    baseUnit: PCS,
    minStock: 0,
    aliases: ["BENG DRINK"],
  },
  { name: "CHIKI BALL", baseUnit: PCS, minStock: 0, aliases: ["CHIKI"] },
  { name: "CHOCOLATOS", baseUnit: PCS, minStock: 0, aliases: ["COCOLATOS"] },
  {
    name: "CHOCOLATOS RICH",
    baseUnit: PCS,
    minStock: 0,
    aliases: ["CHOCO RICH"],
  },
  { name: "COLA", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "FANTA", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "FLORIDINA", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "GARUDA CRUNCHY", baseUnit: PCS, minStock: 0, aliases: ["CRUNCHY"] },
  { name: "GARUDA PILUS", baseUnit: PCS, minStock: 0, aliases: [] },
  {
    name: "GARUDA PILUS KECIL",
    baseUnit: PCS,
    minStock: 0,
    aliases: ["PILUS KECIL"],
  },
  {
    name: "GOOD TIME",
    baseUnit: PCS,
    minStock: 0,
    aliases: ["GOODTIME", "GOOTIME"],
  },
  {
    name: "GOODDAY",
    baseUnit: PCS,
    minStock: 0,
    aliases: ["GOODAY", "GOOD DAY"],
  },
  { name: "HAPPYTOS", baseUnit: PCS, minStock: 0, aliases: ["HAPPYTOSS"] },
  { name: "JETZ", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "MILO", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "MOMOGI", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "NASI", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "NUTRISARI", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "ROSTA", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "SPRITE", baseUnit: PCS, minStock: 0, aliases: [] },
  {
    name: "TEH PUCUK",
    baseUnit: PCS,
    minStock: 0,
    aliases: ["PUCUK", "TEH PUCUK HARUM"],
  },
  { name: "TEH TARIK", baseUnit: PCS, minStock: 0, aliases: [] },
  {
    name: "TICTAC",
    baseUnit: PCS,
    minStock: 0,
    aliases: ["TIC TAC"],
  },
  {
    name: "TWIST",
    baseUnit: PCS,
    minStock: 0,
    aliases: ["CHICKI TWIST", "CHIKY TWIST", "CHIKI TWIST"],
  },
  { name: "CHITATO", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "SIIP", baseUnit: PCS, minStock: 0, aliases: ["SIP"] },
  { name: "TICTIC", baseUnit: PCS, minStock: 0, aliases: ["TIC TIC"] },
  { name: "SNACK 2000", baseUnit: PCS, minStock: 0, aliases: [] },
  {
    name: "WHITE COFFEE",
    baseUnit: PCS,
    minStock: 0,
    aliases: ["WHITE COFE", "WHITE COFFE"],
  },
  { name: "ES BATU", baseUnit: PCS, minStock: 0, aliases: ["ES", "ESBATU"] },
  { name: "ES SUSU", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "ES TEH", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "TEH HANGAT", baseUnit: PCS, minStock: 0, aliases: ["TEH"] },
  { name: "KOPI", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "AIR ES", baseUnit: PCS, minStock: 0, aliases: ["AIRES"] },
  { name: "SUSU", baseUnit: PCS, minStock: 0, aliases: [] },
  { name: "GULA", baseUnit: GRAM, minStock: 0, aliases: [] },
];

// Daftar menu, harga jual, kategori, dan nama alternatif.

const menus = [
  {
    name: "GULA",
    description: "Tambahan gula untuk menyesuaikan rasa manis minuman.",
    price: 0,
    category: "Tambahan",
    aliases: [],
    isActive: false,
  },
  {
    name: "CHITATO",
    description:
      "Keripik kentang Chitato bergelombang yang renyah dengan bumbu gurih.",
    price: 3000,
    category: "Snack",
    aliases: [],
    isActive: true,
  },
  {
    name: "SIIP",
    description:
      "Snack jagung SiiP yang ringan dan renyah, camilan hemat untuk teman santai.",
    price: 1000,
    category: "Snack",
    aliases: ["SIP"],
    isActive: true,
  },
  {
    name: "SNACK 2000",
    description:
      "Aneka snack kemasan harga Rp2.000, varian menyesuaikan stok yang tersedia.",
    price: 2000,
    category: "Snack",
    aliases: [],
    isActive: true,
  },
  {
    name: "TEH HANGAT",
    description:
      "Teh manis hangat yang diseduh segar, pas untuk menemani waktu santai.",
    price: 5000,
    category: "Minuman",
    aliases: ["TEH"],
    isActive: true,
  },
  {
    name: "ES BATU",
    description: "Segelas es batu untuk mendinginkan minuman pilihanmu.",
    price: 3000,
    category: "Tambahan",
    aliases: ["ES", "ESBATU"],
    isActive: true,
  },
  {
    name: "TEH PUCUK",
    description:
      "Teh Pucuk Harum dalam kemasan botol dengan rasa teh melati yang segar.",
    price: 5000,
    category: "Minuman",
    aliases: ["PUCUK", "TEH PUCUK HARUM"],
    isActive: true,
  },
  {
    name: "AIR ES",
    description: "Air putih dingin dengan es batu, segar untuk melepas dahaga.",
    price: 4000,
    category: "Minuman",
    aliases: ["AIRES"],
    isActive: true,
  },
  {
    name: "MOMOGI",
    description:
      "Snack stik jagung Momogi yang renyah dengan pilihan rasa gurih.",
    price: 1000,
    category: "Snack",
    aliases: [],
    isActive: true,
  },
  {
    name: "KENTANG",
    description:
      "Kentang goreng renyah di luar dan lembut di dalam, cocok dinikmati bersama teman.",
    price: 12000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "AQUA",
    description: "Air mineral Aqua dalam kemasan botol.",
    price: 5000,
    category: "Minuman",
    aliases: ["AQUAA"],
    isActive: true,
  },
  {
    name: "MI TELOR",
    description:
      "Mi goreng instan dengan tambahan telur, gurih dan mengenyangkan.",
    price: 11000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "JOSHUA",
    description:
      "Minuman khas warkop dari Extra Joss yang dicampur susu, manis, creamy, dan menambah tenaga.",
    price: 8000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "MIGOR",
    description: "Mi goreng instan dengan bumbu khas, disajikan hangat.",
    price: 8000,
    category: "Makanan",
    aliases: ["MI GORENG", "MIE GORENG"],
    isActive: true,
  },
  {
    name: "MILO",
    description:
      "Minuman cokelat malt Milo yang manis dan creamy, bisa panas atau dingin.",
    price: 7000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "TEH TARIK",
    description:
      "Teh susu yang ditarik hingga berbusa, rasanya manis dan creamy.",
    price: 7000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "MI DOUBLE",
    description:
      "Mi goreng instan porsi dobel (dua bungkus) untuk yang lapar berat.",
    price: 14000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "MI KUAH",
    description:
      "Mi instan berkuah hangat dengan kuah gurih yang menghangatkan.",
    price: 8000,
    category: "Makanan",
    aliases: ["MIE KUAH"],
    isActive: true,
  },
  {
    name: "MIX PLATER",
    description:
      "Sepiring aneka camilan goreng campur, pas untuk dinikmati ramai-ramai.",
    price: 18000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "EXTRAJOSS",
    description:
      "Minuman energi Extra Joss yang diseduh dingin untuk menambah semangat.",
    price: 5000,
    category: "Minuman",
    aliases: ["EXTRAJOS"],
    isActive: true,
  },
  {
    name: "RICE BOWL",
    description:
      "Nasi hangat dalam mangkuk dengan lauk di atasnya, praktis dan mengenyangkan.",
    price: 15000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "GOODDAY",
    description:
      "Kopi Good Day yang manis dan creamy, bisa disajikan panas atau dingin.",
    price: 7000,
    category: "Minuman",
    aliases: ["GOODAY", "GOOD DAY"],
    isActive: true,
  },
  {
    name: "FLORIDINA",
    description:
      "Minuman jeruk Floridina dengan bulir jeruk, segar diminum dingin.",
    price: 5000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "SPRITE",
    description: "Minuman bersoda Sprite rasa lemon-lime yang segar.",
    price: 7000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "MI DOUBLE TELOR",
    description:
      "Mi goreng instan porsi dobel dengan tambahan telur, puas dan mengenyangkan.",
    price: 17000,
    category: "Makanan",
    aliases: ["MIE DOUBLE TELOR"],
    isActive: true,
  },
  {
    name: "NUTRISARI",
    description: "Minuman serbuk rasa buah Nutrisari yang manis dan segar.",
    price: 5000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "OMLET",
    description: "Omelet telur yang dimasak dadakan, lembut dan gurih.",
    price: 15000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "COLA",
    description: "Minuman bersoda rasa cola, segar disajikan dingin.",
    price: 7000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "GARUDA PILUS KECIL",
    description:
      "Garuda Pilus kemasan kecil, butiran renyah dan gurih dari tepung tapioka.",
    price: 1000,
    category: "Snack",
    aliases: ["PILUS KECIL"],
    isActive: true,
  },
  {
    name: "DRINK BENG BENG",
    description:
      "Minuman cokelat Beng-Beng Drink yang manis, bisa panas atau dingin.",
    price: 7000,
    category: "Minuman",
    aliases: ["BENG DRINK"],
    isActive: true,
  },
  {
    name: "MI KUAH TELOR",
    description:
      "Mi instan kuah dengan tambahan telur, hangat dan mengenyangkan.",
    price: 11000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "MI KUAH DOUBLE TELOR",
    description:
      "Mi instan kuah porsi dobel dengan tambahan telur untuk yang lapar berat.",
    price: 17000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "GARUDA PILUS",
    description: "Garuda Pilus, butiran renyah dan gurih dari tepung tapioka.",
    price: 2000,
    category: "Snack",
    aliases: [],
    isActive: true,
  },
  {
    name: "MARSU",
    description:
      "Minuman khas warkop dari Kuku Bima Energi yang dicampur susu, manis dan menambah stamina.",
    price: 8000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "AHH",
    description:
      "Snack Nabati Ahh dari jagung yang renyah, dilapisi krim rasa keju atau cokelat.",
    price: 1000,
    category: "Snack",
    aliases: [],
    isActive: true,
  },
  {
    name: "NASI",
    description: "Nasi putih hangat, pas jadi pendamping lauk atau mi.",
    price: 5000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "GARUDA CRUNCHY",
    description:
      "Garuda Crunchy, snack jagung berbentuk spiral yang renyah di setiap gigitan.",
    price: 3000,
    category: "Snack",
    aliases: ["CRUNCHY"],
    isActive: true,
  },
  {
    name: "BENG BENG",
    description: "Wafer Beng-Beng berlapis karamel, rice crispy, dan cokelat.",
    price: 3000,
    category: "Snack",
    aliases: [],
    isActive: true,
  },
  {
    name: "TELOR",
    description: "Tambahan telur untuk melengkapi mi atau nasi.",
    price: 3000,
    category: "Tambahan",
    aliases: [],
    isActive: true,
  },
  {
    name: "KUKUBIMA",
    description:
      "Minuman energi Kuku Bima Energi yang diseduh dingin, menyegarkan dan menambah stamina.",
    price: 5000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "ROSTA",
    description:
      "Garuda Rosta, kacang panggang rasa bawang yang renyah dan gurih.",
    price: 2000,
    category: "Snack",
    aliases: [],
    isActive: true,
  },
  {
    name: "TICTAC",
    description:
      "Snack Tic Tac yang renyah dan gurih, camilan ringan untuk teman santai.",
    price: 2000,
    category: "Snack",
    aliases: ["TIC TAC"],
    isActive: true,
  },
  {
    name: "TICTIC",
    description: "Snack Tic Tic yang renyah dan gurih, cocok untuk ngemil.",
    price: 3000,
    category: "Snack",
    aliases: ["TIC TIC"],
    isActive: true,
  },
  {
    name: "ROTBAR COKLAT",
    description: "Roti bakar hangat dengan isian cokelat yang manis dan lumer.",
    price: 14000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "MI KUAH DOUBLE",
    description:
      "Mi instan kuah porsi dobel (dua bungkus), hangat dan mengenyangkan.",
    price: 14000,
    category: "Makanan",
    aliases: ["MI DOUBLE KUAH"],
    isActive: true,
  },
  {
    name: "ES TEH",
    description: "Es teh manis yang segar, pelepas dahaga favorit.",
    price: 5000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "KOPI",
    description:
      "Kopi hitam panas yang diseduh segar, pas untuk teman begadang.",
    price: 5000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "CHOCOLATOS RICH",
    description:
      "Wafer roll Chocolatos dengan isian cokelat yang lebih kaya rasa.",
    price: 3000,
    category: "Snack",
    aliases: ["CHOCO RICH", "CHOCORICH"],
    isActive: true,
  },
  {
    name: "ROTBAR MIX",
    description: "Roti bakar hangat dengan isian campuran cokelat dan keju.",
    price: 16000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "TWIST",
    description:
      "Chiki Twist, snack jagung berbentuk pilin yang renyah dan gurih.",
    price: 3000,
    category: "Snack",
    aliases: ["CHICKI TWIST", "CHIKY TWIST", "CHIKI TWIST"],
    isActive: true,
  },
  {
    name: "CHOCOLATOS",
    description: "Wafer roll Chocolatos berisi krim cokelat yang manis.",
    price: 1000,
    category: "Snack",
    aliases: ["COCOLATOS"],
    isActive: true,
  },
  {
    name: "SOSIS",
    description:
      "Sosis siap santap yang praktis, camilan gurih pengganjal lapar.",
    price: 2000,
    category: "Tambahan",
    aliases: [],
    isActive: true,
  },
  {
    name: "WHITE COFFEE",
    description:
      "Kopi putih yang lembut dan creamy dengan rasa manis yang pas.",
    price: 8000,
    category: "Minuman",
    aliases: ["WHITE COFE", "WHITE COFFE"],
    isActive: true,
  },
  {
    name: "ROTBAR KEJU",
    description: "Roti bakar hangat dengan taburan keju yang gurih.",
    price: 14000,
    category: "Makanan",
    aliases: [],
    isActive: true,
  },
  {
    name: "ROTI",
    description: "Tambahan roti tawar sebagai pelengkap.",
    price: 0,
    category: "Tambahan",
    aliases: [],
    isActive: false,
  },
  {
    name: "ES SUSU",
    description: "Susu dingin dengan es batu, manis dan menyegarkan.",
    price: 5000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "FANTA",
    description: "Minuman bersoda Fanta rasa buah yang manis dan segar.",
    price: 7000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "SUSU",
    description: "Susu hangat yang manis dan lembut.",
    price: 5000,
    category: "Minuman",
    aliases: [],
    isActive: true,
  },
  {
    name: "CHIKI BALL",
    description:
      "Chiki Balls, snack jagung berbentuk bola yang renyah dengan rasa gurih.",
    price: 3000,
    category: "Snack",
    aliases: ["CHIKI", "CHICKY BALL", "CHIKY BALL"],
    isActive: true,
  },
  {
    name: "GOOD TIME",
    description: "Kue kering Good Time dengan taburan choco chips yang renyah.",
    price: 3000,
    category: "Snack",
    aliases: ["GOODTIME", "GOOTIME"],
    isActive: true,
  },
  {
    name: "HAPPYTOS",
    description:
      "Keripik tortilla jagung Happytos yang renyah dengan bumbu gurih.",
    price: 3000,
    category: "Snack",
    aliases: ["HAPPYTOSS"],
    isActive: true,
  },
  {
    name: "JETZ",
    description:
      "Snack stik Jetz yang renyah, terbuat dari tapioka dan terigu dengan aneka rasa.",
    price: 3000,
    category: "Snack",
    aliases: [],
    isActive: true,
  },
  {
    name: "BAKSO",
    description: "Tambahan bakso untuk melengkapi makanan.",
    price: 1000,
    category: "Tambahan",
    aliases: [],
    isActive: true,
  },
];

// Komposisi bahan untuk setiap menu.
// Menu kemasan menggunakan aturan satu menu terjual = satu bahan terpakai.

const RECIPES: Record<string, Record<string, number>> = {
  MIGOR: { "MI GORENG": 1 },
  "MI TELOR": { "MI GORENG": 1, TELOR: 1 },
  "MI DOUBLE": { "MI GORENG": 2 },
  "MI DOUBLE TELOR": { "MI GORENG": 2, TELOR: 1 },

  "MI KUAH": { "MI KUAH": 1 },
  "MI KUAH TELOR": { "MI KUAH": 1, TELOR: 1 },
  "MI KUAH DOUBLE": { "MI KUAH": 2 },
  "MI KUAH DOUBLE TELOR": { "MI KUAH": 2, TELOR: 1 },

  "RICE BOWL": { TELOR: 1, SOSIS: 1, BAKSO: 2 },
  OMLET: { "MI GORENG": 1, TELOR: 2, SOSIS: 1 },
  "MIX PLATER": { SOSIS: 3, KENTANG: 100, BAKSO: 4 },
  KENTANG: { KENTANG: 150 },
  EXTRAJOSS: { EXTRAJOSS: 1 },
  JOSHUA: { EXTRAJOSS: 1 },
  KUKUBIMA: { KUKUBIMA: 1 },
  MARSU: { KUKUBIMA: 1 },

  "ROTBAR MIX": { ROTI: 4 },
  "ROTBAR COKLAT": { ROTI: 4 },
  "ROTBAR KEJU": { ROTI: 4 },
  // Menu kemasan dan minuman: setiap penjualan mengurangi satu PCS bahan.

  AHH: { AHH: 1 },
  AQUA: { AQUA: 1 },
  BAKSO: { BAKSO: 1 },
  "BENG BENG": { "BENG BENG": 1 },
  "DRINK BENG BENG": { "DRINK BENG BENG": 1 },
  "CHIKI BALL": { "CHIKI BALL": 1 },
  CHOCOLATOS: { CHOCOLATOS: 1 },
  "CHOCOLATOS RICH": { "CHOCOLATOS RICH": 1 },
  COLA: { COLA: 1 },
  "ES BATU": { "ES BATU": 1 },
  "ES SUSU": { "ES SUSU": 1 },
  "ES TEH": { "ES TEH": 1 },
  FANTA: { FANTA: 1 },
  FLORIDINA: { FLORIDINA: 1 },
  "GARUDA CRUNCHY": { "GARUDA CRUNCHY": 1 },
  "GARUDA PILUS": { "GARUDA PILUS": 1 },
  "GARUDA PILUS KECIL": { "GARUDA PILUS KECIL": 1 },
  GOODDAY: { GOODDAY: 1 },
  JETZ: { JETZ: 1 },
  KOPI: { KOPI: 1 },
  MILO: { MILO: 1 },
  MOMOGI: { MOMOGI: 1 },
  NASI: { NASI: 1 },
  NUTRISARI: { NUTRISARI: 1 },
  ROSTA: { ROSTA: 1 },
  SOSIS: { SOSIS: 1 },
  SPRITE: { SPRITE: 1 },
  "TEH HANGAT": { "TEH HANGAT": 1 },
  "TEH PUCUK": { "TEH PUCUK": 1 },
  "TEH TARIK": { "TEH TARIK": 1 },
  TELOR: { TELOR: 1 },
  TICTAC: { TICTAC: 1 },
  CHITATO: { CHITATO: 1 },
  SIIP: { SIIP: 1 },
  "SNACK 2000": { "SNACK 2000": 1 },
  "WHITE COFFEE": { "WHITE COFFEE": 1 },
  "GOOD TIME": { "GOOD TIME": 1 },
  HAPPYTOS: { HAPPYTOS: 1 },
  TWIST: { TWIST: 1 },
  TICTIC: { TICTIC: 1 },
  "AIR ES": { "AIR ES": 1 },
  SUSU: { SUSU: 1 },
};

// Harga pokok (HPP) per satuan dasar. KENTANG dalam gram.
// Hanya mengisi StockInItem yang unitCost-nya masih NULL.

const UNIT_COSTS: Record<string, number> = {
  CHITATO: 1850,
  SIIP: 450,
  "SNACK 2000": 900,
  "TEH HANGAT": 1000,
  "ES BATU": 500,
  "TEH PUCUK": 2646,
  MOMOGI: 450,
  KENTANG: 53,
  AQUA: 1792,
  "MI GORENG": 2950,
  MILO: 1930,
  "TEH TARIK": 2450,
  "MI KUAH": 2740,
  EXTRAJOSS: 1166,
  GOODDAY: 2150,
  FLORIDINA: 2670,
  SPRITE: 3500,
  NUTRISARI: 1350,
  COLA: 3500,
  "GARUDA PILUS KECIL": 410,
  "DRINK BENG BENG": 2180,
  "GARUDA PILUS": 835,
  AHH: 475,
  NASI: 2000,
  "GARUDA CRUNCHY": 1800,
  "BENG BENG": 2180,
  TELOR: 1800,
  KUKUBIMA: 1133,
  ROSTA: 875,
  TICTAC: 900,
  TICTIC: 2700,
  TWIST: 1800,
  "CHOCOLATOS RICH": 1858,
  CHOCOLATOS: 480,
  SOSIS: 937,
  ROTI: 1400,
  "ES SUSU": 2000,
  SUSU: 1000,
  FANTA: 3500,
  "CHIKI BALL": 1750,
  "GOOD TIME": 1800,
  HAPPYTOS: 1618,
  JETZ: 1800,
  BAKSO: 420,
};

// Stok minimum per cabang (satuan dasar), restock 2 hari sekali, Z = 1,65 (±95%).
// Sumber: Minimum_Stok_Restock_2_Hari.xlsx (data opname 1 Agu - 31 Okt 2026).
// Tidak tercantum (isi manual): SNACK 2000, TICTIC, WHITE COFFEE.

const MIN_STOCKS: Record<string, Record<string, number>> = {
  CBG1: {
    AHH: 7,
    AQUA: 40,
    BAKSO: 46,
    "BENG BENG": 11,
    "CHIKI BALL": 8,
    CHITATO: 8,
    CHOCOLATOS: 19,
    "CHOCOLATOS RICH": 6,
    COLA: 5,
    "DRINK BENG BENG": 5,
    EXTRAJOSS: 37,
    FLORIDINA: 5,
    "GOOD TIME": 4,
    GOODDAY: 16,
    KENTANG: 2345,
    KUKUBIMA: 7,
    "MI GORENG": 79,
    "MI KUAH": 20,
    MILO: 9,
    NUTRISARI: 6,
    ROSTA: 11,
    SIIP: 5,
    SOSIS: 43,
    SPRITE: 9,
    "TEH PUCUK": 20,
    "TEH TARIK": 7,
    TELOR: 59,
    TICTAC: 8,

    // Tidak distok 19-31 Okt. Aktifkan kalau barangnya masih dijual.
    // FANTA: 2,
    // "GARUDA CRUNCHY": 8,
    // "GARUDA PILUS": 5,
    // "GARUDA PILUS KECIL": 4,
    // JETZ: 6,
    // MOMOGI: 8,
    // ROTI: 6,
    // TWIST: 7,
  },
  CBG2: {
    AHH: 16,
    AQUA: 52,
    BAKSO: 60,
    "BENG BENG": 15,
    "CHIKI BALL": 6,
    CHITATO: 14,
    CHOCOLATOS: 19,
    "CHOCOLATOS RICH": 4,
    COLA: 6,
    "DRINK BENG BENG": 2,
    EXTRAJOSS: 46,
    FANTA: 4,
    "GOOD TIME": 8,
    GOODDAY: 19,
    JETZ: 7,
    KENTANG: 2777,
    KUKUBIMA: 7,
    "MI GORENG": 102,
    "MI KUAH": 24,
    MILO: 11,
    NUTRISARI: 15,
    ROSTA: 20,
    ROTI: 22,
    SOSIS: 53,
    SPRITE: 7,
    "TEH PUCUK": 20,
    "TEH TARIK": 11,
    TELOR: 75,
    TICTAC: 27,

    // Tidak distok 19-31 Okt. Aktifkan kalau barangnya masih dijual.
    // FLORIDINA: 6,
    // HAPPYTOS: 7,
    // TWIST: 3,
  },
};

// Riwayat stok masuk per cabang.
// Format setiap baris: M/D/YYYY NAMA JUMLAH.

const STOCK_IN_CBG2 = `
8/1/2026 MI GORENG 280
8/1/2026 MI KUAH 40
8/1/2026 AQUA 120
8/1/2026 EXTRAJOSS 60
8/1/2026 NUTRISARI 80
8/1/2026 FLORIDINA 24
8/1/2026 GOODDAY 20
8/1/2026 CHOCOLATOS 120
8/1/2026 TICTAC 100
8/1/2026 TEH PUCUK 48
8/1/2026 TELOR 150
8/1/2026 SOSIS 40
8/1/2026 BAKSO 50
8/1/2026 BENG BENG 51
8/1/2026 TEH TARIK 20
8/1/2026 MILO 20
8/2/2026 KENTANG 2000
8/2/2026 SOSIS 40
8/2/2026 BAKSO 50
8/4/2026 EXTRAJOSS 180
8/4/2026 KENTANG 2000
8/4/2026 SOSIS 40
8/4/2026 BAKSO 50
8/4/2026 CHIKI BALL 20
8/4/2026 JETZ 22
8/4/2026 ROTI 15
8/4/2026 HAPPYTOS 20
8/6/2026 TELOR 150
8/6/2026 ROTI 30
8/8/2026 KENTANG 2000
8/8/2026 SOSIS 40
8/8/2026 BAKSO 50
8/9/2026 MI GORENG 120
8/9/2026 MI KUAH 40
8/9/2026 AQUA 144
8/9/2026 KENTANG 2000
8/9/2026 COLA 24
8/9/2026 SPRITE 24
8/9/2026 FLORIDINA 24
8/9/2026 SOSIS 40
8/9/2026 BAKSO 50
8/9/2026 FANTA 12
8/9/2026 MILO 20
8/10/2026 GOODDAY 20
8/10/2026 TELOR 150
8/13/2026 MI GORENG 200
8/13/2026 MI KUAH 80
8/13/2026 EXTRAJOSS 120
8/13/2026 KENTANG 2000
8/13/2026 GOODDAY 30
8/13/2026 AHH 60
8/13/2026 ROSTA 30
8/13/2026 TICTAC 40
8/13/2026 SOSIS 40
8/13/2026 BENG BENG 51
8/13/2026 CHIKI BALL 20
8/13/2026 GOOD TIME 36
8/13/2026 TEH TARIK 20
8/13/2026 JETZ 22
8/13/2026 ROTI 15
8/15/2026 KENTANG 2000
8/15/2026 SOSIS 40
8/15/2026 BAKSO 50
8/15/2026 ROTI 30
8/17/2026 KENTANG 2000
8/17/2026 SOSIS 40
8/17/2026 BAKSO 50
8/17/2026 ROTI 15
8/18/2026 AQUA 24
8/18/2026 TELOR 30
8/18/2026 GOODDAY 10
8/18/2026 TEH TARIK 10
8/18/2026 MILO 10
8/18/2026 ROTI 20
8/19/2026 AQUA 24
8/19/2026 KENTANG 2000
8/19/2026 TELOR 150
8/19/2026 SOSIS 40
8/19/2026 BAKSO 50
8/21/2026 MI GORENG 40
8/21/2026 KENTANG 2000
8/22/2026 MI GORENG 200
8/22/2026 AQUA 120
8/22/2026 GOODDAY 20
8/22/2026 ROSTA 20
8/22/2026 TICTAC 20
8/22/2026 TEH PUCUK 24
8/22/2026 CHIKI BALL 20
8/22/2026 TEH TARIK 20
8/22/2026 JETZ 22
8/22/2026 MILO 20
8/23/2026 KENTANG 2000
8/23/2026 SOSIS 40
8/23/2026 BAKSO 50
8/24/2026 TELOR 30
8/24/2026 ROTI 15
8/25/2026 KENTANG 2000
8/25/2026 SOSIS 40
8/25/2026 BAKSO 50
8/26/2026 ROSTA 40
8/26/2026 TICTAC 20
8/26/2026 TELOR 60
8/26/2026 BENG BENG 34
8/26/2026 GOOD TIME 24
8/26/2026 ROTI 15
8/28/2026 MI GORENG 80
8/28/2026 AQUA 72
8/28/2026 KENTANG 2000
8/28/2026 TEH PUCUK 24
8/28/2026 SOSIS 40
8/28/2026 BAKSO 50
8/28/2026 MILO 20
8/28/2026 ROTI 15
8/29/2026 EXTRAJOSS 60
8/29/2026 TELOR 60
8/29/2026 ROTI 15
8/31/2026 KENTANG 2000
8/31/2026 TWIST 30
8/31/2026 SOSIS 40
8/31/2026 BAKSO 50
9/1/2026 MI GORENG 96
9/1/2026 MI KUAH 80
9/1/2026 AQUA 120
9/1/2026 EXTRAJOSS 300
9/1/2026 COLA 24
9/1/2026 NUTRISARI 40
9/1/2026 CHOCOLATOS 120
9/1/2026 ROSTA 80
9/1/2026 TICTAC 40
9/1/2026 TEH PUCUK 48
9/1/2026 TELOR 150
9/1/2026 GOOD TIME 36
9/1/2026 TEH TARIK 20
9/1/2026 JETZ 22
9/1/2026 MILO 20
9/2/2026 MI GORENG 134
9/2/2026 KENTANG 2000
9/2/2026 GOODDAY 20
9/2/2026 SOSIS 40
9/2/2026 BAKSO 50
9/2/2026 BENG BENG 85
9/2/2026 CHIKI BALL 20
9/2/2026 ROTI 30
9/3/2026 KENTANG 2000
9/3/2026 SOSIS 40
9/3/2026 BAKSO 50
9/3/2026 ROTI 15
9/5/2026 KENTANG 2000
9/5/2026 SOSIS 40
9/5/2026 BAKSO 50
9/5/2026 ROTI 15
9/6/2026 KENTANG 2000
9/6/2026 SOSIS 40
9/6/2026 BAKSO 50
9/7/2026 MI GORENG 40
9/7/2026 TELOR 150
9/7/2026 ROTI 15
9/8/2026 MI GORENG 200
9/8/2026 AQUA 120
9/8/2026 GOODDAY 20
9/8/2026 TICTAC 40
9/8/2026 TWIST 20
9/8/2026 TEH TARIK 10
9/8/2026 MILO 10
9/8/2026 CHITATO 40
9/11/2026 KENTANG 2000
9/11/2026 SOSIS 40
9/11/2026 ROTI 15
9/12/2026 KENTANG 2000
9/12/2026 GOODDAY 20
9/12/2026 TELOR 170
9/12/2026 SOSIS 40
9/12/2026 BAKSO 50
9/12/2026 TEH TARIK 10
9/12/2026 MILO 20
9/12/2026 ROTI 15
9/13/2026 MI GORENG 160
9/13/2026 MI KUAH 80
9/13/2026 AQUA 72
9/13/2026 KENTANG 2000
9/13/2026 NUTRISARI 80
9/13/2026 GOODDAY 20
9/13/2026 ROSTA 40
9/13/2026 SOSIS 40
9/13/2026 BAKSO 50
9/13/2026 MILO 20
9/13/2026 CHITATO 20
9/14/2026 MI GORENG 40
9/14/2026 AQUA 48
9/14/2026 KENTANG 2000
9/14/2026 ROSTA 40
9/14/2026 TEH PUCUK 24
9/14/2026 SOSIS 40
9/14/2026 BAKSO 50
9/14/2026 TEH TARIK 30
9/16/2026 KENTANG 2000
9/16/2026 SOSIS 40
9/16/2026 BAKSO 50
9/16/2026 ROTI 15
9/17/2026 TELOR 60
9/18/2026 MI GORENG 160
9/18/2026 MI KUAH 80
9/18/2026 AQUA 96
9/18/2026 EXTRAJOSS 18
9/18/2026 COLA 24
9/18/2026 SPRITE 12
9/18/2026 TICTAC 30
9/18/2026 TEH PUCUK 24
9/18/2026 BENG BENG 51
9/18/2026 CHIKI BALL 10
9/18/2026 JETZ 22
9/18/2026 CHITATO 20
9/19/2026 KENTANG 2000
9/19/2026 SOSIS 40
9/19/2026 BAKSO 50
9/19/2026 ROTI 15
9/20/2026 TELOR 60
9/21/2026 KENTANG 2000
9/21/2026 SOSIS 40
9/21/2026 BAKSO 50
9/21/2026 ROTI 15
9/22/2026 EXTRAJOSS 185
9/22/2026 TELOR 60
9/23/2026 MI GORENG 160
9/23/2026 AQUA 120
9/23/2026 EXTRAJOSS 30
9/23/2026 CHOCOLATOS 48
9/23/2026 ROSTA 40
9/23/2026 TICTAC 20
9/23/2026 TELOR 210
9/23/2026 CHITATO 20
9/24/2026 KENTANG 2000
9/24/2026 SOSIS 40
9/24/2026 BAKSO 50
9/24/2026 ROTI 15
9/27/2026 KENTANG 2000
9/27/2026 CHOCOLATOS 120
9/27/2026 AHH 100
9/27/2026 ROSTA 40
9/27/2026 TICTAC 20
9/27/2026 SOSIS 40
9/27/2026 BAKSO 50
9/27/2026 GOOD TIME 36
9/27/2026 JETZ 22
9/27/2026 MILO 30
9/27/2026 CHITATO 20
9/29/2026 KENTANG 2000
9/29/2026 SOSIS 40
9/29/2026 BAKSO 50
9/29/2026 ROTI 15
9/30/2026 MI GORENG 40
9/30/2026 TELOR 30
10/1/2026 MI GORENG 280
10/1/2026 AQUA 120
10/1/2026 EXTRAJOSS 30
10/1/2026 KUKUBIMA 12
10/1/2026 KENTANG 2000
10/1/2026 COLA 12
10/1/2026 SPRITE 12
10/1/2026 NUTRISARI 20
10/1/2026 ROSTA 60
10/1/2026 TICTAC 30
10/1/2026 TEH PUCUK 48
10/1/2026 TELOR 150
10/1/2026 SOSIS 40
10/1/2026 BAKSO 50
10/1/2026 GOOD TIME 12
10/1/2026 TEH TARIK 50
10/1/2026 MILO 20
10/1/2026 CHITATO 40
10/2/2026 EXTRAJOSS 24
10/2/2026 KUKUBIMA 72
10/2/2026 ROTI 15
10/4/2026 KENTANG 2000
10/4/2026 GOODDAY 20
10/4/2026 SOSIS 40
10/4/2026 BAKSO 50
10/6/2026 KENTANG 2000
10/6/2026 SOSIS 40
10/7/2026 AQUA 72
10/7/2026 GOODDAY 30
10/7/2026 TELOR 30
10/7/2026 CHIKI BALL 30
10/8/2026 KENTANG 4000
10/8/2026 TELOR 120
10/8/2026 SOSIS 40
10/8/2026 BAKSO 100
10/9/2026 MI GORENG 160
10/9/2026 MI KUAH 120
10/9/2026 AQUA 168
10/9/2026 COLA 12
10/9/2026 SPRITE 12
10/9/2026 ROSTA 60
10/9/2026 TICTAC 30
10/9/2026 TEH PUCUK 24
10/9/2026 BENG BENG 68
10/9/2026 GOOD TIME 36
10/9/2026 JETZ 22
10/9/2026 CHITATO 20
10/11/2026 EXTRAJOSS 180
10/11/2026 NUTRISARI 30
10/11/2026 MILO 30
10/12/2026 MI GORENG 80
10/12/2026 KENTANG 2000
10/12/2026 TELOR 150
10/12/2026 BAKSO 50
10/12/2026 ROTI 15
10/13/2026 SOSIS 40
10/15/2026 MI GORENG 240
10/15/2026 AQUA 168
10/15/2026 KENTANG 2000
10/15/2026 GOODDAY 40
10/15/2026 TICTAC 40
10/15/2026 TEH PUCUK 48
10/15/2026 SOSIS 40
10/15/2026 BAKSO 50
10/15/2026 BENG BENG 51
10/15/2026 FANTA 12
10/15/2026 TEH TARIK 20
10/15/2026 MILO 30
10/15/2026 TICTIC 20
10/15/2026 CHITATO 20
10/15/2026 CHOCOLATOS RICH 36
10/18/2026 KENTANG 2000
10/18/2026 SOSIS 40
10/18/2026 BAKSO 50
10/19/2026 TELOR 120
10/21/2026 EXTRAJOSS 180
10/23/2026 KENTANG 2000
10/23/2026 SOSIS 40
10/24/2026 MI GORENG 120
10/24/2026 GOODDAY 30
10/24/2026 TELOR 120
10/25/2026 BAKSO 100
10/26/2026 ROSTA 20
10/26/2026 TICTAC 20
10/26/2026 CHITATO 20
10/27/2026 KENTANG 2000
10/28/2026 TELOR 90
10/29/2026 MI GORENG 80
10/29/2026 MI KUAH 80
10/29/2026 KENTANG 2000
10/29/2026 SOSIS 40
10/29/2026 BAKSO 50
10/30/2026 ROTI 15
10/31/2026 MI GORENG 40
10/31/2026 GOODDAY 10
10/31/2026 TICTAC 30
10/31/2026 TELOR 30
10/31/2026 MILO 10
`;

const STOCK_IN_CBG1 = `
8/1/2026 EXTRAJOSS 120
8/1/2026 KUKUBIMA 60
8/1/2026 GOODDAY 80
8/1/2026 TEH TARIK 60
8/1/2026 GARUDA PILUS 44
8/1/2026 GARUDA PILUS KECIL 40
8/2/2026 MI GORENG 40
8/2/2026 SOSIS 80
8/2/2026 BAKSO 100
8/2/2026 KENTANG 4000
8/2/2026 AQUA 24
8/2/2026 ROTI 30
8/3/2026 MI GORENG 40
8/3/2026 TELOR 70
8/4/2026 MI GORENG 280
8/4/2026 MI KUAH 120
8/4/2026 AQUA 120
8/4/2026 TEH PUCUK 24
8/4/2026 FLORIDINA 36
8/4/2026 NUTRISARI 30
8/4/2026 MOMOGI 80
8/4/2026 TICTAC 50
8/4/2026 ROSTA 40
8/4/2026 CHIKI BALL 10
8/4/2026 CHOCOLATOS 72
8/4/2026 AHH 40
8/4/2026 BENG BENG 68
8/4/2026 MILO 70
8/4/2026 CHOCOLATOS RICH 36
8/4/2026 JETZ 11
8/7/2026 TELOR 60
8/8/2026 SOSIS 80
8/8/2026 BAKSO 100
8/8/2026 KENTANG 4000
8/9/2026 TELOR 60
8/9/2026 ROTI 15
8/13/2026 EXTRAJOSS 180
8/13/2026 TELOR 60
8/16/2026 SOSIS 80
8/16/2026 BAKSO 50
8/16/2026 KENTANG 4000
8/16/2026 AQUA 24
8/16/2026 TEH PUCUK 24
8/16/2026 TELOR 60
8/19/2026 MI GORENG 40
8/19/2026 AQUA 24
8/19/2026 TELOR 60
8/21/2026 MI GORENG 40
8/21/2026 SOSIS 40
8/21/2026 BAKSO 100
8/21/2026 KENTANG 2000
8/21/2026 AQUA 24
8/21/2026 TELOR 60
8/21/2026 GOODDAY 70
8/21/2026 TEH TARIK 20
8/23/2026 MI GORENG 90
8/24/2026 MI GORENG 40
8/24/2026 SOSIS 40
8/24/2026 BAKSO 50
8/24/2026 KENTANG 4000
8/24/2026 AQUA 24
8/24/2026 TEH PUCUK 24
8/24/2026 TELOR 60
8/24/2026 NUTRISARI 20
8/24/2026 TICTAC 22
8/24/2026 BENG BENG 34
8/24/2026 GARUDA CRUNCHY 10
8/26/2026 MI KUAH 40
8/26/2026 AQUA 24
8/27/2026 MI GORENG 80
8/27/2026 SOSIS 80
8/27/2026 BAKSO 50
8/27/2026 KENTANG 4000
8/27/2026 TELOR 75
8/28/2026 AQUA 48
8/30/2026 EXTRAJOSS 60
8/30/2026 TELOR 60
8/31/2026 BAKSO 50
8/31/2026 KENTANG 2000
9/1/2026 MI GORENG 80
9/1/2026 SOSIS 80
9/1/2026 KENTANG 4000
9/3/2026 AQUA 24
9/3/2026 TEH PUCUK 24
9/3/2026 TELOR 60
9/4/2026 MI GORENG 40
9/4/2026 MI KUAH 40
9/4/2026 AQUA 24
9/5/2026 EXTRAJOSS 12
9/5/2026 TELOR 66
9/6/2026 MI GORENG 80
9/6/2026 EXTRAJOSS 120
9/6/2026 SOSIS 80
9/6/2026 BAKSO 100
9/6/2026 KUKUBIMA 60
9/6/2026 AQUA 24
9/6/2026 TEH PUCUK 24
9/6/2026 TICTAC 20
9/6/2026 ROSTA 10
9/6/2026 ROTI 15
9/6/2026 GARUDA CRUNCHY 20
9/6/2026 CHOCOLATOS RICH 12
9/7/2026 KENTANG 4000
9/8/2026 MI GORENG 320
9/8/2026 MI KUAH 160
9/8/2026 AQUA 144
9/8/2026 TEH PUCUK 120
9/8/2026 FLORIDINA 36
9/8/2026 SPRITE 36
9/8/2026 TELOR 60
9/8/2026 GOODDAY 50
9/8/2026 BENG BENG 68
9/8/2026 TWIST 40
9/8/2026 TEH TARIK 30
9/8/2026 MILO 50
9/8/2026 GARUDA CRUNCHY 50
9/10/2026 SOSIS 80
9/10/2026 BAKSO 100
9/10/2026 KENTANG 4000
9/11/2026 TELOR 120
9/16/2026 TICTAC 20
9/16/2026 ROSTA 40
9/16/2026 ROTI 15
9/16/2026 CHOCOLATOS RICH 24
9/17/2026 EXTRAJOSS 8
9/17/2026 SOSIS 80
9/17/2026 BAKSO 100
9/17/2026 KENTANG 4000
9/17/2026 TELOR 120
9/18/2026 EXTRAJOSS 120
9/18/2026 ROTI 15
9/20/2026 AQUA 48
9/21/2026 MI GORENG 80
9/21/2026 SOSIS 40
9/21/2026 BAKSO 50
9/21/2026 KENTANG 4000
9/24/2026 AQUA 24
9/24/2026 TELOR 85
9/25/2026 MI GORENG 80
9/26/2026 AQUA 48
9/27/2026 SOSIS 80
9/27/2026 BAKSO 100
9/27/2026 KENTANG 4000
9/28/2026 TELOR 90
9/28/2026 GOODDAY 30
9/28/2026 TICTAC 20
9/28/2026 CHOCOLATOS 48
9/28/2026 BENG BENG 34
9/28/2026 CHOCOLATOS RICH 12
9/29/2026 MI GORENG 80
9/29/2026 EXTRAJOSS 120
9/29/2026 AQUA 48
10/1/2026 MI GORENG 400
10/1/2026 MI KUAH 200
10/1/2026 EXTRAJOSS 120
10/1/2026 AQUA 168
10/1/2026 TEH PUCUK 120
10/1/2026 GOODDAY 30
10/1/2026 TICTAC 40
10/1/2026 ROSTA 80
10/1/2026 CHIKI BALL 40
10/1/2026 CHOCOLATOS 120
10/1/2026 MILO 50
10/1/2026 CHITATO 40
10/1/2026 SIIP 100
10/3/2026 SOSIS 80
10/3/2026 TELOR 90
10/4/2026 KENTANG 4000
10/6/2026 SOSIS 40
10/6/2026 KENTANG 2000
10/6/2026 TELOR 90
10/7/2026 SOSIS 40
10/7/2026 BAKSO 100
10/7/2026 KENTANG 2000
10/9/2026 TELOR 120
10/10/2026 GOODDAY 50
10/14/2026 SOSIS 120
10/14/2026 BAKSO 150
10/14/2026 KENTANG 6000
10/14/2026 AQUA 72
10/14/2026 TEH PUCUK 48
10/14/2026 ROTI 10
10/15/2026 MI GORENG 240
10/15/2026 MI KUAH 80
10/15/2026 EXTRAJOSS 120
10/15/2026 KUKUBIMA 60
10/15/2026 AQUA 120
10/15/2026 TEH PUCUK 24
10/15/2026 FLORIDINA 24
10/15/2026 GOODDAY 30
10/15/2026 NUTRISARI 30
10/15/2026 ROSTA 20
10/15/2026 CHIKI BALL 20
10/15/2026 CHOCOLATOS 48
10/15/2026 AHH 80
10/15/2026 BENG BENG 34
10/15/2026 GOOD TIME 24
10/15/2026 CHITATO 20
10/15/2026 CHOCOLATOS RICH 24
10/15/2026 TICTIC 10
10/16/2026 TELOR 120
10/22/2026 TELOR 120
10/25/2026 MI GORENG 40
10/25/2026 SOSIS 80
10/25/2026 BAKSO 100
10/25/2026 KENTANG 4000
10/25/2026 AQUA 24
10/25/2026 GOODDAY 20
10/25/2026 TEH TARIK 30
10/25/2026 MILO 50
10/26/2026 MI GORENG 40
10/26/2026 EXTRAJOSS 120
10/28/2026 MI GORENG 40
10/28/2026 AQUA 24
10/28/2026 TELOR 120
10/29/2026 MI GORENG 40
10/30/2026 MI GORENG 40
10/30/2026 SOSIS 80
10/30/2026 AQUA 24
10/31/2026 BAKSO 50
10/31/2026 KENTANG 2000
10/31/2026 AQUA 24
`;

// Fungsi bantu untuk membaca dan menyiapkan data stok.

type StockInRow = {
  date: Date;
  dateKey: string;
  name: string;
  qty: number;
};

function parseStockIn(raw: string): StockInRow[] {
  const rows: StockInRow[] = [];

  const lines = raw
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);

  for (const line of lines) {
    const match = line.match(
      /^(\d{1,2})\/(\d{1,2})\/(\d{4})\s+(.+?)\s+(\d+(?:\.\d+)?)$/,
    );

    if (!match) {
      throw new Error(`Baris stok masuk tidak valid: "${line}"`);
    }

    const [, monthText, dayText, yearText, name, qtyText] = match;

    const month = Number(monthText);
    const day = Number(dayText);
    const year = Number(yearText);
    const qty = Number(qtyText);

    const date = new Date(Date.UTC(year, month - 1, day));

    // Pastikan tanggal yang dimasukkan benar-benar valid.
    if (
      month < 1 ||
      month > 12 ||
      day < 1 ||
      day > 31 ||
      date.getUTCFullYear() !== year ||
      date.getUTCMonth() !== month - 1 ||
      date.getUTCDate() !== day
    ) {
      throw new Error(`Tanggal tidak valid: "${line}"`);
    }

    // Jumlah stok harus berupa angka positif.
    if (!Number.isFinite(qty) || qty <= 0) {
      throw new Error(`Jumlah stok tidak valid: "${line}"`);
    }

    const dateKey = [
      year,
      String(month).padStart(2, "0"),
      String(day).padStart(2, "0"),
    ].join("-");

    rows.push({
      date,
      dateKey,
      name: name.trim().toUpperCase(),
      qty,
    });
  }

  return rows;
}

// Membuat lookup nama bahan dan alias agar keduanya mengarah ke ID yang sama.
function buildAllRecipes() {
  const all: Record<string, Record<string, number>> = { ...RECIPES };

  const pcsIngredients = new Set(
    ingredients
      .filter((ingredient) => ingredient.baseUnit === PCS)
      .map((ingredient) => ingredient.name),
  );

  for (const menu of menus) {
    if (all[menu.name]) continue;

    if (pcsIngredients.has(menu.name)) {
      all[menu.name] = { [menu.name]: 1 };
    }
  }

  return all;
}

function buildIngredientLookup(
  ingList: {
    id: number;
    name: string;
    aliases: string[];
  }[],
) {
  const lookup = new Map<string, number>();

  for (const ingredient of ingList) {
    const canonicalName = ingredient.name.trim().toUpperCase();

    lookup.set(canonicalName, ingredient.id);

    for (const alias of ingredient.aliases) {
      const normalizedAlias = alias.trim().toUpperCase();

      const existingId = lookup.get(normalizedAlias);

      if (existingId !== undefined && existingId !== ingredient.id) {
        throw new Error(
          `Alias bahan "${normalizedAlias}" digunakan oleh lebih dari satu ingredient.`,
        );
      }

      lookup.set(normalizedAlias, ingredient.id);
    }
  }

  return lookup;
}

// Memasukkan data bahan, menu, dan resep untuk satu cabang.

async function seedBranchMaster(branchId: number) {
  console.log("  Memproses ingredients...");

  // Simpan data bahan baku.

  for (const ingredient of ingredients) {
    await prisma.ingredient.upsert({
      where: {
        branchId_name: {
          branchId,
          name: ingredient.name,
        },
      },

      update: {
        baseUnit: ingredient.baseUnit,
        minStock: ingredient.minStock,
        aliases: ingredient.aliases,
      },

      create: {
        branchId,
        ...ingredient,
      },
    });
  }

  console.log("  Memproses menus...");

  // Simpan data menu.

  for (const menu of menus) {
    await prisma.menu.upsert({
      where: {
        branchId_name: {
          branchId,
          name: menu.name,
        },
      },

      update: {
        price: menu.price,
        category: menu.category,
        aliases: menu.aliases,
        isActive: menu.isActive,
      },

      create: {
        branchId,
        ...menu,
      },
    });
  }

  // Ambil data master yang sudah tersimpan untuk digunakan saat menyusun resep.

  const [ingList, menuList] = await Promise.all([
    prisma.ingredient.findMany({
      where: { branchId },
    }),

    prisma.menu.findMany({
      where: { branchId },
    }),
  ]);

  const ingByName = new Map(
    ingList.map((ingredient) => [ingredient.name, ingredient.id]),
  );

  const menuByName = new Map(menuList.map((menu) => [menu.name, menu.id]));

  // Ubah konfigurasi resep menjadi data yang siap disimpan ke database.

  const recipeData: {
    branchId: number;
    menuId: number;
    ingredientId: number;
    qty: number;
  }[] = [];

  for (const [menuName, parts] of Object.entries(RECIPES)) {
    const menuId = menuByName.get(menuName);

    if (!menuId) {
      throw new Error(`Menu resep tidak ditemukan: ${menuName}`);
    }

    for (const [ingredientName, qty] of Object.entries(parts)) {
      const ingredientId = ingByName.get(ingredientName);

      if (!ingredientId) {
        throw new Error(
          `Ingredient "${ingredientName}" tidak ditemukan untuk menu "${menuName}".`,
        );
      }

      if (!Number.isFinite(qty) || qty <= 0) {
        throw new Error(
          `Qty resep tidak valid: ${menuName} - ${ingredientName}`,
        );
      }

      recipeData.push({
        branchId,
        menuId,
        ingredientId,
        qty,
      });
    }
  }

  // Samakan resep di database dengan konfigurasi resep saat ini.

  await prisma.$transaction(
    async (tx) => {
      const desiredKeys = new Set(
        recipeData.map((recipe) => `${recipe.menuId}:${recipe.ingredientId}`),
      );

      const existingRecipes = await tx.recipeItem.findMany({
        where: { branchId },
      });

      // Hapus komposisi resep yang sudah tidak ada di konfigurasi.
      for (const existing of existingRecipes) {
        const key = `${existing.menuId}:${existing.ingredientId}`;

        if (!desiredKeys.has(key)) {
          await tx.recipeItem.delete({
            where: {
              id: existing.id,
            },
          });
        }
      }

      // Tambahkan resep baru atau perbarui komposisi yang sudah ada.
      for (const recipe of recipeData) {
        await tx.recipeItem.upsert({
          where: {
            menuId_ingredientId: {
              menuId: recipe.menuId,
              ingredientId: recipe.ingredientId,
            },
          },

          update: {
            branchId,
            qty: recipe.qty,
          },

          create: recipe,
        });
      }
    },
    {
      timeout: 120_000,
      maxWait: 20_000,
    },
  );

  console.log(`  ✓ ${ingList.length} ingredients`);

  console.log(`  ✓ ${menuList.length} menus`);

  console.log(`  ✓ ${recipeData.length} recipe items`);
}

// Hitung ulang currentStock berdasarkan seluruh riwayat StockMovement.

async function rebuildCurrentStock(branchId: number) {
  await prisma.$transaction(
    async (tx) => {
      const ingredients = await tx.ingredient.findMany({
        where: { branchId },
        select: { id: true },
      });

      const movements = await tx.stockMovement.groupBy({
        by: ["ingredientId"],
        where: { branchId },
        _sum: { qty: true },
      });

      const stockMap = new Map(
        movements.map((movement) => [
          movement.ingredientId,
          movement._sum.qty ?? 0,
        ]),
      );

      for (const ingredient of ingredients) {
        await tx.ingredient.update({
          where: { id: ingredient.id },
          data: {
            currentStock: stockMap.get(ingredient.id) ?? 0,
          },
        });
      }
    },
    {
      timeout: 300_000,
      maxWait: 20_000,
    },
  );

  console.log("  ✓ Current stock berhasil direkonsiliasi dari StockMovement");
}

// Memasukkan riwayat stok masuk dan membuat StockMovement terkait.

async function seedStockIn(
  branchId: number,
  createdById: number,
  raw: string,
  label: string,
) {
  console.log(`  Memproses stok masuk ${label}...`);

  const rows = parseStockIn(raw);

  if (rows.length === 0) {
    throw new Error(`[${label}] Data stok masuk kosong.`);
  }

  const ingList = await prisma.ingredient.findMany({
    where: { branchId },
  });

  const lookup = buildIngredientLookup(ingList);

  const unknown = [
    ...new Set(
      rows.filter((row) => !lookup.has(row.name)).map((row) => row.name),
    ),
  ];

  if (unknown.length > 0) {
    throw new Error(
      `[${label}] Ingredient tidak dikenali: ${unknown.join(", ")}`,
    );
  }

  const byDate = new Map<string, StockInRow[]>();

  for (const row of rows) {
    if (!byDate.has(row.dateKey)) {
      byDate.set(row.dateKey, []);
    }

    byDate.get(row.dateKey)!.push(row);
  }

  await prisma.$transaction(
    async (tx) => {
      const sortedDates = [...byDate.entries()].sort(([a], [b]) =>
        a.localeCompare(b),
      );

      for (const [dateKey, list] of sortedDates) {
        const date = list[0].date;

        // Periksa apakah data stok untuk tanggal ini sudah pernah diimpor.
        const existingHeader = await tx.stockIn.findFirst({
          where: {
            branchId,
            date,
          },
          include: {
            items: true,
          },
        });

        let items;

        if (existingHeader) {
          items = existingHeader.items;

          // Cocokkan isi data lama dengan sumber agar impor ulang tidak mengubah riwayat tanpa sengaja.
          const expected = new Map<string, number>();
          const actual = new Map<string, number>();

          for (const row of list) {
            const ingredientId = lookup.get(row.name)!;

            expected.set(
              String(ingredientId),
              (expected.get(String(ingredientId)) ?? 0) + row.qty,
            );
          }

          for (const item of items) {
            const key = String(item.ingredientId);

            actual.set(key, (actual.get(key) ?? 0) + Number(item.qty));
          }

          if (
            expected.size !== actual.size ||
            [...expected].some(([key, qty]) => actual.get(key) !== qty)
          ) {
            throw new Error(
              `[${label}] Data stok tanggal ${dateKey} berbeda dengan seed sebelumnya. Periksa sebelum mengubah data historis.`,
            );
          }
        } else {
          const header = await tx.stockIn.create({
            data: {
              branchId,
              date,
              createdById,
              items: {
                create: list.map((row) => ({
                  ingredientId: lookup.get(row.name)!,
                  qty: row.qty,
                })),
              },
            },
            include: {
              items: true,
            },
          });

          items = header.items;
        }

        // Catat seluruh pergerakan stok masuk dalam satu operasi batch.
        const movementData = items.map((item) => ({
          branchId,
          ingredientId: item.ingredientId,
          type: MovementType.STOCK_IN,
          qty: item.qty,
          stockInItemId: item.id,
          sourceKey: `SEED:STOCKIN:${branchId}:${item.id}`,
          note: "Seed stok masuk",
          createdById,
          occurredAt: item.stockInId ? date : date,
        }));

        await tx.stockMovement.createMany({
          data: movementData,
          skipDuplicates: true,
        });
      }
    },
    {
      timeout: 300_000,
      maxWait: 20_000,
    },
  );

  console.log(`  ✓ ${label}: ${byDate.size} tanggal stok masuk diproses`);

  await rebuildCurrentStock(branchId);
}

// Mengisi unitCost pada StockInItem yang masih kosong, per bahan di satu cabang.

async function seedUnitCosts(branchId: number, label: string) {
  console.log(`  Memproses harga pokok ${label}...`);

  const ingList = await prisma.ingredient.findMany({
    where: { branchId },
    select: { id: true, name: true },
  });

  const idByName = new Map(
    ingList.map((ingredient) => [
      ingredient.name.trim().toUpperCase(),
      ingredient.id,
    ]),
  );

  let updatedRows = 0;

  await prisma.$transaction(
    async (tx) => {
      for (const [name, unitCost] of Object.entries(UNIT_COSTS)) {
        const ingredientId = idByName.get(name);

        if (!ingredientId) {
          throw new Error(
            `[${label}] Ingredient "${name}" untuk harga pokok tidak ditemukan.`,
          );
        }

        // Hanya baris yang unitCost-nya NULL, jadi nilai yang sudah diisi tidak ditimpa.
        const result = await tx.stockInItem.updateMany({
          where: {
            ingredientId,
            unitCost: null,
          },
          data: { unitCost },
        });

        updatedRows += result.count;
      }
    },
    {
      timeout: 300_000,
      maxWait: 20_000,
    },
  );

  console.log(`  ✓ ${label}: ${updatedRows} baris StockInItem diisi unitCost`);
}

// Memperbarui minStock bahan baku sesuai hasil perhitungan restock 2 hari sekali.
// Pencocokan lewat nama, lalu alias (huruf besar/kecil dan spasi ujung diabaikan).

async function seedMinStock(
  branchId: number,
  branchCode: string,
  label: string,
) {
  console.log(`  Memproses stok minimum ${label}...`);

  const targets = MIN_STOCKS[branchCode];

  if (!targets) {
    throw new Error(
      `[${label}] Data stok minimum untuk ${branchCode} tidak ada.`,
    );
  }

  const ingList = await prisma.ingredient.findMany({
    where: { branchId },
    select: { id: true, name: true, aliases: true },
  });

  const lookup = buildIngredientLookup(ingList);

  // Cegah dua item di daftar mengarah ke bahan yang sama.
  const resolved = new Map<number, { name: string; minStock: number }>();

  for (const [item, minStock] of Object.entries(targets)) {
    const ingredientId = lookup.get(item.trim().toUpperCase());

    if (!ingredientId) {
      throw new Error(
        `[${label}] Ingredient "${item}" untuk stok minimum tidak ditemukan.`,
      );
    }

    const duplicate = resolved.get(ingredientId);

    if (duplicate) {
      throw new Error(
        `[${label}] "${item}" dan "${duplicate.name}" mengarah ke ingredient yang sama.`,
      );
    }

    resolved.set(ingredientId, { name: item, minStock });
  }

  await prisma.$transaction(
    async (tx) => {
      for (const [ingredientId, { minStock }] of resolved) {
        await tx.ingredient.update({
          where: { id: ingredientId },
          data: { minStock },
        });
      }
    },
    {
      timeout: 300_000,
      maxWait: 20_000,
    },
  );

  console.log(`  ✓ ${label}: ${resolved.size} stok minimum diperbarui`);
}

// Membuat atau memperbarui data cabang.

async function seedBranches() {
  const branchMap = new Map<string, number>();

  for (const branch of BRANCHES) {
    const result = await prisma.branch.upsert({
      where: {
        code: branch.code,
      },

      update: {
        name: branch.name,
        address: branch.address,
        isActive: true,
      },

      create: {
        ...branch,
        isActive: true,
      },
    });

    branchMap.set(branch.code, result.id);
  }

  return branchMap;
}

// Membuat akun pengguna sekaligus menyinkronkan akses cabangnya.

async function seedUsers(branchMap: Map<string, number>) {
  const userMap = new Map<string, number>();

  // Hash ini dipakai untuk akun baru; password akun yang sudah ada tetap dipertahankan.
  const passwordHash = await bcrypt.hash(DEFAULT_PASSWORD, 10);

  for (const user of USERS) {
    const result = await prisma.user.upsert({
      where: {
        username: user.username,
      },

      // Perubahan data akun tidak mengganti password yang sudah tersimpan.
      update: {
        name: user.name,
        role: user.role,
        isActive: true,
      },

      create: {
        username: user.username,
        name: user.name,
        role: user.role,
        passwordHash,
        isActive: true,
      },
    });

    userMap.set(user.username, result.id);

    // Pastikan semua kode cabang pada konfigurasi memiliki ID di database.

    const assignedBranchIds = user.branches.map((code) => {
      const branchId = branchMap.get(code);

      if (!branchId) {
        throw new Error(
          `Branch "${code}" tidak ditemukan untuk user "${user.username}".`,
        );
      }

      return branchId;
    });

    // Sesuaikan daftar cabang pengguna dengan konfigurasi.

    await prisma.$transaction(
      async (tx) => {
        // Lepaskan akses ke cabang yang tidak lagi tercantum.
        await tx.userBranch.deleteMany({
          where: {
            userId: result.id,
            branchId: {
              notIn: assignedBranchIds,
            },
          },
        });

        // Tambahkan akses ke cabang yang belum terhubung dengan pengguna.
        for (const branchId of assignedBranchIds) {
          await tx.userBranch.upsert({
            where: {
              userId_branchId: {
                userId: result.id,
                branchId,
              },
            },

            update: {},

            create: {
              userId: result.id,
              branchId,
            },
          });
        }
      },
      {
        timeout: 300_000,
      },
    );
  }

  return userMap;
}

// Memeriksa konsistensi konfigurasi sebelum proses seed dijalankan.

function validateConfiguration() {
  // Setiap cabang harus memiliki kode yang unik.
  const branchCodes = BRANCHES.map((branch) => branch.code);

  if (new Set(branchCodes).size !== branchCodes.length) {
    throw new Error("Terdapat kode cabang duplikat.");
  }

  // Setiap akun harus memiliki username yang unik.
  const usernames = USERS.map((user) => user.username);

  if (new Set(usernames).size !== usernames.length) {
    throw new Error("Terdapat username duplikat.");
  }

  // Nama bahan baku tidak boleh duplikat.
  const ingredientNames = ingredients.map((ingredient) => ingredient.name);

  if (new Set(ingredientNames).size !== ingredientNames.length) {
    throw new Error("Terdapat nama ingredient duplikat.");
  }

  // Nama menu tidak boleh duplikat.
  const menuNames = menus.map((menu) => menu.name);

  if (new Set(menuNames).size !== menuNames.length) {
    throw new Error("Terdapat nama menu duplikat.");
  }

  // Pastikan setiap menu dan bahan pada resep sudah terdaftar.
  const menuNameSet = new Set(menuNames);
  const ingredientNameSet = new Set(ingredientNames);

  for (const [menuName, parts] of Object.entries(RECIPES)) {
    if (!menuNameSet.has(menuName)) {
      throw new Error(
        `Menu "${menuName}" di RECIPES belum terdaftar di menus.`,
      );
    }

    for (const [ingredientName, qty] of Object.entries(parts)) {
      if (!ingredientNameSet.has(ingredientName)) {
        throw new Error(
          `Ingredient "${ingredientName}" di resep "${menuName}" belum terdaftar.`,
        );
      }

      if (!Number.isFinite(qty) || qty <= 0) {
        throw new Error(
          `Qty resep tidak valid: ${menuName} - ${ingredientName}`,
        );
      }
    }
  }

  // Harga pokok dan stok minimum harus mengarah ke bahan yang terdaftar dan bernilai valid.
  for (const [name, cost] of Object.entries(UNIT_COSTS)) {
    if (!ingredientNameSet.has(name)) {
      throw new Error(`Ingredient "${name}" di UNIT_COSTS belum terdaftar.`);
    }

    if (!Number.isFinite(cost) || cost < 0) {
      throw new Error(`Harga pokok tidak valid: ${name}`);
    }
  }

  const branchCodeSet = new Set(branchCodes);

  for (const [code, items] of Object.entries(MIN_STOCKS)) {
    if (!branchCodeSet.has(code)) {
      throw new Error(`Kode cabang "${code}" di MIN_STOCKS tidak terdaftar.`);
    }

    for (const [name, qty] of Object.entries(items)) {
      if (!ingredientNameSet.has(name)) {
        throw new Error(
          `Ingredient "${name}" di MIN_STOCKS (${code}) belum terdaftar.`,
        );
      }

      if (!Number.isFinite(qty) || qty < 0) {
        throw new Error(`Stok minimum tidak valid: ${code} - ${name}`);
      }
    }
  }

  // Harga menu harus berupa angka dan tidak boleh negatif.
  for (const menu of menus) {
    if (!Number.isFinite(menu.price) || menu.price < 0) {
      throw new Error(`Harga menu tidak valid: ${menu.name}`);
    }
  }
}

// Urutan utama proses pengisian data awal database.

async function main() {
  console.log("");
  console.log("======================================");
  console.log("       SW GAME DATABASE SEED");
  console.log("======================================");
  console.log("");

  // 1. Periksa konfigurasi master.

  console.log("[1/5] Validasi konfigurasi...");

  validateConfiguration();

  console.log("  ✓ Konfigurasi valid");

  // 2. Siapkan data cabang.

  console.log("");
  console.log("[2/5] Seed branches...");

  const branchMap = await seedBranches();

  console.log(`  ✓ ${branchMap.size} cabang berhasil diproses`);

  // 3. Siapkan akun pengguna dan akses cabangnya.

  console.log("");
  console.log("[3/5] Seed users...");

  const userMap = await seedUsers(branchMap);

  console.log(`  ✓ ${userMap.size} user berhasil diproses`);

  // Pastikan cabang dan akun kasir yang dibutuhkan tersedia.

  const cbg1 = branchMap.get("CBG1");
  const cbg2 = branchMap.get("CBG2");

  const kasir1 = userMap.get("karyawan_cabang1");
  const kasir2 = userMap.get("karyawan_cabang2");

  if (!cbg1 || !cbg2) {
    throw new Error("Cabang CBG1 atau CBG2 tidak ditemukan.");
  }

  if (!kasir1 || !kasir2) {
    throw new Error("User kasir cabang tidak ditemukan.");
  }

  // 4. Isi data master dan stok masuk Cabang 1 (Bedugul).

  console.log("");
  console.log("[4/5] Seed Cabang 1 - Bedugul");

  await seedBranchMaster(cbg1);

  await seedStockIn(cbg1, kasir1, STOCK_IN_CBG1, "CBG1 - Bedugul");

  // Harga pokok dan stok minimum dijalankan setelah master dan stok masuk,
  // supaya minStock tidak tertimpa kembali ke 0 oleh seedBranchMaster.
  await seedUnitCosts(cbg1, "CBG1 - Bedugul");

  await seedMinStock(cbg1, "CBG1", "CBG1 - Bedugul");

  // 5. Isi data master dan stok masuk Cabang 2 (Nangka).

  console.log("");
  console.log("[5/5] Seed Cabang 2 - Nangka");

  await seedBranchMaster(cbg2);

  await seedStockIn(cbg2, kasir2, STOCK_IN_CBG2, "CBG2 - Nangka");

  await seedUnitCosts(cbg2, "CBG2 - Nangka");

  await seedMinStock(cbg2, "CBG2", "CBG2 - Nangka");

  // Semua proses seed selesai.

  console.log("");
  console.log("======================================");
  console.log("       SEED COMPLETED SUCCESSFULLY");
  console.log("======================================");
  console.log("");
}

// Jalankan proses utama dan tutup koneksi database setelah selesai.

main()
  .catch((error) => {
    console.error("");
    console.error("======================================");
    console.error("             SEED FAILED");
    console.error("======================================");
    console.error(error);

    process.exitCode = 1;
  })
  .finally(async () => {
    await prisma.$disconnect();
  });

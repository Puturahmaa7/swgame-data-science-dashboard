"""
SW Transform: membersihkan dan memformat file RAW data transaksi SW 1 dan SW 2.
Cara pakai:
    python sw_transform.py NAMA_FILE_RAW.xlsx NAMA_FILE_HASIL.xlsx

Keluaran:
    HASIL.xlsx      -> file CLEAN (1 sheet per hari)
    HASIL_LOG.xlsx  -> daftar hal yang perlu dicek / dikoreksi manual

Syarat:
    - prices.json (harga satuan per menu) satu folder dengan file ini.
    - Nama file RAW mengandung "SW_1" atau "SW_2" untuk menentukan cabang dan membuat kode ID.

Aturan transaksi:
    - 1 transaksi = 1 pegawai + 1 billing + 1 ruangan. Jika salah satunya berubah di tengah
      blok, item berikutnya otomatis menjadi transaksi baru.
    - Ruangan LOBBY selalu memakai billing -1.
    - Nama pegawai diseragamkan lewat canon_name() dan NAME_ALIAS.
"""
import datetime
import difflib
import json
import os
import re
import sys
from collections import Counter

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side


# =============================================================================
# DATA REFERENSI & PENGATURAN
# =============================================================================
HERE = os.path.dirname(os.path.abspath(__file__))

# Harga satuan untuk setiap menu.
PRICES = json.load(open(os.path.join(HERE, 'prices.json')))

# Isi kolom C yang menandakan header ruangan.
ROOMS = {'VIP', 'VVIP', 'REG', 'REG PS5', 'VVIP+'}

# Nomor billing untuk ruangan LOBBY.
LOBBY_BILL = -1

# Samakan penulisan menu di RAW dengan nama di prices.json.
MENU_ALIAS = {
    'PILUS KECIL': 'GARUDA PILUS KECIL',
    'PUCUK': 'TEH PUCUK',
    'CRUNCHY': 'GARUDA CRUNCHY',
    'COCOLATOS': 'CHOCOLATOS RICH',
    'CHOCO RICH': 'CHOCOLATOS RICH',
    'CHIKI': 'CHIKI BALL',
    'SIP': 'SIIP',
    'GOODAY': 'GOODDAY',
    'CHICKY BALL': 'CHIKI BALL',
    'CHIKY BALL': 'CHIKI BALL',
    'CHITTO': 'CHITATO',
    'CITATO': 'CHITATO',
    'AQUAA': 'AQUA',
    'EXTRAJOS': 'EXTRAJOSS',
    'CHOCORICH': 'CHOCOLATOS RICH',
    'GOOTIME': 'GOOD TIME',
    'CHICKI TWIST': 'CHIKI TWIST',
    'CHIKY TWIST': 'CHIKI TWIST',
    'MI DOUBLE KUAH': 'MI KUAH DOUBLE',
}

# Nama bulan untuk judul sheet.
MONTHS = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus',
          'September', 'Oktober', 'November', 'Desember']

# Versi huruf besar untuk mencocokkan nama bulan.
BULAN = [m.upper() for m in MONTHS]

# Penyeragaman nama pegawai: variasi penulisan (kiri) -> nama baku (kanan).
# Hanya salah ketik yang jelas. Semua kunci harus huruf besar tanpa tanda baca.
NAME_ALIAS = {
    # OTS / RANDOM / LOBBY / TOKO SEBELAH / BENGKEL
    "0TS": "OTS",
    "QTS": "OTS",
    "OTSS": "OTS",
    "OPTS": "OTS",
    "RNDM": "RANDOM",
    "RNDOM": "RANDOM",
    "RENDOM": "RANDOM",
    "RANDMO": "RANDOM",
    "RENDM": "RANDOM",
    "LOBY": "LOBBY",
    "TOKO SEBVELAH": "TOKO SEBELAH",
    "TOKO SEBALH": "TOKO SEBELAH",
    "TOKO SEBELA": "TOKO SEBELAH",
    "TKO SEBELAH": "TOKO SEBELAH",
    "SEBELAH": "TOKO SEBELAH",
    "BENGEKL": "BENGKEL",

    # Huruf berulang / salah ketik
    "ALDYY": "ALDY",
    "ALDY GANTENGG": "ALDY",
    "WAHYYU": "WAHYU",
    "JOOO": "JOO",
    "KUPLEKS": "KUPLEK",
    "BOJESS": "BOJES",
    "DIESTERIA": "DISTERIA",
    "MIRRAH": "MIRAH",
    "NIRII": "NIRI",
    "DIPTAH": "DIPTA",
    "KENNN": "KEN",
    "AGUSS": "AGUS",
    "MESSIA": "MESIA",

    # Spasi / panggilan yang sama
    "GUSADIT": "GUS ADIT",
    "GUSDE": "GUS DE",
    "KA INDY": "KAK INDY",
    "KAK INDI": "KAK INDY",
    "INDI": "KAK INDY",
    "INDY": "KAK INDY",

    # Variasi penulisan nama
    "PATRICH": "PATRICK",
    "CHANDRA": "CANDRA",
    "DHARMA": "DARMA",
    "ANDHIKA": "ANDIKA",
    "NANDIWARDHANA": "NANDIWARDANA",
    "RIDO": "RIDHO",
    "GLEN": "GLENN",
    "GOS ALIT": "GUS ALIT",
    "ARIE": "ARIEE",
    "NIGRAT": "NINGRAT",
    "FYAN": "FIAN",
    "NANDHA": "NANDA",
    "KHRISNA": "KRISNA",
    "REYSYA": "REYSHA",
    "KHAIRIL": "HAIRIL",
    "MARCELLA": "MARCELA",
    "MAECELLA": "MARCELA",
    "ADHY SURYA": "ADHYASURYA",
    "NARARYA": "NARAARYA",
    "MIKKI": "MIKI",
    "TATAR": "TATAN",
}


# Label rekap di kolom K-M yang tidak dihitung sebagai reject.
RECAP = {
    'CASH PENJUALAN', 'PATTY CASH', 'PENGELUARAN', 'TOTAL CASH', 'TOTAL CASH PENJUALAN',
    'PENJUALAN', 'PLUS', 'MINUS', 'TOTAL PENJUALAN',
}

# Kode temuan yang masuk ke file log dengan prioritas TINGGI.
HIGH = {
    'PAY_TIDAK_ADA', 'PAY_QR_CASH_KEDUANYA', 'PAY_ANGKA_DI_TENGAH_BLOK',
    'LANJUTAN_SETELAH_PAY_TENGAH', 'RUMUS_TIDAK_SESUAI', 'PAY_TEKS', 'MENU_DIBUANG',
    'KETERANGAN_RAW', 'KOLOM_PAY_TERISI', 'PAY_DIBAGI_TRANSAKSI',
}

# Pencocokan nama menu tanpa memperhatikan spasi.
NOSPACE = {nama.replace(' ', ''): nama for nama in PRICES}

# Menu yang tidak dikenali selama proses.
WARN = set()

# Jumlah transaksi per nama pegawai (untuk laporan nama yang mirip).
NAME_COUNT = Counter()


# =============================================================================
# FUNGSI BANTU
# =============================================================================
def canon(m):
    """Samakan nama menu RAW dengan nama yang ada di daftar harga. Jika tidak ditemukan,
       catat di WARN dan kembalikan nama aslinya."""
    m = MENU_ALIAS.get(m, m)
    if m in PRICES:
        return m
    k = NOSPACE.get(m.replace(' ', ''))
    if k:
        return k
    WARN.add(m)
    return m


def nspace(s):
    """Hilangkan spasi berlebih dan ubah teks menjadi huruf kapital."""
    return re.sub(r'\s+', ' ', str(s).strip().upper())


def canon_name(n):
    """Seragamkan nama pegawai: huruf besar, buang tanda baca, rapikan spasi, lalu
       terapkan NAME_ALIAS. Nama yang kosong setelah dibersihkan menjadi ANONIM."""
    n = re.sub(r'[^A-Z0-9 ]', ' ', nspace(n))
    n = re.sub(r'\s+', ' ', n).strip()
    if not n:
        return 'ANONIM'
    return NAME_ALIAS.get(n, n)


def txn_key(st):
    """Identitas sebuah transaksi: (pegawai, billing, ruangan). Ruangan LOBBY selalu
       memakai billing LOBBY_BILL (-1)."""
    room = st['room']
    bill = LOBBY_BILL if room == 'LOBBY' else st['bill']
    return (st['name'] or 'ANONIM', bill, room)


def has(v):
    """Periksa apakah sel berisi nilai selain None atau spasi."""
    return v is not None and not (isinstance(v, str) and not v.strip())


def isformula(v):
    """Periksa apakah isi sel berupa rumus Excel."""
    return isinstance(v, str) and v.strip().startswith('=')


def formula_refs(v):
    """Kumpulkan nomor baris kolom F yang dirujuk sebuah rumus, misal =SUM(F10:F13)."""
    refs = set()
    for a, b in re.findall(r'F(\d+)(?::F(\d+))?', v.upper()):
        a = int(a)
        b = int(b) if b else a
        refs |= set(range(a, b + 1))
    return refs


def ptime(e):
    """Ubah isi sel jam RAW menjadi datetime.time (atau None jika tidak terbaca).
       Excel sering salah membaca '12.10' sebagai tanggal (12 Okt), maka untuk nilai
       datetime: hari = jam, bulan = menit. Format teks/angka yang diterima:
       15.25, '15:25', '1525'.
    """
    if e is None:
        return None

    # Jika nilai sel terbaca sebagai tanggal atau jam.
    if isinstance(e, datetime.datetime):
        try:
            return datetime.time(e.day % 24, e.month)
        except ValueError:
            return None
    if isinstance(e, datetime.time):
        return e

    # Jika nilai berupa angka atau teks, ubah dulu menjadi format jam-menit.
    if isinstance(e, (int, float)) and not isinstance(e, bool):
        s = '%.2f' % e
    else:
        s = str(e).strip().upper().replace('O', '0')
    if s.startswith('='):
        return None

    m = re.match(r'^(\d{1,3})\D+(\d+)\D*$', s)  # contoh: 15.25 / 15:25
    if m:
        jam, menit = m.group(1), m.group(2)
    else:
        m = re.match(r'^(\d{2})(\d{2})$', s)    # contoh: 1525
        if not m:
            return None
        jam, menit = m.group(1), m.group(2)

    jam = int(jam)
    menit = int(menit[:2])
    try:
        return datetime.time(jam % 24, menit)
    except ValueError:
        return None


def pqty(D):
    """Ambil jumlah item dari kolom D. Jika kosong atau tidak ada angka, gunakan 1."""
    if D is None or D == '':
        return 1
    if isinstance(D, (int, float)):
        return int(D)
    m = re.search(r'\d+', str(D))
    return int(m.group(0)) if m else 1


def price(m):
    """Ambil harga satuan menu dari daftar harga. Jika tidak ditemukan, gunakan 0."""
    return PRICES.get(m, 0)


def txn_total(t):
    """Hitung total transaksi dari harga satuan dikali jumlah setiap item."""
    return sum(price(it['menu']) * it['qty'] for it in t.items)


def split_qty(text):
    """Pisahkan nama menu dan jumlahnya. Jika tidak ada angka di belakang, jumlahnya 1."""
    m = re.match(r'^(.*?)\s+(\d+)$', text.strip())
    if m:
        return m.group(1).strip(), int(m.group(2))
    return text.strip(), 1


def pay_method(p):
    """Tentukan metode pembayaran dari kolom H (QR) dan I (Cash). Jika tidak memenuhi kondisi QR,
       gunakan CASH."""
    h, i = p['H'], p['I']
    if has(h) and not has(i):
        return 'QR'
    if has(i) and not has(h):
        return 'CASH'
    return 'CASH'


# =============================================================================
# MEMBACA SHEET RAW DAFTAR TRANSAKSI
# =============================================================================
class Txn:
    """Menyimpan item, pembayaran, dan temuan yang terkait dengan satu transaksi.
    Satu transaksi hanya boleh berisi satu pegawai, satu billing, dan satu ruangan (self.key)."""

    def __init__(s, st):
        s.key = txn_key(st)   # (pegawai, billing, ruangan)
        s.name = s.key[0]
        s.bill = s.key[1]
        s.room = s.key[2]
        s.items = []    # data setiap item.
        s.pay = None    # data pembayaran dari baris penutup transaksi.
        s.kind = 'REG'
        s.notes = []
        s.status = None
        s.flags = []    # kode dan penjelasan temuan untuk file log.
        s.rawrows = []  # nomor baris RAW yang termasuk transaksi ini.
        # Bawa flag yang masih tertunda dari baris sebelumnya.
        for k in ('lg', 'bflag', 'tflag', 'splitflag', 'pisah'):
            if st.get(k):
                s.flags.append(st[k])
                st[k] = None


def parse_sheet(ws, shift='1'):
    """Baca satu sheet RAW dan susun daftar transaksi.

    Aturan pembacaan:
      - Baris kosong memutus blok.
      - Baris header ruangan (VIP/VVIP/REG/DLL) memperbarui ruangan dan jam datang.
      - Isi kolom H (QR) atau I (Cash) pada baris item = pembayaran, menutup transaksi.
      - Baris PLUS dibuang (tapi tetap memakai satu nomor ID).
      - Teks yang bukan menu dikenal dibuang.
      - Jika pegawai, billing, atau ruangan berubah di tengah blok, transaksi dipecah.
        Satu pembayaran yang menutup beberapa transaksi hasil pecahan dibagi ke semuanya.
      - Setiap tebakan/kondisi meragukan dicatat sebagai flag untuk file log.
    """
    txns = []
    skips = []      # posisi ID yang tetap dilewati karena ada baris PLUS.
    dropped = []    # baris yang tidak masuk hasil CLEAN.
    itemrows = set()
    cur = None      # transaksi yang sedang diproses.
    group = []      # transaksi yang dibuka sejak baris kosong / pembayaran terakhir.

    # Nilai yang diteruskan dari baris sebelumnya.
    st = dict(name=None, bill=None, room=None, time=None,
              lg=None, bflag=None, tflag=None, splitflag=None, pisah=None)

    rows = list(ws.iter_rows(min_row=4, max_col=10, values_only=True))

    # Beberapa sheet tidak memiliki kolom JAM DATANG (E3 berisi 'HARGA').
    # Tambahkan kolom kosong agar posisi data tetap sama.
    h5 = ws.cell(3, 5).value
    if isinstance(h5, str) and h5.strip().upper() == 'HARGA':
        rows = [tuple(r[:4]) + (None,) + tuple(r[4:9]) for r in rows]

    def blank(r):
        return not any(has(x) for x in r)

    for ix, r in enumerate(rows):
        i = ix + 4  # nomor baris pada sheet RAW.
        A, B, C, D, E, F, G, H, I, J = r

        # Baris kosong: tutup blok
        if blank(r):
            cur = None
            group = []
            continue

        nxt_blank = ix + 1 >= len(rows) or blank(rows[ix + 1])

        # Kolom A: nama pelanggan
        a_name = isinstance(A, str) and A.strip() and not A.strip().isdigit()
        if a_name:
            st['name'] = canon_name(A)
            # Jika nama tidak disertai billing dan ruangan, anggap sebagai LOBBY.
            tanpa_billing = not has(B) and isinstance(C, str) and nspace(C) not in ROOMS
            pesan_lobby = (f'baris {i}: nama {st["name"]} tanpa billing/ruangan '
                           f'-> dianggap LOBBY (billing {LOBBY_BILL})')
            if st['bill'] is None and tanpa_billing:
                st['bill'] = LOBBY_BILL
                st['room'] = 'LOBBY'
                st['lg'] = ('LOBBY_DITEBAK', pesan_lobby)
            if shift == '1' and tanpa_billing:
                st['bill'] = LOBBY_BILL
                st['room'] = 'LOBBY'
                st['lg'] = ('LOBBY_DITEBAK', pesan_lobby)

        # Kolom B: nomor billing
        b_isi_nama = (isinstance(B, str) and B.strip()
                      and not re.sub(r'[^0-9]', '', B)
                      and not re.match(r'^\d+\s*[>&]\s*\d+$', B.strip()))
        if b_isi_nama:
            # Jika kolom billing berisi nama, anggap sebagai LOBBY.
            st['name'] = canon_name(B)
            st['bill'] = LOBBY_BILL
            st['room'] = 'LOBBY'
            st['lg'] = ('LOBBY_DITEBAK', f'baris {i}: No Billing berisi nama "{B}" -> LOBBY')
        elif B is not None and not isinstance(B, datetime.datetime):
            m = re.search(r'\d+', str(B))
            if m:
                newbill = int(m.group(0))
                if cur is not None and cur.items and newbill != cur.items[0]['bill']:
                    cur = None   # billing berubah di tengah blok = kunjungan baru
                st['bill'] = newbill
            if isinstance(B, str) and not B.strip().isdigit():
                st['bflag'] = ('BILLING_TEKS',
                               f'baris {i}: No Billing tertulis "{B}" -> dipakai angka pertama '
                               f'({m.group(0) if m else "?"}); cek billing asli')

        # Kolom C: header ruangan / nama menu
        if not (isinstance(C, str) and C.strip()):
            continue
        cn = nspace(C)
        pay_here = has(H) or has(I) # cek apakah baris ini berisi pembayaran.
        closes = pay_here           # Jika ada pembayaran, transaksi ditutup.

        # (a) Header ruangan.
        if cn in ROOMS:
            st['room'] = cn
            t = ptime(E)
            if t:
                st['time'] = t
            elif has(E):
                st['tflag'] = ('JAM_TIDAK_TERBACA',
                               f'baris {i}: jam datang "{E}" tidak terbaca -> memakai jam sebelumnya')
            if cur is not None and cur.items:
                first = cur.items[0]
                if st['bill'] != first['bill'] or cn != cur.key[2] or (t and t != first['time']):
                    # Billing, ruangan, atau jam berubah = kunjungan baru, bukan kelanjutan blok.
                    cur.flags.append(('KUNJUNGAN_BARU_DI_BLOK',
                                      f'baris {i}: billing/ruangan/jam berubah di dalam blok '
                                      f'-> dipisah jadi transaksi baru'))
                    cur = None
                else:
                    cur.flags.append(('HEADER_DI_TENGAH_BLOK',
                                      f'baris {i}: ada baris ruangan {cn} di tengah blok; '
                                      f'billing/ruangan sama, hanya jam'))
            st['lg'] = None
            if closes:
                cur = None
                group = []
            continue

        # (b) Baris PLUS tidak masuk CLEAN, tetapi tetap memakai nomor ID.
        if cn.startswith('PLUS'):
            dropped.append((i, 'BARIS_PLUS_DIBUANG',
                            f'baris {i}: "{cn}" tidak ditulis ke CLEAN (nomor ID tetap terpakai)'))
            skips.append(len(txns))
            cur = None
            continue

        # (c) Item menu.
        menu = canon(cn)
        if menu not in PRICES:  # Lewati jika menu tidak dikenali.
            dropped.append((i, 'MENU_DIBUANG', f'baris {i}: "{cn}" bukan menu dikenal -> dibuang'))
            continue

        # Satu transaksi = satu pegawai + satu billing + satu ruangan.
        key = txn_key(st)
        if cur is not None and cur.key != key:
            beda = [lbl for lbl, a, b in zip(('pegawai', 'billing', 'ruangan'), cur.key, key) if a != b]
            st['pisah'] = ('TRANSAKSI_DIPISAH',
                           f'baris {i}: {", ".join(beda)} berubah di tengah blok '
                           f'({cur.key[0]}/{cur.key[1]}/{cur.key[2]} -> {key[0]}/{key[1]}/{key[2]}) '
                           f'-> transaksi baru')
            cur = None

        if cur is None: # Buka transaksi saat menemukan item pertama.
            cur = Txn(st)
            txns.append(cur)
            group.append(cur)
        cur.items.append(dict(menu=menu, qty=pqty(D), time=st['time'], name=key[0],
                              bill=key[1], room=key[2], row=i))
        itemrows.add(i)
        cur.rawrows.append(i)

        # Isi kolom J atau G perlu diperiksa manual.
        if has(J) and str(J).strip() not in ('/', '-'):
            cur.flags.append(('KETERANGAN_RAW', f'baris {i}: kolom Info "{J}" -> cek DP/status/metode'))
        if has(G):
            cur.flags.append(('KOLOM_PAY_TERISI', f'baris {i}: kolom Pay berisi "{G}"'))
        if pay_here:
            cur.paylast = dict(row=i, H=H, I=I, G=G, J=J)

        # Pembayaran: tutup transaksi
        if closes:
            cur.pay = dict(row=i, H=H, I=I, G=G, J=J)

            # Baris item yang dirujuk rumus pembayaran (jika pembayarannya berupa rumus).
            refs_rumus = [(v, formula_refs(v) & itemrows) for v in (H, I) if isformula(v)]
            refs_all = set().union(*[rf for _, rf in refs_rumus]) if refs_rumus else set()

            # Transaksi hasil pemisahan sebelumnya yang belum punya pembayaran ikut dibayar
            # oleh pembayaran ini (jika rumusnya mencakup barisnya, atau pembayaran berupa angka).
            share = [g for g in group
                     if g is not cur and g.pay is None and (not refs_all or set(g.rawrows) & refs_all)]
            for g in share:
                g.pay = dict(cur.pay)
                g.flags.append(('PAY_DIBAGI_TRANSAKSI',
                                f'baris {i}: satu pembayaran untuk beberapa transaksi hasil pemisahan '
                                f'-> metode {pay_method(cur.pay)} dipakai untuk semuanya; cek metode asli'))

            if has(H) and has(I):
                cur.flags.append(('PAY_QR_CASH_KEDUANYA',
                                  f'baris {i}: QR={H} dan Cash={I} -> diasumsikan Cash sebesar total item'))
            for v in (H, I):
                if isinstance(v, str) and not v.strip().startswith('='):
                    cur.flags.append(('PAY_TEKS', f'baris {i}: sel pembayaran berisi teks "{v}"'))

            # Jika pembayaran muncul di tengah blok, transaksi dipisah pada baris ini.
            if not nxt_blank and not (isformula(H) or isformula(I)):
                cur.flags.append(('PAY_ANGKA_DI_TENGAH_BLOK',
                                  f'baris {i}: pembayaran di tengah blok -> transaksi dipecah di sini; '
                                  f'cek apakah baris berikutnya transaksi sama'))
                st['splitflag'] = ('LANJUTAN_SETELAH_PAY_TENGAH',
                                   f'baris {i+1}+: transaksi baru karena ada pembayaran di baris {i}')

            # Periksa apakah rentang rumus sesuai dengan baris item transaksi
            # (termasuk transaksi pecahan yang ikut dibayar oleh rumus ini).
            mine = set(cur.rawrows)
            for g in share:
                mine |= set(g.rawrows)
            for v, refs in refs_rumus:
                if refs != mine:
                    cur.flags.append(('RUMUS_TIDAK_SESUAI',
                                      f'baris {i}: rumus {v} mencakup baris item {sorted(refs)} '
                                      f'tetapi transaksi berisi {sorted(mine)}'))
            cur = None
            group = []

    # --- Melengkapi jam yang kosong
    allit = [it for t in txns for it in t.items]
    guessed = {} # item dan alasan pengisian jam.
    nxt = None
    # Isi jam kosong dari item berikutnya, mulai dari belakang.
    for it in reversed(allit):
        if it['time'] is None:
            it['time'] = nxt
            guessed[id(it)] = 'diisi dari jam berikutnya'
        else:
            nxt = it['time']
    # Jika masih kosong, gunakan jam default berdasarkan shift.
    dflt = datetime.time(23, 0) if shift == '2' else datetime.time(10, 0)
    for it in allit:
        if it['time'] is None:
            it['time'] = dflt
            guessed[id(it)] = f'tidak ada jam -> default {dflt:%H:%M}'

    for t in txns:
        g = [guessed[id(it)] for it in t.items if id(it) in guessed]
        if g:
            t.flags.append(('JAM_DITEBAK', f'baris {t.items[0]["row"]}: jam {g[0]}'))
        if t.pay is None:
            t.flags.append(('PAY_TIDAK_ADA',
                            'tidak ada pembayaran tercatat -> diasumsikan Cash LUNAS sebesar total item'))

    parse_sheet.dropped = dropped
    parse_sheet.skips = skips
    return txns, st


def parse_bond(ws, shift):
    """Baca daftar BON PEGAWAI. Nama pegawai ada di header kolom: baris 2 pada
    layout SW 2, dan baris 3 pada layout SW 1. Menu dicatat di baris bawahnya."""
    LABEL = {'JUMLAH', 'REJECT', 'VIP', 'VVIP', 'VVIP+', 'REG', 'REG PS5', 'LOBBY',
             'PEGAWAI', 'NAMA MENU', 'CATATAN', 'INFO', 'PIC', 'KETERANGAN', 'NO', 'PAY', 'QR', 'CASH', 'JMLH', 'JML'}
    out = []
    for c in range(12, 18):
        nm = None; hdr = None
        for hr in (2, 3):
            v = ws.cell(hr, c).value
            if isinstance(v, str) and v.strip() and not v.startswith('=') \
               and nspace(v) not in LABEL and not re.match(r'^\d', v.strip()):
                nm, hdr = canon_name(v), hr
                break
        if nm is None:
            continue
        for r in range(hdr + 1, ws.max_row + 1):
            v = ws.cell(r, c).value
            if isinstance(v, str) and v.strip() and not v.startswith('='):
                menu, q = split_qty(nspace(v))
                out.append((nm, canon(menu), q, r, c))
    return out


def parse_reject(ws):
    """Ambil data reject dari kolom K-M pada RAW. Baris rekap dan total dilewati."""
    out = []
    for i, r in enumerate(ws.iter_rows(min_row=4, min_col=11, max_col=13, values_only=True), start=4):
        K, L, M = r
        if not (isinstance(K, str) and K.strip()):
            continue
        k = nspace(K)
        if k in RECAP or k.startswith(('CLOSING', 'PLUS', 'MINUS', 'MINES', 'TOTAL')) or k in ('LUNAS QR',):
            continue
        out.append((i, k, L, M))
    return out


def build_reject(ws):
    """Pisahkan teks reject menjadi nama menu, jumlah, dan catatan."""
    out = []
    warn_awal = set(WARN)   # Simpan dulu agar nama reject tidak masuk ke daftar peringatan menu.
    for i, k, L, M in parse_reject(ws):
        words = k.split()
        menu = None
        # Cocokkan nama menu terpanjang dari awal teks. Sisanya menjadi catatan.
        for n in range(len(words), 0, -1):
            c = canon(' '.join(words[:n]))
            if c in PRICES:
                menu = c
                rest = ' '.join(words[n:])
                break
        if menu is None:
            menu = words[0]
            rest = ' '.join(words[1:])

        jml = None
        notes = []
        if rest:
            notes.append(rest)
        for v in (M, L):
            if isinstance(v, (int, float)) and jml is None:
                jml = int(v)
            elif isinstance(v, str) and v.strip():
                mm = re.match(r'^(\d+)', v.strip())
                if mm and jml is None:
                    jml = int(mm.group(1))
                notes.append(nspace(v))
        out.append((menu, jml if jml is not None else 1, '; '.join(notes) or None))
    WARN.clear()
    WARN.update(warn_awal)
    return out


# =============================================================================
# TRANSFORMASI TRANSAKSI KE BARIS CLEAN
# =============================================================================
def txn_rows(t):
    """Ubah satu transaksi menjadi baris CLEAN dengan 13 kolom.
    Harga dihitung dari harga satuan dikali jumlah. Total pembayaran ditulis
    pada baris item terakhir di kolom QR atau Cash, dengan keterangan LUNAS."""
    total = txn_total(t)
    out = []
    for k, it in enumerate(t.items):
        last = (k == len(t.items) - 1)
        row = [None, it['name'] or 'ANONIM', it['bill'], it['room'], it['menu'], it['qty'],
               it['time'], price(it['menu']) * it['qty'], None, None, None, None, None]
        if last:
            m = pay_method(t.pay) if t.pay else 'CASH'
            row[9 if m == 'QR' else 10] = total # Kolom J untuk QR dan K untuk Cash.
            row[12] = 'LUNAS'
        out.append(row)
    return out


def cek_transaksi_seragam(txns, sheet=''):
    """Pastikan setiap transaksi hanya berisi satu pegawai, satu billing, dan satu ruangan.
    Jika tidak, hentikan proses supaya tidak ada transaksi tercampur yang lolos."""
    for t in txns:
        keys = {(it['name'], it['bill'], it['room']) for it in t.items}
        if len(keys) != 1:
            raise ValueError(f'Sheet {sheet}: transaksi baris {t.rawrows} tercampur: {sorted(keys)}')
        if t.key[2] == 'LOBBY' and t.key[1] != LOBBY_BILL:
            raise ValueError(f'Sheet {sheet}: LOBBY harus billing {LOBBY_BILL}, baris {t.rawrows}')


def build_txns(ws, shift):
    """Ambil transaksi dari satu sheet, lalu tambahkan BON PEGAWAI di bagian akhir
    dengan billing -2 dan ruangan PEGAWAI."""
    txns, st = parse_sheet(ws, shift)
    cek_transaksi_seragam(txns, ws.title)
    build_txns.objs = txns
    for t in txns:
        NAME_COUNT[t.key[0]] += 1
    res = [txn_rows(t) for t in txns]

    # Gunakan jam item terakhir pada sheet untuk BON PEGAWAI.
    jam_item = [it['time'] for t in txns for it in t.items if it['time']]
    btime = jam_item[-1] if jam_item else st['time']
    for nm, menu, q, r, c in parse_bond(ws, shift):
        NAME_COUNT[nm] += 1
        res.append([[None, nm, -2, 'PEGAWAI', menu, q, btime, price(menu) * q,
                     None, None, None, None, 'BON_PEGAWAI']])
    return res


def assemble(txn_list, shift, day, skips=(), ids=None):
    """Buat ID transaksi dengan format 'SWG{shift}-{YYYYMMDD}-{urut}'. Sisipkan
    baris kosong antar transaksi dan lewati nomor yang dipakai baris PLUS."""
    rows = []
    for j, tr in enumerate(txn_list):
        n = ids[j] if ids else j + 1 + sum(1 for p in skips if p <= j)
        tid = f"SWG{shift}-{day}-{n:04d}"
        for r in tr:
            rr = list(r)
            rr[0] = tid
            rows.append(rr)
        rows.append(None)   # Sisipkan baris kosong sebagai pemisah.
    return rows


def fmt_date(ws):
    """Buat judul tanggal, misalnya '1 Agustus 2026'. Nomor hari mengikuti nama
    sheet karena tanggal pada A1 RAW terkadang tidak sesuai."""
    d = ws['A1'].value
    try:
        d = d.replace(day=int(ws.title))
    except (ValueError, AttributeError):
        pass
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}", d


def build_sheet(ws, shift, log=None):
    """Proses satu sheet RAW dan hasilkan judul tanggal, baris CLEAN, serta data reject.
    Jika `log` tersedia, tambahkan juga temuan yang perlu diperiksa."""
    title, d = fmt_date(ws)
    day = d.strftime('%Y%m%d')
    txn_list = build_txns(ws, shift)
    objs = list(build_txns.objs)
    skips = list(parse_sheet.skips)
    dropped = list(parse_sheet.dropped)
    rej = build_reject(ws)
    rows = assemble(txn_list, shift, day, skips)

    if log is not None:
        # Catat temuan untuk setiap transaksi.
        r = 4   # baris awal data pada file hasil.
        for j, tr in enumerate(txn_list):
            if j < len(objs):
                t = objs[j]
                n = j + 1 + sum(1 for p in skips if p <= j)
                seen = set()
                for code, det in t.flags:
                    if (code, det) in seen:
                        continue
                    seen.add((code, det))
                    log.append(dict(
                        sheet=ws.title, id=f"SWG{shift}-{day}-{n:04d}", row=r,
                        name=t.items[0]['name'] or 'ANONIM', bill=t.items[0]['bill'],
                        room=t.items[0]['room'],
                        menu=', '.join(f"{it['menu']}x{it['qty']}" for it in t.items),
                        total=txn_total(t),
                        prio='TINGGI' if code in HIGH else 'SEDANG', code=code, det=det))
            r += len(tr) + 1

        # Catat baris RAW yang tidak diproses.
        for i, code, det in dropped:
            log.append(dict(
                sheet=ws.title, id='-', row=None, name='', bill=None, room='', menu='',
                total=None, prio='TINGGI' if code in HIGH else 'SEDANG', code=code, det=det))

        # Catat reject yang catatannya digabung.
        for m, q, cat in rej:
            if cat or q != 1:
                log.append(dict(
                    sheet=ws.title, id='REJECT', row=None, name='', bill=None, room='',
                    menu=f'{m} x{q}', total=None, prio='RENDAH', code='REJECT_DIPARSE',
                    det=f'catatan reject digabung otomatis: {cat}'))
    return title, rows, rej


def build_file(raw_path, log=None):
    """Proses semua sheet dalam file RAW. Setiap sheet mewakili satu hari.
    Shift ditentukan dari nama file: SW_1 untuk shift 1, selain itu shift 2."""
    shift = '1' if 'SW_1' in os.path.basename(raw_path) else '2'
    wb = openpyxl.load_workbook(raw_path)
    return [(ws.title,) + build_sheet(ws, shift, log) for ws in wb]


def nama_mirip(counter, batas=0.9):
    """Cari pasangan nama pegawai yang penulisannya mirip tetapi belum disatukan.
    Hasilnya hanya untuk dicek manual (jika orang yang sama, tambahkan ke NAME_ALIAS)."""
    nama = sorted(n for n in counter if len(n) >= 4)
    out = []
    for x, a in enumerate(nama):
        for b in nama[x + 1:]:
            if a[0] != b[0] or abs(len(a) - len(b)) > 2:
                continue
            rasio = difflib.SequenceMatcher(None, a, b).ratio()
            if rasio >= batas:
                out.append((a, counter[a], b, counter[b], rasio))
    return sorted(out, key=lambda x: -x[4])


# =============================================================================
# MENULIS FILE LOG
# =============================================================================
def write_log(log, path):
    """Buat file HASIL_LOG.xlsx dengan dua sheet: Log koreksi berisi daftar temuan
    dan kolom untuk koreksi manual, sedangkan Ringkasan berisi jumlah temuan
    untuk setiap kode."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Log koreksi'
    ws.append(['Prioritas', 'Sheet', 'ID Transaksi', 'Baris di HASIL', 'Nama', 'Billing', 'Ruangan',
               'Pesanan', 'Total item', 'Kode', 'Penjelasan', 'Koreksi manual (isi di sini)'])

    # Urutkan berdasarkan prioritas, nomor sheet, lalu baris.
    order = {'TINGGI': 0, 'SEDANG': 1, 'RENDAH': 2}

    def sort_key(e):
        try:
            sh = int(e['sheet'])
        except ValueError:
            sh = 0
        return (order[e['prio']], sh, e['row'] or 0)

    for e in sorted(log, key=sort_key):
        ws.append([e['prio'], e['sheet'], e['id'], e['row'], e['name'], e['bill'], e['room'],
                   e['menu'], e['total'], e['code'], e['det'], None])

    # Atur tampilan header, lebar kolom, filter, dan warna prioritas.
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill('solid', fgColor='FFD9D9D9')
    for col, w in zip('ABCDEFGHIJKL', (10, 7, 20, 12, 16, 8, 9, 42, 11, 28, 70, 30)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    for r in ws.iter_rows(min_row=2):
        if r[0].value == 'TINGGI':
            r[0].fill = PatternFill('solid', fgColor='FFFFC7CE')
        elif r[0].value == 'SEDANG':
            r[0].fill = PatternFill('solid', fgColor='FFFFEB9C')

    # Buat sheet ringkasan.
    sm = wb.create_sheet('Ringkasan')
    sm.append(['Kode', 'Jumlah', 'Prioritas'])
    hitung = Counter((e['code'], e['prio']) for e in log)
    for (kode, prio), jumlah in sorted(hitung.items(), key=lambda x: -x[1]):
        sm.append([kode, jumlah, prio])
    sm.column_dimensions['A'].width = 34
    wb.save(path)


# =============================================================================
# MENULIS FILE EXCEL CLEAN
# =============================================================================
def title_to_date(t):
    """Ubah judul tanggal menjadi datetime.date. Jika formatnya tidak sesuai,
    kembalikan None. Penulisan '0ktober' juga disesuaikan menjadi 'Oktober'."""
    teks = str(t).replace('0KTOBER', 'OKTOBER').replace('0ktober', 'Oktober')
    m = re.match(r'\s*(\d{1,2})\s+(\w+)\s+(\d{4})\s*$', teks)
    if not m or m.group(2).upper() not in BULAN:
        return None
    try:
        return datetime.date(int(m.group(3)), BULAN.index(m.group(2).upper()) + 1, int(m.group(1)))
    except ValueError:
        return None


def write_file(sheets, out_path):
    """Tulis workbook CLEAN: judul tanggal, header, data transaksi, dan tabel REJECT.

    Format kolom:
      A1                  tanggal asli (tampil 'd mmmm yyyy')
      ID, Nama            teks
      No Billing, Jumlah  angka #,##0
      Waktu Pemesanan     jam h:mm:ss AM/PM
      Harga/Pay/QR/Cash   rupiah [$Rp-421]#,##0
    """
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # Style
    thin = Side(style='thin')
    med = Side(style='medium')
    BORDER_TIPIS = Border(left=thin, right=thin, top=thin, bottom=thin)
    BORDER_TEBAL = Border(left=med, right=med, top=med, bottom=med)
    putih = PatternFill('solid', fgColor='FFFFFFFF')
    RP = '[$Rp-421]#,##0'

    # Atur lebar kolom seperti pada file CLEAN.
    widths = dict(A=24.71, B=15.14, C=12.43, D=11.71, E=24, F=10.86, G=15.14, H=12.29,
                  I=11.57, J=11.57, K=12.43, L=13.14, M=14.57, N=3, O=26, P=10, Q=30, R=3)

    # Header kolom A sampai M. Nama 'Cash ' sengaja memakai spasi di akhir.
    HEAD = ['ID Transaksi', 'Nama Pegawai', 'No Billing', 'Ruangan', 'Pesanan', 'Jumlah',
            'Waktu Pemesanan', 'Harga', 'Pay', 'QR', 'Cash ', 'Catatan', 'Keterangan']

    # Format angka untuk data kolom A sampai M.
    fm = ['@', '@', '#,##0', 'General', 'General', '#,##0', 'h:mm:ss AM/PM',
          RP, RP, RP, RP, 'General', 'General']
    # Format angka untuk header kolom A sampai M.
    HFM = ['General'] * 4 + [RP, RP, 'General'] + [RP] * 6
    # Atur perataan isi kolom A sampai M. None mengikuti pengaturan Excel.
    hz = ['center', 'center', 'center', None, None, 'center', 'center',
          'center', 'center', 'center', 'center', None, 'center']

    def gaya_header(c):
        """Atur tampilan header tabel."""
        c.font = Font(name='Calibri', sz=11, b=True, i=True)
        c.fill = putih
        c.border = BORDER_TIPIS
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

    # Satu sheet per hari
    for title, date_title, rows, rej in sheets:
        ws = wb.create_sheet(title)
        for k, v in widths.items():
            ws.column_dimensions[k].width = v
        ws.row_dimensions[1].height = 70
        ws.row_dimensions[2].height = 25
        ws.row_dimensions[3].height = 35

        # Gabungkan A1:M2 untuk judul tanggal. Jika tanggal tidak terbaca, tampilkan sebagai teks.
        ws.merge_cells('A1:M2')
        c = ws['A1']
        dd = title_to_date(date_title)
        c.value = dd if dd else date_title
        c.font = Font(name='Lexend', sz=60, b=True, i=True, color='FF171616')
        c.fill = putih
        c.alignment = Alignment(horizontal='center', vertical='center')
        c.number_format = '[$-421]d mmmm yyyy' if dd else '@'
        for row in ws['A1:M2']:
            for cc in row:
                cc.border = BORDER_TEBAL
                cc.fill = putih

        # Tulis header pada baris 3.
        for j, h in enumerate(HEAD, 1):
            c = ws.cell(3, j, h)
            gaya_header(c)
            if j == 7:  # Kolom G (Waktu Pemesanan) menggunakan Arial tebal.
                c.font = Font(name='Arial', b=True)
            c.number_format = HFM[j - 1]

        # Data transaksi dimulai dari baris 4. Nilai None menjadi pemisah antar transaksi.
        r = 4
        for row in rows:
            if row is not None:
                for j, v in enumerate(row, 1):
                    c = ws.cell(r, j, v)
                    c.font = Font(name='Arial', b=True)
                    c.fill = putih
                    c.border = BORDER_TIPIS
                    c.number_format = fm[j - 1]
                    c.alignment = Alignment(horizontal=hz[j - 1], vertical='bottom')
            r += 1

        # Tabel REJECT berada di kolom O-Q, mulai dari judul pada baris 3.
        ws.merge_cells('O3:Q3')
        for j, h in zip((15, 16, 17), ('REJECT', None, None)):
            gaya_header(ws.cell(3, j, h))
        for j, h in zip((15, 16, 17), ('NAMA MENU', 'JUMLAH', 'CATATAN')):
            gaya_header(ws.cell(4, j, h))
        for n, (m, q, cat) in enumerate(rej):
            for j, v, h in zip((15, 16, 17), (m, q, cat), ('left', 'center', 'left')):
                c = ws.cell(5 + n, j, v)
                c.font = Font(name='Arial', b=True)
                c.fill = putih
                c.border = BORDER_TIPIS
                c.alignment = Alignment(horizontal=h, vertical='bottom')

    wb.save(out_path)


# =============================================================================
# PROGRAM UTAMA
# =============================================================================
def main(raw, out):
    """Proses file RAW, simpan hasil CLEAN dan log ke folder Output."""
    output_dir = os.path.join(HERE, 'Output')
    os.makedirs(output_dir, exist_ok=True)

    # Gunakan nama file dari argumen, tetapi simpan selalu di folder output.
    out = os.path.join(output_dir, os.path.basename(out))

    log = []
    NAME_COUNT.clear()
    res = build_file(raw, log)

    # Nama pegawai yang penulisannya mirip tetapi belum disatukan -> untuk dicek manual.
    for a, ca, b, cb, rasio in nama_mirip(NAME_COUNT):
        log.append(dict(
            sheet='-', id='NAMA', row=None, name=f'{a} ~ {b}', bill=None, room='', menu='',
            total=None, prio='RENDAH', code='NAMA_MIRIP',
            det=f'{a} ({ca}x) mirip {b} ({cb}x), kemiripan {rasio:.0%} '
                f'-> jika orang yang sama, tambahkan ke NAME_ALIAS'))

    write_file([(r[0], r[1], r[2], r[3]) for r in res], out)

    lp = os.path.splitext(out)[0] + '_LOG.xlsx'
    write_log(log, lp)

    n = len(set((e['sheet'], e['id']) for e in log if e['id'] not in ('-', 'REJECT', 'NAMA')))
    print(f'Hasil: {out}\nLog koreksi: {lp}  ({len(log)} catatan, {n} transaksi perlu dicek)')
    if WARN:
        print('Peringatan menu tidak dikenal:', sorted(WARN), file=sys.stderr)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    main(args[0], args[1])
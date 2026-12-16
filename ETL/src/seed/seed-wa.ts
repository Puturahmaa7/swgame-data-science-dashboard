// prisma/seed-wa.ts
// Seed data dummy WaMessage, OrderDraft, dan AiLog dari CSV.
// Taruh CSV di prisma/seed-data/ lalu jalankan: npx tsx prisma/seed-wa.ts

import { readFileSync } from "node:fs";
import { join } from "node:path";
import { parse } from "csv-parse/sync";
import { Prisma, PrismaClient } from "@prisma/client";

const prisma = new PrismaClient();
const DATA_DIR = join(__dirname, "");

type Row = Record<string, string>;

function readCsv(file: string): Row[] {
  return parse(readFileSync(join(DATA_DIR, file), "utf8"), {
    columns: true,
    skip_empty_lines: true,
    bom: true,
  });
}

// CSV tidak punya NULL: sel kosong = string kosong.
const str = (v: string) => (v === "" ? null : v);
const int = (v: string) => (v === "" ? null : Number(v));

// "2026-12-05 22:58:21.343" -> Date, dibaca sebagai UTC (apa adanya).
const date = (v: string) => new Date(v.replace(" ", "T") + "Z");
const dateOrNull = (v: string) => (v === "" ? null : date(v));

const json = (v: string) => (v === "" ? Prisma.DbNull : JSON.parse(v));

async function resetSequence(table: string) {
  await prisma.$executeRawUnsafe(
    `SELECT setval(pg_get_serial_sequence('"${table}"', 'id'),
            COALESCE((SELECT MAX(id) FROM "${table}"), 1))`,
  );
}

async function main() {
  const waMessages = readCsv("WaMessage.csv");
  const orderDrafts = readCsv("OrderDraft.csv");
  const aiLogs = readCsv("AiLog.csv");

  // 1. Branch (FK). Hanya dibuat kalau belum ada.
  const branchIds = new Set(
    [...waMessages, ...orderDrafts, ...aiLogs].map((r) => Number(r.branchId)),
  );
  for (const id of branchIds) {
    await prisma.branch.upsert({
      where: { id },
      update: {},
      create: { id, code: `CABANG-${id}`, name: `Cabang ${id} (dummy)` },
    });
  }

  // 2. WaMessage (harus duluan karena OrderDraft.messageId merujuk ke sini)
  const wa = await prisma.waMessage.createMany({
    skipDuplicates: true,
    data: waMessages.map((r) => ({
      id: Number(r.id),
      branchId: Number(r.branchId),
      waNumber: r.waNumber,
      waMessageId: str(r.waMessageId),
      text: r.text,
      intent: r.intent as any, // ORDER | QUESTION | COMPLAINT | OTHER
      aiStatus: r.aiStatus,
      reply: str(r.reply),
      resolvedAt: dateOrNull(r.resolvedAt),
      resolvedNote: str(r.resolvedNote),
      createdAt: date(r.createdAt),
      updatedAt: date(r.updatedAt),
    })),
  });

  // 3. OrderDraft
  const od = await prisma.orderDraft.createMany({
    skipDuplicates: true,
    data: orderDrafts.map((r) => ({
      id: Number(r.id),
      branchId: Number(r.branchId),
      waNumber: r.waNumber,
      waMessageId: str(r.waMessageId),
      rawText: r.rawText,
      parsedJson: json(r.parsedJson),
      reply: str(r.reply),
      aiStatus: r.aiStatus,
      status: r.status as any, // PENDING | CONFIRMED | REJECTED
      saleId: int(r.saleId), // di dummy ini semuanya kosong
      messageId: int(r.messageId),
      createdAt: date(r.createdAt),
      updatedAt: date(r.updatedAt),
    })),
  });

  // 4. AiLog
  const ai = await prisma.aiLog.createMany({
    skipDuplicates: true,
    data: aiLogs.map((r) => ({
      id: Number(r.id),
      branchId: int(r.branchId),
      kind: r.kind,
      input: json(r.input),
      output: json(r.output),
      createdAt: date(r.createdAt),
    })),
  });

  // 5. Karena id dimasukkan manual, geser sequence autoincrement
  //    supaya insert berikutnya tidak bentrok.
  for (const t of ["Branch", "WaMessage", "OrderDraft", "AiLog"]) {
    await resetSequence(t);
  }

  console.log(
    `WaMessage: ${wa.count}/${waMessages.length}, ` +
      `OrderDraft: ${od.count}/${orderDrafts.length}, ` +
      `AiLog: ${ai.count}/${aiLogs.length}`,
  );
}

main()
  .catch((e) => {
    console.error(e);
    process.exit(1);
  })
  .finally(() => prisma.$disconnect());

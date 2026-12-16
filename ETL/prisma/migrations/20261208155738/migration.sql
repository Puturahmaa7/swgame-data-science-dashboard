-- CreateEnum
CREATE TYPE "PaymentMethod" AS ENUM ('CASH', 'QRIS');

-- CreateEnum
CREATE TYPE "Role" AS ENUM ('KASIR', 'OWNER');

-- CreateEnum
CREATE TYPE "BaseUnit" AS ENUM ('GRAM', 'ML', 'PCS');

-- CreateEnum
CREATE TYPE "MovementType" AS ENUM ('INITIAL', 'STOCK_IN', 'SALE', 'REJECT', 'ADJUSTMENT');

-- CreateEnum
CREATE TYPE "Room" AS ENUM ('REG', 'REG PS5', 'VIP', 'VVIP', 'VVIP+', 'LOBBY', 'PEGAWAI');

-- CreateEnum
CREATE TYPE "SaleStatus" AS ENUM ('LUNAS', 'BELUM_LUNAS', 'BON_PEGAWAI', 'FREE_OWNER', 'FREE');

-- CreateEnum
CREATE TYPE "RejectReason" AS ENUM ('RUSAK', 'BUSUK', 'KADALUARSA', 'LAINNYA');

-- CreateEnum
CREATE TYPE "SaleSource" AS ENUM ('KASIR', 'WHATSAPP');

-- CreateEnum
CREATE TYPE "DraftStatus" AS ENUM ('PENDING', 'CONFIRMED', 'REJECTED');

-- CreateEnum
CREATE TYPE "MessageIntent" AS ENUM ('ORDER', 'QUESTION', 'COMPLAINT', 'OTHER');

-- CreateEnum
CREATE TYPE "ImportStatus" AS ENUM ('PROCESSING', 'COMPLETED', 'FAILED', 'PARTIAL');

-- CreateEnum
CREATE TYPE "ImportEntity" AS ENUM ('SALE', 'SALE_ITEM', 'STOCK_IN', 'STOCK_IN_ITEM', 'STOCK_REJECT', 'STOCK_MOVEMENT', 'STOCK_OPNAME', 'STOCK_OPNAME_ITEM');

-- CreateTable
CREATE TABLE "Branch" (
    "id" SERIAL NOT NULL,
    "code" TEXT NOT NULL,
    "name" TEXT NOT NULL,
    "address" TEXT,
    "phone" TEXT,
    "isActive" BOOLEAN NOT NULL DEFAULT true,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Branch_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "User" (
    "id" SERIAL NOT NULL,
    "username" TEXT NOT NULL,
    "name" TEXT NOT NULL,
    "passwordHash" TEXT NOT NULL,
    "role" "Role" NOT NULL,
    "isActive" BOOLEAN NOT NULL DEFAULT true,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "User_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "UserBranch" (
    "id" SERIAL NOT NULL,
    "userId" INTEGER NOT NULL,
    "branchId" INTEGER NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "UserBranch_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Ingredient" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "name" TEXT NOT NULL,
    "baseUnit" "BaseUnit" NOT NULL,
    "currentStock" DECIMAL(18,3) NOT NULL DEFAULT 0,
    "minStock" DECIMAL(18,3) NOT NULL DEFAULT 0,
    "aliases" TEXT[] DEFAULT ARRAY[]::TEXT[],
    "isActive" BOOLEAN NOT NULL DEFAULT true,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Ingredient_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Menu" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "name" TEXT NOT NULL,
    "description" TEXT,
    "price" INTEGER NOT NULL,
    "category" TEXT NOT NULL DEFAULT 'Makanan',
    "aliases" TEXT[] DEFAULT ARRAY[]::TEXT[],
    "isActive" BOOLEAN NOT NULL DEFAULT true,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Menu_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "RecipeItem" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "menuId" INTEGER NOT NULL,
    "ingredientId" INTEGER NOT NULL,
    "qty" DECIMAL(18,3) NOT NULL,

    CONSTRAINT "RecipeItem_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Sale" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "source" "SaleSource" NOT NULL DEFAULT 'KASIR',
    "customerName" TEXT,
    "status" "SaleStatus",
    "paidAmount" INTEGER NOT NULL DEFAULT 0,
    "paymentMethod" "PaymentMethod",
    "room" "Room",
    "billingNo" INTEGER,
    "note" TEXT,
    "businessDate" DATE NOT NULL,
    "orderedAt" TIMESTAMP(3) NOT NULL,
    "total" INTEGER NOT NULL,
    "createdById" INTEGER NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Sale_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "SaleItem" (
    "id" SERIAL NOT NULL,
    "saleId" INTEGER NOT NULL,
    "menuId" INTEGER NOT NULL,
    "qty" DECIMAL(18,3) NOT NULL,
    "unitPrice" DECIMAL(18,2) NOT NULL,
    "lineTotal" INTEGER NOT NULL,

    CONSTRAINT "SaleItem_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "StockIn" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "supplier" TEXT,
    "note" TEXT,
    "date" DATE NOT NULL,
    "createdById" INTEGER NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "StockIn_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "StockInItem" (
    "id" SERIAL NOT NULL,
    "stockInId" INTEGER NOT NULL,
    "ingredientId" INTEGER NOT NULL,
    "qty" DECIMAL(18,3) NOT NULL,
    "unitCost" INTEGER,

    CONSTRAINT "StockInItem_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "StockReject" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "ingredientId" INTEGER NOT NULL,
    "qty" DECIMAL(18,3) NOT NULL,
    "menuId" INTEGER,
    "menuQty" DECIMAL(18,3),
    "reason" "RejectReason" NOT NULL,
    "note" TEXT,
    "date" DATE NOT NULL,
    "createdById" INTEGER NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "StockReject_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "StockMovement" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "ingredientId" INTEGER NOT NULL,
    "type" "MovementType" NOT NULL,
    "qty" DECIMAL(18,3) NOT NULL,
    "saleItemId" INTEGER,
    "stockInItemId" INTEGER,
    "stockRejectId" INTEGER,
    "sourceKey" TEXT,
    "note" TEXT,
    "createdById" INTEGER,
    "occurredAt" TIMESTAMP(3) NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "StockMovement_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "StockOpname" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "opnameDate" DATE NOT NULL,
    "periodStart" DATE NOT NULL,
    "periodEnd" DATE NOT NULL,
    "staffName" TEXT,
    "note" TEXT,
    "analysisSource" TEXT NOT NULL DEFAULT 'IMPORT',
    "createdById" INTEGER NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "StockOpname_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "StockOpnameItem" (
    "id" SERIAL NOT NULL,
    "opnameId" INTEGER NOT NULL,
    "ingredientId" INTEGER NOT NULL,
    "grossQty" DECIMAL(18,3) NOT NULL,
    "usedQty" DECIMAL(18,3) NOT NULL,
    "systemQty" DECIMAL(18,3) NOT NULL,
    "physicalQty" DECIMAL(18,3) NOT NULL,
    "diff" DECIMAL(18,3) NOT NULL,
    "isAnomaly" BOOLEAN NOT NULL DEFAULT false,
    "explanation" TEXT,
    "adjustedAt" TIMESTAMP(3),

    CONSTRAINT "StockOpnameItem_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "OrderDraft" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "waNumber" TEXT NOT NULL,
    "waMessageId" TEXT,
    "rawText" TEXT NOT NULL,
    "parsedJson" JSONB,
    "reply" TEXT,
    "aiStatus" TEXT NOT NULL DEFAULT 'OK',
    "status" "DraftStatus" NOT NULL DEFAULT 'PENDING',
    "saleId" INTEGER,
    "messageId" INTEGER,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "OrderDraft_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "WaMessage" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "waNumber" TEXT NOT NULL,
    "waMessageId" TEXT,
    "text" TEXT NOT NULL,
    "intent" "MessageIntent" NOT NULL,
    "aiStatus" TEXT NOT NULL DEFAULT 'OK',
    "reply" TEXT,
    "resolvedAt" TIMESTAMP(3),
    "resolvedNote" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "WaMessage_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "ImportBatch" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "fileName" TEXT NOT NULL,
    "fileHash" TEXT NOT NULL,
    "status" "ImportStatus" NOT NULL DEFAULT 'PROCESSING',
    "startedAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "completedAt" TIMESTAMP(3),
    "errorMessage" TEXT,

    CONSTRAINT "ImportBatch_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "ImportRecord" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER NOT NULL,
    "batchId" INTEGER NOT NULL,
    "entityType" "ImportEntity" NOT NULL,
    "sourceKey" TEXT NOT NULL,
    "sheetName" TEXT NOT NULL,
    "rowNumber" INTEGER,
    "rowHash" TEXT NOT NULL,
    "entityId" INTEGER NOT NULL,
    "importedAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "ImportRecord_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "AiLog" (
    "id" SERIAL NOT NULL,
    "branchId" INTEGER,
    "kind" TEXT NOT NULL,
    "input" JSONB,
    "output" JSONB,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "AiLog_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE UNIQUE INDEX "Branch_code_key" ON "Branch"("code");

-- CreateIndex
CREATE INDEX "Branch_isActive_idx" ON "Branch"("isActive");

-- CreateIndex
CREATE UNIQUE INDEX "User_username_key" ON "User"("username");

-- CreateIndex
CREATE INDEX "UserBranch_branchId_idx" ON "UserBranch"("branchId");

-- CreateIndex
CREATE UNIQUE INDEX "UserBranch_userId_branchId_key" ON "UserBranch"("userId", "branchId");

-- CreateIndex
CREATE INDEX "Ingredient_branchId_isActive_idx" ON "Ingredient"("branchId", "isActive");

-- CreateIndex
CREATE UNIQUE INDEX "Ingredient_branchId_name_key" ON "Ingredient"("branchId", "name");

-- CreateIndex
CREATE UNIQUE INDEX "Ingredient_branchId_id_key" ON "Ingredient"("branchId", "id");

-- CreateIndex
CREATE INDEX "Menu_branchId_isActive_idx" ON "Menu"("branchId", "isActive");

-- CreateIndex
CREATE UNIQUE INDEX "Menu_branchId_name_key" ON "Menu"("branchId", "name");

-- CreateIndex
CREATE UNIQUE INDEX "Menu_branchId_id_key" ON "Menu"("branchId", "id");

-- CreateIndex
CREATE INDEX "RecipeItem_branchId_idx" ON "RecipeItem"("branchId");

-- CreateIndex
CREATE INDEX "RecipeItem_ingredientId_idx" ON "RecipeItem"("ingredientId");

-- CreateIndex
CREATE UNIQUE INDEX "RecipeItem_menuId_ingredientId_key" ON "RecipeItem"("menuId", "ingredientId");

-- CreateIndex
CREATE INDEX "Sale_branchId_businessDate_idx" ON "Sale"("branchId", "businessDate");

-- CreateIndex
CREATE INDEX "Sale_branchId_orderedAt_idx" ON "Sale"("branchId", "orderedAt");

-- CreateIndex
CREATE INDEX "Sale_branchId_status_businessDate_idx" ON "Sale"("branchId", "status", "businessDate");

-- CreateIndex
CREATE INDEX "SaleItem_saleId_idx" ON "SaleItem"("saleId");

-- CreateIndex
CREATE INDEX "SaleItem_menuId_idx" ON "SaleItem"("menuId");

-- CreateIndex
CREATE INDEX "StockIn_branchId_date_idx" ON "StockIn"("branchId", "date");

-- CreateIndex
CREATE INDEX "StockInItem_stockInId_idx" ON "StockInItem"("stockInId");

-- CreateIndex
CREATE INDEX "StockInItem_ingredientId_idx" ON "StockInItem"("ingredientId");

-- CreateIndex
CREATE INDEX "StockReject_branchId_date_idx" ON "StockReject"("branchId", "date");

-- CreateIndex
CREATE INDEX "StockReject_branchId_ingredientId_idx" ON "StockReject"("branchId", "ingredientId");

-- CreateIndex
CREATE INDEX "StockReject_branchId_menuId_idx" ON "StockReject"("branchId", "menuId");

-- CreateIndex
CREATE UNIQUE INDEX "StockMovement_stockInItemId_key" ON "StockMovement"("stockInItemId");

-- CreateIndex
CREATE UNIQUE INDEX "StockMovement_stockRejectId_key" ON "StockMovement"("stockRejectId");

-- CreateIndex
CREATE INDEX "StockMovement_branchId_ingredientId_occurredAt_idx" ON "StockMovement"("branchId", "ingredientId", "occurredAt");

-- CreateIndex
CREATE INDEX "StockMovement_branchId_type_occurredAt_idx" ON "StockMovement"("branchId", "type", "occurredAt");

-- CreateIndex
CREATE INDEX "StockMovement_saleItemId_idx" ON "StockMovement"("saleItemId");

-- CreateIndex
CREATE UNIQUE INDEX "StockMovement_branchId_sourceKey_key" ON "StockMovement"("branchId", "sourceKey");

-- CreateIndex
CREATE INDEX "StockOpname_branchId_opnameDate_idx" ON "StockOpname"("branchId", "opnameDate");

-- CreateIndex
CREATE INDEX "StockOpname_branchId_periodStart_periodEnd_idx" ON "StockOpname"("branchId", "periodStart", "periodEnd");

-- CreateIndex
CREATE INDEX "StockOpnameItem_ingredientId_idx" ON "StockOpnameItem"("ingredientId");

-- CreateIndex
CREATE UNIQUE INDEX "StockOpnameItem_opnameId_ingredientId_key" ON "StockOpnameItem"("opnameId", "ingredientId");

-- CreateIndex
CREATE UNIQUE INDEX "OrderDraft_waMessageId_key" ON "OrderDraft"("waMessageId");

-- CreateIndex
CREATE UNIQUE INDEX "OrderDraft_saleId_key" ON "OrderDraft"("saleId");

-- CreateIndex
CREATE UNIQUE INDEX "OrderDraft_messageId_key" ON "OrderDraft"("messageId");

-- CreateIndex
CREATE INDEX "OrderDraft_branchId_status_createdAt_idx" ON "OrderDraft"("branchId", "status", "createdAt");

-- CreateIndex
CREATE UNIQUE INDEX "WaMessage_waMessageId_key" ON "WaMessage"("waMessageId");

-- CreateIndex
CREATE INDEX "WaMessage_branchId_intent_createdAt_idx" ON "WaMessage"("branchId", "intent", "createdAt");

-- CreateIndex
CREATE INDEX "ImportBatch_branchId_status_startedAt_idx" ON "ImportBatch"("branchId", "status", "startedAt");

-- CreateIndex
CREATE UNIQUE INDEX "ImportBatch_branchId_fileHash_key" ON "ImportBatch"("branchId", "fileHash");

-- CreateIndex
CREATE INDEX "ImportRecord_branchId_entityType_entityId_idx" ON "ImportRecord"("branchId", "entityType", "entityId");

-- CreateIndex
CREATE INDEX "ImportRecord_batchId_idx" ON "ImportRecord"("batchId");

-- CreateIndex
CREATE INDEX "ImportRecord_sheetName_rowNumber_idx" ON "ImportRecord"("sheetName", "rowNumber");

-- CreateIndex
CREATE UNIQUE INDEX "ImportRecord_branchId_sourceKey_key" ON "ImportRecord"("branchId", "sourceKey");

-- CreateIndex
CREATE INDEX "AiLog_branchId_kind_createdAt_idx" ON "AiLog"("branchId", "kind", "createdAt");

-- AddForeignKey
ALTER TABLE "UserBranch" ADD CONSTRAINT "UserBranch_userId_fkey" FOREIGN KEY ("userId") REFERENCES "User"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "UserBranch" ADD CONSTRAINT "UserBranch_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Ingredient" ADD CONSTRAINT "Ingredient_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Menu" ADD CONSTRAINT "Menu_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "RecipeItem" ADD CONSTRAINT "RecipeItem_branchId_menuId_fkey" FOREIGN KEY ("branchId", "menuId") REFERENCES "Menu"("branchId", "id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "RecipeItem" ADD CONSTRAINT "RecipeItem_branchId_ingredientId_fkey" FOREIGN KEY ("branchId", "ingredientId") REFERENCES "Ingredient"("branchId", "id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Sale" ADD CONSTRAINT "Sale_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Sale" ADD CONSTRAINT "Sale_createdById_fkey" FOREIGN KEY ("createdById") REFERENCES "User"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SaleItem" ADD CONSTRAINT "SaleItem_saleId_fkey" FOREIGN KEY ("saleId") REFERENCES "Sale"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SaleItem" ADD CONSTRAINT "SaleItem_menuId_fkey" FOREIGN KEY ("menuId") REFERENCES "Menu"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockIn" ADD CONSTRAINT "StockIn_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockIn" ADD CONSTRAINT "StockIn_createdById_fkey" FOREIGN KEY ("createdById") REFERENCES "User"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockInItem" ADD CONSTRAINT "StockInItem_stockInId_fkey" FOREIGN KEY ("stockInId") REFERENCES "StockIn"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockInItem" ADD CONSTRAINT "StockInItem_ingredientId_fkey" FOREIGN KEY ("ingredientId") REFERENCES "Ingredient"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockReject" ADD CONSTRAINT "StockReject_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockReject" ADD CONSTRAINT "StockReject_ingredientId_fkey" FOREIGN KEY ("ingredientId") REFERENCES "Ingredient"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockReject" ADD CONSTRAINT "StockReject_menuId_fkey" FOREIGN KEY ("menuId") REFERENCES "Menu"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockReject" ADD CONSTRAINT "StockReject_createdById_fkey" FOREIGN KEY ("createdById") REFERENCES "User"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockMovement" ADD CONSTRAINT "StockMovement_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockMovement" ADD CONSTRAINT "StockMovement_branchId_ingredientId_fkey" FOREIGN KEY ("branchId", "ingredientId") REFERENCES "Ingredient"("branchId", "id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockMovement" ADD CONSTRAINT "StockMovement_saleItemId_fkey" FOREIGN KEY ("saleItemId") REFERENCES "SaleItem"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockMovement" ADD CONSTRAINT "StockMovement_stockInItemId_fkey" FOREIGN KEY ("stockInItemId") REFERENCES "StockInItem"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockMovement" ADD CONSTRAINT "StockMovement_stockRejectId_fkey" FOREIGN KEY ("stockRejectId") REFERENCES "StockReject"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockMovement" ADD CONSTRAINT "StockMovement_createdById_fkey" FOREIGN KEY ("createdById") REFERENCES "User"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockOpname" ADD CONSTRAINT "StockOpname_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockOpname" ADD CONSTRAINT "StockOpname_createdById_fkey" FOREIGN KEY ("createdById") REFERENCES "User"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockOpnameItem" ADD CONSTRAINT "StockOpnameItem_opnameId_fkey" FOREIGN KEY ("opnameId") REFERENCES "StockOpname"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "StockOpnameItem" ADD CONSTRAINT "StockOpnameItem_ingredientId_fkey" FOREIGN KEY ("ingredientId") REFERENCES "Ingredient"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "OrderDraft" ADD CONSTRAINT "OrderDraft_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "OrderDraft" ADD CONSTRAINT "OrderDraft_saleId_fkey" FOREIGN KEY ("saleId") REFERENCES "Sale"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "OrderDraft" ADD CONSTRAINT "OrderDraft_messageId_fkey" FOREIGN KEY ("messageId") REFERENCES "WaMessage"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "WaMessage" ADD CONSTRAINT "WaMessage_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ImportBatch" ADD CONSTRAINT "ImportBatch_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ImportRecord" ADD CONSTRAINT "ImportRecord_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ImportRecord" ADD CONSTRAINT "ImportRecord_batchId_fkey" FOREIGN KEY ("batchId") REFERENCES "ImportBatch"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "AiLog" ADD CONSTRAINT "AiLog_branchId_fkey" FOREIGN KEY ("branchId") REFERENCES "Branch"("id") ON DELETE SET NULL ON UPDATE CASCADE;

/**
 * Gemini receipt parsing. Mirrors the TaxAssistant pattern:
 *   - @google/genai SDK, model gemini-2.5-flash
 *   - API key read from process.env.GEMINI_API_KEY (server-side ONLY)
 *   - image sent as an inlineData base64 part + a prompt
 *   - structured JSON out via responseSchema, validated with Zod
 *
 * This module is server-only. The key never leaves the server.
 */
import { GoogleGenAI, Type } from "@google/genai";
import { z } from "zod";
import { withRetry } from "./retry";

const MODEL = "gemini-2.5-flash"; // free tier; strong at document/vision extraction

export const ParsedItemSchema = z.object({
  name: z.string(),
  qty: z.number(),
  unit_price: z.number(),
});

export const ParsedReceiptSchema = z.object({
  merchant: z.string().nullable(),
  items: z.array(ParsedItemSchema),
  subtotal: z.number().nullable(),
  tax: z.number().nullable(),
  tip: z.number().nullable(),
  total: z.number().nullable(),
});

export type ParsedReceipt = z.infer<typeof ParsedReceiptSchema>;

/** Is a usable API key present? Used to render a graceful no-key state. */
export function hasApiKey(): boolean {
  return !!process.env.GEMINI_API_KEY;
}

let _ai: GoogleGenAI | null = null;
function ai() {
  if (_ai) return _ai;
  const apiKey = process.env.GEMINI_API_KEY;
  if (!apiKey) throw new Error("GEMINI_API_KEY is not set in environment");
  _ai = new GoogleGenAI({ apiKey });
  return _ai;
}

// Gemini's responseSchema is an OpenAPI subset; describe it directly.
const RESPONSE_SCHEMA = {
  type: Type.OBJECT,
  properties: {
    merchant: { type: Type.STRING, nullable: true },
    items: {
      type: Type.ARRAY,
      items: {
        type: Type.OBJECT,
        properties: {
          name: { type: Type.STRING },
          qty: { type: Type.NUMBER },
          unit_price: { type: Type.NUMBER },
        },
        required: ["name", "qty", "unit_price"],
      },
    },
    subtotal: { type: Type.NUMBER, nullable: true },
    tax: { type: Type.NUMBER, nullable: true },
    tip: { type: Type.NUMBER, nullable: true },
    total: { type: Type.NUMBER, nullable: true },
  },
  required: ["items"],
};

const INSTRUCTIONS = `You are a receipt parsing engine. You are given a photo or scan of a store/restaurant receipt.
Extract every purchasable LINE ITEM. For each line item return:
  - name: the product/dish name as printed (clean it up lightly, no leading quantity numbers)
  - qty: the quantity purchased (integer >= 1; default 1 if not shown)
  - unit_price: the price PER SINGLE unit (if the receipt shows a line total for qty>1, divide it by qty)

Rules:
  - Do NOT include subtotal, tax, tip, total, change, balance, payment, or discount lines as items.
  - Capture those separately in the subtotal/tax/tip/total fields when present (numbers only, no currency symbols).
  - If a value is not present on the receipt, use null for that field.
  - All money values are plain numbers (e.g. 12.99), no "$".
  - Return ONLY the structured JSON.`;

export async function parseReceiptImage(
  base64: string,
  mimeType: string
): Promise<ParsedReceipt> {
  const part = { inlineData: { mimeType, data: base64 } };
  const response = await withRetry(
    () =>
      ai().models.generateContent({
        model: MODEL,
        contents: [{ role: "user", parts: [part, { text: "Extract the line items from this receipt." }] }],
        config: {
          systemInstruction: INSTRUCTIONS,
          responseMimeType: "application/json",
          responseSchema: RESPONSE_SCHEMA as never,
          temperature: 0,
        },
      }),
    { timeoutMs: 90_000 }
  );
  const text = response.text;
  if (!text) throw new Error("Gemini returned no text");
  let json: unknown;
  try {
    json = JSON.parse(text);
  } catch {
    throw new Error(`Gemini returned non-JSON: ${text.slice(0, 200)}`);
  }
  const parsed = ParsedReceiptSchema.parse(json);
  // Normalize: clamp negatives, ensure qty integer >= 1.
  parsed.items = parsed.items
    .filter((it) => it.name && it.name.trim().length > 0)
    .map((it) => ({
      name: it.name.trim(),
      qty: Math.max(1, Math.round(it.qty || 1)),
      unit_price: Math.max(0, Number(it.unit_price) || 0),
    }));
  return parsed;
}

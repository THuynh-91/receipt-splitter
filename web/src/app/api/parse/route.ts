import { NextRequest, NextResponse } from "next/server";
import { parseReceiptImage, hasApiKey } from "@/lib/gemini";

export const maxDuration = 120; // vision extraction can be slow
export const runtime = "nodejs";

const MAX_BYTES = 12 * 1024 * 1024; // 12 MB
const ALLOWED = ["image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"];

export async function POST(req: NextRequest) {
  if (!hasApiKey()) {
    return NextResponse.json(
      {
        error:
          "No Gemini API key configured. Set GEMINI_API_KEY in the server environment (.env.local) and restart.",
        code: "NO_KEY",
      },
      { status: 503 }
    );
  }

  let form: FormData;
  try {
    form = await req.formData();
  } catch {
    return NextResponse.json({ error: "Expected multipart/form-data with a 'file' field." }, { status: 400 });
  }

  const file = form.get("file");
  if (!(file instanceof File)) {
    return NextResponse.json({ error: "No image uploaded." }, { status: 400 });
  }
  const mime = file.type || "image/jpeg";
  if (!ALLOWED.includes(mime)) {
    return NextResponse.json(
      { error: `Unsupported image type "${mime}". Use JPEG, PNG, or WebP.` },
      { status: 400 }
    );
  }
  const bytes = await file.arrayBuffer();
  if (bytes.byteLength > MAX_BYTES) {
    return NextResponse.json({ error: "Image too large (max 12 MB)." }, { status: 413 });
  }

  const base64 = Buffer.from(bytes).toString("base64");
  try {
    const receipt = await parseReceiptImage(base64, mime);
    if (!receipt.items.length) {
      return NextResponse.json(
        { error: "Gemini could not find any line items on that image. Try a clearer photo." },
        { status: 422 }
      );
    }
    return NextResponse.json({ receipt });
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    // Don't leak internals; surface a readable message.
    return NextResponse.json({ error: `Parsing failed: ${msg}` }, { status: 500 });
  }
}

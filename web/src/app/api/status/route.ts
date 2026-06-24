import { NextResponse } from "next/server";
import { hasApiKey } from "@/lib/gemini";

export const runtime = "nodejs";

export async function GET() {
  return NextResponse.json({ hasKey: hasApiKey() });
}

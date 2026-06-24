"use client";
import React, { useCallback, useRef, useState } from "react";
import { Button } from "./ui";

export default function Uploader({
  onParsed,
  hasKey,
}: {
  onParsed: (receipt: ParsedReceiptResponse, previewUrl: string) => void;
  hasKey: boolean | null;
}) {
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const upload = useCallback(
    async (file: File) => {
      setError(null);
      const previewUrl = URL.createObjectURL(file);
      setPreview(previewUrl);
      setLoading(true);
      try {
        const fd = new FormData();
        fd.append("file", file);
        const res = await fetch("/api/parse", { method: "POST", body: fd });
        const data = await res.json();
        if (!res.ok) {
          setError(data.error || "Parsing failed.");
          return;
        }
        onParsed(data.receipt, previewUrl);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Network error.");
      } finally {
        setLoading(false);
      }
    },
    [onParsed]
  );

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) upload(file);
  };

  return (
    <div>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
        className={`group relative flex min-h-[220px] cursor-pointer flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed p-8 text-center transition ${
          dragging
            ? "border-teal-400 bg-teal-400/10"
            : "border-white/15 bg-white/[0.02] hover:border-teal-400/50 hover:bg-white/[0.04]"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) upload(f);
          }}
        />
        {loading ? (
          <>
            <Spinner />
            <p className="text-sm font-medium text-teal-200">
              Reading your receipt with Gemini…
            </p>
            <p className="text-xs text-slate-400">This usually takes a few seconds.</p>
          </>
        ) : preview && !error ? (
          <img
            src={preview}
            alt="Receipt preview"
            className="max-h-40 rounded-lg object-contain opacity-80"
          />
        ) : (
          <>
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-teal-500/15 text-teal-300 ring-1 ring-teal-400/30">
              <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                <polyline points="17 8 12 3 7 8" />
                <line x1="12" y1="3" x2="12" y2="15" />
              </svg>
            </div>
            <p className="text-base font-semibold text-white">
              Drop a receipt photo, or click to browse
            </p>
            <p className="text-sm text-slate-400">
              JPEG, PNG, or WebP · Gemini reads the line items automatically
            </p>
          </>
        )}
      </div>

      {hasKey === false && (
        <div className="mt-4 rounded-xl border border-amber-400/30 bg-amber-400/10 p-4 text-sm text-amber-200">
          <strong className="font-semibold">Gemini key not configured.</strong> Set{" "}
          <code className="rounded bg-black/30 px-1.5 py-0.5">GEMINI_API_KEY</code> in the
          server environment and restart to enable AI parsing.
        </div>
      )}

      {error && (
        <div className="mt-4 rounded-xl border border-rose-400/30 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}
    </div>
  );
}

function Spinner() {
  return (
    <svg className="h-8 w-8 animate-spin text-teal-300" viewBox="0 0 24 24" fill="none">
      <circle className="opacity-20" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-90" fill="currentColor" d="M4 12a8 8 0 0 1 8-8V0C5.4 0 0 5.4 0 12h4z" />
    </svg>
  );
}

export interface ParsedReceiptResponse {
  merchant: string | null;
  items: { name: string; qty: number; unit_price: number }[];
  subtotal: number | null;
  tax: number | null;
  tip: number | null;
  total: number | null;
}

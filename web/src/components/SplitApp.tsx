"use client";
import React, { useEffect, useMemo, useState } from "react";
import { computeSplit, type LineItem, type Person } from "@/lib/split";
import Uploader, { type ParsedReceiptResponse } from "./Uploader";
import { Button, Card, SectionTitle, money } from "./ui";

let idc = 0;
const uid = (p: string) => `${p}_${++idc}_${Math.random().toString(36).slice(2, 7)}`;

const PALETTE = ["#2dd4bf", "#818cf8", "#f472b6", "#fbbf24", "#34d399", "#60a5fa", "#f87171", "#a78bfa"];

export default function SplitApp() {
  const [hasKey, setHasKey] = useState<boolean | null>(null);
  const [merchant, setMerchant] = useState<string | null>(null);
  const [items, setItems] = useState<LineItem[]>([]);
  const [people, setPeople] = useState<Person[]>([]);
  const [taxAmount, setTaxAmount] = useState(0);
  const [tipAmount, setTipAmount] = useState(0);
  const [parsed, setParsed] = useState(false);

  useEffect(() => {
    fetch("/api/status")
      .then((r) => r.json())
      .then((d) => setHasKey(!!d.hasKey))
      .catch(() => setHasKey(null));
  }, []);

  const onParsed = (r: ParsedReceiptResponse) => {
    setMerchant(r.merchant);
    setItems(
      r.items.map((it) => ({
        id: uid("item"),
        name: it.name,
        qty: it.qty,
        unitPrice: it.unit_price,
        assignedTo: null,
      }))
    );
    setTaxAmount(r.tax ?? 0);
    setTipAmount(r.tip ?? 0);
    if (people.length === 0) {
      setPeople([
        { id: uid("p"), name: "Person 1" },
        { id: uid("p"), name: "Person 2" },
      ]);
    }
    setParsed(true);
  };

  const result = useMemo(
    () => computeSplit({ items, people, taxAmount, tipAmount }),
    [items, people, taxAmount, tipAmount]
  );

  const colorOf = (id: string | "shared" | null) => {
    if (id === "shared") return "#94a3b8";
    const idx = people.findIndex((p) => p.id === id);
    return idx >= 0 ? PALETTE[idx % PALETTE.length] : "#475569";
  };

  // ---- item editing ----
  const updateItem = (id: string, patch: Partial<LineItem>) =>
    setItems((xs) => xs.map((it) => (it.id === id ? { ...it, ...patch } : it)));
  const removeItem = (id: string) => setItems((xs) => xs.filter((it) => it.id !== id));
  const addItem = () =>
    setItems((xs) => [...xs, { id: uid("item"), name: "New item", qty: 1, unitPrice: 0, assignedTo: null }]);

  // ---- people editing ----
  const addPerson = () => setPeople((ps) => [...ps, { id: uid("p"), name: `Person ${ps.length + 1}` }]);
  const renamePerson = (id: string, name: string) =>
    setPeople((ps) => ps.map((p) => (p.id === id ? { ...p, name } : p)));
  const removePerson = (id: string) => {
    setPeople((ps) => ps.filter((p) => p.id !== id));
    setItems((xs) => xs.map((it) => (it.assignedTo === id ? { ...it, assignedTo: null } : it)));
  };

  const reset = () => {
    setItems([]);
    setMerchant(null);
    setParsed(false);
    setTaxAmount(0);
    setTipAmount(0);
  };

  const unassignedCount = items.filter((it) => it.assignedTo === null).length;

  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:py-14">
      <header className="mb-10 flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-teal-400 to-indigo-500 text-slate-950 shadow-lg shadow-teal-500/20">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1Z" />
                <path d="M8 7h8M8 11h8M8 15h5" />
              </svg>
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-white">Receipt Splitter</h1>
              <p className="text-sm text-slate-400">
                Upload a photo · AI reads the items · split it fairly
              </p>
            </div>
          </div>
        </div>
        {parsed && (
          <Button variant="ghost" onClick={reset}>
            ↺ New receipt
          </Button>
        )}
      </header>

      {!parsed ? (
        <Card>
          <SectionTitle step={1} title="Upload your receipt" subtitle="Gemini will extract the line items for you." />
          <Uploader onParsed={onParsed} hasKey={hasKey} />
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-5">
          {/* Left: items + people */}
          <div className="space-y-6 lg:col-span-3">
            <Card>
              <SectionTitle
                step={2}
                title="Items"
                subtitle={merchant ? `Extracted from ${merchant} · edit if needed` : "Edit anything Gemini got wrong"}
              />
              <ItemsTable
                items={items}
                people={people}
                colorOf={colorOf}
                onUpdate={updateItem}
                onRemove={removeItem}
              />
              <Button variant="ghost" className="mt-4" onClick={addItem}>
                + Add item
              </Button>
            </Card>

            <Card>
              <SectionTitle step={3} title="People" subtitle="Add everyone splitting the bill." />
              <div className="flex flex-wrap gap-2">
                {people.map((p, i) => (
                  <div
                    key={p.id}
                    className="flex items-center gap-2 rounded-xl bg-white/5 px-3 py-2 ring-1 ring-white/10"
                  >
                    <span className="h-3 w-3 rounded-full" style={{ background: PALETTE[i % PALETTE.length] }} />
                    <input
                      value={p.name}
                      onChange={(e) => renamePerson(p.id, e.target.value)}
                      className="w-28 bg-transparent text-sm text-white outline-none"
                    />
                    {people.length > 1 && (
                      <button
                        onClick={() => removePerson(p.id)}
                        className="text-slate-500 transition hover:text-rose-400"
                        aria-label={`Remove ${p.name}`}
                      >
                        ✕
                      </button>
                    )}
                  </div>
                ))}
                <Button variant="ghost" onClick={addPerson}>
                  + Add person
                </Button>
              </div>
              <p className="mt-3 text-xs text-slate-500">
                Tip: use the dropdown on each item to assign it, or pick{" "}
                <span className="text-slate-300">Shared</span> to split equally.
              </p>
            </Card>

            <Card>
              <SectionTitle step={4} title="Tax & tip" subtitle="Split proportionally to each person's order." />
              <div className="grid grid-cols-2 gap-4">
                <MoneyInput label="Tax" value={taxAmount} onChange={setTaxAmount} />
                <MoneyInput label="Tip" value={tipAmount} onChange={setTipAmount} />
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                {[15, 18, 20].map((pct) => (
                  <button
                    key={pct}
                    onClick={() => setTipAmount(round2((result.itemsSubtotal * pct) / 100))}
                    className="rounded-lg bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-300 ring-1 ring-white/10 transition hover:bg-teal-500/15 hover:text-teal-200"
                  >
                    Tip {pct}%
                  </button>
                ))}
                <span className="self-center text-xs text-slate-500">
                  (of {money(result.itemsSubtotal)} items subtotal)
                </span>
              </div>
            </Card>
          </div>

          {/* Right: breakdown */}
          <div className="lg:col-span-2">
            <div className="sticky top-6 space-y-4">
              <Card className="bg-gradient-to-b from-teal-500/[0.07] to-transparent">
                <SectionTitle step={5} title="Per-person breakdown" />
                {unassignedCount > 0 && (
                  <div className="mb-4 rounded-lg border border-amber-400/30 bg-amber-400/10 px-3 py-2 text-xs text-amber-200">
                    {unassignedCount} item{unassignedCount > 1 ? "s" : ""} not assigned yet
                    {" "}({money(result.unassignedTotal)} excluded).
                  </div>
                )}
                <div className="space-y-3">
                  {result.people.map((pb, i) => (
                    <div key={pb.personId} className="rounded-xl bg-white/[0.03] p-4 ring-1 ring-white/10">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="h-3 w-3 rounded-full" style={{ background: PALETTE[i % PALETTE.length] }} />
                          <span className="font-semibold text-white">{pb.name}</span>
                        </div>
                        <span className="text-lg font-bold text-teal-300">{money(pb.total)}</span>
                      </div>
                      <dl className="mt-2 space-y-1 text-xs text-slate-400">
                        <Row label="Items" value={money(pb.subtotal)} />
                        <Row label="Tax" value={money(pb.tax)} />
                        <Row label="Tip" value={money(pb.tip)} />
                      </dl>
                    </div>
                  ))}
                </div>
                <div className="mt-4 flex items-center justify-between border-t border-white/10 pt-4">
                  <span className="text-sm font-medium text-slate-300">Grand total</span>
                  <span className="text-xl font-bold text-white">{money(result.grandTotal)}</span>
                </div>
                <p className="mt-2 text-[11px] text-slate-500">
                  Items {money(result.itemsSubtotal - result.unassignedTotal)} + Tax{" "}
                  {money(result.tax)} + Tip {money(result.tip)}
                </p>
              </Card>
            </div>
          </div>
        </div>
      )}

      <footer className="mt-12 text-center text-xs text-slate-600">
        Line items extracted on-device-by-proxy via Google Gemini · your image is sent to the
        server only to be parsed.
      </footer>
    </main>
  );
}

const round2 = (n: number) => Math.round((n + Number.EPSILON) * 100) / 100;

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between">
      <dt>{label}</dt>
      <dd className="text-slate-300">{value}</dd>
    </div>
  );
}

function MoneyInput({
  label,
  value,
  onChange,
}: {
  label: string;
  value: number;
  onChange: (n: number) => void;
}) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-xs font-medium text-slate-400">{label}</span>
      <div className="flex items-center rounded-xl bg-white/5 ring-1 ring-white/10 focus-within:ring-teal-400/60">
        <span className="pl-3 text-slate-500">$</span>
        <input
          type="number"
          min={0}
          step="0.01"
          value={Number.isFinite(value) ? value : 0}
          onChange={(e) => onChange(Math.max(0, parseFloat(e.target.value) || 0))}
          className="w-full bg-transparent px-2 py-2 text-sm text-white outline-none"
        />
      </div>
    </label>
  );
}

function ItemsTable({
  items,
  people,
  colorOf,
  onUpdate,
  onRemove,
}: {
  items: LineItem[];
  people: Person[];
  colorOf: (id: string | "shared" | null) => string;
  onUpdate: (id: string, patch: Partial<LineItem>) => void;
  onRemove: (id: string) => void;
}) {
  if (items.length === 0) {
    return <p className="text-sm text-slate-500">No items. Add one below.</p>;
  }
  return (
    <div className="overflow-hidden rounded-xl ring-1 ring-white/10">
      <table className="w-full text-sm">
        <thead>
          <tr className="bg-white/[0.03] text-left text-xs uppercase tracking-wide text-slate-500">
            <th className="px-3 py-2.5 font-medium">Item</th>
            <th className="w-16 px-2 py-2.5 font-medium">Qty</th>
            <th className="w-24 px-2 py-2.5 font-medium">Unit $</th>
            <th className="w-36 px-2 py-2.5 font-medium">Assign</th>
            <th className="w-8 px-2 py-2.5" />
          </tr>
        </thead>
        <tbody className="divide-y divide-white/5">
          {items.map((it) => (
            <tr key={it.id} className="group">
              <td className="px-3 py-1.5">
                <input
                  value={it.name}
                  onChange={(e) => onUpdate(it.id, { name: e.target.value })}
                  className="w-full rounded-md bg-transparent px-1.5 py-1 text-white outline-none focus:bg-white/5"
                />
              </td>
              <td className="px-2 py-1.5">
                <input
                  type="number"
                  min={1}
                  value={it.qty}
                  onChange={(e) => onUpdate(it.id, { qty: Math.max(1, parseInt(e.target.value) || 1) })}
                  className="w-full rounded-md bg-transparent px-1.5 py-1 text-white outline-none focus:bg-white/5"
                />
              </td>
              <td className="px-2 py-1.5">
                <input
                  type="number"
                  min={0}
                  step="0.01"
                  value={it.unitPrice}
                  onChange={(e) => onUpdate(it.id, { unitPrice: Math.max(0, parseFloat(e.target.value) || 0) })}
                  className="w-full rounded-md bg-transparent px-1.5 py-1 text-white outline-none focus:bg-white/5"
                />
              </td>
              <td className="px-2 py-1.5">
                <div
                  className="flex items-center gap-1.5 rounded-md ring-1 ring-white/10 focus-within:ring-teal-400/60"
                  style={{ borderLeft: `3px solid ${colorOf(it.assignedTo)}` }}
                >
                  <select
                    value={it.assignedTo ?? ""}
                    onChange={(e) =>
                      onUpdate(it.id, {
                        assignedTo: e.target.value === "" ? null : (e.target.value as LineItem["assignedTo"]),
                      })
                    }
                    className="w-full bg-transparent px-2 py-1.5 text-white outline-none [&>option]:bg-slate-800"
                  >
                    <option value="">Unassigned</option>
                    <option value="shared">Shared (all)</option>
                    {people.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </div>
              </td>
              <td className="px-2 py-1.5 text-center">
                <button
                  onClick={() => onRemove(it.id)}
                  className="text-slate-600 opacity-0 transition group-hover:opacity-100 hover:text-rose-400"
                  aria-label="Remove item"
                >
                  ✕
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

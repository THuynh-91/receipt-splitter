/**
 * Pure bill-splitting math. No React, no network — fully unit-testable.
 *
 * Model:
 *  - Each line item is assigned to exactly one person, OR marked "shared"
 *    (split equally among all people).
 *  - A person's subtotal = their assigned items + their equal share of every
 *    shared item.
 *  - Tax and tip are distributed PROPORTIONALLY to each person's subtotal
 *    (the fair way: someone who ordered more pays more tax/tip).
 *  - Rounding: per-person totals are rounded to cents; the largest remainder
 *    absorbs any penny drift so the parts always sum back to the grand total.
 */

export interface LineItem {
  id: string;
  name: string;
  qty: number;
  unitPrice: number;
  /** personId this item is assigned to, "shared", or null (unassigned). */
  assignedTo: string | "shared" | null;
}

export interface Person {
  id: string;
  name: string;
}

export interface PersonBreakdown {
  personId: string;
  name: string;
  items: { name: string; amount: number }[];
  itemsSubtotal: number;
  sharedSubtotal: number;
  subtotal: number;
  tax: number;
  tip: number;
  total: number;
}

export interface SplitResult {
  people: PersonBreakdown[];
  itemsSubtotal: number; // sum of all assigned + shared items
  unassignedTotal: number;
  tax: number;
  tip: number;
  grandTotal: number;
}

const round2 = (n: number) => Math.round((n + Number.EPSILON) * 100) / 100;
const lineTotal = (it: LineItem) => Math.max(0, it.qty) * Math.max(0, it.unitPrice);

export interface SplitInput {
  items: LineItem[];
  people: Person[];
  taxAmount: number; // absolute dollars
  tipAmount: number; // absolute dollars
}

export function computeSplit(input: SplitInput): SplitResult {
  const { items, people } = input;
  const taxAmount = Math.max(0, input.taxAmount || 0);
  const tipAmount = Math.max(0, input.tipAmount || 0);

  const personMap = new Map<string, PersonBreakdown>();
  for (const p of people) {
    personMap.set(p.id, {
      personId: p.id,
      name: p.name,
      items: [],
      itemsSubtotal: 0,
      sharedSubtotal: 0,
      subtotal: 0,
      tax: 0,
      tip: 0,
      total: 0,
    });
  }

  let itemsSubtotal = 0;
  let unassignedTotal = 0;
  const sharedItems: LineItem[] = [];

  for (const it of items) {
    const total = lineTotal(it);
    itemsSubtotal += total;
    if (it.assignedTo === "shared") {
      sharedItems.push(it);
    } else if (it.assignedTo && personMap.has(it.assignedTo)) {
      const pb = personMap.get(it.assignedTo)!;
      pb.items.push({ name: it.name, amount: total });
      pb.itemsSubtotal += total;
    } else {
      unassignedTotal += total;
    }
  }

  // Distribute shared items equally across all people.
  const n = people.length;
  if (n > 0) {
    for (const it of sharedItems) {
      const total = lineTotal(it);
      const share = total / n;
      for (const pb of personMap.values()) {
        pb.sharedSubtotal += share;
        pb.items.push({ name: `${it.name} (shared)`, amount: share });
      }
    }
  }

  // Raw subtotals.
  for (const pb of personMap.values()) {
    pb.subtotal = pb.itemsSubtotal + pb.sharedSubtotal;
  }

  // Proportional tax & tip. Base = sum of person subtotals (excludes unassigned).
  const base = [...personMap.values()].reduce((s, p) => s + p.subtotal, 0);
  for (const pb of personMap.values()) {
    const frac = base > 0 ? pb.subtotal / base : 0;
    pb.tax = taxAmount * frac;
    pb.tip = tipAmount * frac;
    pb.total = pb.subtotal + pb.tax + pb.tip;
  }

  // Round everything to cents, fixing drift on the largest-total person.
  const people_ = [...personMap.values()];
  const grandTotalExact = base + taxAmount + tipAmount;
  for (const pb of people_) {
    pb.itemsSubtotal = round2(pb.itemsSubtotal);
    pb.sharedSubtotal = round2(pb.sharedSubtotal);
    pb.subtotal = round2(pb.subtotal);
    pb.tax = round2(pb.tax);
    pb.tip = round2(pb.tip);
    pb.items = pb.items.map((i) => ({ ...i, amount: round2(i.amount) }));
    pb.total = round2(pb.total);
  }
  // Penny reconciliation: ensure sum(totals) === round2(grandTotal).
  const targetGrand = round2(grandTotalExact);
  const sumRounded = round2(people_.reduce((s, p) => s + p.total, 0));
  const drift = round2(targetGrand - sumRounded);
  if (drift !== 0 && people_.length > 0) {
    const biggest = people_.reduce((a, b) => (b.total > a.total ? b : a));
    biggest.total = round2(biggest.total + drift);
  }

  return {
    people: people_,
    itemsSubtotal: round2(itemsSubtotal),
    unassignedTotal: round2(unassignedTotal),
    tax: round2(taxAmount),
    tip: round2(tipAmount),
    grandTotal: targetGrand,
  };
}

import { describe, it, expect } from "vitest";
import { computeSplit, type LineItem, type Person } from "./split";

const people: Person[] = [
  { id: "a", name: "Alice" },
  { id: "b", name: "Bob" },
];

function item(over: Partial<LineItem>): LineItem {
  return { id: "x", name: "Item", qty: 1, unitPrice: 0, assignedTo: null, ...over };
}

describe("computeSplit", () => {
  it("assigns items to the right person", () => {
    const r = computeSplit({
      items: [
        item({ id: "1", name: "Burger", unitPrice: 10, assignedTo: "a" }),
        item({ id: "2", name: "Salad", unitPrice: 8, assignedTo: "b" }),
      ],
      people,
      taxAmount: 0,
      tipAmount: 0,
    });
    expect(r.people.find((p) => p.personId === "a")!.subtotal).toBe(10);
    expect(r.people.find((p) => p.personId === "b")!.subtotal).toBe(8);
    expect(r.grandTotal).toBe(18);
  });

  it("splits shared items equally", () => {
    const r = computeSplit({
      items: [item({ id: "1", name: "Nachos", unitPrice: 12, assignedTo: "shared" })],
      people,
      taxAmount: 0,
      tipAmount: 0,
    });
    expect(r.people[0].subtotal).toBe(6);
    expect(r.people[1].subtotal).toBe(6);
  });

  it("distributes tax and tip proportionally to subtotal", () => {
    const r = computeSplit({
      items: [
        item({ id: "1", name: "A", unitPrice: 30, assignedTo: "a" }),
        item({ id: "2", name: "B", unitPrice: 10, assignedTo: "b" }),
      ],
      people,
      taxAmount: 4, // 10% of 40
      tipAmount: 8, // 20% of 40
    });
    const a = r.people.find((p) => p.personId === "a")!;
    const b = r.people.find((p) => p.personId === "b")!;
    // Alice has 75% of subtotal -> 75% of tax/tip
    expect(a.tax).toBe(3);
    expect(a.tip).toBe(6);
    expect(a.total).toBe(39); // 30 + 3 + 6
    expect(b.total).toBe(13); // 10 + 1 + 2
    expect(r.grandTotal).toBe(52);
  });

  it("handles quantity > 1", () => {
    const r = computeSplit({
      items: [item({ id: "1", name: "Beer", qty: 3, unitPrice: 5, assignedTo: "a" })],
      people,
      taxAmount: 0,
      tipAmount: 0,
    });
    expect(r.people.find((p) => p.personId === "a")!.subtotal).toBe(15);
  });

  it("tracks unassigned items separately", () => {
    const r = computeSplit({
      items: [item({ id: "1", name: "Mystery", unitPrice: 9, assignedTo: null })],
      people,
      taxAmount: 0,
      tipAmount: 0,
    });
    expect(r.unassignedTotal).toBe(9);
    expect(r.people[0].subtotal).toBe(0);
  });

  it("per-person totals always sum to grand total (penny reconciliation)", () => {
    const r = computeSplit({
      items: [
        item({ id: "1", name: "A", unitPrice: 10, assignedTo: "a" }),
        item({ id: "2", name: "B", unitPrice: 10, assignedTo: "b" }),
        item({ id: "3", name: "C", unitPrice: 10.01, assignedTo: "shared" }),
      ],
      people,
      taxAmount: 3.33,
      tipAmount: 5.55,
    });
    const sum = r.people.reduce((s, p) => s + p.total, 0);
    expect(Math.round(sum * 100) / 100).toBe(r.grandTotal);
  });

  it("clamps negative prices and quantities to zero", () => {
    const r = computeSplit({
      items: [item({ id: "1", name: "Bad", unitPrice: -5, qty: 2, assignedTo: "a" })],
      people,
      taxAmount: 0,
      tipAmount: 0,
    });
    expect(r.people.find((p) => p.personId === "a")!.subtotal).toBe(0);
  });
});

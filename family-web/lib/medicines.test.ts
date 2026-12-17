import { describe, expect, it } from "vitest";
import { medicineRows } from "./medicines";
import type { MedicineList } from "./types";

const list: MedicineList = {
  medicines: [
    { id: "local_1", label: "Amlodipine", times: ["07:00"], purpose: "bp", source: "local", active: true },
    { id: "fam_abc123", label: "Metformin", times: ["21:00", "08:00"], purpose: null, source: "family", active: false },
  ],
  waiting: [
    { id: "fam_new001", label: "Thyronorm", times: ["06:30"], purpose: "thyroid" },
    { id: "fam_abc123", label: "Metformin", times: ["08:00"] },
  ],
  updated_at: "2026-12-12T10:00:00+00:00",
};

describe("medicineRows", () => {
  it("lists phone medicines first, then ones still on their way", () => {
    expect(medicineRows(list).map((r) => [r.label, r.state, r.addedBy])).toEqual([
      ["Amlodipine", "on", "phone"],
      ["Metformin", "off", "family"],
      ["Thyronorm", "waiting", "family"],
    ]);
  });

  it("sorts times and does not change the list it was given", () => {
    const before = JSON.stringify(list);
    expect(medicineRows(list)[1].times).toEqual(["08:00", "21:00"]);
    expect(JSON.stringify(list)).toBe(before);
  });

  it("is empty before the list loads", () => {
    expect(medicineRows(null)).toEqual([]);
  });
});

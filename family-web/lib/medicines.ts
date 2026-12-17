// The parent's medicine list as rows for the Medicines page: what is on the phone, then what was
// sent from here and is still on its way. Pure: nothing here changes the list it is given.
import type { MedicineList } from "./types";

export type MedRow = {
  id: string;
  label: string;
  times: string[];
  purpose: string;
  state: "on" | "off" | "waiting";
  addedBy: "family" | "phone";
};

export function medicineRows(list: MedicineList | null): MedRow[] {
  if (!list) return [];
  const onPhone: MedRow[] = list.medicines.map((m) => ({
    id: m.id,
    label: m.label,
    times: [...m.times].sort(),
    purpose: m.purpose ?? "",
    state: m.active ? "on" : "off",
    addedBy: m.source === "family" ? "family" : "phone",
  }));
  const seen = new Set(onPhone.map((r) => r.id));
  const waiting: MedRow[] = list.waiting
    .filter((w) => !seen.has(w.id))
    .map((w) => ({
      id: w.id,
      label: w.label,
      times: [...w.times].sort(),
      purpose: w.purpose ?? "",
      state: "waiting",
      addedBy: "family",
    }));
  return [...onPhone, ...waiting];
}

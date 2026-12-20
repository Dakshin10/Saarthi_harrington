"use client";
// The parent's medicines: what is saved on their phone (name, times, what it is for, who added
// it) and what was sent from here and is still on its way to the phone.
import { clock12 } from "@/lib/status";
import type { MedRow } from "@/lib/medicines";
import { addMedWords } from "@/lib/words";
import { clockOf, dateOf } from "./bits";

const STATE: Record<MedRow["state"], { text: string; tone: string }> = {
  on: { text: "Reminder on", tone: "bg-sage-soft text-sage" },
  off: { text: "Paused on phone", tone: "bg-warn-soft text-warn" },
  waiting: { text: "On its way to the phone", tone: "bg-ivory text-muted ring-1 ring-line" },
};

export function MedicineList({
  rows,
  name,
  lang,
  updatedAt,
}: {
  rows: MedRow[];
  name: string;
  lang: string | null;
  updatedAt: string | null;
}) {
  const purposes = addMedWords(lang).purposes;
  if (rows.length === 0) {
    return <p className="mt-3 text-muted">No medicines yet. Add one below, or {name} can add one on the phone.</p>;
  }
  return (
    <>
      <ul className="mt-3 divide-y divide-line">
        {rows.map((r) => (
          <li key={r.id} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:gap-4">
            <div className="min-w-0 flex-1">
              <p className="text-base font-medium text-brown">{r.label}</p>
              <p className="text-sm text-muted">
                {r.times.map(clock12).join(", ") || "No time set"}
                {r.purpose && ` · ${purposes[r.purpose] ?? r.purpose}`}
                {` · Added by ${r.addedBy === "family" ? "family" : name}`}
              </p>
            </div>
            <span className={`self-start rounded-full px-3 py-0.5 text-xs font-medium sm:self-center ${STATE[r.state].tone}`}>
              {STATE[r.state].text}
            </span>
          </li>
        ))}
      </ul>
      {updatedAt && (
        <p className="mt-2 text-sm text-muted">
          From {name}&apos;s phone, {dateOf(updatedAt)} at {clockOf(updatedAt)}.
        </p>
      )}
    </>
  );
}

"use client";
// Medicines on /parent/[id]#medicines: today's doses beside the phone's medicine list, and the
// Remind now and Add medicine forms, which the page places separately.
import { useCallback, useEffect, useState } from "react";
import { AddMedicine } from "@/components/add-medicine";
import { Card, ErrorNote, Loading, SectionTitle } from "@/components/bits";
import { MedicineList } from "@/components/medicine-list";
import { RemindNow } from "@/components/remind-now";
import { api, familyPath } from "@/lib/api";
import { medicineRows } from "@/lib/medicines";
import { clock12 } from "@/lib/status";
import type { Day, DoseStatus, MedicineList as MedList, Parent } from "@/lib/types";
import { addMedWords } from "@/lib/words";

const DOSE_WORDS: Record<DoseStatus, { text: string; tone: string }> = {
  taken: { text: "Taken", tone: "bg-sage-soft text-sage" },
  due: { text: "Due", tone: "bg-warn-soft text-[#8f5106]" },
  snoozed: { text: "Snoozed", tone: "bg-warn-soft text-[#8f5106]" },
  skipped: { text: "Missed", tone: "bg-bad-soft text-bad" },
  missed: { text: "Missed", tone: "bg-bad-soft text-bad" },
};

const LIST_REFRESH_MS = 20_000;

export function useMedicineList(parent: Parent) {
  const [list, setList] = useState<MedList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reload = useCallback(async (signal?: AbortSignal) => {
    try {
      const next = await api<MedList>(parent, familyPath(parent, "medicines"), { signal });
      setList(next);
      setError(null);
    } catch (e) {
      if (!signal?.aborted) setError((e as Error).message);
    }
  }, [parent]);

  useEffect(() => {
    const ctl = new AbortController();
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload(ctl.signal);
    const t = setInterval(() => void reload(ctl.signal), LIST_REFRESH_MS);
    return () => {
      ctl.abort();
      clearInterval(t);
    };
  }, [reload]);

  return { list, error, reload };
}

export function ParentMedicines({ parent, day, meds }: { parent: Parent; day: Day; meds: ReturnType<typeof useMedicineList> }) {
  const rings = [...day.dose_rings].sort((a, b) => a.scheduled_hhmm.localeCompare(b.scheduled_hhmm));

  return (
    <section id="medicines" aria-labelledby="medicines-heading" className="scroll-mt-24">
      <Card>
        <h2 id="medicines-heading" className="font-display text-2xl italic font-normal text-charcoal">
          Medicines
        </h2>
        <div className="mt-4 grid gap-x-10 gap-y-6 lg:grid-cols-2">
          <div>
            <h3 className="text-sm font-semibold text-charcoal">Today&apos;s doses</h3>
            {rings.length === 0 ? (
              <p className="mt-3 text-muted">No medicine reminders are shared yet.</p>
            ) : (
              <ul className="mt-3 divide-y divide-line">
                {rings.map((r) => (
                  <li key={r.label + r.scheduled_hhmm} className="flex items-center gap-4 py-3.5">
                    <span className="tnum w-20 shrink-0 text-sm text-muted">{clock12(r.scheduled_hhmm)}</span>
                    <span className="min-w-0 flex-1 text-base text-charcoal">{r.label}</span>
                    <span className={`rounded-full px-3 py-0.5 text-xs font-medium ${DOSE_WORDS[r.status]?.tone ?? ""}`}>
                      {DOSE_WORDS[r.status]?.text ?? r.status}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="max-lg:border-t max-lg:border-line max-lg:pt-5">
            <h3 className="text-sm font-semibold text-charcoal">{parent.elderName}&apos;s saved list</h3>
            {meds.error ? (
              <div className="mt-3"><ErrorNote message={meds.error} /></div>
            ) : !meds.list ? (
              <div className="mt-3"><Loading label="Loading the medicine list" /></div>
            ) : (
              <MedicineList
                rows={medicineRows(meds.list)}
                name={parent.elderName}
                lang={day.caregiver_language}
                updatedAt={meds.list.updated_at}
              />
            )}
          </div>
        </div>
        <p className="mt-5 border-t border-line pt-4 text-sm text-muted">
          Reminders are set on {parent.elderName}&apos;s phone and ring there even without internet.
        </p>
      </Card>
    </section>
  );
}

export function MedicineActions({ parent, day, wide, onSent }: { parent: Parent; day: Day; wide: boolean; onSent: () => void }) {
  const pending = [...day.dose_rings]
    .sort((a, b) => a.scheduled_hhmm.localeCompare(b.scheduled_hhmm))
    .filter((r) => r.status !== "taken")
    .map((r) => r.label);
  return (
    <div className={`grid gap-5 md:grid-cols-2 ${wide ? "" : "xl:grid-cols-1"}`}>
      <Card>
        <SectionTitle>Remind {parent.elderName} now</SectionTitle>
        <div className="mt-4">
          <RemindNow parent={parent} suggestions={pending} />
        </div>
      </Card>
      <Card>
        <SectionTitle>{addMedWords(day.caregiver_language).title}</SectionTitle>
        <div className="mt-4">
          <AddMedicine parent={parent} lang={day.caregiver_language} onSent={onSent} />
        </div>
      </Card>
    </div>
  );
}

"use client";
// Consolidated parent page (/parent/[id]):
// Header with the day scene, then two columns on a wide screen (medicines and history beside what
// Saarthi noticed, the reminder forms and the week), then Teach across the full width.
// On a phone the same blocks run in one column, ordered by the max-xl:order-* classes.
import { useEffect, useState } from "react";
import { ageLine, dayStatus } from "@/lib/status";
import type { Parent } from "@/lib/types";
import { useParentDay } from "@/lib/use-parent-day";
import { Card, ErrorNote, Loading, SectionTitle, StatusBadge } from "./bits";
import { DayScene } from "./day-scene";
import { MedRings } from "./med-rings";
import { NudgeList } from "./nudges";
import { ParentHistory } from "./parent/parent-history";
import { MedicineActions, ParentMedicines, useMedicineList } from "./parent/parent-medicines";
import { ParentTeach } from "./parent/parent-teach";
import { ParentWeek } from "./parent/parent-week";

export function ParentDayView({ parent }: { parent: Parent }) {
  const { day, brief, events, nudges, error, loading } = useParentDay(parent);
  const meds = useMedicineList(parent);
  const [now, setNow] = useState<Date | null>(null);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setNow(new Date());
    const t = setInterval(() => setNow(new Date()), 60_000);
    return () => clearInterval(t);
  }, []);

  useEffect(() => {
    if (loading || !now || !day) return;
    const hash = typeof window !== "undefined" ? window.location.hash.slice(1) : "";
    if (!hash) return;
    document.getElementById(hash)?.scrollIntoView({ behavior: "smooth" });
  }, [loading, now, day]);

  if (loading || !now) return <div className="mt-10"><Loading /></div>;
  if (error || !day) {
    return (
      <div className="mt-10">
        <ErrorNote message={error ?? "Could not load the day."} />
      </div>
    );
  }

  const line = dayStatus(parent.elderName, day.dose_rings, events, now);
  // With nothing logged yet the history is one line, so the forms take the wide column instead.
  const quiet = events.length === 0;
  const history = <ParentHistory parent={parent} liveEvents={events} />;
  const actions = (
    <div className="max-xl:order-3">
      <MedicineActions parent={parent} day={day} wide={quiet} onSent={() => void meds.reload()} />
    </div>
  );
  const age = ageLine(day.members[0]?.age);

  return (
    <div className="space-y-5 pt-6">
      <section className="grid overflow-hidden rounded-3xl border border-line bg-card shadow-[0_6px_16px_rgba(74,36,16,0.05)] xl:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <div className="flex flex-col gap-6 p-6 sm:flex-row sm:items-center sm:p-8">
          <MedRings rings={day.dose_rings} size={148} />
          <div className="min-w-0 flex-1">
            <p className="text-sm text-muted">
              <span className="font-display text-3xl italic font-normal text-charcoal">{parent.elderName}</span>
              {age && <span className="ml-2">{age}</span>}
            </p>
            <div className="mt-2">
              <StatusBadge status={line.status} />
            </div>
            <h1 className="mt-3 font-display text-2xl italic font-normal text-charcoal">{line.head}</h1>
            {line.status !== "ok" && <p className="mt-1 text-sm text-charcoal">{line.sub}</p>}
            {brief?.summary && <p className="mt-3 text-sm leading-relaxed text-muted">{brief.summary}</p>}
            {brief?.learned_week && <p className="mt-1 text-xs text-muted">{brief.learned_week}</p>}
          </div>
        </div>
        <DayScene rings={day.dose_rings} events={events} now={now} />
      </section>

      <div className="flex flex-col gap-5 xl:grid xl:grid-cols-[minmax(0,1.7fr)_minmax(360px,1fr)]">
        <div className="contents xl:flex xl:min-w-0 xl:flex-col xl:gap-5">
          <div className="max-xl:order-1">
            <ParentMedicines parent={parent} day={day} meds={meds} />
          </div>
          {quiet ? (
            actions
          ) : (
            // Fills whatever height the right column leaves and scrolls inside.
            <div className="max-xl:order-4 xl:min-h-[440px] xl:grow xl:basis-0">{history}</div>
          )}
        </div>
        <div className="contents xl:flex xl:min-w-0 xl:flex-col xl:gap-5">
          <Card className="max-xl:order-2">
            <SectionTitle>Saarthi noticed</SectionTitle>
            <div className="mt-4">
              <NudgeList nudges={nudges} />
            </div>
          </Card>
          {quiet ? <div className="max-xl:order-4">{history}</div> : actions}
          <div className="max-xl:order-5">
            <ParentWeek parent={parent} />
          </div>
        </div>
      </div>

      <ParentTeach parent={parent} />
    </div>
  );
}

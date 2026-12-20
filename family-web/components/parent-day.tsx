"use client";
// Consolidated parent page (/parent/[id]):
// Header -> Today path -> Medicines -> Saarthi noticed -> Everything that happened -> Teach -> This week.
import { useEffect, useState } from "react";
import { ageLine, dayStatus } from "@/lib/status";
import type { Parent } from "@/lib/types";
import { useParentDay } from "@/lib/use-parent-day";
import { Card, ErrorNote, Loading, SectionTitle, StatusBadge } from "./bits";
import { DayPath } from "./day-path";
import { MedRings } from "./med-rings";
import { NudgeList } from "./nudges";
import { ParentHistory } from "./parent/parent-history";
import { ParentMedicines } from "./parent/parent-medicines";
import { ParentTeach } from "./parent/parent-teach";
import { ParentWeek } from "./parent/parent-week";

export function ParentDayView({ parent }: { parent: Parent }) {
  const { day, brief, events, nudges, error, loading } = useParentDay(parent);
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
  const age = ageLine(day.members[0]?.age);

  return (
    <div className="space-y-8 pt-6">
      <Card>
        <div className="flex flex-col gap-6 sm:flex-row sm:items-center">
          <MedRings rings={day.dose_rings} size={128} />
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
      </Card>

      <Card>
        <SectionTitle>Today path</SectionTitle>
        <div className="mt-4">
          <DayPath rings={day.dose_rings} events={events} now={now} />
        </div>
      </Card>

      <ParentMedicines parent={parent} day={day} />

      <Card>
        <SectionTitle>Saarthi noticed</SectionTitle>
        <div className="mt-4">
          <NudgeList nudges={nudges} />
        </div>
      </Card>

      <ParentHistory parent={parent} liveEvents={events} />

      <ParentTeach parent={parent} />

      <ParentWeek parent={parent} />
    </div>
  );
}

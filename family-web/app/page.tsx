"use client";
// Adapted from Maga (github.com/SiddarthAA/maga), MIT License, (c) 2026 Siddartha Aralakuppe Yogesha.
// Calm home page: greeting, one deterministic summary line, parent cards, and Today across the family.
import { useEffect, useState } from "react";
import { Loading, NeedParent } from "@/components/bits";
import { FamilyTimeline } from "@/components/family-timeline";
import { ParentCard } from "@/components/parent-card";
import { useFamilyDays } from "@/lib/family-days-context";
import { useParents } from "@/lib/parents-context";
import { dayStatus, familyLine, todayDateLabel, type Status } from "@/lib/status";

function greeting(now: Date): string {
  const hour = Number(now.toLocaleString("en-GB", { timeZone: "Asia/Kolkata", hour: "2-digit", hour12: false }));
  return hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
}

const SUMMARY_TONE: Record<Status, string> = {
  ok: "text-sage",
  check: "text-[#8f5106]",
  alert: "text-bad",
};

export default function Home() {
  const { ready, parents, current } = useParents();
  const { days } = useFamilyDays();
  const [now, setNow] = useState<Date | null>(null);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setNow(new Date());
    const t = setInterval(() => setNow(new Date()), 60_000);
    return () => clearInterval(t);
  }, []);

  if (!ready || !now) return <div className="mt-10"><Loading /></div>;

  const me = parents[0]?.caregiverName;
  const loadedLines = parents
    .map((p) => {
      const state = days[p.familyId];
      if (!state?.day) return null;
      return {
        name: p.elderName,
        status: dayStatus(p.elderName, state.day.dose_rings, state.events, now).status,
      };
    })
    .filter((x): x is { name: string; status: Status } => x !== null);

  const summary = familyLine(loadedLines);
  const perParent = parents.map((p) => ({
    familyId: p.familyId,
    elderName: p.elderName,
    events: days[p.familyId]?.events ?? [],
  }));
  const showAllId = current?.familyId ?? parents[0]?.familyId ?? null;

  return (
    <div className="pt-6">
      <p className="text-sm text-muted lg:hidden">{todayDateLabel(now)}</p>
      <header className="mb-7 mt-1">
        <h1 className="font-display text-4xl italic font-normal text-charcoal sm:text-[42px]">
          {greeting(now)}{me ? `, ${me}` : ""}.
        </h1>
        {parents.length > 0 && summary.text && (
          <p className={`mt-2 text-base font-medium ${SUMMARY_TONE[summary.status]}`}>{summary.text}</p>
        )}
      </header>

      {parents.length === 0 ? (
        <NeedParent />
      ) : (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1.9fr)_minmax(340px,1fr)]">
          {/* A lone or odd last card takes the full row, so no hole is left beside it. */}
          <div className="grid gap-5 md:grid-cols-2 md:[&>*:last-child:nth-child(odd)]:col-span-2">
            {parents.map((p) => (
              <ParentCard key={p.familyId} parent={p} dayState={days[p.familyId]} now={now} />
            ))}
          </div>
          {/* As tall as the cards beside it; a long day scrolls inside. */}
          <div className="relative xl:min-h-[420px]">
            <FamilyTimeline perParent={perParent} now={now} showAllParentId={showAllId} />
          </div>
        </div>
      )}
    </div>
  );
}

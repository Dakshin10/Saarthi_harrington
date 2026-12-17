"use client";
// Adapted from Maga (github.com/SiddarthAA/maga), MIT License, (c) 2026 Siddartha Aralakuppe Yogesha.
// One card per parent on the home page: single ring, status, brief, day path, 2 latest events, nudge pill.
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { useParents } from "@/lib/parents-context";
import { dayStatus, todaysEvents, type Status } from "@/lib/status";
import { eventTag } from "@/lib/timeline";
import type { Parent } from "@/lib/types";
import type { ParentDay } from "@/lib/use-parent-day";
import { eventWords } from "@/lib/words";
import { Card, ErrorNote, Loading, STATUS_WORDS, clockOf } from "./bits";
import { DayPath } from "./day-path";
import { MedRings } from "./med-rings";

const CARD_TONE: Record<Status, string> = {
  ok: "border-[#d6e4cc] bg-[#f4f8ee]",
  check: "border-[#f0dcb9] bg-[#fdf5e6]",
  alert: "border-[#efc8c0] bg-[#fdf0ed]",
};

const DOT_TONE: Record<Status, string> = {
  ok: "bg-sage",
  check: "bg-warn",
  alert: "bg-bad",
};

const TEXT_TONE: Record<Status, string> = {
  ok: "text-sage",
  check: "text-[#8f5106]",
  alert: "text-bad",
};

export function ParentCard({ parent, dayState, now }: { parent: Parent; dayState?: ParentDay; now: Date }) {
  const { choose } = useParents();
  if (!dayState || dayState.loading) {
    return (
      <Card>
        <Loading label={`Loading ${parent.elderName}'s day`} />
      </Card>
    );
  }
  const { day, brief, events, nudges, error } = dayState;
  if (error || !day) {
    return (
      <Card>
        <h2 className="font-display text-2xl italic font-normal text-charcoal">{parent.elderName}</h2>
        <div className="mt-4">
          <ErrorNote message={error ?? "Could not load the day."} />
        </div>
      </Card>
    );
  }

  const line = dayStatus(parent.elderName, day.dose_rings, events, now);
  const latestTwo = [...todaysEvents(events, now)]
    .sort((a, b) => Date.parse(b.ts) - Date.parse(a.ts))
    .slice(0, 2);

  return (
    <Link
      href={`/parent/${encodeURIComponent(parent.familyId)}`}
      onClick={() => choose(parent.familyId)}
      className={`group flex flex-col rounded-[24px] border p-6 shadow-[0_6px_18px_rgba(74,36,16,0.05)] transition hover:-translate-y-0.5 motion-reduce:transition-none motion-reduce:hover:translate-y-0 ${CARD_TONE[line.status]}`}
    >
      <div className="flex items-start gap-4">
        <MedRings rings={day.dose_rings} size={72} single status={line.status} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <h2 className="truncate font-display text-2xl italic font-normal text-charcoal">{parent.elderName}</h2>
            <ArrowUpRight className="size-4 shrink-0 text-muted transition group-hover:-translate-y-0.5 group-hover:translate-x-0.5" aria-hidden />
          </div>
          <p className={`mt-0.5 flex items-center gap-1.5 text-xs font-medium ${TEXT_TONE[line.status]}`}>
            <span className={`size-1.5 rounded-full ${DOT_TONE[line.status]}`} aria-hidden />
            {STATUS_WORDS[line.status]}
          </p>
          {line.status !== "ok" && <p className="mt-1 text-xs leading-snug text-charcoal">{line.sub}</p>}
        </div>
      </div>

      {brief?.summary && (
        <p className="mt-4 line-clamp-3 text-sm leading-relaxed text-muted">{brief.summary}</p>
      )}

      <div className="mt-4">
        <DayPath rings={day.dose_rings} events={events} now={now} compact />
      </div>

      {latestTwo.length > 0 && (
        <ul className="mt-3 space-y-1.5 border-t border-line/70 pt-3">
          {latestTwo.map((e) => (
            <li key={e.id} className="flex items-center gap-2 text-xs">
              <span className="tnum w-14 shrink-0 text-muted">{clockOf(e.ts)}</span>
              <span className="min-w-0 flex-1 truncate text-charcoal">{eventWords(e)}</span>
              <span className="shrink-0 rounded-md border border-line bg-card/90 px-1.5 py-0.5 text-[11px] text-muted">
                {eventTag(e.kind)}
              </span>
            </li>
          ))}
        </ul>
      )}

      {nudges[0] && (
        <p className="mt-3 rounded-xl border border-line bg-card/90 px-3.5 py-2.5 text-xs leading-relaxed text-charcoal">
          <strong className="mr-1.5 font-semibold">Saarthi noticed</strong>
          {nudges[0].text}
        </p>
      )}
    </Link>
  );
}

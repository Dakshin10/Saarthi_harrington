// The small day arc on the home cards, 6 AM to 11 PM (India time): lit up to now, with a mark for
// each thing that happened and each dose still due. The parent page draws it large in day-scene.tsx.
import { AlertTriangle, BookOpen, Check, HeartPulse, Pill, ShieldAlert, X } from "lucide-react";
import { istMinutes } from "@/lib/status";
import { PATH_END, PATH_START, dayMarks, pathFraction, type Mark, type MarkKind } from "@/lib/timeline";
import type { DoseRing, FamilyEvent } from "@/lib/types";

export const MARK_ICON: Record<MarkKind, typeof Check> = {
  taken: Check,
  missed: X,
  due: Pill,
  scam: ShieldAlert,
  health: HeartPulse,
  lesson: BookOpen,
  other: AlertTriangle,
};
export const MARK_TONE: Record<MarkKind, string> = {
  taken: "bg-sage text-white",
  missed: "bg-bad text-white",
  scam: "bg-card text-bad ring-2 ring-bad",
  health: "bg-bad text-white",
  due: "bg-card text-warn ring-2 ring-warn",
  lesson: "bg-card text-charcoal ring-1 ring-line",
  other: "bg-card text-muted ring-1 ring-line",
};
const STEPS = 40;
const HEIGHT = 56;
const RISE = 14;
const BASE = 40;

export function DayPath({
  rings,
  events,
  now,
}: {
  rings: DoseRing[];
  events: FamilyEvent[];
  now: Date;
}) {
  const y = (f: number) => BASE - RISE * Math.sin(Math.PI * f);
  const line = Array.from({ length: STEPS + 1 }, (_, i) => `${i ? "L" : "M"}${(i / STEPS) * 1000} ${y(i / STEPS).toFixed(1)}`).join(" ");
  const nowF = pathFraction(istMinutes(now));
  const litSteps = Math.round(nowF * STEPS);
  const lit = Array.from({ length: litSteps + 1 }, (_, i) => `${i ? "L" : "M"}${(i / STEPS) * 1000} ${y(i / STEPS).toFixed(1)}`).join(" ");
  const marks = dayMarks(rings, events, now);
  const minutes = istMinutes(now);

  return (
    <div className="relative w-full" style={{ height: HEIGHT }}>
      <svg viewBox={`0 0 1000 ${HEIGHT}`} preserveAspectRatio="none" className="absolute inset-0 size-full" aria-hidden>
        <path d={line} fill="none" stroke="var(--color-line)" strokeWidth={2} vectorEffect="non-scaling-stroke" />
        {minutes > PATH_START && litSteps > 0 && (
          <path d={lit} pathLength={1} className="path-draw" fill="none" stroke="var(--color-sage)" strokeWidth={2.5} strokeLinecap="round" vectorEffect="non-scaling-stroke" />
        )}
      </svg>
      {minutes > PATH_START && minutes < PATH_END && (
        <span className="absolute z-20 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-sage ring-2 ring-card" style={{ left: `${nowF * 100}%`, top: y(nowF) }} title="Now" />
      )}
      <ul aria-label="Today so far">
        {marks.map((m: Mark, i) => {
          const f = pathFraction(m.min);
          const Icon = MARK_ICON[m.kind];
          return (
            <li key={`${m.min}-${m.kind}-${i}`} className="absolute z-10 -translate-x-1/2 -translate-y-1/2" style={{ left: `${f * 100}%`, top: y(f) }}>
              <span tabIndex={0} title={m.label} className={`grid place-items-center rounded-full size-5 ${MARK_TONE[m.kind]}`}>
                <Icon className="size-3" strokeWidth={2.5} aria-hidden />
                <span className="sr-only">{m.label}</span>
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

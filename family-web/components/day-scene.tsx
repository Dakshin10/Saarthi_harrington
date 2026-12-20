// The parent's day drawn as the sun crossing Saarthi's hills, 6 AM to 11 PM (India time).
// The travelled part of the arc is lit; every mark is something that happened or a dose still due.
import { Moon, Sun } from "lucide-react";
import { istMinutes } from "@/lib/status";
import { PATH_END, PATH_START, dayMarks, pathFraction } from "@/lib/timeline";
import type { DoseRing, FamilyEvent } from "@/lib/types";
import { MARK_ICON, MARK_TONE } from "./day-path";

const STEPS = 60;
const SCENE_HEIGHT = 300;
const ARC_BASE = 196;
const ARC_RISE = 112;
const SUNSET = 18 * 60 + 30;
/** Keeps the first and last marks clear of the panel's edges. */
const EDGE_PERCENT = 5;

const HOURS = [
  { min: 6 * 60, label: "6 AM" },
  { min: 9 * 60, label: "9 AM", wideOnly: true },
  { min: 12 * 60, label: "Noon" },
  { min: 15 * 60, label: "3 PM", wideOnly: true },
  { min: 18 * 60, label: "6 PM" },
  { min: 23 * 60, label: "11 PM" },
];

const yAt = (f: number) => ARC_BASE - ARC_RISE * Math.sin(Math.PI * f);
const xPercent = (f: number) => EDGE_PERCENT + f * (100 - 2 * EDGE_PERCENT);

function arcTo(steps: number): string {
  return Array.from({ length: steps + 1 }, (_, i) => {
    const f = i / STEPS;
    return `${i ? "L" : "M"}${(xPercent(f) * 10).toFixed(1)} ${yAt(f).toFixed(1)}`;
  }).join(" ");
}

function Hills() {
  return (
    <svg viewBox="0 0 1200 130" preserveAspectRatio="none" aria-hidden="true" className="absolute inset-x-0 bottom-0 h-[130px] w-full">
      <path d="M0 52 Q240 8 540 44 Q840 2 1200 36 L1200 130 L0 130 Z" fill="#F8DFC3" />
      <path d="M0 84 Q360 50 720 80 Q1020 58 1200 70 L1200 130 L0 130 Z" fill="#F1CDA7" />
      <path d="M0 104 Q300 92 600 96 Q900 100 1200 104 L1200 130 L0 130 Z" fill="#D9DE9A" />
    </svg>
  );
}

export function DayScene({ rings, events, now }: { rings: DoseRing[]; events: FamilyEvent[]; now: Date }) {
  const minutes = istMinutes(now);
  const nowF = pathFraction(minutes);
  const litSteps = Math.round(nowF * STEPS);
  const NowIcon = minutes >= SUNSET ? Moon : Sun;

  return (
    // The sky stretches to the panel's height; the drawing keeps its own height and sits at the bottom.
    <div className="flex h-full w-full items-end overflow-hidden bg-gradient-to-b from-[#fdf1df] to-[#fbe6cd]">
      <div className="relative w-full" style={{ height: SCENE_HEIGHT }}>
        <Hills />
        <svg viewBox={`0 0 1000 ${SCENE_HEIGHT}`} preserveAspectRatio="none" className="absolute inset-0 size-full" aria-hidden="true">
          <path d={arcTo(STEPS)} fill="none" stroke="#dcb88f" strokeWidth={2} strokeDasharray="2 7" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
          {minutes > PATH_START && litSteps > 0 && (
            <path d={arcTo(litSteps)} fill="none" stroke="var(--color-sage)" strokeWidth={3} strokeLinecap="round" vectorEffect="non-scaling-stroke" />
          )}
        </svg>

        {minutes > PATH_START && minutes < PATH_END && (
          <span
            className="absolute z-10 grid size-11 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-accent text-brown ring-8 ring-accent/25"
            style={{ left: `${xPercent(nowF)}%`, top: yAt(nowF) }}
          >
            <NowIcon className="size-5" aria-hidden />
            <span className="sr-only">Now</span>
          </span>
        )}

        <ul aria-label="Today so far">
          {dayMarks(rings, events, now).map((m, i) => {
            const f = pathFraction(m.min);
            const Icon = MARK_ICON[m.kind];
            const side = f < 0.2 ? "left-0" : f > 0.8 ? "right-0" : "left-1/2 -translate-x-1/2";
            return (
              <li
                key={`${m.min}-${m.kind}-${i}`}
                className="group absolute z-20 -translate-x-1/2 -translate-y-1/2 focus-within:z-30 hover:z-30"
                style={{ left: `${xPercent(f)}%`, top: yAt(f) }}
              >
                <span tabIndex={0} className={`grid size-8 place-items-center rounded-full ${MARK_TONE[m.kind]}`}>
                  <Icon className="size-4" strokeWidth={2.5} aria-hidden />
                  <span className="sr-only">{m.label}</span>
                </span>
                <span
                  aria-hidden
                  className={`pointer-events-none absolute bottom-full mb-2 hidden whitespace-nowrap rounded-lg bg-brown px-2.5 py-1 text-xs text-white group-focus-within:block group-hover:block ${side}`}
                >
                  {m.label}
                </span>
              </li>
            );
          })}
        </ul>

        <div className="absolute inset-x-0 bottom-2 h-5 text-xs font-medium text-brown" aria-hidden>
          {HOURS.map((h) => (
            <span
              key={h.min}
              className={`absolute -translate-x-1/2 whitespace-nowrap ${h.wideOnly ? "hidden sm:block" : ""}`}
              style={{ left: `${xPercent(pathFraction(h.min))}%` }}
            >
              {h.label}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

// One ring per medicine dose today (nested) or a single summary ring for the home card.
// Filled sage when taken/ok, amber when due/check, red when missed/alert.
import { Pill } from "lucide-react";
import type { Status } from "@/lib/status";
import type { DoseRing } from "@/lib/types";

const COLOR: Record<string, string> = {
  taken: "var(--color-sage)",
  skipped: "var(--color-bad)",
  missed: "var(--color-bad)",
  snoozed: "var(--color-warn)",
  due: "var(--color-warn)",
};
const FILL: Record<string, number> = { taken: 1, skipped: 1, missed: 1, snoozed: 0.35, due: 0 };

const RING_GAP = 3;
const MIN_STROKE = 4;
/** Share of the size kept clear in the middle for the "3/4" count. */
const COUNT_RADIUS = 0.19;

const STATUS_COLOR: Record<Status, string> = {
  ok: "var(--color-sage)",
  check: "var(--color-warn)",
  alert: "var(--color-bad)",
};

/** "2/4" in the middle of the ring; a pill when no doses are shared, since "0/0" says nothing. */
function RingCount({ taken, total, className }: { taken: number; total: number; className: string }) {
  return (
    <span className="absolute inset-0 grid place-content-center text-center">
      {total === 0 ? (
        <Pill className="size-6 text-muted" aria-hidden />
      ) : (
        <b className={`tnum font-semibold text-charcoal ${className}`}>
          {taken}/{total}
        </b>
      )}
    </span>
  );
}

export function MedRings({
  rings,
  size = 120,
  single = false,
  status = "ok",
}: {
  rings: DoseRing[];
  size?: number;
  single?: boolean;
  status?: Status;
}) {
  const taken = rings.filter((r) => r.status === "taken").length;
  const label = rings.length ? `${taken} of ${rings.length} medicines taken today` : "No medicine reminders shared yet";
  if (single) {
    const stroke = Math.max(7, size / 10);
    const radius = size / 2 - stroke / 2;
    const c = 2 * Math.PI * radius;
    const ratio = rings.length > 0 ? taken / rings.length : 0;
    const fill = ratio > 0 ? ratio : status !== "ok" ? 0.25 : 0;
    return (
      <div
        className="relative shrink-0"
        style={{ width: size, height: size }}
        role="img"
        aria-label={label}
      >
        <svg width={size} height={size} className="-rotate-90" aria-hidden>
          <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="var(--color-line)" strokeWidth={stroke} />
          {fill > 0 && (
            <circle
              cx={size / 2}
              cy={size / 2}
              r={radius}
              fill="none"
              stroke={STATUS_COLOR[status]}
              strokeWidth={stroke}
              strokeLinecap="round"
              strokeDasharray={`${c * fill} ${c}`}
            />
          )}
        </svg>
        <RingCount taken={taken} total={rings.length} className="text-base" />
      </div>
    );
  }

  // Rings thin out as doses are added, so a dose still due is never the one left undrawn.
  const room = size / 2 - size * COUNT_RADIUS;
  const stroke = Math.min(size / 12, Math.max(MIN_STROKE, room / Math.max(1, rings.length) - RING_GAP));
  const shown = rings.slice(0, Math.max(1, Math.floor(room / (stroke + RING_GAP))));
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} role="img" aria-label={label}>
      <svg width={size} height={size} className="-rotate-90" aria-hidden>
        {(shown.length ? shown : [null]).map((r, i) => {
          const radius = size / 2 - stroke / 2 - i * (stroke + RING_GAP);
          const c = 2 * Math.PI * radius;
          const rStatus = r?.status ?? "due";
          const fill = r ? FILL[rStatus] ?? 0 : 0;
          return (
            <g key={r ? `${r.label}-${r.scheduled_hhmm}` : "none"}>
              <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="var(--color-line)" strokeWidth={stroke} />
              {fill > 0 && (
                <circle
                  cx={size / 2}
                  cy={size / 2}
                  r={radius}
                  fill="none"
                  stroke={COLOR[rStatus]}
                  strokeWidth={stroke}
                  strokeLinecap="round"
                  strokeDasharray={`${c * fill} ${c}`}
                />
              )}
            </g>
          );
        })}
      </svg>
      <RingCount taken={taken} total={rings.length} className="text-2xl" />
    </div>
  );
}

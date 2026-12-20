// One ring per medicine dose today (nested) or a single summary ring for the home card.
// Filled sage when taken/ok, amber when due/check, red when missed/alert.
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

const STATUS_COLOR: Record<Status, string> = {
  ok: "var(--color-sage)",
  check: "var(--color-warn)",
  alert: "var(--color-bad)",
};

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
        aria-label={`${taken} of ${rings.length} medicines taken today`}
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
        <span className="absolute inset-0 grid place-content-center text-center">
          <b className="tnum text-base font-semibold text-charcoal">
            {taken}/{rings.length}
          </b>
        </span>
      </div>
    );
  }

  const stroke = Math.max(6, size / 12);
  const shown = rings.slice(0, Math.max(1, Math.floor(size / 2 / (stroke + 3)) - 1));
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} role="img" aria-label={`${taken} of ${rings.length} medicines taken today`}>
      <svg width={size} height={size} className="-rotate-90" aria-hidden>
        {(shown.length ? shown : [null]).map((r, i) => {
          const radius = size / 2 - stroke / 2 - i * (stroke + 3);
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
      <span className="absolute inset-0 grid place-content-center text-center">
        <b className="tnum text-xl font-semibold text-charcoal">
          {taken}/{rings.length}
        </b>
      </span>
    </div>
  );
}

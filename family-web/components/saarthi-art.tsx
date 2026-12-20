// Shared vector art mirroring mobile/lib/core/saarthi_ui.dart:
// 8-petal flower mark, Saarthi wordmark, leaf sprig, and rolling hills/tree/house footer.
const LIGHT_PETALS = [45, 135, 225, 315] as const;
const DEEP_PETALS = [0, 90, 180, 270] as const;

export function SaarthiFlower({ size = 32, className = "" }: { size?: number; className?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      aria-hidden="true"
      className={`shrink-0 pointer-events-none ${className}`}
    >
      {LIGHT_PETALS.map((deg) => (
        <ellipse
          key={deg}
          cx="50"
          cy="24"
          rx="10.5"
          ry="21"
          fill="#F7B661"
          transform={`rotate(${deg} 50 50)`}
        />
      ))}
      {DEEP_PETALS.map((deg) => (
        <ellipse
          key={deg}
          cx="50"
          cy="24"
          rx="10.5"
          ry="21"
          fill="#E07B3C"
          transform={`rotate(${deg} 50 50)`}
        />
      ))}
      <circle cx="50" cy="50" r="6" fill="#F7B661" />
    </svg>
  );
}

export function SaarthiWordmark({ size = 32 }: { size?: number }) {
  return (
    <span className="inline-flex items-center gap-2">
      <SaarthiFlower size={size} />
      <span className="inline-flex items-baseline gap-1.5">
        <span className="font-display text-2xl font-bold leading-none text-brown">Saarthi</span>
        <span className="whitespace-nowrap text-xs text-muted">for family</span>
      </span>
    </span>
  );
}

export function LeafSprig({ className = "" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 120 120"
      aria-hidden="true"
      className={`pointer-events-none select-none ${className}`}
    >
      <path d="M120 66 Q72 54 18 74" fill="none" stroke="#9DB35E" strokeWidth="3" strokeLinecap="round" />
      <g transform="translate(86 58) rotate(-115)">
        <path d="M0 0 Q28 -18 56 0 Q28 18 0 0 Z" fill="#B9C97A" />
      </g>
      <g transform="translate(60 60) rotate(-138)">
        <path d="M0 0 Q25 -16 50 0 Q25 16 0 0 Z" fill="#9DB35E" fillOpacity="0.8" />
      </g>
      <g transform="translate(42 67) rotate(149)">
        <path d="M0 0 Q23 -15 46 0 Q23 15 0 0 Z" fill="#B9C97A" />
      </g>
      <g transform="translate(74 60) rotate(109)">
        <path d="M0 0 Q22 -14 44 0 Q22 14 0 0 Z" fill="#B9C97A" fillOpacity="0.85" />
      </g>
      <g transform="translate(114 67) rotate(-92)">
        <path d="M0 0 Q28 -18 56 0 Q28 18 0 0 Z" fill="#B9C97A" />
      </g>
    </svg>
  );
}

export function LandscapeFooter({ className = "" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 1200 150"
      preserveAspectRatio="xMidYMax slice"
      aria-hidden="true"
      className={`pointer-events-none select-none ${className}`}
    >
      <path d="M0 68 Q240 30 540 63 Q840 23 1200 53 L1200 150 L0 150 Z" fill="#F8E3CC" />
      <path d="M0 105 Q360 75 720 102 Q1020 83 1200 93 L1200 150 L0 150 Z" fill="#F3D2B0" />
      <path d="M0 129 Q300 120 600 123 Q900 126 1200 129 L1200 150 L0 150 Z" fill="#D9DE9A" />

      <circle cx="660" cy="132" r="14" fill="#B9C97A" />
      <circle cx="744" cy="129" r="14" fill="#B9C97A" />
      <circle cx="1116" cy="132" r="14" fill="#B9C97A" />

      {/* Tree on the left */}
      <line x1="192" y1="135" x2="192" y2="82" stroke="#A9774F" strokeWidth="5" strokeLinecap="round" />
      <circle cx="192" cy="67" r="25" fill="#A8BD68" />
      <circle cx="172" cy="82" r="18" fill="#A8BD68" />
      <circle cx="212" cy="82" r="18" fill="#A8BD68" />

      {/* House on the right */}
      <rect x="864" y="75" width="110" height="54" fill="#FFF7EE" />
      <rect x="943" y="36" width="12" height="17" fill="#B65E37" />
      <polygon points="851,77 886,48 968,48 987,77" fill="#D4774A" />
      <rect x="880" y="91" width="20" height="15" fill="#B07A55" />
      <rect x="932" y="91" width="20" height="15" fill="#B07A55" />
    </svg>
  );
}

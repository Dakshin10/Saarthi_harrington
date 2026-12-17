"use client";
// Adapted from Maga (github.com/SiddarthAA/maga), MIT License, (c) 2026 Siddartha Aralakuppe Yogesha.
// The frame of every page: calm 5-item sidebar (Home, linked parents, Memory, Settings) and the Ask bar.
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { Home, Menu, Network, Settings, X } from "lucide-react";
import { useFamilyDays } from "@/lib/family-days-context";
import { NAV, type NavHref } from "@/lib/nav";
import { useParents } from "@/lib/parents-context";
import { dayStatus, type Status } from "@/lib/status";
import { ChatDock } from "./dock/chat-dock";
import { LandscapeFooter, LeafSprig, SaarthiWordmark } from "./saarthi-art";

export { NAV };

const NAV_ICONS: Record<NavHref, typeof Home> = {
  "/": Home,
  "/memory": Network,
  "/settings": Settings,
};

const DOT_CLASS: Record<Status, string> = {
  ok: "bg-sage",
  check: "bg-warn",
  alert: "bg-bad",
};

const STATUS_LABEL: Record<Status, string> = {
  ok: "Doing well",
  check: "One thing to check",
  alert: "Needs you now",
};

function Nav({ onPick }: { onPick: () => void }) {
  const path = usePathname();
  const { parents, choose } = useParents();
  const { days } = useFamilyDays();
  const [now] = useState(() => new Date());

  const homeItem = NAV[0];
  const tailItems = NAV.slice(1);
  const HomeIcon = NAV_ICONS[homeItem.href];
  const homeActive = path === "/";

  return (
    <nav aria-label="Main" className="flex h-full flex-col gap-5">
      <Link href="/" onClick={onPick} className="px-1">
        <SaarthiWordmark size={30} />
      </Link>

      <div className="space-y-1">
        <Link
          href={homeItem.href}
          onClick={onPick}
          aria-current={homeActive ? "page" : undefined}
          className={`flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition ${
            homeActive ? "bg-peach text-brown" : "text-charcoal hover:bg-peach/60"
          }`}
        >
          <HomeIcon className="size-4 text-muted" aria-hidden />
          {homeItem.label}
        </Link>

        {parents.length > 0 && (
          <ul className="space-y-1 pt-1">
            {parents.map((p) => {
              const href = `/parent/${encodeURIComponent(p.familyId)}`;
              const active = path === href || path === `/parent/${p.familyId}`;
              const state = days[p.familyId];
              const status: Status | null = state?.day
                ? dayStatus(p.elderName, state.day.dose_rings, state.events, now).status
                : null;
              return (
                <li key={p.familyId}>
                  <Link
                    href={href}
                    onClick={() => {
                      choose(p.familyId);
                      onPick();
                    }}
                    aria-current={active ? "page" : undefined}
                    className={`flex items-center justify-between gap-2 rounded-xl px-3 py-2 text-sm transition ${
                      active ? "bg-peach font-medium text-brown" : "text-charcoal hover:bg-peach/60"
                    }`}
                  >
                    <span className="truncate">{p.elderName}</span>
                    {status && (
                      <span
                        className={`size-2 shrink-0 rounded-full ${DOT_CLASS[status]}`}
                        title={STATUS_LABEL[status]}
                        aria-label={STATUS_LABEL[status]}
                      />
                    )}
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <ul className="space-y-1 border-t border-line pt-4">
        {tailItems.map((item) => {
          const Icon = NAV_ICONS[item.href];
          const active = path === item.href || path.startsWith(`${item.href}/`);
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                onClick={onPick}
                aria-current={active ? "page" : undefined}
                className={`flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm transition ${
                  active ? "bg-peach font-medium text-brown" : "text-charcoal hover:bg-peach/60"
                }`}
              >
                <Icon className="size-4 text-muted" aria-hidden />
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>

      <p className="mt-auto px-2 text-xs leading-relaxed text-muted">
        Saarthi guides; your parent does every tap. You see summaries only, never messages or screens.
      </p>
    </nav>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[200px_1fr]">
      <aside className="hidden border-r border-line bg-card px-3 py-6 lg:block">
        <div className="sticky top-6 h-[calc(100dvh-3rem)]">
          <Nav onPick={() => undefined} />
        </div>
      </aside>

      <div className="flex items-center justify-between border-b border-line bg-card px-4 py-3 lg:hidden">
        <Link href="/">
          <SaarthiWordmark size={28} />
        </Link>
        <button type="button" onClick={() => setOpen(true)} aria-label="Open menu" className="rounded-full p-2 hover:bg-peach">
          <Menu className="size-6" aria-hidden />
        </button>
      </div>

      {open && (
        <div className="fixed inset-0 z-50 bg-charcoal/40 lg:hidden" onClick={() => setOpen(false)}>
          <div role="dialog" aria-modal="true" aria-label="Menu" className="h-full w-[240px] overflow-y-auto bg-card px-4 py-6" onClick={(e) => e.stopPropagation()}>
            <button type="button" onClick={() => setOpen(false)} aria-label="Close menu" className="mb-4 rounded-full p-2 hover:bg-peach">
              <X className="size-5" aria-hidden />
            </button>
            <Nav onPick={() => setOpen(false)} />
          </div>
        </div>
      )}

      <div className="relative flex min-h-[calc(100dvh-56px)] flex-col overflow-x-clip lg:min-h-dvh">
        <LeafSprig className="pointer-events-none absolute right-0 top-0 z-0 h-24 w-24 opacity-85 sm:h-28 sm:w-28" />
        <main className="relative z-10 mx-auto w-full max-w-[760px] flex-1 px-4 pb-12 sm:px-6">{children}</main>
        <LandscapeFooter className="pointer-events-none relative z-0 mt-auto h-28 w-full sm:h-36" />
      </div>
      <ChatDock />
    </div>
  );
}

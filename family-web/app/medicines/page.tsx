"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { Loading } from "@/components/bits";
import { useParents } from "@/lib/parents-context";

export default function MedicinesRedirectPage() {
  const router = useRouter();
  const { ready, current } = useParents();

  useEffect(() => {
    if (!ready) return;
    router.replace(current ? `/parent/${encodeURIComponent(current.familyId)}#medicines` : "/");
  }, [ready, current, router]);

  return <div className="mt-10"><Loading /></div>;
}

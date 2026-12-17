"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { Loading } from "@/components/bits";

export default function RemembersRedirectPage() {
  const router = useRouter();

  useEffect(() => {
    router.replace("/memory?tab=keeps");
  }, [router]);

  return <div className="mt-10"><Loading /></div>;
}

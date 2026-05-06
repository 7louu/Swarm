"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function EventsRedirectPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/workspace/automation/runs");
  }, [router]);
  return null;
}


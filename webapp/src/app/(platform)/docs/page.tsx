"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useDocsTreeQuery } from "@/features/docs/queries";

export default function DocsIndexPage() {
  const router = useRouter();
  const { data: tree } = useDocsTreeQuery();

  useEffect(() => {
    if (!tree || tree.length === 0) return;
    const first = tree[0];
    const target =
      first.children.length > 0 ? first.children[0].slug : first.slug;
    if (target) {
      router.replace(`/docs/${target}`);
    }
  }, [tree, router]);

  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 text-muted-foreground">
      <p className="text-sm">Loading documentation...</p>
    </div>
  );
}

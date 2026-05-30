"use client";

import { use } from "react";
import { ApiResponseError } from "@/lib/api";
import { DocsSectionView } from "@/features/docs/components/docs-section-view";
import { useDocsSectionQuery, useDocsMetaQuery } from "@/features/docs/queries";

interface DocsSlugPageProps {
  params: Promise<{ slug: string[] }>;
}

export default function DocsSlugPage({ params }: DocsSlugPageProps) {
  const { slug: slugParts } = use(params);
  const slug = slugParts.join("/");

  const { data: section, isLoading, error } = useDocsSectionQuery(slug);
  const { data: meta } = useDocsMetaQuery();

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="h-5 w-48 animate-pulse rounded bg-muted" />
        <div className="h-8 w-72 animate-pulse rounded bg-muted" />
        <div className="space-y-2 pt-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-4 animate-pulse rounded bg-muted" style={{ width: `${70 + (i % 3) * 10}%` }} />
          ))}
        </div>
      </div>
    );
  }

  if (error || !section) {
    const is404 = error instanceof ApiResponseError && error.status === 404;
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 text-center">
        <p className="font-heading text-lg font-semibold">
          {is404 ? "Section not found" : "Failed to load"}
        </p>
        <p className="text-sm text-muted-foreground">
          {is404
            ? `No documentation section found for "${slug}".`
            : "Something went wrong. Try reloading the page."}
        </p>
      </div>
    );
  }

  if (!meta) {
    return null;
  }

  return <DocsSectionView section={section} meta={meta} />;
}

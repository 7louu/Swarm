"use client";

import { memo } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeSanitize, { defaultSchema } from "rehype-sanitize";
import rehypeHighlight from "rehype-highlight";
import { cn } from "@/lib/utils";
import { MermaidBlock } from "./mermaid-block";
import type { SectionResponse } from "../types";
import { DocsBreadcrumbs } from "./docs-breadcrumbs";
import { DocsPrevNext } from "./docs-prev-next";
import { DocsMetaFooter } from "./docs-meta-footer";
import type { MetaResponse } from "../types";

const sanitizeSchema = {
  ...defaultSchema,
  attributes: {
    ...defaultSchema.attributes,
    code: [...(defaultSchema.attributes?.code ?? []), "className"],
    span: [...(defaultSchema.attributes?.span ?? []), "className"],
  },
};

interface DocsSectionViewProps {
  section: SectionResponse;
  meta: MetaResponse;
  className?: string;
}

function DocsSectionViewImpl({ section, meta, className }: DocsSectionViewProps) {
  return (
    <article className={cn("flex flex-col gap-6", className)}>
      <div className="space-y-1">
        <DocsBreadcrumbs breadcrumbs={section.breadcrumbs} />
        <h1 className="font-heading text-2xl font-semibold tracking-tight">
          {section.title}
        </h1>
        {typeof section.frontmatter.summary === "string" && section.frontmatter.summary && (
          <p className="text-sm text-muted-foreground">{section.frontmatter.summary}</p>
        )}
      </div>

      <div
        className={cn(
          "text-sm leading-relaxed",
          "[&_p]:my-2 first:[&_p]:mt-0 last:[&_p]:mb-0",
          "[&_ul]:my-2 [&_ul]:list-disc [&_ul]:pl-5",
          "[&_ol]:my-2 [&_ol]:list-decimal [&_ol]:pl-5",
          "[&_li]:my-1",
          "[&_h1]:mt-6 [&_h1]:mb-2 [&_h1]:text-xl [&_h1]:font-semibold [&_h1]:font-heading",
          "[&_h2]:mt-5 [&_h2]:mb-2 [&_h2]:text-lg [&_h2]:font-semibold [&_h2]:font-heading",
          "[&_h3]:mt-4 [&_h3]:mb-1 [&_h3]:text-base [&_h3]:font-semibold",
          "[&_a]:text-primary [&_a]:underline [&_a]:underline-offset-2 hover:[&_a]:text-primary/80",
          "[&_code]:rounded [&_code]:bg-muted [&_code]:px-1.5 [&_code]:py-0.5 [&_code]:font-mono [&_code]:text-[0.85em]",
          "[&_pre]:my-3 [&_pre]:overflow-x-auto [&_pre]:rounded-md [&_pre]:bg-muted [&_pre]:p-3",
          "[&_pre_code]:bg-transparent [&_pre_code]:p-0 [&_pre_code]:text-xs",
          "[&_blockquote]:my-2 [&_blockquote]:border-l-2 [&_blockquote]:border-border [&_blockquote]:pl-3 [&_blockquote]:text-muted-foreground",
          "[&_table]:my-3 [&_table]:w-full [&_table]:border-collapse [&_table]:text-xs",
          "[&_th]:border [&_th]:border-border [&_th]:px-2 [&_th]:py-1 [&_th]:text-left [&_th]:font-semibold [&_th]:bg-muted/50",
          "[&_td]:border [&_td]:border-border [&_td]:px-2 [&_td]:py-1",
          "[&_hr]:my-4 [&_hr]:border-border",
        )}
      >
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          rehypePlugins={[rehypeHighlight, [rehypeSanitize, sanitizeSchema]]}
          components={{
            a: ({ ...props }) => (
              <a {...props} target="_blank" rel="noopener noreferrer" />
            ),
            code: ({ className: cls, children, ...props }) => {
              const match = /language-(\w+)/.exec(cls ?? "");
              const lang = match?.[1];
              if (lang === "mermaid" && typeof children === "string") {
                return <MermaidBlock code={children} />;
              }
              return <code className={cls} {...props}>{children}</code>;
            },
          }}
        >
          {section.body_markdown}
        </ReactMarkdown>
      </div>

      <DocsPrevNext neighbors={section.neighbors} />
      <DocsMetaFooter meta={meta} isGenerated={section.generated} lastUpdated={section.last_updated} />
    </article>
  );
}

export const DocsSectionView = memo(DocsSectionViewImpl);

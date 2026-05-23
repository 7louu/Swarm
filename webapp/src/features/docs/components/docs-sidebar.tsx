"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import type { TreeNode } from "../types";

interface DocsSidebarProps {
  tree: TreeNode[];
}

function SidebarNode({ node, depth = 0 }: { node: TreeNode; depth?: number }) {
  const pathname = usePathname();
  const href = node.slug ? `/docs/${node.slug}` : "/docs";
  const active = pathname === href || pathname.startsWith(`${href}/`);
  const hasChildren = node.children.length > 0;

  return (
    <li>
      <Link
        href={href}
        className={cn(
          "group flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm transition-colors",
          "hover:bg-accent hover:text-accent-foreground",
          active
            ? "bg-accent/60 font-medium text-foreground"
            : "text-muted-foreground",
          depth > 0 && "pl-5 text-[0.8rem]",
        )}
      >
        {hasChildren && (
          <ChevronRight className="h-3 w-3 shrink-0 opacity-50 group-hover:opacity-100" />
        )}
        <span className="truncate">{node.title}</span>
      </Link>
      {hasChildren && (
        <ul className="mt-0.5 space-y-0.5">
          {node.children.map((child) => (
            <SidebarNode key={child.slug} node={child} depth={depth + 1} />
          ))}
        </ul>
      )}
    </li>
  );
}

export function DocsSidebar({ tree }: DocsSidebarProps) {
  return (
    <aside className="w-60 shrink-0 overflow-y-auto border-r border-border/60 py-5 pr-2">
      <p className="mb-2 px-2.5 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
        Documentation
      </p>
      <nav aria-label="Docs navigation">
        <ul className="space-y-0.5">
          {tree.map((node) => (
            <SidebarNode key={node.slug} node={node} />
          ))}
        </ul>
      </nav>
    </aside>
  );
}

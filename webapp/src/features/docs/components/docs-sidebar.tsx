"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronRight } from "lucide-react";
import { useState } from "react";
import { cn } from "@/lib/utils";
import type { TreeNode } from "../types";

interface DocsSidebarProps {
  tree: TreeNode[];
}

function isAncestorOrSelf(node: TreeNode, pathname: string): boolean {
  const href = node.slug ? `/docs/${node.slug}` : "/docs";
  if (pathname === href || pathname.startsWith(`${href}/`)) return true;
  return node.children.some((child) => isAncestorOrSelf(child, pathname));
}

function SidebarNode({ node, depth = 0 }: { node: TreeNode; depth?: number }) {
  const pathname = usePathname();
  const href = node.slug ? `/docs/${node.slug}` : "/docs";
  const active = pathname === href;
  const hasChildren = node.children.length > 0;

  const [open, setOpen] = useState(false);

  // A section is shown open if the user toggled it OR the active page is inside it
  const isActiveSubtree = isAncestorOrSelf(node, pathname);
  const isOpen = open || isActiveSubtree;

  return (
    <li>
      <div className={cn("flex items-center", depth > 0 && "pl-3")}>
        {hasChildren ? (
          <button
            onClick={() => setOpen((o) => !o)}
            aria-label={isOpen ? "Collapse section" : "Expand section"}
            className="flex h-6 w-5 shrink-0 items-center justify-center rounded-sm text-muted-foreground transition-colors hover:text-foreground"
          >
            <ChevronRight
              className={cn(
                "h-3 w-3 transition-transform duration-150",
                isOpen && "rotate-90",
              )}
            />
          </button>
        ) : (
          <span className="w-5 shrink-0" />
        )}
        <Link
          href={href}
          className={cn(
            "flex-1 truncate rounded-md px-2 py-1.5 text-sm transition-colors",
            "hover:bg-accent hover:text-accent-foreground",
            active
              ? "bg-accent/60 font-medium text-foreground"
              : "text-muted-foreground",
            depth > 0 && "text-[0.8rem]",
          )}
        >
          {node.title}
        </Link>
      </div>
      {hasChildren && isOpen && (
        <ul className="mt-0.5 space-y-0.5 border-l border-border/40 ml-5">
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

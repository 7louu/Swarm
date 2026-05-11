"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import type { ReactNode } from "react";

import { Checkbox } from "@/components/ui/checkbox";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { cn } from "@/lib/utils";
import type { Density } from "@/features/workspace/hooks/use-density";
import { useDensity } from "@/features/workspace/hooks/use-density";

export interface EntityColumn<T> {
  key: string;
  header: string;
  cell: (row: T) => ReactNode;
  /** Column is sortable on the server. When provided, clicks toggle sort/order. */
  sortKey?: string;
  /** Only visible to admins (e.g., Owner column). */
  adminOnly?: boolean;
  /** Tailwind classes applied to both the head and body cell. */
  className?: string;
  /** Align head/body text. Default: left. */
  align?: "left" | "right";
}

export interface EntitySortState {
  sort?: string;
  order?: "asc" | "desc";
}

export interface EntityListProps<T> {
  columns: EntityColumn<T>[];
  rows: T[] | undefined;
  getRowId: (row: T) => string;
  getRowHref: (row: T) => string;
  /** Called when a row is clicked (not cmd/ctrl click). */
  onRowClick?: (row: T) => void;

  loading?: boolean;
  error?: unknown;

  /** Rendered as the empty state when rows.length === 0 and !loading. */
  emptyState?: ReactNode;

  /** Optional mobile renderer. If omitted, the desktop table is shown at all widths (scrolled). */
  mobileCardRenderer?: (row: T) => ReactNode;

  /** Current user is admin — controls admin-only columns + selection UI. */
  isAdmin?: boolean;

  /** Controlled sort state. When omitted, sort UI is hidden. */
  sort?: EntitySortState;
  onSortChange?: (next: EntitySortState) => void;

  /** Selection (admin-only). */
  selectable?: boolean;
  selectedIds?: Set<string>;
  onSelectionChange?: (next: Set<string>) => void;

  /** Footer slot (usually PaginationBar). */
  footer?: ReactNode;
}

function rowPaddingForDensity(density: Density) {
  return density === "compact" ? "py-2" : "py-3";
}

export function EntityList<T>(props: EntityListProps<T>) {
  const {
    columns,
    rows,
    getRowId,
    getRowHref,
    onRowClick,
    loading,
    error,
    emptyState,
    mobileCardRenderer,
    isAdmin = false,
    sort,
    onSortChange,
    selectable = false,
    selectedIds,
    onSelectionChange,
    footer,
  } = props;

  const { density } = useDensity();
  const router = useRouter();

  const visibleColumns = columns.filter((c) => !c.adminOnly || isAdmin);
  const showSelection = selectable && isAdmin;
  const colSpan = visibleColumns.length + (showSelection ? 1 : 0);

  const toggleSort = (col: EntityColumn<T>) => {
    if (!col.sortKey || !onSortChange) return;
    const isActive = sort?.sort === col.sortKey;
    const nextOrder: "asc" | "desc" = isActive && sort?.order === "asc" ? "desc" : "asc";
    onSortChange({ sort: col.sortKey, order: isActive ? nextOrder : "desc" });
  };

  const toggleRowSelection = (id: string) => {
    if (!onSelectionChange) return;
    const next = new Set(selectedIds ?? []);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    onSelectionChange(next);
  };

  const allSelected =
    showSelection &&
    rows &&
    rows.length > 0 &&
    rows.every((r) => selectedIds?.has(getRowId(r)));
  const someSelected =
    showSelection &&
    rows &&
    rows.some((r) => selectedIds?.has(getRowId(r))) &&
    !allSelected;

  const toggleSelectAll = () => {
    if (!onSelectionChange || !rows) return;
    if (allSelected) {
      onSelectionChange(new Set());
    } else {
      onSelectionChange(new Set(rows.map(getRowId)));
    }
  };

  const handleRowActivate = (
    row: T,
    event?: React.MouseEvent | React.KeyboardEvent
  ) => {
    const href = getRowHref(row);
    if (event && "metaKey" in event && (event.metaKey || event.ctrlKey)) {
      router.push(href);
      return;
    }
    if (onRowClick) {
      onRowClick(row);
    } else {
      router.push(href);
    }
  };

  // ---------- Error ----------
  if (error) {
    return (
      <div className="flex flex-1 flex-col">
        <div className="mx-5 my-6 rounded-xl border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive md:mx-8">
          Something went wrong loading this list.{" "}
          {typeof (error as Error)?.message === "string"
            ? (error as Error).message
            : ""}
        </div>
      </div>
    );
  }

  // ---------- Loading ----------
  if (loading) {
    return <EntityListSkeleton columnCount={colSpan} density={density} />;
  }

  // ---------- Empty ----------
  if (!rows || rows.length === 0) {
    return (
      <div className="flex flex-1 flex-col">
        <div className="flex flex-1 items-center justify-center px-6 py-12">
          {emptyState ?? (
            <p className="text-sm text-muted-foreground">No items yet.</p>
          )}
        </div>
        {footer}
      </div>
    );
  }

  // ---------- Mobile cards ----------
  const mobileList = mobileCardRenderer ? (
    <div className="flex flex-col gap-2 px-4 py-3 md:hidden">
      {rows.map((row, index) => {
        const id = getRowId(row);
        const href = getRowHref(row);
        return (
          <Link
            key={id}
            href={href}
            onClick={(e) => {
              if (onRowClick && !e.metaKey && !e.ctrlKey) {
                e.preventDefault();
                onRowClick(row);
              }
            }}
            style={{ animationDelay: `${Math.min(index, 10) * 30}ms` }}
            className={cn(
              "rounded-xl border border-border/60 bg-card p-4",
              "shadow-[0px_2px_6px_rgba(26,26,30,0.03)] transition-colors",
              "hover:border-border active:bg-muted/40",
              "animate-in fade-in-0 slide-in-from-bottom-1 duration-200 motion-reduce:animate-none"
            )}
          >
            {mobileCardRenderer(row)}
          </Link>
        );
      })}
    </div>
  ) : null;

  // ---------- Desktop table ----------
  const table = (
    <div
      className={cn(
        "overflow-x-auto",
        mobileCardRenderer ? "hidden md:block" : "block"
      )}
    >
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            {showSelection ? (
              <TableHead className="w-8">
                <Checkbox
                  checked={allSelected}
                  indeterminate={!allSelected && someSelected}
                  onCheckedChange={toggleSelectAll}
                  aria-label="Select all rows"
                />
              </TableHead>
            ) : null}
            {visibleColumns.map((col) => {
              const sortable = Boolean(col.sortKey && onSortChange);
              const isActive = sortable && sort?.sort === col.sortKey;
              const Icon = !isActive
                ? ArrowUpDown
                : sort?.order === "asc"
                ? ArrowUp
                : ArrowDown;
              return (
                <TableHead
                  key={col.key}
                  className={cn(
                    col.align === "right" && "text-right",
                    col.className
                  )}
                >
                  {sortable ? (
                    <button
                      type="button"
                      onClick={() => toggleSort(col)}
                      className={cn(
                        "inline-flex items-center gap-1 text-xs font-medium uppercase tracking-wide",
                        isActive
                          ? "text-foreground"
                          : "text-muted-foreground hover:text-foreground"
                      )}
                    >
                      <span>{col.header}</span>
                      <Icon
                        className={cn(
                          "h-3 w-3",
                          !isActive && "opacity-40"
                        )}
                        aria-hidden="true"
                      />
                    </button>
                  ) : (
                    <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                      {col.header}
                    </span>
                  )}
                </TableHead>
              );
            })}
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row, index) => {
            const id = getRowId(row);
            const selected = showSelection ? selectedIds?.has(id) ?? false : false;
            return (
              <TableRow
                key={id}
                data-selected={selected || undefined}
                onClick={(e) => {
                  // Ignore clicks originating from interactive children.
                  const target = e.target as HTMLElement;
                  if (target.closest("a,button,input,[role=checkbox]")) return;
                  handleRowActivate(row, e);
                }}
                style={{ animationDelay: `${Math.min(index, 10) * 25}ms` }}
                className={cn(
                  "cursor-pointer transition-colors",
                  "hover:bg-muted/40",
                  selected && "bg-muted/60",
                  "animate-in fade-in-0 duration-200 motion-reduce:animate-none"
                )}
              >
                {showSelection ? (
                  <TableCell className={cn("w-8", rowPaddingForDensity(density))}>
                    <Checkbox
                      checked={selected}
                      onCheckedChange={() => toggleRowSelection(id)}
                      aria-label="Select row"
                    />
                  </TableCell>
                ) : null}
                {visibleColumns.map((col) => (
                  <TableCell
                    key={col.key}
                    className={cn(
                      rowPaddingForDensity(density),
                      col.align === "right" && "text-right",
                      col.className
                    )}
                  >
                    {col.cell(row)}
                  </TableCell>
                ))}
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );

  return (
    <div className="flex flex-1 flex-col">
      {mobileList}
      {table}
      {footer}
    </div>
  );
}

function EntityListSkeleton({
  columnCount,
  density,
}: {
  columnCount: number;
  density: Density;
}) {
  const rowHeight = density === "compact" ? "h-8" : "h-10";
  const safeCount = Math.max(columnCount, 3);
  return (
    <div className="flex flex-1 flex-col">
      {/* Mobile skeletons */}
      <div className="flex flex-col gap-2 px-4 py-3 md:hidden">
        {Array.from({ length: 6 }).map((_, i) => (
          <div
            key={i}
            className="rounded-xl border border-border/60 bg-card p-4"
          >
            <Skeleton className="mb-2 h-4 w-2/3" />
            <Skeleton className="h-3 w-1/3" />
          </div>
        ))}
      </div>
      {/* Desktop skeletons */}
      <div className="hidden overflow-x-auto md:block">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              {Array.from({ length: safeCount }).map((_, i) => (
                <TableHead key={i}>
                  <Skeleton className="h-3 w-20" />
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {Array.from({ length: 8 }).map((_, r) => (
              <TableRow key={r}>
                {Array.from({ length: safeCount }).map((_, c) => (
                  <TableCell key={c}>
                    <Skeleton className={cn(rowHeight, "w-full max-w-40")} />
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}

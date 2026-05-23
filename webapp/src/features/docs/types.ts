export interface TreeNode {
  slug: string;
  title: string;
  order: number;
  summary: string;
  generated: boolean;
  children: TreeNode[];
}

export interface BreadcrumbItem {
  slug: string;
  title: string;
}

export interface NeighborNodes {
  prev: BreadcrumbItem | null;
  next: BreadcrumbItem | null;
}

export interface SectionResponse {
  slug: string;
  title: string;
  body_markdown: string;
  frontmatter: Record<string, unknown>;
  last_updated: string | null;
  generated: boolean;
  neighbors: NeighborNodes;
  breadcrumbs: BreadcrumbItem[];
}

export interface SearchHit {
  slug: string;
  title: string;
  snippet: string;
  score: number;
  matched_terms: string[];
}

export interface SearchResponse {
  hits: SearchHit[];
  query: string;
  total: number;
}

export interface MetaResponse {
  doc_count: number;
  generated_at: string;
  build_version: string;
}

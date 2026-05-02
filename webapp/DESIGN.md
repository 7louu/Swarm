# Swarm Design System — "The Ethereal Workshop"

> Generated via Google Stitch MCP + curated for Swarm's multi-agent chat platform.
> Source of truth for all UI decisions. AI coding agents should read this file before generating any component.

---

## 1. Overview & Creative North Star

**North Star: "The Ethereal Workshop"**

Swarm is a B2B SaaS platform where five AI agents (Router, Tech Support, Sales, Project Manager, Marketing) collaborate through an intelligent router. The UI must make it immediately obvious *which agent is speaking* and *when a transfer happens* — this is the defining UX challenge of the product.

The aesthetic is inspired by **atoms.dev**, **Linear**, and the **Vercel dashboard**: clean, airy, warm, and trustworthy. We reject the "cinematic command center" look and instead treat the UI as a series of lightweight physical sheets of fine paper — organized, tactile, and breathing with intentional white space.

Premium feel comes from:
- Hyper-precise 1px hairline borders
- Warm neutral surfaces (no pure white, no pure black)
- Modest, friendly typographic hierarchy (weight-driven, not size-dramatic)
- Soft, barely-there shadows on cards
- Pastel agent accents that color-code the AI team without overwhelming the surface

This is a product for business users, not developers. It should feel like a polished tool — approachable, not intimidating.

---

## 2. Colors & Tonal Architecture

### Core palette (both modes)

| Role | CSS Variable | Light Mode | Dark Mode |
| :--- | :--- | :--- | :--- |
| Page background | `--background` | `#FBFAF8` | `#111113` |
| Card / elevated surface | `--card` | `#FFFFFF` | `#1C1C1F` |
| Popover / dropdown surface | `--popover` | `#FFFFFF` | `#1C1C1F` |
| Primary text | `--foreground` | `#1A1A1E` | `#F5F5F5` |
| Muted text | `--muted-foreground` | `#5D605E` | `#9D9DA0` |
| Primary brand / action | `--primary` | `#6366F1` | `#818CF8` |
| Primary text on brand | `--primary-foreground` | `#FFFFFF` | `#111113` |
| Sidebar / subtle tint | `--sidebar` | `#F4F4F1` | `#17171A` |
| Hairline border | `--border` | `#EDEDED` | `#2A2A2E` |
| Input border | `--input` | `#EDEDED` | `#2A2A2E` |
| Focus ring | `--ring` | `#6366F1` | `#818CF8` |
| Muted / hover surface | `--muted` | `#F4F4F1` | `#17171A` |
| Accent surface | `--accent` | `#EDEEEC` | `#1C1C1F` |
| Secondary surface | `--secondary` | `#F4F4F1` | `#17171A` |
| Destructive | `--destructive` | `#A8364B` | `#F97386` |

### Surface hierarchy & nesting

Depth is achieved through tonal stacking, never through solid section-divider lines.

| Layer | Light | Dark | Usage |
| :--- | :--- | :--- | :--- |
| Base (page) | `#FBFAF8` | `#111113` | Root background |
| Low (sidebar) | `#F4F4F1` | `#17171A` | Sidebar, drawer backgrounds |
| Mid (container) | `#EDEEEC` | `#1C1C1F` | Hover states, code blocks |
| High (card) | `#FFFFFF` | `#1C1C1F` | Cards, message containers |
| Highest (float) | `#E7E8E6` | `#25252D` | Tooltips, dropdowns |

**The no-line rule for layout:** Major layout sections (sidebar vs. main area) are separated by background shifts, not 1px lines. Lines are reserved for component-level hairline borders only.

### Agent identity colors

Each agent has a distinct accent used for avatars, agent trail chips, tool-call card left-edge strips, and chat context badges. All are soft pastels — they must harmonize, not compete.

| Agent | CSS Variable | Light Mode | Dark Mode |
| :--- | :--- | :--- | :--- |
| Router | `--agent-router` | `#818CF8` | `#A5B4FC` |
| Tech Support | `--agent-tech` | `#0EA5E9` | `#7DD3FC` |
| Sales | `--agent-sales` | `#10B981` | `#6EE7B7` |
| Project Manager | `--agent-pm` | `#F59E0B` | `#FCD34D` |
| Marketing | `--agent-marketing` | `#F43F5E` | `#FDA4AF` |

Agent colors are also mapped to Tailwind utility classes via `--color-agent-*` in `globals.css`:
- `bg-agent-router`, `text-agent-router`, `border-agent-router`, etc.

### Chart colors (agent identity reuse)

`--chart-1` through `--chart-5` map to the agent accent colors in order: Router, Tech Support, Sales, PM, Marketing.

---

## 3. Typography

**Font stack:** Geist Sans for all UI, Geist Mono strictly for technical/system text.

| Use case | Font |
| :--- | :--- |
| All UI text, headings, body, labels | Geist Sans |
| Agent handles (`@tech_support`) | Geist Mono |
| Tool names (`create_ticket`) | Geist Mono |
| Code snippets | Geist Mono |
| Keyboard shortcuts (`Cmd+Enter`) | Geist Mono |
| Timestamps (optional) | Geist Mono |

### Type scale

| Level | Size | Weight | Notes |
| :--- | :--- | :--- | :--- |
| Display | 3.5rem | 700 | Empty state hero only. Tracking: `-0.02em` |
| Headline | 1.5–2rem | 600–700 | View titles. No all-caps. |
| Title | 1–1.125rem | 500–600 | Section headings, card titles |
| Body | 0.875rem | 400 | Standard UI text |
| Label | 0.75rem | 500 | Badges, status tags, metadata |
| Caption | 0.6875rem | 400 | Timestamps, helper text in muted color |

Hierarchy comes from **weight and color**, not dramatic size jumps. Never use all-caps for labels or buttons.

---

## 4. Spacing

Base unit: **8px**. All spacing should be a multiple of 4px minimum, 8px preferred.

| Token | Value | Usage |
| :--- | :--- | :--- |
| `xs` | 4px | Tight inline gaps (icon + label) |
| `sm` | 8px | Internal component padding |
| `md` | 12px | Between related elements in a list |
| `lg` | 16px | Between unrelated elements, card padding base |
| `xl` | 24px | Between logical groups, section spacing |
| `2xl` | 32px | Between major page sections |
| `3xl` | 48px | Hero/empty state vertical centering |

Never use divider lines between list items. Use 12–16px of vertical white space instead.

---

## 5. Elevation & Depth

No glassmorphism. No backdrop-blur. Depth through physical stacking and soft shadows.

### Card shadow (floating elements)

```
box-shadow: 0px 4px 12px rgba(26, 26, 30, 0.04);   /* Light mode */
box-shadow: 0px 4px 12px rgba(0, 0, 0, 0.40);       /* Dark mode */
```

This is "barely-there" — you feel it, you don't see it as a hard edge. If the shadow is visible at a glance, it's too heavy.

### Border radius

Base radius: `0.5rem` (8px). Scale via CSS calc:

| Token | Value |
| :--- | :--- |
| `rounded-sm` | ~5px |
| `rounded-md` | ~6px |
| `rounded-lg` | 8px (base) |
| `rounded-xl` | ~11px |
| `rounded-2xl` | ~14px |
| `rounded-3xl` | ~18px |
| `rounded-4xl` | ~21px |
| `rounded-full` | 9999px (chips, badges, avatars) |

Cards use 12–16px (rounded-2xl to rounded-3xl). Buttons and inputs use 8px (rounded-lg). Chips and badges use rounded-full.

---

## 6. Components

### Button

| Variant | Light background | Dark background | Text | Border | Radius |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Primary | `#6366F1` | `#818CF8` | White / `#111113` | None | 8px |
| Secondary | Transparent | Transparent | Foreground | 1px `#EDEDED` / `#2A2A2E` | 8px |
| Ghost | Transparent | Transparent | Foreground | None; hover: muted bg | 8px |
| Destructive | `#A8364B` | `#F97386` | White | None | 8px |

No gradient fills on buttons. Solid color only. Primary hover: `#5254CC` light / `#9599FF` dark.

### Card

- Background: `--card` (`#FFFFFF` light / `#1C1C1F` dark)
- Border: 1px hairline `--border`
- Radius: 12–16px
- Shadow: see Elevation section
- Internal padding: minimum 24px
- Never use horizontal dividers inside cards

### Input / Textarea

- Border: 1px `--input` at rest
- Focus: border color → `--primary`, outer halo: `ring-2 ring-primary/10`
- Radius: 8px
- No invisible-until-focus — border is always visible at rest
- Textarea: auto-grow, same border treatment

### Agent Avatar

- Shape: rounded-full (circle)
- Size: 28–32px for message avatars, 20–24px for inline chips
- Background: 15% opacity of the agent's accent color
- Glyph: a simple geometric shape or initial letter in the agent's accent color at full opacity
- Never use photos or emoji

### Agent Trail Chip + Collapsible

When more than one specialist contributes to a single turn, the canonical
assistant bubble (the speaker the user actually hears from) is followed by a
small "with X" chip that expands to reveal the full collaboration trail.

```
[ with Project Manager, Sales  v ]
```

- Background: `--muted/50` (barely tinted)
- Border: 1px `--border`
- Text: Geist Mono, 11px caption, `--muted-foreground`
- Padding: 2px 10px, rounded-full
- Chevron rotates 180deg on expand

When expanded, a panel below the chip lists the trail entries one per line,
each showing the agent labels separated by a `→` arrow plus the supervisor's
short reason in italics. The supervisor itself is never named — entries with
no `from` agent render as "Started with X", and `to: "FINISH"` renders as
"Wrapped up". The chip is suppressed entirely for trivial single-agent turns
(`trail.length < 2`) and for system-style apology bubbles.

### Tool-Call Card

An expandable card embedded within an agent message when the agent invokes a tool:

- Background: `--card` with slight elevation (use `--surface-container-mid` equivalent)
- Border: 1px `--border`
- Radius: 12px
- **Left edge accent strip:** 3px solid line in the calling agent's accent color (`--agent-tech`, etc.)
- Header: tool name in Geist Mono + small expand/collapse chevron icon
- Body (collapsed by default): args and result in a code-block style
- Never show a dramatic glow or heavy shadow — treat it like an IDE hint block

### Chip / Pill / Badge

- Shape: `rounded-full`
- Background: 10% opacity of the relevant accent color
- Text: 100% opacity of the accent color
- Font: Geist Sans label size (0.75rem), medium weight
- Usage: agent domain labels, status tags, suggestion chips on empty state

### Message Bubbles

- **User messages:** right-aligned, `bg-primary/10` bubble (soft indigo tint), rounded-3xl with sharper bottom-right corner, 16px padding
- **Agent messages:** left-aligned, flat — no bubble background. Agent avatar + handle on top, timestamp beside handle in caption + muted color. Message body in standard body text.

### Message Composer

- Multi-line textarea with visible border at rest
- Left side: paperclip icon (attachment), muted color
- Right side: primary send button (solid fill)
- Below: `Cmd+Enter to send` in Geist Mono, caption size, muted color
- Auto-grow: max height ~200px before internal scroll

### Empty State

- Centered vertically and horizontally in the chat area
- Swarm wordmark in Geist Sans, headline weight
- Tagline below: "Your AI team, one conversation." — body size, muted color
- Below: 2×2 grid of suggestion chips, one per agent domain, each with the agent's accent color as chip tint

### Code Block

- Background: `--muted` (one level darker than card)
- Border: 1px `--border`
- Radius: 8px
- Font: Geist Mono, body size
- Subtle syntax highlighting using muted accent colors (avoid neon)
- Horizontal scroll for long lines

---

## 7. Layout

### Main layout structure

```
┌─────────────────────────────────────────────────────┐
│  Sidebar (260px)  │        Chat Area                 │
│                   │  ┌─────────────────────────┐    │
│  Logo/wordmark    │  │  Context bar (agent)    │    │
│  [New chat btn]   │  ├─────────────────────────┤    │
│                   │  │                         │    │
│  Conversations    │  │   Message list          │    │
│  ─ Today          │  │   (scrollable)          │    │
│  ─ Yesterday      │  │                         │    │
│  ─ Previous 7d    │  ├─────────────────────────┤    │
│                   │  │   Composer              │    │
│  [User profile]   │  └─────────────────────────┘    │
└─────────────────────────────────────────────────────┘
```

### Sidebar

- Width: 260px, collapsible to icon-rail (48px)
- Background: `--sidebar` (slightly tinted from main background, no explicit border on the right — use background shift to separate)
- Sections: wordmark top, new chat button, conversation list (scrollable), user profile pinned to bottom
- Conversation list items: conversation title in body text, small agent accent dot indicating the last active agent, timestamp in caption + muted. No dividers between items.

### Chat area

- Context bar: 48px tall, shows active agent avatar + `@handle` in Geist Mono + domain label in Geist Sans + status dot. Background: `--background`.
- Message list: max-width 720px, centered, scrollable
- Composer: sticky to bottom, max-width 720px centered, 16px padding around

### Responsive behavior

- Desktop (≥1280px): sidebar always visible, full chat area
- Tablet (768–1279px): sidebar collapses to icon-rail by default, toggle to expand
- Mobile (<768px): sidebar becomes a bottom sheet drawer, chat area is full-width. Composer stays fixed at bottom.

---

## 8. Do's and Don'ts

### Do

- **Use Geist Mono** for every `@agent_handle`, `tool_name`, keyboard shortcut, and code snippet
- **Use hairline borders** (1px, `--border`) on cards, inputs, and component containers
- **Use background shifts** to separate layout regions (sidebar vs. main) — no divider lines for layout
- **Use soft drop shadows** on floating cards and modals — see the Elevation section
- **Keep grays warm** — all neutral values have a subtle brown/warm tint, never blue-gray
- **Use agent accent colors** consistently: avatar, transfer chip, tool-call edge strip, context bar badge all use the same agent color
- **Give everything at least 8px radius** — `radius: none` is not allowed anywhere

### Don't

- **Don't use glassmorphism** or `backdrop-blur` anywhere in the product
- **Don't use all-caps** for buttons, labels, or section headings
- **Don't use gradient-filled buttons** — solid flat fill only
- **Don't use high-contrast shadows** — if the shadow is visible at a glance, it's too heavy
- **Don't use pure `#000000`** for text or `#FFFFFF` as the page background — always use the soft variants
- **Don't mix agent accent colors** — each agent owns exactly one accent across the entire product
- **Don't use heavy borders** for layout sections — use background tonal shifts

---

## 9. AI Agent Prompt Guide

When generating Swarm UI components, use this condensed prompt as context:

```
Design system: "The Ethereal Workshop" — atoms.dev + Linear aesthetic.
Primary color: #6366F1 (light) / #818CF8 (dark).
Background: #FBFAF8 (light) / #111113 (dark).
Cards: white with 1px hairline border #EDEDED (light) / #1C1C1F / #2A2A2E (dark). Radius 12-16px.
Buttons: solid flat fill, no gradients. 8px radius.
Fonts: Geist Sans for all UI. Geist Mono ONLY for @handles, tool names, code, shortcuts.
Shadows: 0px 4px 12px rgba(26,26,30,0.04) light / rgba(0,0,0,0.4) dark. Soft, not dramatic.
No glassmorphism. No backdrop-blur. No all-caps labels. No pure black/white surfaces.
Agent colors (light/dark): Tech #0EA5E9/#7DD3FC, Sales #10B981/#6EE7B7, PM #F59E0B/#FCD34D, Marketing #F43F5E/#FDA4AF.
Agent trail chip: small "with <agent>" pill in Geist Mono below an assistant bubble when 2+ specialists collaborated; clicking expands a panel listing the hop trail with arrows. Supervisor and router are never surfaced.
Tool-call card: elevated card with 3px left-edge strip in calling agent's color.
User messages: right-aligned soft indigo bubble. Agent messages: flat left-aligned text with avatar above.
```

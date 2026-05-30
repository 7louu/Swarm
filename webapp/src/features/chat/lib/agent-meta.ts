import { createAvatar, type Options as CoreOptions } from "@dicebear/core";
import { openPeeps } from "@dicebear/collection";
import type { Options as PeepsOptions } from "@dicebear/open-peeps";

import type { AgentName } from "@/types";

export interface AgentMeta {
  name: AgentName;
  handle: string;
  label: string;
  initial: string;
  firstName: string;
  role: string;
  accentHex: string;
  tokenClass: {
    text: string;
    bg: string;
    bgSoft: string;
    border: string;
  };
  avatarUri: string;
}

type AvatarOpts = Partial<PeepsOptions & CoreOptions>;

function buildAvatar(opts: AvatarOpts): string {
  return createAvatar(openPeeps, {
    radius: 50,
    backgroundType: ["solid"],
    ...opts,
  } as Parameters<typeof createAvatar<PeepsOptions>>[1]).toDataUri();
}

const CLEMENT_AVATAR = buildAvatar({
  seed: "Clement",
  backgroundColor: ["bae6fd", "e0f2fe"],
  head: ["short1", "short2", "short3", "short4", "short5", "pomp", "flatTop"],
  facialHairProbability: 100,
  facialHair: ["full2", "goatee1", "goatee2"],
  accessoriesProbability: 100,
  accessories: ["glasses", "glasses2", "glasses3"],
  face: ["calm", "smile", "cute"],
});

const NATHALIE_AVATAR = buildAvatar({
  seed: "Nathalie",
  backgroundColor: ["a7f3d0", "d1fae5"],
  head: [
    "mediumStraight",
    "medium1",
    "medium2",
    "medium3",
    "mediumBangs",
    "mediumBangs2",
  ],
  facialHairProbability: 0,
  accessoriesProbability: 20,
  accessories: ["glasses"],
  face: ["smile", "smileBig", "cute"],
});

const EVA_AVATAR = buildAvatar({
  seed: "Eva",
  backgroundColor: ["fde68a", "fef3c7"],
  head: ["bun", "buns", "long", "longBangs", "mediumStraight", "twists"],
  facialHairProbability: 0,
  accessoriesProbability: 30,
  accessories: ["glasses2", "glasses4"],
  face: ["calm", "serious", "smile"],
});

const JULIE_AVATAR = buildAvatar({
  seed: "Julie",
  backgroundColor: ["fecdd3", "fda4af"],
  head: ["longCurly", "longAfro", "afro", "bangs", "longBangs", "twists2"],
  facialHairProbability: 0,
  accessoriesProbability: 0,
  face: ["smileBig", "cute", "smileLOL"],
});

const UNKNOWN_AVATAR = buildAvatar({
  seed: "swarm",
  backgroundColor: ["e5e7eb", "f3f4f6"],
});

export const AGENT_META: Record<AgentName, AgentMeta> = {
  tech_support: {
    name: "tech_support",
    handle: "@tech_support",
    label: "Tech Support",
    initial: "C",
    firstName: "Clement",
    role: "Chief Technology Officer",
    accentHex: "#0369A1",
    tokenClass: {
      text: "text-agent-tech",
      bg: "bg-agent-tech",
      bgSoft: "bg-agent-tech/15",
      border: "border-agent-tech",
    },
    avatarUri: CLEMENT_AVATAR,
  },
  sales: {
    name: "sales",
    handle: "@sales",
    label: "Sales",
    initial: "N",
    firstName: "Nathalie",
    role: "Sales Specialist",
    accentHex: "#10B981",
    tokenClass: {
      text: "text-agent-sales",
      bg: "bg-agent-sales",
      bgSoft: "bg-agent-sales/15",
      border: "border-agent-sales",
    },
    avatarUri: NATHALIE_AVATAR,
  },
  project_manager: {
    name: "project_manager",
    handle: "@project_manager",
    label: "Project Manager",
    initial: "E",
    firstName: "Eva",
    role: "Chief Operation Officer",
    accentHex: "#F59E0B",
    tokenClass: {
      text: "text-agent-pm",
      bg: "bg-agent-pm",
      bgSoft: "bg-agent-pm/15",
      border: "border-agent-pm",
    },
    avatarUri: EVA_AVATAR,
  },
  marketing: {
    name: "marketing",
    handle: "@marketing",
    label: "Marketing",
    initial: "J",
    firstName: "Julie",
    role: "Marketing Specialist",
    accentHex: "#F43F5E",
    tokenClass: {
      text: "text-agent-marketing",
      bg: "bg-agent-marketing",
      bgSoft: "bg-agent-marketing/15",
      border: "border-agent-marketing",
    },
    avatarUri: JULIE_AVATAR,
  },
};

const UNKNOWN_META: AgentMeta = {
  name: "tech_support",
  handle: "@swarm",
  label: "Assistant",
  initial: "?",
  firstName: "Swarm",
  role: "AI Assistant",
  accentHex: "#9D9DA0",
  tokenClass: {
    text: "text-muted-foreground",
    bg: "bg-muted",
    bgSoft: "bg-muted",
    border: "border-border",
  },
  avatarUri: UNKNOWN_AVATAR,
};

export function getAgentMeta(name: AgentName | null | undefined): AgentMeta {
  if (!name) return UNKNOWN_META;
  return AGENT_META[name] ?? UNKNOWN_META;
}
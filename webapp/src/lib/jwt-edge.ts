export type SessionClaims = {
  sub: string;
  role: "user" | "admin" | "platform_admin";
  exp: number;
  iat: number;
};

function base64UrlDecode(input: string): string {
  const padded = input.replace(/-/g, "+").replace(/_/g, "/");
  const pad = padded.length % 4 === 0 ? "" : "=".repeat(4 - (padded.length % 4));
  return atob(padded + pad);
}

export function decodeSessionClaims(token: string): SessionClaims | null {
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return null;
    const json = base64UrlDecode(parts[1]);
    const claims = JSON.parse(json) as SessionClaims;
    if (typeof claims.sub !== "string" || typeof claims.role !== "string") {
      return null;
    }
    if (typeof claims.exp === "number" && Date.now() / 1000 > claims.exp) {
      return null;
    }
    return claims;
  } catch {
    return null;
  }
}

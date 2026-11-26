import { describe, expect, it } from "vitest";
import { notifText } from "../src/lib/notif";
import { toQuery, EMPTY } from "../src/components/Filters";
import en from "../messages/en.json"; import kn from "../messages/kn.json";

const mk = (m: any) => { const get = (k: string) => k.split(".").reduce((a: any, p) => a?.[p], m); return (k: string, v?: any) => Object.entries(v ?? {}).reduce((s: string, [x, y]) => s.replace(`{${x}}`, String(y)), get(k) ?? k); };

describe("notification text is built from the kind", () => {
  it("English status change", () => expect(notifText(mk(en), k => (en.status as any)[k], { kind: "status_in_progress" })).toBe("Status changed to In progress"));
  it("Kannada status change uses Kannada status word", () => expect(notifText(mk(kn), k => (kn.status as any)[k], { kind: "status_resolved" })).toContain("ಪರಿಹಾರವಾಗಿದೆ"));
  it("reporter-originated change", () => expect(notifText(mk(en), k => (en.status as any)[k], { kind: "reporter_reopened" })).toContain("Reopened"));
  it("unknown kinds fall back to the stored body", () => expect(notifText(mk(en), k => k, { kind: "custom", body: "Hello" })).toBe("Hello"));
});

describe("filters", () => {
  it("only non-empty filters become query parameters", () => expect(toQuery({ ...EMPTY, priority: "high", date_from: "2026-01-01" }).toString()).toBe("date_from=2026-01-01&priority=high"));
});

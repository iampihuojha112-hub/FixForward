import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("../src/lib/supabase", () => ({ supabase: { auth: { getSession: async () => ({ data: { session: { access_token: "tok" } } }) } } }));
import { api, ApiError } from "../src/lib/api";

afterEach(() => vi.restoreAllMocks());
describe("api client", () => {
  it("sends the bearer token", async () => {
    const f = vi.fn(async () => new Response(JSON.stringify({ ok: 1 }), { status: 200 })); vi.stubGlobal("fetch", f);
    await api("/x"); expect((f.mock.calls[0] as any)[1].headers.Authorization).toBe("Bearer tok");
  });
  it("surfaces the server's message on errors", async () => {
    vi.stubGlobal("fetch", async () => new Response(JSON.stringify({ detail: "Computer Vision model is not configured or loaded." }), { status: 503 }));
    await expect(api("/cv")).rejects.toMatchObject({ status: 503, message: "Computer Vision model is not configured or loaded." });
    await expect(api("/cv")).rejects.toBeInstanceOf(ApiError);
  });
});

import { test, expect } from "@playwright/test";

const PW = "SynthE2E#8421";

async function reg(api, name, email, role) {
  const r = await api.post("/api/v1/auth/register", {
    data: { name, email, role, password: PW },
  });
  expect(r.status()).toBe(201);
  return await r.json();
}

test.describe("Modules 8 & 9 — PLKI Firm Separation, Grant Limits & Revision Revocation", () => {
  test("cross-firm lawyer cannot view/search/share, reader cannot download/view old version, v2 wipes grant, owner deletes", async ({
    playwright,
  }) => {
    const ctx = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });
    const ts = Date.now();
    const srA = await reg(ctx, "Senior Firm A", `plki-sra-${ts}@example.com`, "senior");
    const jrA = await reg(ctx, "Junior Firm A", `plki-jra-${ts}@example.com`, "junior");
    const srB = await reg(ctx, "Senior Firm B", `plki-srb-${ts}@example.com`, "senior");

    const hdrA = { Authorization: `Bearer ${srA.access_token}` };
    const hdrJ = { Authorization: `Bearer ${jrA.access_token}` };
    const hdrB = { Authorization: `Bearer ${srB.access_token}` };

    // Create two separate firms
    const firmA = await (await ctx.post("/api/v1/firms", { headers: hdrA, data: { name: "Chamber Alpha" } })).json();
    const firmB = await (await ctx.post("/api/v1/firms", { headers: hdrB, data: { name: "Chamber Beta" } })).json();
    expect(firmA.firm_id).not.toBe(firmB.firm_id);
    expect(
      (await ctx.post(`/api/v1/firms/${firmA.firm_id}/members`, { headers: hdrA, data: { email: jrA.user.email } })).ok()
    ).toBeTruthy();

    // Senior A uploads private reference v1
    const up = await ctx.post("/api/v1/knowledge", {
      headers: hdrA,
      multipart: {
        metadata: JSON.stringify({ title: "Alpha Secret Precedent", category: "Note", standing: "Reviewed" }),
        note: "Alpha chamber exclusive marker ORCHID-551.",
      },
    });
    expect(up.status()).toBe(200);
    const ref = await up.json();
    expect(ref.revision).toBe(1);

    // Firm B lawyer CANNOT list, read, search, share, or delete Firm A's reference
    expect((await ctx.get(`/api/v1/knowledge/${ref.id}`, { headers: hdrB })).status()).toBe(404);
    expect((await ctx.delete(`/api/v1/knowledge/${ref.id}`, { headers: hdrB })).status()).toBe(404);
    const srchB = await (
      await ctx.post("/api/v1/knowledge/search", {
        headers: hdrB,
        data: { query: "ORCHID-551" },
      })
    ).json();
    expect(srchB.sources).toHaveLength(0);

    // Senior A shares v1 with Junior A in Firm A
    const sh = await ctx.post(
      `/api/v1/knowledge/${ref.id}/share/${jrA.user.user_id}?firm=${firmA.firm_id}&version=1`,
      { headers: hdrA }
    );
    expect(sh.status()).toBe(200);

    // Junior A can READ current text, CANNOT download original (403)
    expect((await ctx.get(`/api/v1/knowledge/${ref.id}`, { headers: hdrJ })).status()).toBe(200);
    expect((await ctx.get(`/api/v1/knowledge/${ref.id}?download=true`, { headers: hdrJ })).status()).toBe(403);

    // Senior A cannot share cross-firm with Senior B under Firm A (403)
    expect(
      (
        await ctx.post(
          `/api/v1/knowledge/${ref.id}/share/${srB.user.user_id}?firm=${firmA.firm_id}&version=1`,
          { headers: hdrA }
        )
      ).status()
    ).toBe(403);

    // Re-indexing to v2 MUST automatically wipe existing grant to Junior A
    const v2 = await ctx.post("/api/v1/knowledge", {
      headers: hdrA,
      multipart: {
        rid: String(ref.id),
        version: "1",
        metadata: JSON.stringify({ title: "Alpha Secret Precedent", category: "Note", standing: "Reviewed" }),
        note: "Alpha chamber revised edition v2 ORCHID-772.",
      },
    });
    expect(v2.status()).toBe(200);
    expect((await v2.json()).revision).toBe(2);

    // Junior A immediately loses access to v2 AND cannot read old v1
    expect((await ctx.get(`/api/v1/knowledge/${ref.id}`, { headers: hdrJ })).status()).toBe(404);
    expect((await ctx.get(`/api/v1/knowledge/${ref.id}?version=1`, { headers: hdrJ })).status()).toBe(404);

    // Owner deletes reference completely
    expect((await ctx.delete(`/api/v1/knowledge/${ref.id}`, { headers: hdrA })).status()).toBe(200);
    expect((await ctx.get(`/api/v1/knowledge/${ref.id}`, { headers: hdrA })).status()).toBe(404);
    await ctx.dispose();
  });
});

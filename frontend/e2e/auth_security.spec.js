import { test, expect } from "@playwright/test";

const PW = "SynthE2E#8421";

async function registerApi(api, name, email, role) {
  const res = await api.post("/api/v1/auth/register", {
    data: { name, email, role, password: PW },
  });
  expect(res.status()).toBe(201);
  return await res.json();
}

test.describe("Modules 1, 3 & 12 — Authentication, Roles & Security", () => {
  test("invalid login shows error, unauthenticated routes redirect, and cookie mode hides tokens", async ({
    page,
    playwright,
  }) => {
    const email = `auth-ui-${Date.now()}@example.com`;
    const api = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });
    await registerApi(api, "Auth Test Senior", email, "senior");
    await api.dispose();

    // Unauthenticated protected route redirects to /login
    await page.goto("/cases");
    await expect(page).toHaveURL(/\/login$/);
    await page.goto("/knowledge");
    await expect(page).toHaveURL(/\/login$/);

    // Invalid password rejected by backend and surfaced in UI
    await page.getByLabel("Email", { exact: true }).fill(email);
    await page.getByLabel("Password", { exact: true }).fill("WrongPass#9999");
    const badLogin = page.waitForResponse((r) => r.url().endsWith("/auth/login"));
    await page.locator('button[type="submit"]').click();
    expect((await badLogin).status()).toBe(401);
    await expect(page.getByText(/invalid|incorrect|unauthorized/i).first()).toBeVisible();

    // Valid cookie-mode login returns null access_token/refresh_token in JSON
    await page.getByLabel("Password", { exact: true }).fill(PW);
    const okLogin = page.waitForResponse((r) => r.url().endsWith("/auth/login"));
    await page.locator('button[type="submit"]').click();
    const loginResp = await okLogin;
    expect(loginResp.status()).toBe(200);
    const body = await loginResp.json();
    expect(body.access_token).toBeNull();
    expect(body.refresh_token).toBeNull();
    await expect(page).toHaveURL(/\/dashboard$/);
  });

  test("RBAC blocks public_user role from cases, knowledge, and admin APIs/pages", async ({ page }) => {
    const email = `client-rbac-${Date.now()}@example.com`;
    const auth = await registerApi(page.request, "Public User", email, "public_user");
    const hdr = { Authorization: `Bearer ${auth.access_token}` };

    expect((await page.request.get("/api/v1/cases", { headers: hdr })).status()).toBe(403);
    expect((await page.request.get("/api/v1/knowledge", { headers: hdr })).status()).toBe(403);
    expect((await page.request.get("/api/v1/admin/users", { headers: hdr })).status()).toBe(403);

    // UI blocks public_user from lawyer-only pages via Access Denied (RBAC)
    await page.goto("/cases");
    await expect(page.getByText("Access Denied (RBAC)")).toBeVisible();
    await page.goto("/knowledge");
    await expect(page.getByText("Access Denied (RBAC)")).toBeVisible();
  });

  test("CSRF protection rejects cookie-auth mutation missing X-CSRF-Token", async ({ page, context }) => {
    const email = `csrf-${Date.now()}@example.com`;
    await page.goto("/login");
    const reg = await page.request.post("/api/v1/auth/register", {
      headers: { "X-Session-Mode": "cookie" },
      data: { name: "CSRF Counsel", email, role: "senior", password: PW },
    });
    expect(reg.status()).toBe(201);
    const cookies = await context.cookies();
    expect(cookies.some((c) => c.name === "nyaya_access_token")).toBeTruthy();

    // Mutation without X-CSRF-Token header must fail 403
    const noCsrf = await page.request.post("/api/v1/cases", {
      data: { title: "Should Fail CSRF", category: "Civil" },
    });
    expect(noCsrf.status()).toBe(403);

    // Mutation WITH matching X-CSRF-Token succeeds
    const csrfCookie = cookies.find((c) => c.name === "nyaya_csrf_token");
    expect(csrfCookie).toBeTruthy();
    const withCsrf = await page.request.post("/api/v1/cases", {
      headers: { "X-CSRF-Token": csrfCookie.value },
      data: { title: "Allowed CSRF Case", category: "Civil" },
    });
    expect(withCsrf.status()).toBe(201);
  });

  test("refresh token rotation detects replay attack and revokes all sessions", async ({
    playwright,
  }) => {
    const ctx = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });
    const email = `replay-${Date.now()}@example.com`;
    const reg = await registerApi(ctx, "Replay Counsel", email, "senior");
    const oldRefresh = reg.refresh_token;
    const oldAccess = reg.access_token;

    // Legitimate rotation
    const rot1 = await ctx.post("/api/v1/auth/refresh", {
      data: { refresh_token: oldRefresh },
    });
    expect(rot1.status()).toBe(200);
    const rotated = await rot1.json();
    expect(rotated.access_token).toBeTruthy();

    // Replay of OLD refresh token must fail 401 and revoke ALL tokens for user
    const replay = await ctx.post("/api/v1/auth/refresh", {
      data: { refresh_token: oldRefresh },
    });
    expect(replay.status()).toBe(401);

    // Both old and newly rotated access tokens must now be invalid
    expect(
      (await ctx.get("/api/v1/auth/me", { headers: { Authorization: `Bearer ${oldAccess}` } })).status()
    ).toBe(401);
    expect(
      (
        await ctx.get("/api/v1/auth/me", {
          headers: { Authorization: `Bearer ${rotated.access_token}` },
        })
      ).status()
    ).toBe(401);
    await ctx.dispose();
  });

  test("cross-lawyer IDOR isolation blocks access to another lawyer's case and confidential docs", async ({
    playwright,
  }) => {
    const ctx = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });
    const a = await registerApi(ctx, "Lawyer A", `idor-a-${Date.now()}@example.com`, "senior");
    const b = await registerApi(ctx, "Lawyer B", `idor-b-${Date.now()}@example.com`, "senior");
    const hdrA = { Authorization: `Bearer ${a.access_token}` };
    const hdrB = { Authorization: `Bearer ${b.access_token}` };

    const c = await ctx.post("/api/v1/cases", {
      headers: hdrA,
      data: { title: "Confidential Merger A", category: "Corporate", client_name: "Secret Client A" },
    });
    expect(c.status()).toBe(201);
    const caseId = (await c.json()).case_id;

    // Lawyer B cannot read, modify, or RAG-query Lawyer A's case
    expect((await ctx.get(`/api/v1/cases/${caseId}`, { headers: hdrB })).status()).toBe(403);
    expect(
      (
        await ctx.patch(`/api/v1/cases/${caseId}`, {
          headers: hdrB,
          data: { title: "Tampered" },
        })
      ).status()
    ).toBe(403);
    expect(
      (await ctx.get(`/api/v1/documents/case/${caseId}`, { headers: hdrB })).status()
    ).toBe(403);
    expect(
      (
        await ctx.post(`/api/v1/rag/cases/${caseId}/query`, {
          headers: hdrB,
          data: { query: "Secret Client A" },
        })
      ).status()
    ).toBe(403);
    await ctx.dispose();
  });
});

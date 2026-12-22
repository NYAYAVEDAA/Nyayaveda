import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const PW = "SynthE2E#8421";
const PDF_BUF = fs.readFileSync(path.resolve("e2e/fixtures/case_bundle.pdf"));

test.describe("Extended Coverage — Onboarding, Admin Governance & Multilingual", () => {
  test("RegisterPage duplicate handling & OnboardingPage OTP verification / invalid OTP lockout", async ({
    page,
    playwright,
  }) => {
    test.setTimeout(90000);
    const ts = Date.now();
    const api = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });

    // Create Senior Lawyer sponsor
    const srEmail = `onb-sr-${ts}@example.com`;
    const srReg = await (
      await api.post("/api/v1/auth/register", {
        data: { name: "Sponsor Senior", email: srEmail, role: "senior", password: PW },
      })
    ).json();
    const srHdr = { Authorization: `Bearer ${srReg.access_token}` };
    const srProf = await api.put("/api/v1/lawyers/profile", {
      headers: srHdr,
      data: {
        bar_council: "Bar Council of Telangana",
        enrollment_no: `TS/SR/${ts}`,
        specialization: "Civil Law",
        jurisdiction: "Telangana High Court",
        location: "Hyderabad",
        experience_years: 15,
      },
    });
    expect([200, 201]).toContain(srProf.status());
    const srLawyerId = (await srProf.json()).lawyer_id;
    const srDoc = await api.post("/api/v1/lawyers/profile/document", {
      headers: srHdr,
      multipart: { file: { name: "sr_bar.pdf", mimeType: "application/pdf", buffer: PDF_BUF } },
    });
    expect([200, 201]).toContain(srDoc.status());
    const admLogin = await api.post("/api/v1/auth/login", {
      data: { email: "smoke@example.com", password: "TestOnly#9274" },
    });
    const admHdr = { Authorization: `Bearer ${(await admLogin.json()).access_token}` };
    const srVer = await api.patch(`/api/v1/admin/lawyers/${srLawyerId}/verify`, {
      headers: admHdr,
      data: { verification_status: "verified", verification_notes: "E2E sponsor verified" },
    });
    expect(srVer.status()).toBe(200);
    const jrEmail = `onb-jr-${ts}@example.com`;
    await api.dispose();

    // Duplicate registration rejected cleanly on RegisterPage UI
    await page.goto("/register");
    await page.getByLabel("Account Role").selectOption("junior");
    await page.getByLabel("Full Name").fill("Duplicate Senior");
    await page.getByLabel("Email").fill(srEmail);
    await page.locator("#register-password").fill(PW);
    const dupResp = page.waitForResponse((r) => r.url().endsWith("/auth/register"));
    await page.locator('button[type="submit"]').click();
    expect((await dupResp).status()).toBe(409);
    await expect(page.getByText(/already registered|exists/i).first()).toBeVisible();

    // Register fresh Junior via UI
    await page.getByLabel("Full Name").fill("New Junior");
    await page.getByLabel("Email").fill(jrEmail);
    const okReg = page.waitForResponse((r) => r.url().endsWith("/auth/register"));
    await page.locator('button[type="submit"]').click();
    expect((await okReg).status()).toBe(201);

    // Submit Senior-sponsored onboarding request through OnboardingPage UI
    await page.goto("/onboarding");
    await page.getByPlaceholder(/Your Enrollment No/).fill(`TS/NEW/${ts}`);
    await page.getByPlaceholder("Senior Lawyer Email or Enrollment No").fill(srEmail);
    const onbResp = page.waitForResponse((r) => r.url().endsWith("/onboarding/request"));
    await page.getByRole("button", { name: "Submit Onboarding Request" }).click();
    const onbStatus = await onbResp;
    expect(onbStatus.status()).toBe(201);
    const onbBody = await onbStatus.json();
    // Ensure raw OTP is NEVER exposed in API response!
    expect(JSON.stringify(onbBody)).not.toMatch(/"otp"\s*:\s*"\d{6}"|"otp_code"/i);
    await expect(page.getByText(/verification OTP has been dispatched/i)).toBeVisible();

    // Log in as Senior -> Senior OTP Approvals tab -> enter INVALID OTP
    const api2 = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });
    await page.goto("/login");
    await page.getByLabel("Email", { exact: true }).fill(srEmail);
    await page.getByLabel("Password", { exact: true }).fill(PW);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/dashboard$/);
    await page.goto("/onboarding");
    await expect(page.getByPlaceholder("Enter 6-digit OTP...")).toBeVisible({ timeout: 15000 });
    await page.getByPlaceholder("Enter 6-digit OTP...").fill("000000");
    const badOtp = page.waitForResponse((r) => r.url().includes("/senior-verify-otp"));
    await page.getByRole("button", { name: /Verify OTP & Link Junior/i }).click();
    expect([400, 401, 422]).toContain((await badOtp).status());
    await expect(page.getByText(/invalid|incorrect|expired|failed/i).first()).toBeVisible();

    // Repeat wrong OTP attempts to confirm lockout protection works
    let lockedOut = false;
    for (let i = 0; i < 6; i++) {
      const r = await api2.post(`/api/v1/onboarding/${onbBody.onboarding_id}/senior-verify-otp`, {
        headers: srHdr,
        data: { otp: "111111", approve: true },
      });
      if ([423, 429].includes(r.status()) || (await r.text()).toLowerCase().includes("lock")) {
        lockedOut = true;
        break;
      }
    }
    expect(lockedOut).toBeTruthy();
    await api2.dispose();
  });

  test("AdminDashboardPage enforces RBAC, displays users/audit/AI runs/onboarding & exports CSV", async ({
    page,
    playwright,
  }) => {
    const api = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });
    const srEmail = `nonadmin-${Date.now()}@example.com`;
    const sr = await (
      await api.post("/api/v1/auth/register", {
        data: { name: "Non Admin", email: srEmail, role: "senior", password: PW },
      })
    ).json();
    const srHdr = { Authorization: `Bearer ${sr.access_token}` };
    expect((await api.get("/api/v1/admin/users", { headers: srHdr })).status()).toBe(403);
    expect((await api.get("/api/v1/admin/audit-logs", { headers: srHdr })).status()).toBe(403);
    await api.dispose();

    // Log in as Non-Admin in UI -> /admin blocked
    await page.goto("/login");
    await page.getByLabel("Email", { exact: true }).fill(srEmail);
    await page.getByLabel("Password", { exact: true }).fill(PW);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/dashboard$/);
    await page.goto("/admin");
    await expect(page.getByText("Access Denied (RBAC)")).toBeVisible();

    // Log in as Admin -> exercise all governance tabs + CSV export
    await page.goto("/login");
    await page.getByLabel("Email", { exact: true }).fill("smoke@example.com");
    await page.getByLabel("Password", { exact: true }).fill("TestOnly#9274");
    await page.locator('button[type="submit"]').click();
    await expect(page.getByText("Admin Governance Console")).toBeVisible({ timeout: 15000 });

    await page.getByRole("button", { name: /Users & Roles/i }).click();
    await expect(page.getByRole("cell", { name: "smoke@example.com" })).toBeVisible({ timeout: 15000 });
    await expect(page.locator("table tbody tr").first()).toBeVisible();

    await page.getByRole("button", { name: /Audit Logs/i }).click();
    await expect(page.getByText(/USER_REGISTERED|LOGIN_SUCCESS/i).first()).toBeVisible();
    const csvResp = page.waitForResponse((r) => r.url().includes("/admin/audit-logs/export"));
    await page.getByRole("button", { name: /Export Audit CSV/i }).click();
    expect((await csvResp).status()).toBe(200);

    await page.getByRole("button", { name: /AI Runs/i }).click();
    await page.getByRole("button", { name: /Onboarding/i }).click();
  });

  test("MultilingualPage detects English, Hindi & Telugu scripts, translates & handles errors", async ({
    page,
    playwright,
  }) => {
    const api = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });
    const mlEmail = `ml-${Date.now()}-${Math.floor(Math.random() * 10000)}@example.com`;
    expect(
      (
        await api.post("/api/v1/auth/register", {
          data: { name: "ML Advocate", email: mlEmail, role: "advocate", password: PW },
        })
      ).status()
    ).toBe(201);
    await api.dispose();

    await page.goto("/login");
    await page.getByLabel("Email", { exact: true }).fill(mlEmail);
    await page.getByLabel("Password", { exact: true }).fill(PW);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 15000 });

    await page.goto("/multilingual");
    const box = page.getByPlaceholder(/Paste legal notice/);

    // English -> Hindi
    await box.fill("The accused filed a bail application under Section 480.");
    await page.getByRole("button", { name: "Detect Language" }).click();
    await expect(page.getByText(/Detected:\s*English/i)).toBeVisible();
    await page.getByRole("button", { name: "Translate" }).click();
    await expect(page.getByText(/English → Hindi/i)).toBeVisible();

    // Hindi detection
    await box.fill("अभियुक्त ने जमानत आवेदन दाखिल किया।");
    await page.getByRole("button", { name: "Detect Language" }).click();
    await expect(page.getByText(/Detected:\s*Hindi/i)).toBeVisible();

    // Telugu detection & translation
    await box.fill("నిందితుడు బెయిల్ పిటిషన్ దాఖలు చేశారు.");
    await page.getByRole("button", { name: "Detect Language" }).click();
    await expect(page.getByText(/Detected:\s*Telugu/i)).toBeVisible();
    await page.locator("select").first().selectOption("English");
    await page.getByRole("button", { name: "Translate" }).click();
    await expect(page.getByText(/Telugu → English/i)).toBeVisible();

    // Simulated backend error surfaces cleanly in UI
    await page.route("**/multilingual/translate", (route) =>
      route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "Translation unavailable" }) })
    );
    await page.getByRole("button", { name: "Translate" }).click();
    await expect(page.getByText("Translation unavailable")).toBeVisible();
  });
});

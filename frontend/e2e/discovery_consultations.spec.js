import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const PW = "SynthE2E#8421";
const PDF_BUF = fs.readFileSync(path.resolve("e2e/fixtures/case_bundle.pdf"));

async function loginAdmin(api) {
  const r = await api.post("/api/v1/auth/login", {
    data: { email: "smoke@example.com", password: "TestOnly#9274" },
  });
  expect(r.status()).toBe(200);
  return { Authorization: `Bearer ${(await r.json()).access_token}` };
}

test.describe("Extended Coverage — LawyerDiscoveryPage & ConsultationsPage", () => {
  test("discovery filters, verified profile details, consultation creation, status flow & unauthorized isolation", async ({
    page,
    playwright,
  }) => {
    test.setTimeout(90000);
    const ts = Date.now();
    const api = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });
    const adminHdr = await loginAdmin(api);

    // 1. Register & verify a synthetic Senior Lawyer with distinct city/language
    const lwEmail = `disc-sr-${ts}@example.com`;
    const lwReg = await (
      await api.post("/api/v1/auth/register", {
        data: { name: "Adv. Kavya Reddy", email: lwEmail, role: "senior", password: PW },
      })
    ).json();
    const lwHdr = { Authorization: `Bearer ${lwReg.access_token}` };

    const profRes = await api.put("/api/v1/lawyers/profile", {
      headers: lwHdr,
      data: {
        bar_council: "Bar Council of Telangana",
        enrollment_no: `TS/E2E/${ts}`,
        specialization: "Criminal Law",
        jurisdiction: "Telangana High Court",
        location: "Hyderabad",
        languages: "English, Telugu",
        experience_years: 11,
        consultation_modes: "online, in_person",
      },
    });
    expect([200, 201]).toContain(profRes.status());
    const lawyerId = (await profRes.json()).lawyer_id;

    // Upload synthetic credential doc so admin can verify
    const upDoc = await api.post("/api/v1/lawyers/profile/document", {
      headers: lwHdr,
      multipart: {
        file: { name: "bar_cert.pdf", mimeType: "application/pdf", buffer: PDF_BUF },
      },
    });
    expect([200, 201]).toContain(upDoc.status());
    const ver = await api.patch(`/api/v1/admin/lawyers/${lawyerId}/verify`, {
      headers: adminHdr,
      data: { verification_status: "verified", verification_notes: "E2E test verified" },
    });
    expect(ver.status()).toBe(200);

    // 2. Register Public User (client) and an Outsider (for IDOR check)
    const clEmail = `disc-cl-${ts}@example.com`;
    await api.post("/api/v1/auth/register", {
      data: { name: "Rohan Client", email: clEmail, role: "public_user", password: PW },
    });
    const outReg = await (
      await api.post("/api/v1/auth/register", {
        data: { name: "Outsider User", email: `disc-out-${ts}@example.com`, role: "public_user", password: PW },
      })
    ).json();
    const outHdr = { Authorization: `Bearer ${outReg.access_token}` };
    await api.dispose();

    // 3. Log in as Public User via UI -> LawyerDiscoveryPage
    await page.goto("/login");
    await page.getByLabel("Email", { exact: true }).fill(clEmail);
    await page.getByLabel("Password", { exact: true }).fill(PW);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/dashboard$/);

    await page.goto("/discover");
    await page.getByRole("button", { name: "Criminal / Anticipatory Bail" }).click();
    await page.getByPlaceholder("e.g. Hyderabad").fill("Hyderabad");
    await page.getByPlaceholder("e.g. English, Telugu").fill("Telugu");
    await page.getByRole("button", { name: /Classify & Find Verified Lawyers/i }).click();

    // Verify ranked profile card appears with details
    await expect(page.getByText("Adv. Kavya Reddy").first()).toBeVisible({ timeout: 15000 });
    await expect(page.getByText("Hyderabad").first()).toBeVisible();

    // Open ConsultationRequestModal from matched card & submit request
    await page.getByRole("button", { name: /Request Consultation/i }).first().click();
    await expect(page.getByRole("heading", { name: "Request Legal Consultation" })).toBeVisible();
    await page
      .getByPlaceholder(/Briefly describe your case facts/)
      .fill("Need urgent anticipatory bail consultation for synthetic E2E case #442.");
    const consResp = page.waitForResponse(
      (r) => r.url().endsWith("/api/v1/consultations") && r.request().method() === "POST"
    );
    await page.getByRole("button", { name: /Submit Request|Send Request|Confirm/i }).first().click();
    const createdCons = await (await consResp).json();
    expect(createdCons.consultation_id).toBeTruthy();
    expect(createdCons.status).toBe("requested");

    // 4. Verify navigation to ConsultationsPage and status display
    await page.getByRole("button", { name: /View My Consultations/i }).click();
    await expect(page).toHaveURL(/\/consultations$/);
    await expect(page.getByText(/requested/i).first()).toBeVisible();
    await expect(page.getByText("Adv. Kavya Reddy").first()).toBeVisible();

    // 5. Unauthorized outsider MUST be blocked from reading/responding/cancelling
    const api2 = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });
    expect(
      (await api2.get(`/api/v1/consultations/${createdCons.consultation_id}`, { headers: outHdr })).status()
    ).toBe(403);
    expect(
      (
        await api2.patch(`/api/v1/consultations/${createdCons.consultation_id}/respond`, {
          headers: outHdr,
          data: { status: "accepted" },
        })
      ).status()
    ).toBe(403);
    expect(
      (
        await api2.get(`/api/v1/consultations/${createdCons.consultation_id}/messages`, { headers: outHdr })
      ).status()
    ).toBe(403);

    // 6. Lawyer accepts consultation -> verify updated status visible in client UI
    const acc = await api2.patch(`/api/v1/consultations/${createdCons.consultation_id}/respond`, {
      headers: lwHdr,
      data: { status: "accepted", lawyer_response_note: "Available tomorrow morning." },
    });
    expect(acc.status()).toBe(200);
    await api2.dispose();

    await page.reload();
    await expect(page.getByText(/accepted/i).first()).toBeVisible();
  });
});

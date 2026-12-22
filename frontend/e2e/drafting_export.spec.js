import { test, expect } from "@playwright/test";
import fs from "node:fs";

const PW = "SynthE2E#8421";

test.describe("Modules 10 & 11 — Legal Drafting, Validation, Approval Gates & Exports", () => {
  test("drafts Legal Notice & Bail Application, enforces placeholder/RBAC gates, exports verified DOCX & Telugu PDF", async ({
    page,
  }) => {
    test.setTimeout(90000);
    const srEmail = `sr-draft-${Date.now()}@example.com`;
    const jrEmail = `jr-draft-${Date.now()}@example.com`;
    const srReg = await page.request.post("/api/v1/auth/register", {
      data: { name: "Draft Senior", email: srEmail, role: "senior", password: PW },
    });
    expect(srReg.status()).toBe(201);
    const srHdr = { Authorization: `Bearer ${(await srReg.json()).access_token}` };

    const jrReg = await page.request.post("/api/v1/auth/register", {
      data: { name: "Draft Junior", email: jrEmail, role: "junior", password: PW },
    });
    const jrHdr = { Authorization: `Bearer ${(await jrReg.json()).access_token}` };

    const c = await page.request.post("/api/v1/cases", {
      headers: srHdr,
      data: {
        title: "Metro Contract Breach",
        category: "Civil",
        client_name: "Kiran Traders",
        court_name: "District Court Hyderabad",
        case_number: "OS-512-2026",
      },
    });
    const caseId = (await c.json()).case_id;
    await page.request.post(`/api/v1/cases/${caseId}/members`, {
      headers: srHdr,
      data: { email: jrEmail, case_role: "junior" },
    });

    // Generate Legal Notice via UI
    await page.goto(`/cases/${caseId}`);
    await page.getByRole("button", { name: "Drafting", exact: true }).click();
    await page.locator("select").first().selectOption("Legal Notice");
    await page.getByPlaceholder("Optional Jurisdiction / Court Forum").fill("Telangana Commercial Court");
    const genNotice = page.waitForResponse((r) => r.url().includes(`/drafts/cases/${caseId}/generate`));
    await page.getByRole("button", { name: "Generate Grounded Draft" }).click();
    const noticeDraft = await (await genNotice).json();
    expect(noticeDraft.draft_id).toBeTruthy();

    // Unapproved draft export MUST be blocked (400)
    expect(
      (await page.request.get(`/api/v1/drafts/${noticeDraft.draft_id}/export?format=pdf`, { headers: srHdr })).status()
    ).toBe(400);
    expect(
      (await page.request.get(`/api/v1/drafts/${noticeDraft.draft_id}/export?format=docx`, { headers: srHdr })).status()
    ).toBe(400);

    // Draft with unresolved placeholders MUST be blocked from approval (422)
    expect(
      (
        await page.request.post(`/api/v1/drafts/${noticeDraft.draft_id}/review`, {
          headers: srHdr,
          data: { review_status: "approved" },
        })
      ).status()
    ).toBe(422);

    // Also generate Bail Application via UI (structured check)
    await page.locator("select").first().selectOption("Bail Application");
    const genBail = page.waitForResponse((r) => r.url().includes(`/drafts/cases/${caseId}/generate`));
    await page.getByRole("button", { name: "Prepare draft for review" }).click();
    const bailDraft = await (await genBail).json();
    expect(bailDraft.draft_id).toBeTruthy();

    // Edit Legal Notice to remove placeholders & include Telugu Unicode for Indic PDF check -> v2
    const cleanText =
      "LEGAL NOTICE\n\nTo: Metro Warehousing Ltd.\nRef: OS-512-2026\nClient: Kiran Traders\n" +
      "Take notice that payment of Rs. 450000 is due within 15 days.\nతెలుగు న్యాయ వేద ధృవీకరణ.\n" +
      "Advocate: Draft Senior, Hyderabad.";
    const editRes = await page.request.patch(`/api/v1/drafts/${noticeDraft.draft_id}`, {
      headers: srHdr,
      data: { draft_content: cleanText, submit_for_review: true, change_summary: "Resolved placeholders" },
    });
    expect(editRes.status()).toBe(200);
    expect((await editRes.json()).current_version).toBe(2);

    // Junior MUST NOT be allowed to approve (403)
    expect(
      (
        await page.request.post(`/api/v1/drafts/${noticeDraft.draft_id}/review`, {
          headers: jrHdr,
          data: { review_status: "approved" },
        })
      ).status()
    ).toBe(403);

    // Senior approves v2
    const appRes = await page.request.post(`/api/v1/drafts/${noticeDraft.draft_id}/review`, {
      headers: srHdr,
      data: { review_status: "approved", review_notes: "Verified clean copy" },
    });
    expect(appRes.status()).toBe(200);

    // Export approved v2 DOCX and PDF through UI & verify real binary headers + case ID filename
    await page.reload();
    await page.getByRole("button", { name: "Drafting", exact: true }).click();
    const docxDlPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "DOCX" }).last().click();
    const docxDl = await docxDlPromise;
    expect(docxDl.suggestedFilename()).toContain(`case_${caseId}`);
    const docxBytes = fs.readFileSync(await docxDl.path());
    expect(docxBytes.slice(0, 2).toString()).toBe("PK");

    const pdfDlPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "PDF" }).last().click();
    const pdfDl = await pdfDlPromise;
    expect(pdfDl.suggestedFilename()).toContain(`case_${caseId}`);
    const pdfBytes = fs.readFileSync(await pdfDl.path());
    expect(pdfBytes.slice(0, 4).toString()).toBe("%PDF");
    expect(pdfBytes.length).toBeGreaterThan(2000);

    // Creating v3 leaves approved v2 exportable while blocking unapproved v3
    const v3Res = await page.request.patch(`/api/v1/drafts/${noticeDraft.draft_id}`, {
      headers: srHdr,
      data: { draft_content: cleanText + "\nPost-approval amendment.", submit_for_review: true },
    });
    expect(v3Res.status()).toBe(200);
    expect((await v3Res.json()).current_version).toBe(3);
    expect(
      (
        await page.request.get(
          `/api/v1/drafts/${noticeDraft.draft_id}/export?format=pdf&version_number=3`,
          { headers: srHdr }
        )
      ).status()
    ).toBe(400);
    expect(
      (
        await page.request.get(
          `/api/v1/drafts/${noticeDraft.draft_id}/export?format=pdf&version_number=2`,
          { headers: srHdr }
        )
      ).status()
    ).toBe(200);
  });
});

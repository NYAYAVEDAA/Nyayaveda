import { test, expect } from "@playwright/test";
import path from "node:path";
import fs from "node:fs";

const PW = "SynthE2E#8421";
const FIXTURES = path.resolve("e2e/fixtures");

async function loginFreshSenior(page, tag) {
  const email = `${tag}-${Date.now()}@example.com`;
  const r = await page.request.post("/api/v1/auth/register", {
    data: { name: `Senior ${tag}`, email, role: "senior", password: PW },
  });
  expect(r.status()).toBe(201);
  return { email, data: await r.json(), hdr: { Authorization: `Bearer ${(await r.json()).access_token}` } };
}

test.describe("Modules 4, 5, 6 & 7 — Cases, Documents, OCR & RAG", () => {
  test("create, view, edit case; upload PDF/DOCX; reject bad ext; preview, download & RAG citations", async ({
    page,
  }) => {
    test.setTimeout(90000);
    const { hdr } = await loginFreshSenior(page, "casedocs");

    // Module 4: Create case through UI
    await page.goto("/cases");
    await page.getByRole("button", { name: "New Legal Case" }).click();
    await page.getByLabel("Case title").fill("Sunrise Logistics Dispute");
    await page.getByLabel("Case client name").fill("Sunrise Logistics Pvt Ltd");
    await page.getByLabel("Case court name").fill("Telangana High Court");
    await page.getByLabel("Case case number").fill("CS-NV-2026-88");
    const createResp = page.waitForResponse((r) => r.url().endsWith("/api/v1/cases") && r.request().method() === "POST");
    await page.getByRole("button", { name: /create case|save case/i }).first().click();
    const created = await (await createResp).json();
    expect(created.case_id).toBeTruthy();

    await expect(page.getByText("Sunrise Logistics Dispute").first()).toBeVisible();

    // Edit case via backend API & verify persistence in UI
    const patch = await page.request.patch(`/api/v1/cases/${created.case_id}`, {
      headers: hdr,
      data: { title: "Sunrise Logistics Dispute (Amended)" },
    });
    expect(patch.status()).toBe(200);

    await page.goto(`/cases/${created.case_id}`);
    await expect(page.getByText("Sunrise Logistics Dispute (Amended)").first()).toBeVisible();

    // Module 5: Upload real PDF via UI
    await page.getByRole("button", { name: /Documents & OCR/i }).click();
    await page.locator('input[type="file"]').setInputFiles(path.join(FIXTURES, "case_bundle.pdf"));
    const pdfUp = page.waitForResponse((r) => r.url().includes("/documents/case/") && r.request().method() === "POST");
    await page.getByRole("button", { name: "Upload & Run OCR" }).click();
    expect((await pdfUp).status()).toBe(201);
    await expect(page.getByRole("heading", { name: "case_bundle.pdf" })).toBeVisible({ timeout: 15000 });

    // Upload real DOCX via UI
    await page.locator('input[type="file"]').setInputFiles(path.join(FIXTURES, "demand_note.docx"));
    const docxUp = page.waitForResponse((r) => r.url().includes("/documents/case/") && r.request().method() === "POST");
    await page.getByRole("button", { name: "Upload & Run OCR" }).click();
    expect((await docxUp).status()).toBe(201);
    await expect(page.getByRole("heading", { name: "demand_note.docx" })).toBeVisible({ timeout: 15000 });

    // Reject disallowed executable extension at backend API
    const badRes = await page.request.post(`/api/v1/documents/case/${created.case_id}/upload`, {
      headers: hdr,
      multipart: {
        doc_type: "Other",
        file: { name: "malware.exe", mimeType: "application/octet-stream", buffer: Buffer.from("MZfake") },
      },
    });
    expect([400, 415, 422]).toContain(badRes.status());

    // Preview extracted text from PDF
    await page.getByRole("button", { name: "View Extracted Text" }).first().click();
    await expect(page.getByText(/NV-2026-88|INV-904/).first()).toBeVisible();

    // Download file and confirm real binary response (%PDF or PK)
    const dlPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download" }).first().click();
    const dl = await dlPromise;
    const tmpPath = await dl.path();
    const dlBytes = fs.readFileSync(tmpPath);
    expect(dlBytes.length).toBeGreaterThan(200);
    const isValid = dlBytes.slice(0, 4).toString() === "%PDF" || dlBytes.slice(0, 2).toString() === "PK";
    expect(isValid).toBeTruthy();

    // Module 7: Create private case note + query RAG verifying source relevance & page citations
    await page.getByRole("button", { name: /Notes & RAG/i }).click();
    await page.getByPlaceholder("Note Title...").fill("Confidential Strategy Note");
    await page
      .getByPlaceholder(/Write strategy notes/)
      .fill("Secret negotiation floor is Rs. 310000 code PRIVATE-OMEGA-99.");
    await page.getByRole("button", { name: "Save Note" }).click();
    await expect(page.getByText("Confidential Strategy Note")).toBeVisible();

    await page
      .getByPlaceholder(/Ask a natural-language question/)
      .fill("What is the delay penalty code and arbitration clause?");
    const ragResp = page.waitForResponse((r) => r.url().includes("/rag/cases/") && r.url().endsWith("/query"));
    await page.getByRole("button", { name: "Ask RAG" }).click();
    const ragData = await (await ragResp).json();
    expect(ragData.citations.length).toBeGreaterThan(0);
    expect(JSON.stringify(ragData)).toMatch(/ZQ-77|Arbitration|clause 14/i);
    await expect(page.getByText("Grounded Answer")).toBeVisible();
    await expect(page.getByText(/p\.2|p\.1/).first()).toBeVisible();

    // Verify private note is NOT leaked to an assigned Junior in RAG
    const jrEmail = `jr-rag-${Date.now()}@example.com`;
    const jrReg = await page.request.post("/api/v1/auth/register", {
      data: { name: "Junior RAG", email: jrEmail, role: "junior", password: PW },
    });
    const jrHdr = { Authorization: `Bearer ${(await jrReg.json()).access_token}` };
    const addMem = await page.request.post(`/api/v1/cases/${created.case_id}/members`, {
      headers: hdr,
      data: { email: jrEmail, case_role: "junior" },
    });
    expect([200, 201]).toContain(addMem.status());

    const jrRag = await page.request.post(`/api/v1/rag/cases/${created.case_id}/query`, {
      headers: jrHdr,
      data: { query: "PRIVATE-OMEGA-99 negotiation floor" },
    });
    expect(jrRag.status()).toBe(200);
    const jrData = await jrRag.json();
    expect(jrData.authorized_sources_count).toBe(2);
    expect(jrData.citations).toHaveLength(0);
    expect(jrData.answer).not.toContain("310000");
    expect(jrData.answer).not.toContain("PRIVATE-OMEGA-99");
    expect(jrData.answer).toMatch(/insufficient evidence/i);
  });

  test("Module 6 — OCR processes real English and Indic scanned PNG uploads via backend pipeline", async ({
    page,
  }) => {
    test.setTimeout(90000);
    const { hdr } = await loginFreshSenior(page, "ocrmulti");
    const c = await page.request.post("/api/v1/cases", {
      headers: hdr,
      data: { title: "Multilingual OCR Case", category: "Constitutional" },
    });
    const caseId = (await c.json()).case_id;

    // Upload English + all 6 Indic PNG scans and assert real OCR engine runs & extracts script text
    const expected = [
      ["eng", /HIGH COURT|404/i],
      ["hin", /भारत|संविधान|न्याय/],
      ["tel", /భారత|రాజ్యాంగం|న్యాయ/],
      ["tam", /இந்திய|அரசியலமைப்பு|நீதி/],
      ["kan", /ಭಾರತದ|ಸಂವಿಧಾನ|ನ್ಯಾಯ/],
      ["mal", /ഇന്ത്യൻ|ഇന്ത്യന്‍|ഭരണഘടന|നീതി/],
      ["ben", /ভারতের|সংবিধান|ন্যায়/],
    ];
    for (const [lang, pattern] of expected) {
      const buf = fs.readFileSync(path.join(FIXTURES, `ocr_${lang}.png`));
      const up = await page.request.post(`/api/v1/documents/case/${caseId}/upload`, {
        headers: hdr,
        multipart: {
          doc_type: "Evidence",
          file: { name: `scan_${lang}.png`, mimeType: "image/png", buffer: buf },
        },
      });
      expect(up.status(), `OCR upload failed for ${lang}`).toBe(201);
      const doc = await up.json();
      expect(doc.ocr_engine, `Expected tesseract engine for ${lang}`).toBe("tesseract");
      const listRes = await page.request.get(`/api/v1/documents/case/${caseId}`, {
        headers: hdr,
      });
      expect(listRes.status()).toBe(200);
      const found = (await listRes.json()).find((d) => d.document_id === doc.document_id);
      const text = found?.extracted_text || "";
      expect(text, `OCR text mismatch for ${lang}: ${text}`).toMatch(pattern);
    }
  });
});

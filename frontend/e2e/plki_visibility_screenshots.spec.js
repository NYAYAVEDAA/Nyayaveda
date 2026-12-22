import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const SHOTS =
  process.env.PLKI_SHOT_DIR ||
  "C:/Users/YATHIPATHI SATHYA/.gemini/antigravity/brain/25f15aa4-2bf1-491c-8c28-20cc082fe26c/plki_screenshots";

test("PLKI visibility, Practice tools card, note persistence, upload, AI retrieval & privacy", async ({
  page,
  playwright,
}) => {
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.setViewportSize({ width: 1440, height: 960 });

  const ts = Date.now();
  const email1 = `plki-vis-1-${ts}@example.com`;
  const email2 = `plki-vis-2-${ts}@example.com`;
  const pw = "PlkiVis#9241";

  const api = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });
  expect(
    (
      await api.post("/api/v1/auth/register", {
        data: { name: "Adv. Meera Rao", email: email1, role: "senior", password: pw },
      })
    ).status()
  ).toBe(201);
  const user2 = await (
    await api.post("/api/v1/auth/register", {
      data: { name: "Adv. Other Counsel", email: email2, role: "advocate", password: pw },
    })
  ).json();
  const hdr2 = { Authorization: `Bearer ${user2.access_token}` };
  await api.dispose();

  // 1. Account login via UI
  await page.goto("/login");
  await page.getByLabel("Email", { exact: true }).fill(email1);
  await page.getByLabel("Password", { exact: true }).fill(pw);
  await page.screenshot({ path: path.join(SHOTS, "01_login.png"), fullPage: true });
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole("heading", { name: "Practice tools" })).toBeVisible({ timeout: 15000 });

  // 2. Permanent "My Legal Knowledge" card under Practice tools
  const toolsSection = page.locator("section.practice-box").filter({ hasText: "Practice tools" });
  const knowledgeCard = toolsSection.getByRole("link", { name: "My Legal Knowledge" });
  await expect(knowledgeCard).toBeVisible();
  await expect(knowledgeCard).toHaveAttribute("href", "/knowledge");
  await expect(toolsSection.getByRole("link", { name: "Consultations" })).toBeVisible();
  await expect(toolsSection.getByRole("link", { name: "Firm & team" })).toBeVisible();
  await expect(toolsSection.getByRole("link", { name: "Translation" })).toBeVisible();
  await expect(toolsSection.getByRole("link", { name: "Account & security" })).toBeVisible();
  await toolsSection.scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(SHOTS, "02_dashboard_practice_tools.png"), fullPage: true });

  // 3. Navigate via Practice tools card -> /knowledge and verify all 8 quick action options
  await knowledgeCard.click();
  await expect(page).toHaveURL(/\/knowledge$/);
  for (const label of [
    "Add Personal Notes",
    "Upload Law Books",
    "Upload Bare Acts",
    "Upload Judgments",
    "Upload Previous Petitions",
    "Research Notes",
    "Shared Chamber Library",
    "Search My Knowledge",
  ]) {
    await expect(page.getByRole("button", { name: label, exact: true })).toBeVisible();
  }
  await page.screenshot({ path: path.join(SHOTS, "03_knowledge_library.png"), fullPage: true });

  // 4. Add Personal Note (verifies DB save + persistence after reload + indexing)
  await page.getByRole("button", { name: "Add Personal Notes", exact: true }).click();
  await page.getByLabel("title", { exact: true }).fill("Private Bail Precedent Note");
  await page.locator(".plki .fields select").nth(1).selectOption("Reviewed");
  await page
    .locator(".plki textarea")
    .fill("Partition suit survey schedule and Mulberry boundary note. Marker PRIVATE-PLKI-558.");
  await page.getByRole("button", { name: "Save and index", exact: true }).click();
  await expect(page.getByText("Indexed successfully")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Private Bail Precedent Note")).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS, "04_add_personal_note.png"), fullPage: true });

  // 5. Upload Law Book PDF
  await page.getByRole("button", { name: "Upload Law Books", exact: true }).click();
  await page.getByLabel("title", { exact: true }).fill("Willow Training Law Book");
  await page.locator(".plki .fields select").nth(1).selectOption("Reviewed");
  await page.locator('input[type="file"]').setInputFiles("../example/Willow_Training.pdf");
  await page.getByRole("button", { name: "Save and index", exact: true }).click();
  await expect(page.getByText("Indexed successfully")).toBeVisible({ timeout: 20000 });
  await expect(page.getByText("Willow Training Law Book")).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS, "05_upload_law_book.png"), fullPage: true });

  // 6. AI Retrieval searches personal knowledge BEFORE external research
  await page.getByRole("button", { name: "Search My Knowledge", exact: true }).click();
  await page.getByLabel("Research question").fill("Mulberry survey");
  const searchResp = page.waitForResponse((r) => r.url().endsWith("/knowledge/search"));
  await page.getByRole("button", { name: "Search sources", exact: true }).click();
  const sdata = await (await searchResp).json();
  expect(sdata.sources.length).toBeGreaterThan(0);
  expect(sdata.sources[0].origin).toBe("Private library");
  expect(sdata.web).toMatch(/No public topic approved|Local coverage sufficient/);
  await expect(page.getByText(/Research brief/)).toBeVisible();
  await expect(page.getByText(/Private library/).first()).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS, "06_ai_retrieval.png"), fullPage: true });

  // 7. Strict lawyer-level privacy isolation
  const api2 = await playwright.request.newContext({ baseURL: "http://127.0.0.1:5173" });
  const list2 = await (await api2.get("/api/v1/knowledge", { headers: hdr2 })).json();
  expect(list2).toHaveLength(0);
  const search2 = await (
    await api2.post("/api/v1/knowledge/search", {
      headers: hdr2,
      data: { query: "PRIVATE-PLKI-558 Mulberry survey" },
    })
  ).json();
  expect(search2.sources).toHaveLength(0);
  await api2.dispose();
});

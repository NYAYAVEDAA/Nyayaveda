import { test, expect } from "@playwright/test";
test("lawyer indexes, reviews, revises, and archives a private reference", async ({
  page,
}) => {
  const save = async (name) => {
    if (process.env.DEMO_DIR)
      await page.screenshot({
        path: process.env.DEMO_DIR + "/" + name + ".png",
      });
  };
  await page.setViewportSize({ width: 1400, height: 950 });
  const r = await page.request.post("/api/v1/auth/register", {
    data: {
      name: "Training Advocate",
      email: "library@example.com",
      role: "senior",
      password: "TestOnly#4921",
    },
  });
  expect(r.status()).toBe(201);
  const headers = { Authorization: "Bearer " + (await r.json()).access_token };
  await page.goto("/dashboard");
  await page.getByText("My Legal Knowledge", { exact: true }).first().click();
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("Load fictional demo");
  await expect(page.getByText("References · 6")).toBeVisible({
    timeout: 25000,
  });
  await save("01");
  await click("Search sources");
  await expect(page.getByText(/Possible conflict/).first()).toBeVisible();
  await expect(page.getByText(/Possible conflict/)).toHaveCount(1);
  await save("02");
  await page
    .locator(".plki article")
    .first()
    .evaluate((e) =>
      window.scrollTo({
        top: e.getBoundingClientRect().top + window.scrollY,
        behavior: "instant",
      }),
    );
  await save("03");
  await page.locator(".plki article button").first().click();
  await expect(page.getByText("Extracted text")).toBeVisible();
  await save("04");
  await click("Edit");
  await page
    .locator(".plki textarea")
    .fill("Training revision Willow partition marker.");
  await click("Save and index");
  await expect(page.getByText(/Indexed · v2/)).toBeVisible();
  await page.getByText(/Indexed · v2/).click();
  await click("Archive");
  await click("Archived");
  await expect(page.getByText("Archived · 1")).toBeVisible();
  await click("All references");
  await click("Add reference");
  await page.getByLabel("title", { exact: true }).fill("Proof of filing");
  await page.locator('input[type="file"]').setInputFiles({
    name: "proof.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Proof of filing Hawthorn."),
  });
  await click("Save and index");
  await expect(page.getByText("Proof of filing")).toBeVisible();
  const c = await page.request.post("/api/v1/cases", {
    headers,
    data: {
      title: "Willow",
      category: "Civil",
      client_name: "Training",
      case_number: "DEMO",
      court_name: "Demo forum",
    },
  });
  await page.goto("/cases/" + (await c.json()).case_id);
  await click("Drafting");
  await page.getByText("My Legal Knowledge", { exact: true }).first().click();
  await page
    .getByPlaceholder("Ask about a case or legal issue…")
    .fill("partition");
  await click("Search sources");
  await expect(page.getByText(/Prior argument only/)).toBeVisible();
  await save("05");
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.locator(".plki").evaluate((e) => e.scrollWidth <= e.clientWidth),
  ).toBeTruthy();
});

test("senior shares one reference and revokes the junior's live access", async ({
  browser,
  page,
}) => {
  const junior = await browser.newContext({ baseURL: "http://127.0.0.1:5173" });
  const other = await junior.newPage();
  async function register(p, role) {
    const r = await p.request.post("/api/v1/auth/register", {
      data: {
        name: "Chamber " + role,
        email: role + "-demo@example.com",
        role,
        password: "TestOnly#4921",
      },
    });
    expect(r.status()).toBe(201);
    return { Authorization: "Bearer " + (await r.json()).access_token };
  }
  const headers = await register(page, "senior");
  await register(other, "junior");
  const firm = await page.request.post("/api/v1/firms", {
    headers,
    data: { name: "Training Chamber" },
  });
  expect(firm.ok()).toBeTruthy();
  const id = (await firm.json()).firm_id;
  const member = await page.request.post("/api/v1/firms/" + id + "/members", {
    headers,
    data: { email: "junior-demo@example.com" },
  });
  expect(member.ok()).toBeTruthy();
  await page.goto("/knowledge");
  await page.getByText("Load fictional demo").click();
  await page
    .getByText("Partition practice manual", { exact: true })
    .click({ timeout: 20000 });
  const grant = page.getByLabel("Active chamber lawyer");
  await grant.selectOption({ index: 1 });
  const confirmation = page.waitForEvent("dialog");
  const sharing = page.getByText("Share current text").click();
  const dialog = await confirmation;
  expect(dialog.message()).toContain("Chamber junior");
  await dialog.accept();
  await sharing;
  await expect(page.getByText("Read access granted")).toBeVisible();
  await other.goto("/knowledge");
  await expect(other.getByText("Partition practice manual")).toBeVisible();
  await expect(other.getByText("Willow • conference note")).toHaveCount(0);
  if (process.env.DEMO_DIR)
    await other.screenshot({ path: process.env.DEMO_DIR + "/06.png" });
  await page.getByText("Partition practice manual", { exact: true }).click();
  await page.getByText(/Revoke #/).click();
  await expect(page.getByText("Revoked", { exact: true })).toBeVisible();
  await other.reload();
  await expect(other.getByText("References · 0")).toBeVisible();
  if (process.env.DEMO_DIR)
    await other.screenshot({ path: process.env.DEMO_DIR + "/07.png" });
  await junior.close();
});

test("page level citation and a safe offline fallback", async ({ page }) => {
  const r = await page.request.post("/api/v1/auth/register", {
    data: {
      name: "Review Advocate",
      email: "paper@example.com",
      role: "advocate",
      password: "TestOnly#4921",
    },
  });
  expect(r.status()).toBe(201);
  await page.goto("/knowledge");
  await page.getByText("Add reference", { exact: true }).click();
  await page
    .getByLabel("title", { exact: true })
    .fill("Willow training record");
  await page.locator(".plki .fields select").first().selectOption("Book");
  await page
    .locator('input[type="file"]')
    .setInputFiles("../example/Willow_Training.pdf");
  await page.getByText("Save and index").click();
  await expect(page.getByText("Indexed successfully")).toBeVisible();
  const input = page.getByPlaceholder("Ask about a case or legal issue…");
  await input.fill("Mulberry survey");
  await page.getByText("Search sources", { exact: true }).click();
  await expect(page.locator(".plki article small")).toContainText("p. 2");
  await page
    .locator(".plki article")
    .first()
    .evaluate((e) =>
      e.scrollIntoView({ block: "center", behavior: "instant" }),
    );
  if (process.env.DEMO_DIR)
    await page.screenshot({ path: process.env.DEMO_DIR + "/09.png" });
  await input.fill("Latest partition remedies");
  await page.getByLabel("Web permission").selectOption("Partition");
  await page.getByText("Search sources", { exact: true }).click();
  await expect(page.getByText(/No reliable answer available/)).toBeVisible();
  await expect(page.getByText(/Web research unavailable/)).toBeVisible();
  if (process.env.DEMO_DIR)
    await page.screenshot({ path: process.env.DEMO_DIR + "/10.png" });
});

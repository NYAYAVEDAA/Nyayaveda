import { test, expect } from "@playwright/test";
test("practice dashboard, privacy, local filters and device lock", async ({
  page,
}) => {
  test.setTimeout(65000);
  page.setDefaultTimeout(12000);
  const capture = async (name) => {
    if (process.env.DEMO_DIR)
      await page.screenshot({
        path: process.env.DEMO_DIR + "/" + name + ".png",
        fullPage: true,
      });
  };
  await page.setViewportSize({ width: 1440, height: 970 });
  const auth = {
    email: "practice-demo@example.com",
    password: "TestOnly#9871",
  };
  const r = await page.request.post("/api/v1/auth/register", {
    data: { name: "Ananya Rao", role: "senior", ...auth },
  });
  expect(r.status()).toBe(201);
  const headers = { Authorization: "Bearer " + (await r.json()).access_token };
  const examples = [
    ["Lakeview supply agreement", "Commercial", "District Court", "review"],
    ["Cedar housing association", "Civil", "Civil Court", "open"],
    ["Harbour permit renewal", "Administrative", "High Court", "in_progress"],
    ["Willow estate partition", "Property", "District Court", "active"],
  ];
  for (const [i, [title, category, court, status]] of examples.entries()) {
    const c = await page.request.post("/api/v1/cases", {
      headers,
      data: {
        title,
        category,
        court_name: court,
        status,
        client_name: "Practice client " + i,
        case_number: "TEST-0" + (i + 1),
        priority: i === 3 ? "high" : "medium",
      },
    });
    expect(c.status()).toBe(201);
    const id = (await c.json()).case_id;
    if (i !== 0) {
      const h = await page.request.post(
        "/api/v1/workflow/cases/" + id + "/hearings",
        {
          headers,
          data: {
            court_name: court,
            purpose: "Training hearing",
            hearing_date: new Date(
              new Date().setUTCHours(4 + i, 30, 0, 0) + (8 - 2 * i) * 86400000,
            ).toISOString(),
          },
        },
      );
      expect(h.ok()).toBeTruthy();
    }
  }
  await page.goto("/dashboard");
  await expect(page.getByText("Recent matters")).toBeVisible({
    timeout: 18000,
  });
  await expect(page.getByText("Willow estate partition").first()).toBeVisible();
  await capture("Practice");
  await page.getByRole("button", { name: "Hide details" }).click();
  await expect(page.locator("main")).not.toContainText("Willow");
  await capture("Privacy");
  await page.getByRole("button", { name: "Show details" }).click();
  await page.getByRole("button", { name: "Review", exact: true }).click();
  await expect(
    page.locator(".practice-layout section").first(),
  ).not.toContainText("Willow");
  await page.getByRole("button", { name: "All", exact: true }).click();
  for (const width of [320, 390, 768, 1024, 1280]) {
    await page.setViewportSize({ width, height: 850 });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBeTruthy();
    if (width === 390) await capture("Mobile");
  }
  await page.getByText("New case", { exact: true }).click();
  await expect(page.getByLabel("Case title")).toBeVisible();
  await page.getByLabel("Filter client name").fill("Practice client 3");
  await expect(page.getByText("Showing 1 of 4 cases")).toBeVisible();
  await expect(page.locator("main")).not.toContainText("Cedar");
  await page.getByText("Clear filters").click();
  await expect(page.getByText("Showing 4 of 4 cases")).toBeVisible();
  await page.goto("/dashboard");
  await page.getByRole("button", { name: "Lock device" }).click();
  await expect(page.getByLabel("Password", { exact: true })).toBeVisible({
    timeout: 15000,
  });
  expect(
    (await page.request.get("/api/v1/auth/me", { headers })).status(),
  ).toBe(401);
  await page.setViewportSize({ width: 1440, height: 900 });
  await capture("Login");
  await page.getByLabel("Email", { exact: true }).fill(auth.email);
  await page.getByLabel("Password", { exact: true }).fill(auth.password);
  const login = page.waitForResponse((r) => r.url().endsWith("/auth/login"));
  await page.locator('button[type="submit"]').click();
  expect((await (await login).json()).access_token).toBeNull();
  await expect(page.getByText("Recent matters")).toBeVisible();
  await page.goto("/account");
  await expect(page.getByText("This device", { exact: true })).toBeVisible();
  await expect(page.getByText("Revoked", { exact: true })).toBeVisible();
  await capture("Devices");
});

test("inactivity warning and automatic browser sign-out", async ({ page }) => {
  await page.clock.install();
  const auth = await page.request.post("/api/v1/auth/register", {
    data: {
      name: "Training Account",
      email: "timeout-demo@example.com",
      role: "advocate",
      password: "TestOnly#4217",
    },
  });
  expect(auth.status()).toBe(201);
  await page.goto("/dashboard");
  await expect(page.getByText("Recent matters")).toBeVisible({
    timeout: 15000,
  });
  await page.clock.fastForward(14 * 60 * 1000 + 2000);
  await expect(page.getByText(/workspace will lock/)).toBeVisible();
  const end = page.waitForResponse((r) => r.url().endsWith("/auth/lock"));
  await page.clock.fastForward(60000);
  expect((await end).status()).toBe(204);
  await expect(
    page.getByText("Your session ended. Sign in to continue."),
  ).toBeVisible();
  expect((await page.request.get("/api/v1/auth/me")).status()).toBe(401);
});

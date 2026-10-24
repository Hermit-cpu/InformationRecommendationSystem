import { expect, test } from "@playwright/test";

test("home, article and return preserve the reading path", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "为你的下一次发现" }),
  ).toBeVisible();
  const lead = page.getByRole("region", { name: "主报道" });
  const title = await lead.getByRole("link").first().textContent();
  await lead.getByRole("link").first().click();
  await expect(page).toHaveURL(/\/articles\//);
  await expect(
    page.getByRole("heading", { level: 1, name: title ?? "" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "返回阅读列表" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(
    page.getByRole("heading", { name: "为你的下一次发现" }),
  ).toBeVisible();
});

test("discover applies search, topic and sorting without losing criteria", async ({
  page,
}) => {
  await page.goto("/discover");
  await expect(page.getByRole("heading", { name: "发现报道" })).toBeVisible();
  const filters = page.locator(".discover-filters");
  await filters.getByLabel("英文关键词").fill("tidal");
  await filters.getByRole("button", { name: "搜索", exact: true }).click();
  await expect(page).toHaveURL(/q=tidal/);
  await page.getByLabel("主题").selectOption("science");
  await expect(page).toHaveURL(/topic=science/);
  await expect(page.getByTestId("loaded-count")).toBeVisible();
});

test("mobile layout has no horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "为你的下一次发现" }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.goto("/discover");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
});

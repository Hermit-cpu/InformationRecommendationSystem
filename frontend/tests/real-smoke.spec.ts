import { expect, test } from "@playwright/test";

// 需要 scripts/e2e-real.sh 启动真实 FastAPI、真实 PostgreSQL 与前端。
test("real backend: login, read feed and open an article", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("账号").fill("e2e-reader");
  await page.getByLabel("密码", { exact: true }).fill("e2e-password-1");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("tab", { name: "为你推荐" })).toBeVisible();

  const generate = page.getByRole("button", { name: "生成我的推荐" });
  if (await generate.isVisible().catch(() => false)) {
    await generate.click();
  }
  const lead = page.getByRole("region", { name: "每日推荐" });
  await expect(lead).toBeVisible({ timeout: 60_000 });
  const firstLink = lead.getByRole("link").first();
  const title = (await firstLink.textContent())?.trim() ?? "";
  expect(title.length).toBeGreaterThan(0);
  await firstLink.click();
  await expect(page).toHaveURL(/\/articles\//);
  await expect(page.getByRole("heading", { level: 1 })).toContainText(title);
});

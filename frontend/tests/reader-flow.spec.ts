import { expect, test, type Page } from "@playwright/test";
import {
  ADMIN_DEMO_PASS,
  READER_DEMO_PASS,
} from "../src/services/demo-accounts";

async function login(
  page: Page,
  username = "reader-a",
  password = READER_DEMO_PASS,
  target = "/",
) {
  await page.goto(target);
  await page.getByLabel("账号").fill(username);
  await page.getByLabel("密码", { exact: true }).fill(password);
  await page.getByRole("button", { name: "登录", exact: true }).click();
}

test("home, article and return preserve the reading path", async ({ page }) => {
  await login(page);
  await expect(page.getByRole("tab", { name: "为你推荐" })).toBeVisible();
  const lead = page.getByRole("region", { name: "每日推荐" });
  const title = await lead.getByRole("link").first().textContent();
  await lead.getByRole("link").first().click();
  await expect(page).toHaveURL(/\/articles\//);
  await expect(
    page.getByRole("heading", { level: 1, name: title ?? "" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "返回阅读列表" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("tab", { name: "为你推荐" })).toBeVisible();
});

test("discover applies search, topic and sorting without losing criteria", async ({
  page,
}) => {
  await login(page, "reader-a", READER_DEMO_PASS, "/discover");
  await expect(page.getByRole("heading", { name: "发现报道" })).toBeVisible();
  const filters = page.locator(".discover-filters");
  await filters.getByLabel("英文关键词").fill("tidal");
  await filters.getByRole("button", { name: "搜索", exact: true }).click();
  await expect(page).toHaveURL(/q=tidal/);
  await page.getByLabel("主题").selectOption("science");
  await expect(page).toHaveURL(/topic=science/);
  await expect(page.getByTestId("loaded-count")).toBeVisible();
});

test("personal note edits and returns to the notes list", async ({ page }) => {
  await login(page, "reader-a", READER_DEMO_PASS, "/notes");
  await expect(page.getByRole("heading", { name: "个人笔记" })).toBeVisible();
  await page.getByRole("button", { name: "打开并编辑" }).first().click();
  await expect(page).toHaveURL(/panel=note/);
  const editor = page.getByLabel("我的理解与疑问");
  await expect(editor).toBeVisible();
  await editor.fill("模拟笔记：核对英文引用后继续阅读。");
  await page.getByRole("button", { name: "保存笔记" }).click();
  await expect(page.getByText("笔记已保存", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "关闭", exact: true }).click();
  await page.getByRole("button", { name: "返回阅读列表" }).click();
  await expect(page).toHaveURL(/\/notes$/);
});

test("favorites use compact group navigation and accessible action menus", async ({
  page,
}) => {
  await login(page, "reader-a", READER_DEMO_PASS, "/favorites");
  await expect(page.getByRole("heading", { name: "收藏与分组" })).toBeVisible();
  await expect(
    page.getByRole("navigation", { name: "收藏分组" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "更多收藏操作" }).first().click();
  await expect(page.getByRole("menuitem", { name: "整理分组" })).toBeVisible();
  await page.getByRole("menuitem", { name: "整理分组" }).click();
  await expect(
    page.getByRole("heading", { name: "整理收藏分组" }),
  ).toBeVisible();
});

test("unsaved note blocks navigation until the user decides", async ({
  page,
}) => {
  await login(page, "reader-a", READER_DEMO_PASS, "/notes");
  await page.getByRole("button", { name: "打开并编辑" }).first().click();
  const editor = page.getByLabel("我的理解与疑问");
  await editor.fill("尚未保存的模拟草稿。");
  await page.getByRole("button", { name: "关闭", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "笔记尚未保存" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "继续编辑" }).click();
  await expect(page).toHaveURL(/panel=note/);
  await expect(editor).toHaveValue("尚未保存的模拟草稿。");
});

test("AI explanation is explicit and supports one follow-up", async ({
  page,
}) => {
  await login(
    page,
    "reader-a",
    READER_DEMO_PASS,
    "/articles/10000000-0000-4000-8000-000000000001",
  );
  await page.getByRole("button", { name: "AI 阅读助手", exact: true }).click();
  await page.getByRole("button", { name: "生成模拟解读" }).click();
  await expect(page.getByText("机器生成", { exact: true })).toBeVisible();
  await expect(
    page.getByText("模拟解读已生成", { exact: false }),
  ).toBeVisible();
  await page.getByLabel("追问内容").fill("研究实际测量了什么？");
  await page.getByRole("button", { name: "发送问题" }).click();
  await expect(
    page.getByText("基于当前虚构材料的模拟回答", { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByText("研究实际测量了什么？", { exact: true }),
  ).toBeVisible();
});

test("AI simulation states and model validation failures are explicit", async ({
  page,
}) => {
  await login(
    page,
    "reader-a",
    READER_DEMO_PASS,
    "/articles/10000000-0000-4000-8000-000000000001",
  );
  await page.getByRole("button", { name: "AI 阅读助手", exact: true }).click();
  await page.getByRole("button", { name: "阅读上下文" }).click();
  await page.getByLabel("模拟任务状态").selectOption("queued");
  await page.getByRole("button", { name: "生成模拟解读" }).click();
  await expect(page.getByText("任务排队中", { exact: true })).toBeVisible();

  await page.getByLabel("模拟任务状态").selectOption("failed");
  await page.getByRole("button", { name: "重新生成" }).click();
  await page.getByRole("button", { name: "确认重新生成" }).click();
  await expect(
    page.getByText("固定的模拟生成失败", { exact: false }),
  ).toBeVisible();

  await page.goto("/settings/model");
  await page.getByLabel("账号").fill("reader-a");
  await page.getByLabel("密码", { exact: true }).fill(READER_DEMO_PASS);
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await page.getByLabel("服务基础地址").fill("https://fail.example.invalid/v1");
  await page.getByLabel("更新演示密钥（留空保留）").fill("demo-new-key");
  await page.getByRole("button", { name: "保存配置" }).click();
  await page.getByRole("button", { name: "模拟校验" }).click();
  await expect(page.getByText("模拟校验失败", { exact: false })).toBeVisible();
});

test("negative feedback hides the current feed item without renumbering", async ({
  page,
}) => {
  await login(page);
  const lead = page.getByRole("region", { name: "每日推荐" });
  const title = await lead.getByRole("link").first().textContent();
  await lead.getByRole("link").first().click();
  await page.getByRole("button", { name: "不感兴趣" }).click();
  await page.getByRole("button", { name: "返回阅读列表" }).click();
  await expect(page.getByText(title ?? "", { exact: true })).toBeHidden();
});

test("admin can edit a source, inspect origins and request cancellation", async ({
  page,
}) => {
  await login(page, "admin", ADMIN_DEMO_PASS, "/admin/sources");
  await page.getByRole("button", { name: "编辑", exact: true }).first().click();
  const editDialog = page.getByRole("dialog", { name: /编辑来源/ });
  await editDialog.getByLabel("采集周期").fill("0 */10 * * *");
  await editDialog.getByRole("button", { name: "保存配置" }).click();
  await expect(
    page.getByText("来源配置已保存", { exact: false }),
  ).toBeVisible();

  await page.getByRole("link", { name: "资讯管理", exact: true }).click();
  await page.getByRole("button", { name: "出处", exact: true }).first().click();
  await expect(page.getByRole("heading", { name: /资讯出处/ })).toBeVisible();
  await page.getByRole("button", { name: "关闭对话框" }).click();

  await page.getByRole("link", { name: "任务与清理", exact: true }).click();
  await page.getByRole("button", { name: "取消", exact: true }).first().click();
  await expect(
    page.getByText("已提交取消意图", { exact: false }),
  ).toBeVisible();
});

test("reader cannot enter admin and admin receives the separate workspace", async ({
  page,
}) => {
  await login(page, "reader-a", READER_DEMO_PASS, "/admin");
  await expect(
    page.getByRole("heading", { name: "当前账号不能进入这个工作区" }),
  ).toBeVisible();

  await page.getByRole("button", { name: "返回我的" }).click();
  await page.getByRole("button", { name: "退出登录" }).click();
  await page.getByLabel("账号").fill("admin");
  await page.getByLabel("密码", { exact: true }).fill(ADMIN_DEMO_PASS);
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByRole("heading", { name: "管理总览" })).toBeVisible();
  await page.getByRole("link", { name: "来源与采集", exact: true }).click();
  await expect(page.getByRole("heading", { name: "来源与采集" })).toBeVisible();
});

test("password change is a dismissible dialog for normal accounts", async ({
  page,
}) => {
  await login(page, "reader-a", READER_DEMO_PASS, "/me");
  await page.getByRole("button", { name: "修改密码" }).click();
  await expect(page.getByRole("dialog", { name: "修改密码" })).toBeVisible();
  await expect(page).toHaveURL(/\/me$/);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog", { name: "修改密码" })).toBeHidden();
  await expect(page).toHaveURL(/\/me$/);
});

test("temporary password account must change password before reading", async ({
  page,
}) => {
  await login(page, "reader-b", READER_DEMO_PASS);
  await expect(page.getByRole("dialog", { name: "设置新密码" })).toBeVisible();
  await expect(page.getByRole("button", { name: "关闭对话框" })).toBeHidden();
  await page.getByLabel("当前密码").fill(READER_DEMO_PASS);
  await page.getByLabel("新密码", { exact: true }).fill("reader-b-new");
  await page.getByLabel("再次输入新密码").fill("reader-b-new");
  await page.getByRole("button", { name: "保存并重新登录" }).click();
  await expect(
    page.getByRole("heading", { name: "登录", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("密码已更新，请重新登录。")).toBeVisible();
});

test("mobile layout has no horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await login(page);
  await expect(page.getByRole("tab", { name: "为你推荐" })).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.getByRole("link", { name: "发现报道", exact: true }).click();
  await expect(page.getByRole("heading", { name: "发现报道" })).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
});

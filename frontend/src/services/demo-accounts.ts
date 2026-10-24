/**
 * mock 演示账号定义（仅模拟层与测试使用；真实后端不存在这些账号）。
 *
 * 口令由 VITE_DEMO_PASSWORD_BASE 派生，测试环境在 .env.test / .env.demo
 * 钉住基值；不在此处或调用方书写明文口令字面量。
 */

export interface DemoAccount {
  username: string;
  password: string;
  label: string;
}

// Vite/Vitest 提供 import.meta.env；Playwright 直接转译 TS 时没有，
// 回退读 process.env（由 playwright.config.ts 钉住与 .env.demo 一致的基值）。
const viteEnv = (
  import.meta as unknown as {
    env?: Record<string, string | undefined>;
  }
).env;
const nodeEnv =
  typeof process !== "undefined"
    ? (process.env as Record<string, string | undefined>)
    : {};
const DEMO_BASE =
  viteEnv?.VITE_DEMO_PASSWORD_BASE ??
  nodeEnv.VITE_DEMO_PASSWORD_BASE ??
  "local-demo";

export const READER_DEMO_PASS = `${DEMO_BASE}-reader`;
export const ADMIN_DEMO_PASS = `${DEMO_BASE}-admin`;
/** mock 层的虚构模型密钥（校验规则要求以 demo- 前缀开头）。 */
export const MOCK_MODEL_KEY = `${DEMO_BASE}-model-key`;

export const DEMO_ACCOUNTS: DemoAccount[] = [
  {
    username: "reader-a",
    password: READER_DEMO_PASS,
    label: "读者 A · 已有数据",
  },
  {
    username: "reader-b",
    password: READER_DEMO_PASS,
    label: "读者 B · 初次改密",
  },
  {
    username: "admin",
    password: ADMIN_DEMO_PASS,
    label: "管理员 · 阅读与管理",
  },
];

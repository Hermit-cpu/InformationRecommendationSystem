import { createHttpServices } from "./http/client";
import { createMockServices } from "./mock/services";
import type { ReaderServices } from "./types";

export function createReaderServices(): ReaderServices {
  // 默认走真实后端（Vite 代理到 FastAPI）；测试与阶段6前的演示用
  // VITE_DATA_MODE=mock 显式选择模拟层。
  const mode = import.meta.env.VITE_DATA_MODE ?? "http";
  if (mode === "mock") return createMockServices();
  if (mode === "http") return createHttpServices();
  throw new Error(`Unsupported VITE_DATA_MODE: ${mode}`);
}

export const services = createReaderServices();

export type { CatalogParams, ReaderServices } from "./types";

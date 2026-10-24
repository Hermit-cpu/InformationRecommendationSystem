import { createHttpServices } from "./http/client";
import { createMockServices } from "./mock/services";
import type { ReaderServices } from "./types";

export function createReaderServices(): ReaderServices {
  const mode = import.meta.env.VITE_DATA_MODE ?? "mock";
  if (mode === "mock") return createMockServices();
  if (mode === "http") return createHttpServices();
  throw new Error(`Unsupported VITE_DATA_MODE: ${mode}`);
}

export const services = createReaderServices();

export type { CatalogParams, ReaderServices } from "./types";

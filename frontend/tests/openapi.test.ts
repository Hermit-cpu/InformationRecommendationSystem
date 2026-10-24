import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

interface Operation {
  operationId: string;
  tags: string[];
  parameters?: { name: string; in: string; required?: boolean }[];
  responses: Record<string, unknown>;
  security?: unknown[];
}

const spec = JSON.parse(
  readFileSync(resolve(process.cwd(), "../docs/api/openapi.json"), "utf8"),
) as {
  openapi: string;
  servers: { url: string }[];
  security: unknown[];
  paths: Record<string, Record<string, Operation>>;
  components: {
    securitySchemes: Record<string, unknown>;
    schemas: Record<string, unknown>;
  };
};

const operations = Object.entries(spec.paths).flatMap(([path, item]) =>
  Object.entries(item).map(([method, operation]) => ({
    path,
    method,
    operation,
  })),
);

describe("OpenAPI frontend integration contract", () => {
  it("is a parseable OpenAPI 3.1 document with a stable server and security scheme", () => {
    expect(spec.openapi).toBe("3.1.0");
    expect(spec.servers).toContainEqual(
      expect.objectContaining({ url: "/api/v1" }),
    );
    expect(spec.components.securitySchemes.cookieAuth).toBeTruthy();
    expect(spec.security).toEqual([{ cookieAuth: [] }]);
  });

  it("has unique operation IDs, declared path parameters and error responses", () => {
    const ids = operations.map(({ operation }) => operation.operationId);
    expect(new Set(ids).size).toBe(ids.length);
    expect(operations.length).toBeGreaterThanOrEqual(80);

    for (const { path, operation } of operations) {
      const pathNames = [...path.matchAll(/\{([^}]+)\}/g)].map(
        (match) => match[1],
      );
      const params = (operation.parameters ?? []).filter(
        (parameter) => parameter.in === "path",
      );
      expect(params.map((parameter) => parameter.name)).toEqual(pathNames);
      expect(operation.tags.length).toBeGreaterThan(0);
      expect(operation.responses["401"]).toBeTruthy();
      expect(operation.responses["422"]).toBeTruthy();
      expect(operation.responses["503"]).toBeTruthy();
    }
  });

  it("covers every frontend feature group and keeps login/session public", () => {
    const paths = Object.keys(spec.paths);
    expect(paths).toEqual(
      expect.arrayContaining([
        "/auth/login",
        "/articles",
        "/feeds/world",
        "/me/favorites",
        "/me/notes",
        "/me/interests",
        "/me/model-config",
        "/me/ai-runs",
        "/me/article-conversations/{conversation_id}/turns",
        "/admin/sources/{source_id}",
        "/admin/articles/{article_id}/origins",
        "/admin/runtime-config",
        "/admin/experiment-comparisons",
        "/admin/jobs/{job_id}/cancellations",
        "/admin/users/{user_id}",
      ]),
    );
    const publicIds = operations
      .filter(({ operation }) => operation.security?.length === 0)
      .map(({ operation }) => operation.operationId);
    expect(publicIds).toEqual(expect.arrayContaining(["getSession", "login"]));
    const protectedOperations = operations.filter(
      ({ operation }) => operation.security?.length !== 0,
    );
    expect(protectedOperations.length).toBeGreaterThan(50);
  });

  it("defines asynchronous acceptance separately from successful completion", () => {
    const protectedMutation = operations.find(
      ({ operation }) => operation.operationId === "createAIRun",
    )!.operation;
    expect(protectedMutation.responses["200"]).toBeTruthy();
    expect(protectedMutation.responses["202"]).toBeTruthy();
  });
});

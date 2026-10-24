import { describe, expect, it } from "vitest";
import { createMockServices } from "../src/services/mock/services";
import {
  ADMIN_DEMO_PASS,
  READER_DEMO_PASS,
} from "../src/services/demo-accounts";

async function adminServices() {
  const services = createMockServices();
  await services.auth.login({ username: "admin", password: ADMIN_DEMO_PASS });
  return services;
}

describe("admin authorization and service boundaries", () => {
  it("rejects reader access to admin service methods", async () => {
    const services = createMockServices();
    await services.auth.login({
      username: "reader-a",
      password: READER_DEMO_PASS,
    });
    await expect(services.admin.overview()).rejects.toMatchObject({
      status: 403,
      code: "ADMIN_REQUIRED",
    });
  });

  it("reports simulated operational states without converting failures to success", async () => {
    const services = await adminServices();
    const overview = await services.admin.overview();
    expect(overview.simulated).toBe(true);
    expect(overview.failed_jobs).toBeGreaterThan(0);

    const sources = await services.admin.sources();
    expect(sources.some((source) => source.last_job_state === "failed")).toBe(
      true,
    );
    const job = await services.admin.ingestSource(sources[0].id);
    expect(job.state).toBe("queued");
  });

  it("marks incompatible experiments as non-comparable and keeps null metrics explicit", async () => {
    const services = await adminServices();
    const runs = await services.admin.experiments();
    const comparison = await services.admin.compare([runs[0].id, runs[1].id]);
    expect(comparison.comparable).toBe(false);
    expect(comparison.reason).toBeTruthy();

    const metrics = await services.admin.metrics(runs[2].id);
    const unavailable = metrics.find((metric) => metric.value === null);
    expect(unavailable?.reason).toBeTruthy();
    expect(unavailable?.skipped_count).toBeGreaterThan(0);
  });

  it("switches a ready algorithm version without modifying generated snapshots", async () => {
    const services = await adminServices();
    const [runtime, algorithms] = await Promise.all([
      services.admin.runtimeConfig(),
      services.admin.algorithmConfigs(),
    ]);
    const target = algorithms.find(
      (item) =>
        item.id !== runtime.recommendations_algorithm_id &&
        item.status === "ready",
    )!;
    const updated = await services.admin.updateRuntimeConfig(
      { recommendations_algorithm_id: target.id },
      runtime.etag,
    );
    expect(updated.recommendations_algorithm_id).toBe(target.id);
    expect(updated.revision).toBe(runtime.revision + 1);
  });

  it("edits a source, lists origins and requests job cancellation", async () => {
    const services = await adminServices();
    const [source] = await services.admin.sources();
    const updated = await services.admin.updateSource(
      source.id,
      { schedule: "0 */8 * * *" },
      source.etag,
    );
    expect(updated.schedule).toBe("0 */8 * * *");
    expect(updated.revision).toBe(source.revision + 1);

    const [article] = await services.admin.articles();
    const origins = await services.admin.articleOrigins(
      article.article.article_id,
    );
    expect(origins.length).toBeGreaterThan(0);
    expect(origins[0].source_name).toBeTruthy();

    const running = (await services.admin.jobs()).find(
      (job) => job.state === "running",
    )!;
    expect((await services.admin.cancelJob(running.job_id)).state).toBe(
      "cancel_requested",
    );
  });

  it("creates a source configuration without claiming acquisition succeeded", async () => {
    const services = await adminServices();
    const created = await services.admin.createSource({
      name: "Fictional Test Feed",
      feed_url: "https://example.invalid/test-feed.xml",
      schedule: "0 */6 * * *",
      rights_policy: "metadata_only",
    });
    expect(created.enabled).toBe(false);
    expect(created.last_job_state).toBeNull();
    expect(
      (await services.admin.sources()).some(
        (source) => source.id === created.id,
      ),
    ).toBe(true);
  });
});

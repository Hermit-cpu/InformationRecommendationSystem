import { describe, expect, it, vi } from "vitest";
import type { FeedSnapshot } from "../src/contracts/feed";
import { createHttpServices } from "../src/services/http/client";
import { createMockServices } from "../src/services/mock/services";

function jsonResponse(
  body: unknown,
  status = 200,
  headers: Record<string, string> = {},
) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json", ...headers },
  });
}

describe("mock reader services", () => {
  it("provides deterministic, unique filter options matching catalog articles without sharing mutable fixtures", async () => {
    const services = createMockServices();
    const topics = await services.catalog.topics();
    const sources = await services.catalog.sources();
    const cards = (
      await services.catalog.list({ q: "", sort: "latest", limit: 100 })
    ).items;
    expect(topics.length).toBeGreaterThan(0);
    expect(sources.length).toBeGreaterThan(0);
    expect(new Set(topics.map((topic) => topic.code)).size).toBe(topics.length);
    expect(new Set(sources.map((source) => source.id)).size).toBe(
      sources.length,
    );
    for (const card of cards) {
      if (card.topic) expect(topics).toContainEqual(card.topic);
      for (const source of card.sources) expect(sources).toContainEqual(source);
    }
    expect(await createMockServices().catalog.topics()).toEqual(topics);
    expect(await createMockServices().catalog.sources()).toEqual(sources);
    topics[0].label = "Mutated";
    sources[0].name = "Mutated";
    expect((await services.catalog.topics())[0].label).not.toBe("Mutated");
    expect((await services.catalog.sources())[0].name).not.toBe("Mutated");
  });

  it("keeps one article per snapshot and stable cursor pages", async () => {
    const services = createMockServices();
    const feed = await services.feed.latest("personal");
    expect(
      new Set(feed.items.map((item) => item.article.article_id)).size,
    ).toBe(feed.items.length);
    expect(feed.next_cursor).not.toBeNull();
    if (feed.next_cursor === null)
      throw new Error("Expected another feed page");

    const page = await services.feed.page(feed.snapshot_id, feed.next_cursor);
    expect(
      page.items.every(
        (item) =>
          !feed.items.some(
            (first) => first.article.article_id === item.article.article_id,
          ),
      ),
    ).toBe(true);
  });

  it("returns the same opaque page repeatedly and rejects a cursor from another snapshot", async () => {
    const services = createMockServices();
    const feed = await services.feed.latest("personal");
    if (feed.next_cursor === null)
      throw new Error("Expected another feed page");

    const first = await services.feed.page(feed.snapshot_id, feed.next_cursor);
    const repeated = await services.feed.page(
      feed.snapshot_id,
      feed.next_cursor,
    );
    expect(repeated).toEqual(first);

    const refreshed = await services.feed.refresh();
    await expect(
      services.feed.page(refreshed.snapshot_id, feed.next_cursor),
    ).rejects.toMatchObject({
      code: "INVALID_CURSOR",
    });
  });

  it("does not replace publication date with first seen date", async () => {
    const result = await createMockServices().catalog.list({
      q: "",
      topic: "science",
      sort: "latest",
    });
    expect(
      result.items.some(
        (item) => item.date_quality === "missing" && item.published_at === null,
      ),
    ).toBe(true);
  });

  it("uses explicit sort metadata and deterministic relevance ordering", async () => {
    const services = createMockServices();
    const latest = await services.catalog.list({
      q: "",
      topic: "science",
      sort: "latest",
      limit: 100,
    });
    expect(
      latest.items.some(
        (item) =>
          item.sort_time_kind === "first_seen_at" && item.published_at === null,
      ),
    ).toBe(true);
    expect(
      latest.items
        .filter((item) => item.published_at !== null)
        .every((item) => item.sort_time_kind === "published_at"),
    ).toBe(true);

    const query = "fictional tidal";
    const first = await services.catalog.list({
      q: query,
      sort: "relevance",
      limit: 100,
    });
    const repeated = await services.catalog.list({
      q: query,
      sort: "relevance",
      limit: 100,
    });
    expect(repeated.items.map((item) => item.article_id)).toEqual(
      first.items.map((item) => item.article_id),
    );
    expect(first.items.length).toBeGreaterThan(0);
    expect(
      first.items.every(
        (item) =>
          item.sort_time_kind === "relevance" && item.sort_time === null,
      ),
    ).toBe(true);
  });

  it("alternates between both completed fixed snapshots on consecutive refreshes", async () => {
    const services = createMockServices();
    const original = await services.feed.latest("personal");
    const refreshed = await services.feed.refresh();

    expect(refreshed.snapshot_id).not.toBe(original.snapshot_id);
    expect(refreshed.state).toBe("succeeded");
    expect(refreshed.generated_at).not.toBeNull();
    expect((await services.feed.latest("personal")).snapshot_id).toBe(
      refreshed.snapshot_id,
    );

    const refreshedAgain = await services.feed.refresh();
    expect(refreshedAgain.snapshot_id).toBe(original.snapshot_id);
  });

  it("keeps the previous snapshot when refresh fails", async () => {
    const services = createMockServices({ scenario: "refresh-failed" });
    const original = await services.feed.latest("personal");

    await expect(services.feed.refresh()).rejects.toMatchObject({
      status: 503,
      code: "FEED_REFRESH_FAILED",
      retryable: true,
    });
    expect(await services.feed.latest("personal")).toEqual(original);
  });

  it("reports snapshot expiry without falling back to another feed", async () => {
    const services = createMockServices({ scenario: "snapshot-expired" });
    const feed = await services.feed.latest("personal");
    if (feed.next_cursor === null)
      throw new Error("Expected another feed page");

    await expect(
      services.feed.page(feed.snapshot_id, feed.next_cursor),
    ).rejects.toMatchObject({
      status: 410,
      code: "SNAPSHOT_EXPIRED",
    });
  });

  it("marks reading open idempotently without changing other viewer state", async () => {
    const services = createMockServices();
    const feed = await services.feed.latest("personal");
    const articleId = feed.items[0].article.article_id;
    const before = await services.reading.detail(articleId);
    expect(before.viewer_state.is_read).toBe(false);

    await expect(
      services.reading.open(articleId, feed.snapshot_id),
    ).resolves.toEqual({ is_read: true });
    await expect(
      services.reading.open(articleId, feed.snapshot_id),
    ).resolves.toEqual({ is_read: true });
    const after = await services.reading.detail(articleId);
    expect(after.viewer_state).toEqual({
      ...before.viewer_state,
      is_read: true,
    });
  });

  it("warns about insufficient unread candidates without backfilling read articles", async () => {
    const services = createMockServices({ scenario: "insufficient" });
    const feed = await services.feed.latest("personal");

    expect(feed.unread_exhausted).toBe(true);
    expect(
      feed.warnings.some((warning) => warning.code === "NO_ELIGIBLE_UNREAD"),
    ).toBe(true);
    expect(feed.items.length).toBeLessThan(6);
    expect(feed.items.every((item) => !item.article.viewer_state.is_read)).toBe(
      true,
    );
  });

  it("provides honest media fallbacks and video capabilities", async () => {
    const result = await createMockServices().catalog.list({
      q: "",
      sort: "latest",
      limit: 100,
    });

    expect(result.items.some((item) => item.cover === null)).toBe(true);
    expect(
      result.items.some((item) => item.cover?.availability === "unavailable"),
    ).toBe(true);
    expect(result.items.some((item) => item.summary === null)).toBe(true);
    expect(
      result.items.some(
        (item) => item.video_reference?.capability === "placeholder",
      ),
    ).toBe(true);
    expect(
      result.items.some(
        (item) => item.video_reference?.capability === "external_link",
      ),
    ).toBe(true);
  });

  it("keeps withdrawn metadata distinct from unavailable reading material", async () => {
    const services = createMockServices();
    const withdrawn = await services.reading.detail(
      "10000000-0000-4000-8000-000000000010",
    );
    const unavailable = await services.reading.detail(
      "10000000-0000-4000-8000-000000000011",
    );

    expect(withdrawn.availability).toBe("withdrawn");
    expect(
      withdrawn.content_versions.every(
        (version) => version.availability === "removed",
      ),
    ).toBe(true);
    expect(unavailable.availability).toBe("unavailable");
    expect(
      unavailable.content_versions.some(
        (version) => version.availability === "expired",
      ),
    ).toBe(true);
  });
});

describe("http reader service boundary", () => {
  it("loads filter dictionaries through the exact documented GET endpoints", async () => {
    const topics = [
      { code: "science", label: "科学", dictionary_version: "v1" },
    ];
    const sources = [
      {
        id: "40000000-0000-4000-8000-000000000009",
        name: "HTTP source",
        language: "en",
        availability: "available",
      },
    ];
    const fetchFn = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === "/api/v1/topics") return jsonResponse(topics);
      if (String(input) === "/api/v1/sources") return jsonResponse(sources);
      throw new Error("Undocumented endpoint");
    });
    const services = createHttpServices({ fetchFn });
    expect(await services.catalog.topics()).toEqual(topics);
    expect(await services.catalog.sources()).toEqual(sources);
    expect(fetchFn.mock.calls.map(([input]) => input)).toEqual([
      "/api/v1/topics",
      "/api/v1/sources",
    ]);
    for (const [, init] of fetchFn.mock.calls as unknown as [
      string,
      RequestInit,
    ][]) {
      expect(init.method ?? "GET").toBe("GET");
      expect(init.body).toBeUndefined();
    }
  });

  it.each(["topics", "sources"] as const)(
    "propagates %s errors without falling back to mock options",
    async (method) => {
      const services = createHttpServices({
        fetchFn: vi.fn(async () => jsonResponse({ code: "UNAVAILABLE" }, 503)),
      });
      await expect(services.catalog[method]()).rejects.toMatchObject({
        status: 503,
        code: "UNAVAILABLE",
      });
    },
  );

  it("polls an accepted refresh job and reads only its completed snapshot", async () => {
    const jobId = "50000000-0000-4000-8000-000000000001";
    const snapshotId = "50000000-0000-4000-8000-000000000002";
    const completedSnapshot: FeedSnapshot = {
      snapshot_id: snapshotId,
      state: "succeeded",
      generated_at: "2026-10-24T10:00:00Z",
      profile_revision: 2,
      profile_outdated: false,
      algorithm: "fixed-http-test",
      data_digest: "fixed-http-test",
      items: [],
      next_cursor: null,
      has_more: false,
      unread_exhausted: false,
      warnings: [],
    };
    const responses = [
      jsonResponse({ job_id: jobId, state: "queued", result_ref: null }, 202),
      jsonResponse({
        job_id: jobId,
        state: "running",
        result_ref: null,
        error_code: null,
      }),
      jsonResponse({
        job_id: jobId,
        state: "succeeded",
        result_ref: { snapshot_id: snapshotId },
        error_code: null,
      }),
      jsonResponse(completedSnapshot),
    ];
    const calls: string[] = [];
    const fetchFn = vi.fn(async (input: RequestInfo | URL) => {
      calls.push(String(input));
      const response = responses.shift();
      if (!response) throw new Error("Unexpected request");
      return response;
    }) as unknown as typeof fetch;
    const services = createHttpServices({ fetchFn, pollIntervalMs: 0 });

    await expect(services.feed.refresh()).resolves.toEqual(completedSnapshot);
    expect(calls).toEqual([
      "/api/v1/me/recommendation-snapshots",
      `/api/v1/me/jobs/${jobId}`,
      `/api/v1/me/jobs/${jobId}`,
      `/api/v1/me/recommendation-snapshots/${snapshotId}`,
    ]);
  });

  it.each([
    {
      state: "failed",
      errorCode: "RECOMMENDATION_SOURCE_FAILED",
      expectedCode: "RECOMMENDATION_SOURCE_FAILED",
    },
    {
      state: "uncertain",
      errorCode: null,
      expectedCode: "FEED_REFRESH_UNCERTAIN",
    },
  ] as const)(
    "propagates a terminal $state refresh job without resubmitting",
    async ({ state, errorCode, expectedCode }) => {
      const jobId = "50000000-0000-4000-8000-000000000001";
      const responses = [
        jsonResponse({ job_id: jobId, state: "queued", result_ref: null }, 202),
        jsonResponse({
          job_id: jobId,
          state,
          result_ref: null,
          error_code: errorCode,
        }),
      ];
      const calls: string[] = [];
      const fetchFn = vi.fn(async (input: RequestInfo | URL) => {
        calls.push(String(input));
        const response = responses.shift();
        if (!response) throw new Error("Unexpected request");
        return response;
      }) as unknown as typeof fetch;
      const services = createHttpServices({ fetchFn, pollIntervalMs: 0 });

      await expect(services.feed.refresh()).rejects.toMatchObject({
        status: 503,
        code: expectedCode,
      });
      expect(calls).toEqual([
        "/api/v1/me/recommendation-snapshots",
        `/api/v1/me/jobs/${jobId}`,
      ]);
    },
  );

  it("times out polling without resubmitting the refresh job", async () => {
    const jobId = "50000000-0000-4000-8000-000000000001";
    const responses = [
      jsonResponse({ job_id: jobId, state: "queued", result_ref: null }, 202),
      jsonResponse({
        job_id: jobId,
        state: "running",
        result_ref: null,
        error_code: null,
      }),
      jsonResponse({
        job_id: jobId,
        state: "running",
        result_ref: null,
        error_code: null,
      }),
    ];
    const calls: string[] = [];
    const fetchFn = vi.fn(async (input: RequestInfo | URL) => {
      calls.push(String(input));
      const response = responses.shift();
      if (!response) throw new Error("Unexpected request");
      return response;
    }) as unknown as typeof fetch;
    const services = createHttpServices({
      fetchFn,
      pollIntervalMs: 0,
      maxPollAttempts: 2,
    });

    await expect(services.feed.refresh()).rejects.toMatchObject({
      status: 503,
      code: "FEED_REFRESH_TIMEOUT",
      retryable: true,
    });
    expect(calls).toEqual([
      "/api/v1/me/recommendation-snapshots",
      `/api/v1/me/jobs/${jobId}`,
      `/api/v1/me/jobs/${jobId}`,
    ]);
  });

  it("rejects a succeeded job without result_ref.snapshot_id", async () => {
    const jobId = "50000000-0000-4000-8000-000000000001";
    const responses = [
      jsonResponse({ job_id: jobId, state: "queued", result_ref: null }, 202),
      jsonResponse({
        job_id: jobId,
        state: "succeeded",
        result_ref: null,
        error_code: null,
      }),
    ];
    const calls: string[] = [];
    const fetchFn = vi.fn(async (input: RequestInfo | URL) => {
      calls.push(String(input));
      const response = responses.shift();
      if (!response) throw new Error("Unexpected request");
      return response;
    }) as unknown as typeof fetch;
    const services = createHttpServices({ fetchFn, pollIntervalMs: 0 });

    await expect(services.feed.refresh()).rejects.toMatchObject({
      status: 503,
      code: "FEED_RESULT_UNAVAILABLE",
      retryable: true,
    });
    expect(calls).toEqual([
      "/api/v1/me/recommendation-snapshots",
      `/api/v1/me/jobs/${jobId}`,
    ]);
  });

  it("rejects a referenced recommendation snapshot that has not succeeded", async () => {
    const jobId = "50000000-0000-4000-8000-000000000001";
    const snapshotId = "50000000-0000-4000-8000-000000000002";
    const responses = [
      jsonResponse({ job_id: jobId, state: "queued", result_ref: null }, 202),
      jsonResponse({
        job_id: jobId,
        state: "succeeded",
        result_ref: { snapshot_id: snapshotId },
        error_code: null,
      }),
      jsonResponse({
        snapshot_id: snapshotId,
        state: "running",
        generated_at: null,
        profile_revision: 2,
        profile_outdated: false,
        algorithm: "fixed-http-test",
        data_digest: "fixed-http-test",
        items: [],
        next_cursor: null,
        has_more: false,
        unread_exhausted: false,
        warnings: [],
      }),
    ];
    const calls: string[] = [];
    const fetchFn = vi.fn(async (input: RequestInfo | URL) => {
      calls.push(String(input));
      const response = responses.shift();
      if (!response) throw new Error("Unexpected request");
      return response;
    }) as unknown as typeof fetch;
    const services = createHttpServices({ fetchFn, pollIntervalMs: 0 });

    await expect(services.feed.refresh()).rejects.toMatchObject({
      status: 503,
      code: "FEED_NOT_READY",
      retryable: true,
    });
    expect(calls).toEqual([
      "/api/v1/me/recommendation-snapshots",
      `/api/v1/me/jobs/${jobId}`,
      `/api/v1/me/recommendation-snapshots/${snapshotId}`,
    ]);
  });

  it("uses the snapshot-bound world cursor on the world feed endpoint", async () => {
    const snapshotId = "50000000-0000-4000-8000-000000000010";
    const worldSnapshot: FeedSnapshot = {
      snapshot_id: snapshotId,
      state: "succeeded",
      generated_at: "2026-10-24T10:00:00Z",
      profile_revision: 0,
      profile_outdated: false,
      algorithm: "fixed-http-test",
      data_digest: "fixed-http-test",
      items: [],
      next_cursor: "world-cursor",
      has_more: true,
      unread_exhausted: false,
      warnings: [],
    };
    const responses = [
      jsonResponse(worldSnapshot),
      jsonResponse({ ...worldSnapshot, next_cursor: null, has_more: false }),
    ];
    const calls: string[] = [];
    const fetchFn = vi.fn(async (input: RequestInfo | URL) => {
      calls.push(String(input));
      const response = responses.shift();
      if (!response) throw new Error("Unexpected request");
      return response;
    }) as unknown as typeof fetch;
    const services = createHttpServices({ fetchFn });

    await services.feed.latest("world");
    await services.feed.page(snapshotId, "world-cursor");
    expect(calls).toEqual([
      "/api/v1/feeds/world",
      "/api/v1/feeds/world?cursor=world-cursor",
    ]);
  });

  it("rejects malformed JSON in successful HTTP responses", async () => {
    const fetchFn = vi.fn(
      async () =>
        new Response('{"items":', {
          status: 200,
          headers: {
            "content-type": "application/json",
            "x-request-id": "request-invalid-json",
          },
        }),
    ) as unknown as typeof fetch;
    const services = createHttpServices({ fetchFn });

    await expect(
      services.catalog.list({ q: "", sort: "latest" }),
    ).rejects.toMatchObject({
      type: "about:blank",
      title: "Invalid response",
      status: 200,
      code: "INVALID_RESPONSE",
      detail: "The server returned a successful response with malformed JSON.",
      request_id: "request-invalid-json",
      retryable: false,
    });
  });

  it("signals expired HTTP sessions without treating login rejection as expiry", async () => {
    const problem = {
      type: "about:blank",
      title: "Session expired",
      status: 401,
      code: "SESSION_EXPIRED",
      detail: "Sign in again.",
      request_id: "expired-session",
      retryable: false,
    };
    const listener = vi.fn();
    window.addEventListener("reader:unauthorized", listener);
    const fetchFn = vi.fn(async () =>
      jsonResponse(problem, 401),
    ) as unknown as typeof fetch;
    const services = createHttpServices({ fetchFn });

    await expect(services.auth.session()).rejects.toMatchObject({
      status: 401,
      code: "SESSION_EXPIRED",
    });
    expect(listener).toHaveBeenCalledTimes(1);

    listener.mockClear();
    await expect(
      services.auth.login({ username: "wrong", password: "wrong" }),
    ).rejects.toMatchObject({ status: 401 });
    expect(listener).not.toHaveBeenCalled();
    window.removeEventListener("reader:unauthorized", listener);
  });

  it("converts HTTP errors to Problems and preserves Retry-After", async () => {
    const problem = {
      type: "about:blank",
      title: "Too many requests",
      status: 429,
      code: "RATE_LIMITED",
      detail: "Retry later.",
      request_id: "request-http-test",
      retryable: true,
    };
    const fetchFn = vi.fn(async () =>
      jsonResponse(problem, 429, { "retry-after": "17" }),
    ) as unknown as typeof fetch;
    const services = createHttpServices({ fetchFn });

    await expect(
      services.catalog.list({ q: "", sort: "latest" }),
    ).rejects.toMatchObject({
      ...problem,
      retry_after: 17,
    });
  });
});

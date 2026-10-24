import type {
  ArticleCard,
  ArticleDetail,
  SourceSummary,
  Topic,
} from "../../contracts/article";
import type { CursorPage, Problem, UUID } from "../../contracts/common";
import type { FeedSnapshot } from "../../contracts/feed";
import { ReaderServiceError } from "../types";
import type { ReaderServices } from "../types";

export interface HttpServiceOptions {
  baseUrl?: string;
  fetchFn?: typeof fetch;
  pollIntervalMs?: number;
  maxPollAttempts?: number;
}

type JobState =
  | "queued"
  | "running"
  | "retry_wait"
  | "succeeded"
  | "failed"
  | "cancel_requested"
  | "cancelled"
  | "uncertain";

interface TaskRef {
  job_id: UUID;
  state: JobState;
  result_ref: Record<string, unknown> | null;
}

interface Job extends TaskRef {
  error_code?: string | null;
  retryable?: boolean;
}

function queryPath(
  path: string,
  values: Record<string, string | number | undefined>,
): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) {
    if (value !== undefined) query.set(key, String(value));
  }
  const serialized = query.toString();
  return serialized ? `${path}?${serialized}` : path;
}

function retryAfter(response: Response): number | string | null {
  const value = response.headers.get("retry-after");
  if (value === null) return null;
  return /^\d+$/.test(value) ? Number(value) : value;
}

function jobProblem(
  job: Job,
  code: string,
  detail: string,
  retryable: boolean,
): ReaderServiceError {
  return new ReaderServiceError({
    type: "about:blank",
    title: "Recommendation refresh did not complete",
    status: 503,
    code,
    detail,
    request_id: `job-${job.job_id}`,
    retryable,
  });
}

export function createHttpServices(
  options: HttpServiceOptions = {},
): ReaderServices {
  const baseUrl = (
    options.baseUrl ??
    import.meta.env.VITE_API_BASE ??
    "/api/v1"
  ).replace(/\/$/, "");
  const fetchFn = options.fetchFn ?? globalThis.fetch.bind(globalThis);
  const pollIntervalMs = options.pollIntervalMs ?? 1_000;
  const maxPollAttempts = options.maxPollAttempts ?? 60;
  const worldSnapshotIds = new Set<UUID>();

  async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers);
    headers.set("accept", "application/json");
    if (init.body !== undefined && !headers.has("content-type")) {
      headers.set("content-type", "application/json");
    }
    const response = await fetchFn(`${baseUrl}${path}`, {
      ...init,
      credentials: "include",
      headers,
    });
    const text = await response.text();
    let body: unknown = null;
    let malformedJson = false;
    if (text) {
      try {
        body = JSON.parse(text);
      } catch {
        malformedJson = true;
      }
    }
    if (!response.ok) {
      const problem = (body ?? {}) as Partial<Problem>;
      throw new ReaderServiceError(
        {
          type: typeof problem.type === "string" ? problem.type : "about:blank",
          title:
            typeof problem.title === "string"
              ? problem.title
              : response.statusText || "Request failed",
          status: response.status,
          code: typeof problem.code === "string" ? problem.code : "HTTP_ERROR",
          detail:
            typeof problem.detail === "string"
              ? problem.detail
              : "The HTTP request failed.",
          request_id:
            typeof problem.request_id === "string"
              ? problem.request_id
              : (response.headers.get("x-request-id") ?? "unknown"),
          retryable:
            typeof problem.retryable === "boolean"
              ? problem.retryable
              : response.status === 429 || response.status === 503,
        },
        retryAfter(response),
      );
    }
    if (malformedJson) {
      throw new ReaderServiceError({
        type: "about:blank",
        title: "Invalid response",
        status: response.status,
        code: "INVALID_RESPONSE",
        detail:
          "The server returned a successful response with malformed JSON.",
        request_id: response.headers.get("x-request-id") ?? "unknown",
        retryable: false,
      });
    }
    return body as T;
  }

  async function pause(): Promise<void> {
    if (pollIntervalMs === 0) {
      await Promise.resolve();
      return;
    }
    await new Promise<void>((resolve) => setTimeout(resolve, pollIntervalMs));
  }

  return {
    catalog: {
      topics(): Promise<Topic[]> {
        return request("/topics");
      },
      sources(): Promise<SourceSummary[]> {
        return request("/sources");
      },
      list(params): Promise<CursorPage<ArticleCard>> {
        return request(
          queryPath("/articles", {
            q: params.q,
            topic: params.topic,
            source_id: params.source_id,
            content_kind: params.content_kind,
            sort: params.sort,
            cursor: params.cursor,
            limit: params.limit,
          }),
        );
      },
    },
    feed: {
      async latest(kind) {
        const snapshot = await request<FeedSnapshot>(
          kind === "personal"
            ? "/me/recommendation-snapshots/latest"
            : "/feeds/world",
        );
        if (kind === "world") worldSnapshotIds.add(snapshot.snapshot_id);
        return snapshot;
      },
      async page(snapshotId, cursor) {
        if (worldSnapshotIds.has(snapshotId)) {
          const snapshot = await request<FeedSnapshot>(
            queryPath("/feeds/world", { cursor: cursor ?? undefined }),
          );
          worldSnapshotIds.add(snapshot.snapshot_id);
          return snapshot;
        }
        return request<FeedSnapshot>(
          queryPath(`/me/recommendation-snapshots/${snapshotId}`, {
            cursor: cursor ?? undefined,
          }),
        );
      },
      async refresh() {
        const idempotencyKey = crypto.randomUUID();
        const accepted = await request<TaskRef>(
          "/me/recommendation-snapshots",
          {
            method: "POST",
            headers: { "idempotency-key": idempotencyKey },
            body: JSON.stringify({}),
          },
        );

        for (let attempt = 0; attempt < maxPollAttempts; attempt += 1) {
          const job = await request<Job>(`/me/jobs/${accepted.job_id}`);
          if (job.state === "succeeded") {
            const snapshotId = job.result_ref?.snapshot_id;
            if (typeof snapshotId !== "string") {
              throw jobProblem(
                job,
                "FEED_RESULT_UNAVAILABLE",
                "The completed job did not provide a readable snapshot reference.",
                true,
              );
            }
            const snapshot = await request<FeedSnapshot>(
              `/me/recommendation-snapshots/${snapshotId}`,
            );
            if (snapshot.state !== "succeeded") {
              throw jobProblem(
                job,
                "FEED_NOT_READY",
                "The referenced recommendation snapshot is not complete.",
                true,
              );
            }
            return snapshot;
          }
          if (
            job.state === "failed" ||
            job.state === "cancelled" ||
            job.state === "uncertain"
          ) {
            const code =
              job.error_code ?? `FEED_REFRESH_${job.state.toUpperCase()}`;
            throw jobProblem(
              job,
              code,
              job.state === "uncertain"
                ? "The refresh outcome is uncertain; the request was not submitted again."
                : "The previous snapshot must be retained.",
              job.retryable ?? job.state === "failed",
            );
          }
          if (attempt + 1 === maxPollAttempts) break;
          await pause();
        }
        throw jobProblem(
          accepted,
          "FEED_REFRESH_TIMEOUT",
          "The refresh job did not complete within the polling limit.",
          true,
        );
      },
    },
    reading: {
      detail(articleId): Promise<ArticleDetail> {
        return request(`/articles/${articleId}`);
      },
      similar(articleId): Promise<ArticleCard[]> {
        return request(`/articles/${articleId}/similar`);
      },
      open(articleId, snapshotId): Promise<{ is_read: boolean }> {
        const clientEventId = crypto.randomUUID();
        return request("/me/reading-events", {
          method: "POST",
          headers: { "idempotency-key": clientEventId },
          body: JSON.stringify({
            client_event_id: clientEventId,
            article_id: articleId,
            event_type: "detail_open",
            ...(snapshotId === null ? {} : { snapshot_id: snapshotId }),
          }),
        });
      },
    },
  };
}

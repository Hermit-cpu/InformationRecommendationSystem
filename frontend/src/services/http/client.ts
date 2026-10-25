import type {
  ArticleCard,
  ArticleDetail,
  SourceSummary,
  Topic,
} from "../../contracts/article";
import type { CursorPage, Problem, UUID } from "../../contracts/common";
import type { FeedSnapshot } from "../../contracts/feed";
import type { Session } from "../../contracts/account";
import type {
  AIRun,
  Conversation,
  ConversationTurn,
  ModelConfig,
  ModelConfigInput,
  ModelProtocol,
} from "../../contracts/ai";
import type {
  ArticlePersonalState,
  Favorite,
  FavoriteGroup,
  FeedbackItem,
  GroupDeletionResult,
  HistoryItem,
  Interests,
  Note,
  NoteListItem,
  Versioned,
} from "../../contracts/library";
import type {
  AdminAccount,
  AdminAccountInput,
  AdminArticle,
  AdminArticleOrigin,
  AdminJob,
  AdminOverview,
  AdminSource,
  AdminSourceInput,
  AdminSourceUpdateInput,
  AlgorithmConfig,
  AuditEvent,
  CleanupPreview,
  Curation,
  DatasetVersion,
  ExperimentCase,
  ExperimentComparison,
  ExperimentMetric,
  ExperimentRun,
  ExperimentRunInput,
  FeatureModel,
  IngestBatch,
  QualityReport,
  RuntimeConfig,
  TranslationConfig,
  TranslationConfigInput,
} from "../../contracts/admin";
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
  let csrfToken: string | null = null;

  // 防伪预检走独立通道，失败不解读为会话过期（登录被拒≠会话过期）
  async function ensureCsrf(): Promise<string> {
    if (csrfToken) return csrfToken;
    const body = await rawRequest<{ csrf_token: string }>("/auth/csrf");
    csrfToken = body.csrf_token;
    return csrfToken;
  }

  async function rawRequest<T>(path: string): Promise<T> {
    const response = await fetchFn(`${baseUrl}${path}`, {
      credentials: "include",
      headers: { accept: "application/json" },
    });
    const text = await response.text();
    let body: unknown = null;
    if (text) {
      body = JSON.parse(text);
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
    return body as T;
  }

  async function requestMeta<T>(
    path: string,
    init: RequestInit = {},
    retryOnCsrf = true,
  ): Promise<{ body: T; response: Response }> {
    const headers = new Headers(init.headers);
    headers.set("accept", "application/json");
    if (init.body !== undefined && !headers.has("content-type")) {
      headers.set("content-type", "application/json");
    }
    const method = (init.method ?? "GET").toUpperCase();
    if (method !== "GET" && method !== "HEAD") {
      headers.set("x-csrf-token", await ensureCsrf());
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
      if (response.status === 401 && path !== "/auth/login") {
        csrfToken = null;
        window.dispatchEvent(new Event("reader:unauthorized"));
      }
      const problem = (body ?? {}) as Partial<Problem>;
      if (
        response.status === 403 &&
        problem.code === "CSRF_INVALID" &&
        retryOnCsrf &&
        method !== "GET" &&
        method !== "HEAD"
      ) {
        csrfToken = null;
        return requestMeta<T>(path, init, false);
      }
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
    // 登录成功会轮换会话并返回新的防伪令牌
    if (path === "/auth/login") {
      const token = (body as { csrf_token?: unknown } | null)?.csrf_token;
      if (typeof token === "string") csrfToken = token;
    }
    return { body: body as T, response };
  }

  async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
    return (await requestMeta<T>(path, init)).body;
  }

  async function versioned<T>(
    path: string,
    init: RequestInit = {},
  ): Promise<Versioned<T>> {
    const { body, response } = await requestMeta<T>(path, init);
    const etag = response.headers.get("etag");
    if (!etag) {
      throw new ReaderServiceError({
        type: "about:blank",
        title: "Missing version",
        status: response.status,
        code: "MISSING_ETAG",
        detail:
          "The server response did not include the required version marker.",
        request_id: response.headers.get("x-request-id") ?? "unknown",
        retryable: false,
      });
    }
    return { data: body, etag };
  }

  async function versionedResource<T extends { etag: string }>(
    path: string,
    init: RequestInit = {},
  ): Promise<T> {
    const { body, response } = await requestMeta<T>(path, init);
    return { ...body, etag: response.headers.get("etag") ?? body.etag };
  }

  function mutation(etag: string | null, body?: unknown): RequestInit {
    return {
      method: "PUT",
      headers: {
        ...(etag ? { "if-match": etag } : { "if-none-match": "*" }),
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    };
  }

  async function pause(): Promise<void> {
    if (pollIntervalMs === 0) {
      await Promise.resolve();
      return;
    }
    await new Promise<void>((resolve) => setTimeout(resolve, pollIntervalMs));
  }

  async function waitForRun(initial: AIRun): Promise<AIRun> {
    const terminal = new Set(["succeeded", "failed", "cancelled", "uncertain"]);
    let current = initial;
    for (let attempt = 0; attempt < maxPollAttempts; attempt += 1) {
      if (terminal.has(current.state)) return current;
      await pause();
      current = await request<AIRun>(`/me/ai-runs/${current.run_id}`);
    }
    throw new ReaderServiceError({
      type: "about:blank",
      title: "AI response timeout",
      status: 503,
      code: "AI_RUN_TIMEOUT",
      detail: "AI 任务在轮询时限内未完成，未自动重发。",
      request_id: `run-${initial.run_id}`,
      retryable: true,
    });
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
    auth: {
      session: () => request<Session>("/auth/session"),
      login: (input) =>
        request<Session>("/auth/login", {
          method: "POST",
          body: JSON.stringify(input),
        }),
      logout: () => request<void>("/auth/logout", { method: "POST" }),
      changePassword: (input) =>
        request<void>("/me/password", {
          method: "PUT",
          body: JSON.stringify(input),
        }),
    },
    preferences: {
      getInterests: () => versioned<Interests>("/me/interests"),
      async saveInterests(topics, englishKeywords, currentEtag) {
        return versioned<Interests>("/me/interests", {
          ...mutation(currentEtag, {
            topics,
            english_keywords: englishKeywords,
          }),
        });
      },
      history: () => request<CursorPage<HistoryItem>>("/me/history"),
      async markUnread(articleId) {
        await request<void>(`/me/articles/${articleId}/read-state`, {
          method: "PUT",
          body: JSON.stringify({ is_read: false }),
        });
        return request<ArticlePersonalState>(`/me/articles/${articleId}/state`);
      },
      getFeedback: () => request<CursorPage<FeedbackItem>>("/me/feedback"),
      setFeedback: (articleId) =>
        request<ArticlePersonalState>(`/me/articles/${articleId}/feedback`, {
          method: "PUT",
          body: JSON.stringify({ kind: "not_interested" }),
        }),
      removeFeedback: (articleId) =>
        request<ArticlePersonalState>(`/me/articles/${articleId}/feedback`, {
          method: "DELETE",
        }),
    },
    library: {
      listGroups: () => request<FavoriteGroup[]>("/me/favorite-groups"),
      listFavorites: (params) =>
        request<CursorPage<Favorite>>(
          queryPath("/me/favorites", {
            group_id: params.group_id,
            q: params.q,
            cursor: params.cursor,
          }),
        ),
      createGroup: (name) =>
        request<FavoriteGroup>("/me/favorite-groups", {
          method: "POST",
          body: JSON.stringify({ name }),
        }),
      renameGroup: (groupId, name, currentEtag) =>
        request<FavoriteGroup>(`/me/favorite-groups/${groupId}`, {
          method: "PATCH",
          headers: { "if-match": currentEtag },
          body: JSON.stringify({ name }),
        }),
      deleteGroup: (groupId, currentEtag) =>
        request<GroupDeletionResult>(`/me/favorite-groups/${groupId}`, {
          method: "DELETE",
          headers: { "if-match": currentEtag },
        }),
      addFavorite: (articleId) =>
        request<Favorite>(`/me/articles/${articleId}/favorite`, {
          method: "PUT",
        }),
      removeFavorite: (articleId) =>
        request<Favorite>(`/me/articles/${articleId}/favorite`, {
          method: "DELETE",
        }),
      setFavoriteGroups: (articleId, groupIds, currentEtag) =>
        request<Favorite>(`/me/articles/${articleId}/favorite/groups`, {
          method: "PUT",
          headers: { "if-match": currentEtag },
          body: JSON.stringify({ group_ids: groupIds }),
        }),
      async getNote(articleId) {
        try {
          return await versionedResource<Note>(
            `/me/articles/${articleId}/note`,
          );
        } catch (cause) {
          if (cause instanceof ReaderServiceError && cause.status === 404) {
            return null;
          }
          throw cause;
        }
      },
      saveNote: (articleId, body, currentEtag) =>
        versionedResource<Note>(`/me/articles/${articleId}/note`, {
          ...mutation(currentEtag, { body }),
        }),
      deleteNote: (articleId, currentEtag) =>
        versionedResource<Note>(`/me/articles/${articleId}/note`, {
          method: "DELETE",
          headers: { "if-match": currentEtag },
        }),
      listNotes: (q) =>
        request<CursorPage<NoteListItem>>(
          queryPath("/me/notes", { q: q || undefined }),
        ),
      getArticleState: (articleId) =>
        request<ArticlePersonalState>(`/me/articles/${articleId}/state`),
    },
    ai: {
      protocols: () => request<ModelProtocol[]>("/model-protocols"),
      async getModelConfig() {
        try {
          return await versioned<ModelConfig>("/me/model-config");
        } catch (cause) {
          if (cause instanceof ReaderServiceError && cause.status === 404) {
            return null;
          }
          throw cause;
        }
      },
      saveModelConfig: (input: ModelConfigInput, currentEtag) =>
        versioned<ModelConfig>(
          "/me/model-config",
          mutation(currentEtag, input),
        ),
      async deleteModelConfig(currentEtag) {
        await request<void>("/me/model-config", {
          method: "DELETE",
          headers: { "if-match": currentEtag },
        });
      },
      validateModelConfig: (revision) =>
        versioned<ModelConfig>("/me/model-config/validations", {
          method: "POST",
          headers: { "idempotency-key": crypto.randomUUID() },
          body: JSON.stringify({
            acknowledge_possible_usage: true,
            revision,
          }),
        }),
      async getArticleRun(articleId, articleVersionId) {
        try {
          const result = await request<AIRun[] | AIRun | null>(
            queryPath("/me/ai-runs", {
              article_id: articleId,
              article_version_id: articleVersionId,
            }),
          );
          return Array.isArray(result) ? (result[0] ?? null) : result;
        } catch (cause) {
          if (cause instanceof ReaderServiceError && cause.status === 404) {
            return null;
          }
          throw cause;
        }
      },
      async generateExplanation(articleId, articleVersionId, mode) {
        const created = await request<AIRun>("/me/ai-runs", {
          method: "POST",
          headers: { "idempotency-key": crypto.randomUUID() },
          body: JSON.stringify({
            article_id: articleId,
            article_version_id: articleVersionId,
            operation: "article_explanation",
            generation_mode: mode,
            input_strategy: "prefer_body_allow_summary",
            output_language: "zh-CN",
          }),
        });
        return waitForRun(created);
      },
      createConversation: (rootRunId) =>
        request<Conversation>("/me/article-conversations", {
          method: "POST",
          headers: { "idempotency-key": crypto.randomUUID() },
          body: JSON.stringify({ root_run_id: rootRunId }),
        }),
      async getConversationForRun(runId) {
        try {
          const result = await request<Conversation[] | Conversation | null>(
            queryPath("/me/article-conversations", { root_run_id: runId }),
          );
          return Array.isArray(result) ? (result[0] ?? null) : result;
        } catch (cause) {
          if (cause instanceof ReaderServiceError && cause.status === 404) {
            return null;
          }
          throw cause;
        }
      },
      listTurns: (conversationId) =>
        request<ConversationTurn[]>(
          `/me/article-conversations/${conversationId}/turns`,
        ),
      async ask(conversationId, question, currentEtag) {
        const turn = await request<ConversationTurn>(
          `/me/article-conversations/${conversationId}/turns`,
          {
            method: "POST",
            headers: {
              "if-match": currentEtag,
              "idempotency-key": crypto.randomUUID(),
            },
            body: JSON.stringify({ question }),
          },
        );
        if (turn.run) await waitForRun(turn.run);
        return turn;
      },
      async cancelRun(runId) {
        await request<void>(`/me/ai-runs/${runId}/cancellations`, {
          method: "POST",
        });
      },
    },
    admin: {
      overview: () => request<AdminOverview>("/admin/overview"),
      sources: () => request<AdminSource[]>("/admin/sources"),
      createSource: (input: AdminSourceInput) =>
        request<AdminSource>("/admin/sources", {
          method: "POST",
          body: JSON.stringify(input),
        }),
      updateSource: (sourceId, patch: AdminSourceUpdateInput, currentEtag) =>
        request<AdminSource>(`/admin/sources/${sourceId}`, {
          method: "PATCH",
          headers: { "if-match": currentEtag },
          body: JSON.stringify(patch),
        }),
      toggleSource: (sourceId, enabled, currentEtag) =>
        request<AdminSource>(`/admin/sources/${sourceId}`, {
          method: "PATCH",
          headers: { "if-match": currentEtag },
          body: JSON.stringify({ enabled }),
        }),
      ingestSource: (sourceId) =>
        request<AdminJob>(`/admin/sources/${sourceId}/ingest-jobs`, {
          method: "POST",
          headers: { "idempotency-key": crypto.randomUUID() },
          body: JSON.stringify({}),
        }),
      batches: () => request<IngestBatch[]>("/admin/ingest-batches"),
      articles: (q) =>
        request<AdminArticle[]>(
          queryPath("/admin/articles", { q: q || undefined }),
        ),
      articleOrigins: (articleId) =>
        request<AdminArticleOrigin[]>(`/admin/articles/${articleId}/origins`),
      setDisplayState: (articleId, state, reason, currentEtag) =>
        request<AdminArticle>(`/admin/articles/${articleId}/display-state`, {
          method: "PATCH",
          headers: { "if-match": currentEtag },
          body: JSON.stringify({ display_state: state, reason }),
        }),
      quality: () => request<QualityReport>("/admin/data-quality?scope=global"),
      algorithmConfigs: () =>
        request<AlgorithmConfig[]>("/admin/algorithm-configs"),
      createAlgorithm: (algorithm, parameters) =>
        request<AlgorithmConfig>("/admin/algorithm-configs", {
          method: "POST",
          body: JSON.stringify({ algorithm, parameters }),
        }),
      runtimeConfig: () => request<RuntimeConfig>("/admin/runtime-config"),
      featureModels: () => request<FeatureModel[]>("/admin/feature-models"),
      createFeatureModel: (maxFeatures, activate) =>
        request<FeatureModel>("/admin/feature-models", {
          method: "POST",
          body: JSON.stringify({
            max_features: maxFeatures,
            activate,
          }),
        }),
      updateRuntimeConfig: (patch, currentEtag) =>
        request<RuntimeConfig>("/admin/runtime-config", {
          method: "PATCH",
          headers: { "if-match": currentEtag },
          body: JSON.stringify(patch),
        }),
      curations: () => request<Curation[]>("/admin/curations"),
      createCuration: (articleId, position, validUntil) =>
        request<Curation>("/admin/curations", {
          method: "POST",
          body: JSON.stringify({
            article_id: articleId,
            priority: position,
            starts_at: new Date().toISOString(),
            ends_at: validUntil,
          }),
        }),
      withdrawCuration: (curationId, currentEtag) =>
        request<Curation>(`/admin/curations/${curationId}`, {
          method: "PATCH",
          headers: { "if-match": currentEtag },
          body: JSON.stringify({ state: "withdrawn" }),
        }),
      datasets: () => request<DatasetVersion[]>("/admin/dataset-versions"),
      importDataset: (datasetId) =>
        request<AdminJob>(`/admin/datasets/${datasetId}/import-jobs`, {
          method: "POST",
          headers: { "idempotency-key": crypto.randomUUID() },
          body: JSON.stringify({}),
        }),
      experiments: () => request<ExperimentRun[]>("/admin/experiment-runs"),
      createExperiment: (input: ExperimentRunInput) =>
        request<ExperimentRun>("/admin/experiment-runs", {
          method: "POST",
          headers: { "idempotency-key": crypto.randomUUID() },
          body: JSON.stringify(input),
        }),
      metrics: (runId) =>
        request<ExperimentMetric[]>(`/admin/experiment-runs/${runId}/metrics`),
      cases: (runId) =>
        request<ExperimentCase[]>(`/admin/experiment-runs/${runId}/cases`),
      compare: (runIds) =>
        request<ExperimentComparison>(
          queryPath("/admin/experiment-comparisons", {
            run_ids: runIds.join(","),
          }),
        ),
      jobs: () => request<AdminJob[]>("/admin/jobs"),
      retryJob: (jobId) =>
        request<AdminJob>(`/admin/jobs/${jobId}/retries`, {
          method: "POST",
          headers: { "idempotency-key": crypto.randomUUID() },
          body: JSON.stringify({}),
        }),
      cancelJob: (jobId) =>
        request<AdminJob>(`/admin/jobs/${jobId}/cancellations`, {
          method: "POST",
          headers: { "idempotency-key": crypto.randomUUID() },
          body: JSON.stringify({}),
        }),
      accounts: () => request<AdminAccount[]>("/admin/users"),
      createAccount: (input: AdminAccountInput) =>
        request<AdminAccount>("/admin/users", {
          method: "POST",
          body: JSON.stringify(input),
        }),
      updateAccount: (accountId, patch, currentEtag) =>
        request<AdminAccount>(`/admin/users/${accountId}`, {
          method: "PATCH",
          headers: { "if-match": currentEtag },
          body: JSON.stringify(patch),
        }),
      resetPassword: (accountId, newPassword) =>
        request<{ message: string }>(
          `/admin/users/${accountId}/password-resets`,
          {
            method: "POST",
            headers: { "idempotency-key": crypto.randomUUID() },
            body: JSON.stringify({ new_password: newPassword }),
          },
        ),
      cleanupPreview: (scope) =>
        request<CleanupPreview>("/admin/cleanup-previews", {
          method: "POST",
          body: JSON.stringify({ scope }),
        }),
      auditEvents: () => request<AuditEvent[]>("/admin/audit-events"),
      translationConfig: () =>
        request<TranslationConfig>("/admin/translation-config"),
      updateTranslationConfig: (
        input: TranslationConfigInput,
        currentEtag: string | null,
      ) =>
        request<TranslationConfig>("/admin/translation-config", {
          method: "PUT",
          headers: currentEtag
            ? { "if-match": currentEtag }
            : { "if-none-match": "*" },
          body: JSON.stringify(input),
        }),
    },
  };
}

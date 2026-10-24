/**
 * 模拟数据层（阶段1—3验收用）。
 *
 * 边界：正式应用默认 VITE_DATA_MODE=http，从不加载本模块；
 * 本层仅由前端单测（.env.test）与 e2e（.env.demo）显式启用，
 * 以及阶段6前的 AI 场景演示。禁止在真实模式失败时回退到这里。
 * 阶段6完成 AI 真实接入、e2e 迁移到真实后端后整体删除本目录。
 */
import type { ArticleCard, ArticleDetail } from "../../contracts/article";
import type { CursorPage, UUID } from "../../contracts/common";
import type { FeedSnapshot } from "../../contracts/feed";
import { ReaderServiceError } from "../types";
import type { CatalogParams, ReaderServices } from "../types";
import {
  ARTICLE_DETAILS,
  PERSONAL_SNAPSHOTS,
  WORLD_SNAPSHOT,
} from "./fixtures";
import { createAdminMockLayer } from "./admin";
import { createPersonalMockLayer, registerArticles } from "./personal";

export type MockScenario =
  "normal" | "refresh-failed" | "snapshot-expired" | "insufficient";

export interface MockServiceOptions {
  scenario?: MockScenario;
}

const FEED_CURSOR_PREFIX = "mock-feed-v1";
const CATALOG_CURSOR_PREFIX = "mock-catalog-v1:";
const DEFAULT_FEED_LIMIT = 6;
const DEFAULT_CATALOG_LIMIT = 20;

function clone<T>(value: T): T {
  return structuredClone(value);
}

function problem(
  status: number,
  code: string,
  title: string,
  detail: string,
  retryable = false,
): ReaderServiceError {
  return new ReaderServiceError({
    type: "about:blank",
    title,
    status,
    code,
    detail,
    request_id: `mock-${code.toLowerCase()}`,
    retryable,
  });
}

function validateLimit(limit: number, defaultLimit: number): number {
  const resolved = limit ?? defaultLimit;
  if (!Number.isInteger(resolved) || resolved < 1 || resolved > 100) {
    throw problem(
      422,
      "INVALID_LIMIT",
      "Invalid page size",
      "Limit must be an integer from 1 to 100.",
    );
  }
  return resolved;
}

function encodeFeedCursor(snapshotId: UUID, offset: number): string {
  return `${FEED_CURSOR_PREFIX}:${snapshotId}:${offset}`;
}

function decodeFeedCursor(snapshotId: UUID, cursor: string): number {
  const parts = cursor.split(":");
  const offset = Number(parts[2]);
  if (
    parts.length !== 3 ||
    parts[0] !== FEED_CURSOR_PREFIX ||
    parts[1] !== snapshotId ||
    !/^\d+$/.test(parts[2] ?? "") ||
    !Number.isSafeInteger(offset)
  ) {
    throw problem(
      400,
      "INVALID_CURSOR",
      "Invalid cursor",
      "The feed cursor is invalid for this snapshot.",
    );
  }
  return offset;
}

export function paginate(
  snapshot: FeedSnapshot,
  cursor: string | null,
  limit = DEFAULT_FEED_LIMIT,
): FeedSnapshot {
  const resolvedLimit = validateLimit(limit, DEFAULT_FEED_LIMIT);
  const offset =
    cursor === null ? 0 : decodeFeedCursor(snapshot.snapshot_id, cursor);
  const items = snapshot.items.slice(offset, offset + resolvedLimit);
  const nextOffset = offset + items.length;
  const hasMore = nextOffset < snapshot.items.length;
  return clone({
    ...snapshot,
    items,
    next_cursor: hasMore
      ? encodeFeedCursor(snapshot.snapshot_id, nextOffset)
      : null,
    has_more: hasMore,
  });
}

function catalogKey(params: CatalogParams, limit: number): string {
  return JSON.stringify({
    q: params.q.trim().toLowerCase(),
    topic: params.topic ?? null,
    source_id: params.source_id ?? null,
    content_kind: params.content_kind ?? null,
    sort: params.sort,
    limit,
  });
}

function decodeCatalogOffset(cursor: string, expectedKey: string): number {
  const separator = cursor.lastIndexOf(":");
  const offsetText = cursor.slice(separator + 1);
  const offset = Number(offsetText);
  let key = "";
  try {
    key = decodeURIComponent(
      cursor.slice(CATALOG_CURSOR_PREFIX.length, separator),
    );
  } catch {
    // Converted to the stable service error below.
  }
  if (
    !cursor.startsWith(CATALOG_CURSOR_PREFIX) ||
    separator < CATALOG_CURSOR_PREFIX.length ||
    key !== expectedKey ||
    !/^\d+$/.test(offsetText) ||
    !Number.isSafeInteger(offset)
  ) {
    throw problem(
      400,
      "INVALID_CURSOR",
      "Invalid cursor",
      "The catalog cursor is invalid for these filters.",
    );
  }
  return offset;
}

function encodeCatalogCursor(key: string, offset: number): string {
  return `${CATALOG_CURSOR_PREFIX}${encodeURIComponent(key)}:${offset}`;
}

export function createMockServices(
  options: MockServiceOptions = {},
): ReaderServices {
  const scenario = options.scenario ?? "normal";
  registerArticles(ARTICLE_DETAILS);
  const personal = createPersonalMockLayer();
  const admin = createAdminMockLayer(personal, ARTICLE_DETAILS);
  const articles = new Map(
    ARTICLE_DETAILS.map((detail) => [detail.article_id, detail]),
  );
  const snapshots = new Map(
    [...PERSONAL_SNAPSHOTS, WORLD_SNAPSHOT].map((snapshot) => [
      snapshot.snapshot_id,
      snapshot,
    ]),
  );
  let currentPersonalSnapshotId = PERSONAL_SNAPSHOTS[0].snapshot_id;

  function toCard(detail: ArticleDetail): ArticleCard {
    const {
      author,
      original_links,
      content_versions,
      allowed_actions,
      ...card
    } = detail;
    void author;
    void original_links;
    void content_versions;
    void allowed_actions;
    return clone({
      ...card,
      viewer_state: personal.viewerState(detail.article_id),
    });
  }

  function toDetail(articleId: UUID): ArticleDetail {
    const detail = articles.get(articleId);
    if (!detail) {
      throw problem(
        404,
        "ARTICLE_NOT_FOUND",
        "Article not found",
        "The requested article is unavailable.",
      );
    }
    return clone({
      ...detail,
      viewer_state: personal.viewerState(articleId),
    });
  }

  function materializeSnapshot(snapshot: FeedSnapshot): FeedSnapshot {
    return {
      ...clone(snapshot),
      items: snapshot.items.map((item) => {
        const detail = articles.get(item.article.article_id);
        if (!detail) throw new Error("Fixture article missing from snapshot");
        return { ...clone(item), article: toCard(detail) };
      }),
    };
  }

  function currentSnapshot(kind: "personal" | "world"): FeedSnapshot {
    const snapshot =
      kind === "world"
        ? WORLD_SNAPSHOT
        : snapshots.get(currentPersonalSnapshotId);
    if (!snapshot) throw new Error("Fixture snapshot missing");
    const materialized = materializeSnapshot(snapshot);
    if (kind === "personal" && scenario === "insufficient") {
      return {
        ...materialized,
        items: materialized.items
          .filter((item) => !item.article.viewer_state.is_read)
          .slice(0, 2),
        unread_exhausted: true,
        warnings: [
          {
            code: "NO_ELIGIBLE_UNREAD",
            message:
              "Only a limited set of unread fictional candidates is available.",
          },
        ],
      };
    }
    return materialized;
  }

  async function listCatalog(
    params: CatalogParams,
  ): Promise<CursorPage<ArticleCard>> {
    const limit = validateLimit(
      params.limit ?? DEFAULT_CATALOG_LIMIT,
      DEFAULT_CATALOG_LIMIT,
    );
    const query = params.q.trim().toLowerCase();
    if (params.sort === "relevance" && query.length === 0) {
      throw problem(
        422,
        "INVALID_SORT_COMBINATION",
        "Relevance requires a query",
        "Use latest sorting when the search query is empty.",
      );
    }
    const key = catalogKey(params, limit);
    const offset =
      params.cursor === undefined ? 0 : decodeCatalogOffset(params.cursor, key);
    const matches = ARTICLE_DETAILS.filter((detail) => {
      if (detail.availability !== "active") return false;
      if (params.topic !== undefined && detail.topic?.code !== params.topic)
        return false;
      if (
        params.source_id !== undefined &&
        !detail.sources.some((source) => source.id === params.source_id)
      )
        return false;
      if (
        params.content_kind !== undefined &&
        detail.content_kind !== params.content_kind
      )
        return false;
      if (query.length === 0) return true;
      const searchable = [
        detail.title,
        detail.summary ?? "",
        ...detail.sources.map((source) => source.name),
      ]
        .join(" ")
        .toLowerCase();
      return searchable.includes(query);
    });

    const cards = matches.map((detail) => {
      const card = toCard(detail);
      if (params.sort === "relevance") {
        return {
          ...card,
          sort_time: null,
          sort_time_kind: "relevance" as const,
        };
      }
      const hasPublicationDate =
        detail.date_quality === "valid" && detail.published_at !== null;
      return {
        ...card,
        sort_time: hasPublicationDate
          ? detail.published_at
          : detail.first_seen_at,
        sort_time_kind: hasPublicationDate
          ? ("published_at" as const)
          : ("first_seen_at" as const),
      };
    });

    cards.sort((left, right) => {
      if (params.sort === "latest") {
        return (
          (right.sort_time ?? "").localeCompare(left.sort_time ?? "") ||
          left.article_id.localeCompare(right.article_id)
        );
      }
      const leftTitle = left.title.toLowerCase();
      const rightTitle = right.title.toLowerCase();
      const score = (card: ArticleCard, title: string) => {
        if (title.includes(query)) return 3;
        if (card.summary?.toLowerCase().includes(query)) return 2;
        return 1;
      };
      return (
        score(right, rightTitle) - score(left, leftTitle) ||
        left.article_id.localeCompare(right.article_id)
      );
    });

    const items = cards.slice(offset, offset + limit);
    const nextOffset = offset + items.length;
    const hasMore = nextOffset < cards.length;
    return clone({
      items,
      next_cursor: hasMore ? encodeCatalogCursor(key, nextOffset) : null,
      has_more: hasMore,
    });
  }

  return {
    catalog: {
      list: listCatalog,
      async topics() {
        const topics = ARTICLE_DETAILS.flatMap((detail) =>
          detail.topic ? [detail.topic] : [],
        );
        return clone([
          ...new Map(topics.map((topic) => [topic.code, topic])).values(),
        ]);
      },
      async sources() {
        const sources = ARTICLE_DETAILS.flatMap((detail) => detail.sources);
        return clone([
          ...new Map(sources.map((source) => [source.id, source])).values(),
        ]);
      },
    },
    feed: {
      async latest(kind) {
        return paginate(currentSnapshot(kind), null);
      },
      async page(snapshotId, cursor) {
        if (scenario === "snapshot-expired") {
          throw problem(
            410,
            "SNAPSHOT_EXPIRED",
            "Snapshot expired",
            "Refresh the feed before requesting another page.",
            true,
          );
        }
        const snapshot = snapshots.get(snapshotId);
        if (!snapshot) {
          throw problem(
            404,
            "SNAPSHOT_NOT_FOUND",
            "Snapshot not found",
            "The requested snapshot does not exist.",
          );
        }
        return paginate(materializeSnapshot(snapshot), cursor);
      },
      async refresh() {
        if (scenario === "refresh-failed") {
          throw problem(
            503,
            "FEED_REFRESH_FAILED",
            "Refresh failed",
            "The fixed refresh failure left the previous snapshot unchanged.",
            true,
          );
        }
        currentPersonalSnapshotId =
          currentPersonalSnapshotId === PERSONAL_SNAPSHOTS[0].snapshot_id
            ? PERSONAL_SNAPSHOTS[1].snapshot_id
            : PERSONAL_SNAPSHOTS[0].snapshot_id;
        return paginate(currentSnapshot("personal"), null);
      },
    },
    reading: {
      async detail(articleId) {
        return toDetail(articleId);
      },
      async similar(articleId) {
        const detail = articles.get(articleId);
        if (!detail) {
          throw problem(
            404,
            "ARTICLE_NOT_FOUND",
            "Article not found",
            "The requested article is unavailable.",
          );
        }
        const explicit: Record<string, number[]> = { 1: [8, 3], 8: [1, 3] };
        const sequence = Number(articleId.slice(-12));
        const sequences =
          explicit[sequence] ??
          ARTICLE_DETAILS.filter(
            (candidate) =>
              candidate.article_id !== articleId &&
              candidate.availability === "active" &&
              candidate.topic?.code === detail.topic?.code,
          ).map((candidate) => Number(candidate.article_id.slice(-12)));
        return sequences
          .slice(0, 3)
          .map((candidate) => toCard(ARTICLE_DETAILS[candidate - 1]));
      },
      async open(articleId, _snapshotId) {
        if (!articles.has(articleId)) {
          throw problem(
            404,
            "ARTICLE_NOT_FOUND",
            "Article not found",
            "The requested article is unavailable.",
          );
        }
        personal.recordOpen(articleId);
        return { is_read: true };
      },
    },
    demo: personal.demo,
    auth: personal.auth,
    preferences: personal.preferences,
    library: personal.library,
    ai: personal.ai,
    admin,
  };
}

import type {
  ArticleCard,
  ArticleDetail,
  SourceSummary,
  Topic,
} from "../contracts/article";
import type { CursorPage, Problem, UUID } from "../contracts/common";
import type { FeedSnapshot } from "../contracts/feed";

export interface CatalogParams {
  q: string;
  topic?: string;
  source_id?: UUID;
  content_kind?: ArticleCard["content_kind"];
  sort: "latest" | "relevance";
  cursor?: string;
  limit?: number;
}

export interface ReaderServices {
  catalog: {
    list(params: CatalogParams): Promise<CursorPage<ArticleCard>>;
    topics(): Promise<Topic[]>;
    sources(): Promise<SourceSummary[]>;
  };
  feed: {
    latest(kind: "personal" | "world"): Promise<FeedSnapshot>;
    page(snapshotId: UUID, cursor: string | null): Promise<FeedSnapshot>;
    refresh(): Promise<FeedSnapshot>;
  };
  reading: {
    detail(articleId: UUID): Promise<ArticleDetail>;
    similar(articleId: UUID): Promise<ArticleCard[]>;
    open(
      articleId: UUID,
      snapshotId: UUID | null,
    ): Promise<{ is_read: boolean }>;
  };
}

export class ReaderServiceError extends Error implements Problem {
  readonly type: string;
  readonly title: string;
  readonly status: number;
  readonly code: string;
  readonly detail: string;
  readonly request_id: string;
  readonly retryable: boolean;
  readonly retry_after: number | string | null;

  constructor(problem: Problem, retryAfter: number | string | null = null) {
    super(problem.detail);
    this.name = "ReaderServiceError";
    this.type = problem.type;
    this.title = problem.title;
    this.status = problem.status;
    this.code = problem.code;
    this.detail = problem.detail;
    this.request_id = problem.request_id;
    this.retryable = problem.retryable;
    this.retry_after = retryAfter;
  }
}

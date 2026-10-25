import type { ArticleCard } from "./article";
import type { ISODateTime, UUID, Warning } from "./common";

export interface RecommendationReason {
  code: string;
  message: string;
  basis: Record<string, unknown>;
}

export interface FeedItem {
  rank: number;
  article: ArticleCard;
  reasons: RecommendationReason[];
  components?: Record<string, unknown>;
}

export interface FeedSnapshot {
  snapshot_id: UUID;
  state: "queued" | "running" | "succeeded" | "failed";
  generated_at: ISODateTime | null;
  profile_revision: number;
  profile_outdated: boolean;
  algorithm: string;
  data_digest: string;
  items: FeedItem[];
  next_cursor: string | null;
  has_more: boolean;
  unread_exhausted: boolean;
  warnings: Warning[];
}

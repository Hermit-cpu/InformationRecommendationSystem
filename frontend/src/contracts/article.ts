import type { ISODateTime, UUID, ViewerState } from "./common";

export interface Topic {
  code: string;
  label: string;
  dictionary_version: string;
}

export interface SourceSummary {
  id: UUID;
  name: string;
  language: string;
  availability: "available" | "unavailable";
}

export interface Cover {
  media_id: UUID;
  url: string;
  alt: string;
  credit: string | null;
  availability: string;
}

export type VideoReference =
  { capability: "external_link"; url: string } | { capability: "placeholder" };

export type SortTimeKind = "published_at" | "first_seen_at" | "relevance";

export interface ArticleTranslation {
  language: string;
  status: "ready" | "failed" | "unconfigured" | string;
  machine_generated: boolean;
  title: string | null;
  summary: string | null;
  provider: string | null;
  model: string | null;
  error_code: string | null;
  translated_at: ISODateTime | null;
}

export interface ArticleCard {
  article_id: UUID;
  article_version_id: UUID;
  title: string;
  summary: string | null;
  topic: Topic | null;
  sources: SourceSummary[];
  published_at: ISODateTime | null;
  date_quality: "valid" | "missing" | "invalid";
  first_seen_at: ISODateTime;
  content_kind: "text_article" | "image_article" | "video_link";
  cover: Cover | null;
  viewer_state: ViewerState;
  availability: "active" | "withdrawn" | "unavailable";
  sort_time?: ISODateTime | null;
  sort_time_kind?: SortTimeKind | null;
  video_reference?: VideoReference;
  translation?: ArticleTranslation;
  similarity?: number;
  similarity_basis?: string;
}

export interface OriginalLink {
  source_id: UUID;
  url: string;
}

export interface TextBlock {
  block_id: string;
  kind: "paragraph" | "heading" | "image_caption";
  text: string;
  media_id: UUID | null;
}

export interface ContentVersion {
  id: UUID;
  scope: "summary" | "full" | "partial";
  availability: "available" | "expired" | "removed" | "unavailable";
  blocks: TextBlock[];
  retention_until: ISODateTime | null;
}

export interface ArticleDetail extends ArticleCard {
  author: string | null;
  original_links: OriginalLink[];
  content_versions: ContentVersion[];
  allowed_actions: string[];
}

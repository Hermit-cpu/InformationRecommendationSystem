import type { ISODateTime, UUID, ViewerState } from "./common";
import type { ArticleCard } from "./article";

export interface Versioned<T> {
  data: T;
  etag: string;
}

export interface Interests {
  topics: string[];
  english_keywords: string[];
  dictionary_version: string;
  revision: number;
}

export interface FavoriteGroup {
  id: UUID;
  name: string;
  position: number;
  count: number;
  revision: number;
  etag: string;
}

export interface Favorite {
  favorite_id: UUID;
  article: ArticleCard;
  group_ids: UUID[];
  revision: number;
  etag: string;
}

export interface Note {
  id: UUID;
  article_id: UUID;
  body: string | null;
  status: "active" | "deleted";
  revision: number;
  updated_at: ISODateTime;
  etag: string;
}

export interface NoteListItem {
  note: Note;
  article: ArticleCard;
}

export interface HistoryItem {
  article: ArticleCard;
  last_opened_at: ISODateTime;
  viewer_state: ViewerState;
}

export interface FeedbackItem {
  article: ArticleCard;
  kind: "not_interested";
  created_at: ISODateTime;
}

export interface ArticlePersonalState {
  viewer_state: ViewerState;
  group_ids: UUID[];
  note_status: "active" | "deleted" | "none";
  feedback: boolean;
}

export interface GroupDeletionResult {
  removed_relations: number;
  retained_favorites: number;
}

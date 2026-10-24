export type ISODateTime = string;
export type UUID = string;

export interface CursorPage<T> {
  items: T[];
  next_cursor: string | null;
  has_more: boolean;
}

export interface Problem {
  type: string;
  title: string;
  status: number;
  code: string;
  detail: string;
  request_id: string;
  retryable: boolean;
}

export interface ViewerState {
  is_read: boolean;
  is_favorited: boolean;
  is_disliked: boolean;
  has_note: boolean;
}

export interface Warning {
  code: string;
  message: string;
}

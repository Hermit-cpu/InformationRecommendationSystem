import type { ArticleCard, ArticleDetail } from "../../contracts/article";
import type { ViewerState } from "../../contracts/common";
import { ReaderServiceError } from "../types";

export function clone<T>(value: T): T {
  return structuredClone(value);
}

export function mockProblem(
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

export function cardOf(
  detail: ArticleDetail,
  viewerState: ViewerState = detail.viewer_state,
): ArticleCard {
  const {
    author: _author,
    original_links: _links,
    content_versions: _versions,
    allowed_actions: _actions,
    ...card
  } = detail;
  return clone({ ...card, viewer_state: { ...viewerState } });
}

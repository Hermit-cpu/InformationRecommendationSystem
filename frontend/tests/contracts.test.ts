import { describe, expect, expectTypeOf, it } from "vitest";
import type {
  ArticleCard,
  ArticleDetail,
  TextBlock,
} from "../src/contracts/article";
import type { CursorPage, Problem, ViewerState } from "../src/contracts/common";
import type { FeedSnapshot } from "../src/contracts/feed";

describe("reader contracts", () => {
  it("loads the contract modules at runtime", async () => {
    const modules = await Promise.all([
      import("../src/contracts/common"),
      import("../src/contracts/article"),
      import("../src/contracts/feed"),
    ]);

    expect(modules).toHaveLength(3);
  });

  it("keeps nested feed items and nullable publication dates", () => {
    const article = {
      article_id: crypto.randomUUID(),
      published_at: null,
    } as ArticleCard;
    const snapshot = {
      items: [{ rank: 1, article, reasons: [] }],
    } as unknown as FeedSnapshot;
    expect(snapshot.items[0].article.published_at).toBeNull();
  });

  it("supports detail, cursor, error, and video placeholder contracts", () => {
    const viewerState: ViewerState = {
      is_read: false,
      is_favorited: false,
      is_disliked: false,
      has_note: false,
    };
    const article = {
      article_id: "11111111-1111-4111-8111-111111111111",
      article_version_id: "22222222-2222-4222-8222-222222222222",
      title: "Fictional reader contract article",
      summary: null,
      topic: {
        code: "technology",
        label: "科技",
        dictionary_version: "2026-10",
      },
      sources: [],
      published_at: null,
      date_quality: "missing",
      first_seen_at: "2026-10-23T09:00:00+08:00",
      content_kind: "video_link",
      cover: null,
      viewer_state: viewerState,
      availability: "active",
      sort_time: null,
      sort_time_kind: null,
      video_reference: { capability: "placeholder" },
    } satisfies ArticleCard;
    const detail = {
      ...article,
      author: null,
      original_links: [
        {
          source_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
          url: "https://example.invalid/fictional-article",
        },
      ],
      content_versions: [
        {
          id: "33333333-3333-4333-8333-333333333333",
          scope: "partial",
          availability: "available",
          blocks: [
            {
              block_id: "p001",
              kind: "paragraph",
              text: "Fictional contract text.",
              media_id: null,
            },
          ],
          retention_until: null,
        },
      ],
      allowed_actions: ["detail_open"],
    } satisfies ArticleDetail;
    const page = {
      items: [article],
      next_cursor: null,
      has_more: false,
    } satisfies CursorPage<ArticleCard>;
    const problem = {
      type: "about:blank",
      title: "Snapshot expired",
      status: 410,
      code: "SNAPSHOT_EXPIRED",
      detail: "Refresh the snapshot.",
      request_id: "request-001",
      retryable: true,
    } satisfies Problem;

    expect(detail.topic?.dictionary_version).toBe("2026-10");
    expect(detail.video_reference?.capability).toBe("placeholder");
    expect(page.items[0].sort_time).toBeNull();
    expect(problem.status).toBe(410);
    expectTypeOf<ArticleCard["sort_time"]>().toEqualTypeOf<
      string | null | undefined
    >();
    expectTypeOf<ArticleCard["sort_time_kind"]>().toEqualTypeOf<
      "published_at" | "first_seen_at" | "relevance" | null | undefined
    >();
  });

  it("rejects text block kinds outside the reader contract", () => {
    const block = {
      block_id: "p002",
      // @ts-expect-error quote is not a supported reader text block
      kind: "quote",
      text: "Unsupported block",
      media_id: null,
    } satisfies TextBlock;

    expect(block.text).toBe("Unsupported block");
  });
});

import { createPinia, setActivePinia } from "pinia";
import { enableAutoUnmount, flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import appRouter from "../src/app/router";
import type { ArticleDetail, ContentVersion } from "../src/contracts/article";
import ArticleBlocks from "../src/features/article/ArticleBlocks.vue";
import ArticleMedia from "../src/features/article/ArticleMedia.vue";
import ArticlePage from "../src/pages/reader/ArticlePage.vue";
import { services } from "../src/services";
import { useReaderStore } from "../src/stores/reader";

const ARTICLE_ID = "10000000-0000-4000-8000-000000000001";
const SNAPSHOT_ID = "50000000-0000-4000-8000-000000000001";
const CONTENT_ID = "30000000-0000-4000-8000-000000000001";

function content(overrides: Partial<ContentVersion> = {}): ContentVersion {
  return {
    id: CONTENT_ID,
    scope: "full",
    availability: "available",
    retention_until: null,
    blocks: [
      {
        block_id: "p001",
        kind: "heading",
        text: "A fictional heading",
        media_id: null,
      },
      {
        block_id: "p002",
        kind: "paragraph",
        text: "A fictional paragraph.",
        media_id: null,
      },
      {
        block_id: "p003",
        kind: "image_caption",
        text: "Fictional caption.",
        media_id: "60000000-0000-4000-8000-000000000001",
      },
    ],
    ...overrides,
  };
}

function detail(overrides: Partial<ArticleDetail> = {}): ArticleDetail {
  return {
    article_id: ARTICLE_ID,
    article_version_id: "20000000-0000-4000-8000-000000000001",
    title: "Fictional tidal laboratory report",
    summary: "A clearly fictional summary.",
    topic: { code: "science", label: "Science", dictionary_version: "test-v1" },
    sources: [
      {
        id: "40000000-0000-4000-8000-000000000001",
        name: "Northfield Review (Fictional)",
        language: "en",
        availability: "available",
      },
    ],
    published_at: null,
    date_quality: "missing",
    first_seen_at: "2026-10-24T07:45:00Z",
    content_kind: "text_article",
    cover: null,
    viewer_state: {
      is_read: false,
      is_favorited: false,
      is_disliked: false,
      has_note: false,
    },
    availability: "active",
    author: "A Fictional Author",
    original_links: [
      {
        source_id: "40000000-0000-4000-8000-000000000001",
        url: "https://example.invalid/fictional-report",
      },
    ],
    content_versions: [content()],
    allowed_actions: [],
    ...overrides,
  };
}

enableAutoUnmount(afterEach);
beforeEach(async () => {
  vi.restoreAllMocks();
  await services.auth.login({
    username: "reader-a",
    password: "reader-demo",
  });
  vi.spyOn(services.reading, "detail").mockResolvedValue(detail());
  vi.spyOn(services.reading, "similar").mockResolvedValue([]);
  vi.spyOn(services.reading, "open").mockResolvedValue({ is_read: true });
  HTMLDialogElement.prototype.showModal = function showModal(
    this: HTMLDialogElement,
  ) {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    this.removeAttribute("open");
    this.dispatchEvent(new Event("close"));
  };
});
afterEach(() => vi.restoreAllMocks());

async function mountArticle(
  path = `/articles/${ARTICLE_ID}`,
  configure?: () => void,
) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: appRouter.options.routes,
  });
  await router.push(path);
  await router.isReady();
  const store = useReaderStore();
  configure?.();
  const wrapper = mount(ArticlePage, { global: { plugins: [pinia, router] } });
  await flushPromises();
  return { wrapper, router, store };
}

describe("article content states", () => {
  it("distinguishes unavailable content from an empty article", () => {
    const unavailable = mount(ArticleBlocks, {
      props: {
        blocks: [],
        availability: "removed",
        reason: "来源保留期限已结束",
      },
    });
    expect(unavailable.text()).toContain("正文暂不可展示");
    expect(unavailable.text()).toContain("来源保留期限已结束");

    const empty = mount(ArticleBlocks, {
      props: { blocks: [], availability: "available" },
    });
    expect(empty.text()).toContain("正文内容为空");
    expect(empty.text()).not.toContain("正文暂不可展示");
  });

  it("renders controlled block kinds through text interpolation and no HTML", () => {
    const unsafe = "Fictional <script>alert(1)</script>";
    const wrapper = mount(ArticleBlocks, {
      props: {
        blocks: [
          { block_id: "p001", kind: "paragraph", text: unsafe, media_id: null },
        ],
        availability: "available",
      },
    });
    expect(wrapper.get("p").text()).toBe(unsafe);
    expect(wrapper.find("script").exists()).toBe(false);
  });

  it("removes article media when loading fails", async () => {
    const wrapper = mount(ArticleMedia, {
      props: {
        cover: {
          media_id: "60000000-0000-4000-8000-000000000001",
          url: "/fictional.svg",
          alt: "Fictional illustration",
          credit: null,
          availability: "available",
        },
      },
    });
    expect(wrapper.find("img").exists()).toBe(true);
    await wrapper.get("img").trigger("error");
    expect(wrapper.emitted("error")).toHaveLength(1);
  });
});

describe("article workspace", () => {
  it("shows honest metadata and body, records one direct open without snapshot, and returns home", async () => {
    const { wrapper, router } = await mountArticle();
    expect(wrapper.get("h1").text()).toBe("Fictional tidal laboratory report");
    expect(wrapper.text()).toContain("发布时间缺失");
    expect(wrapper.text()).toContain("A Fictional Author");
    expect(wrapper.text()).toContain("A fictional paragraph.");
    expect(wrapper.text()).toContain("Fictional caption.");
    expect(wrapper.text()).toContain("原始来源");
    expect(wrapper.text()).toContain("尚未生成解读");
    expect(wrapper.text()).toContain("不会自动调用模型");
    expect(wrapper.text()).not.toContain("AI结论");
    expect(services.reading.open).toHaveBeenCalledExactlyOnceWith(
      ARTICLE_ID,
      null,
    );

    await wrapper.get('[data-action="back"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.fullPath).toBe("/");
  });

  it("returns to the actual feed source and passes its snapshot only to the open event", async () => {
    const { wrapper, router } = await mountArticle(
      `/articles/${ARTICLE_ID}`,
      () => {
        useReaderStore().articleSource = {
          articleId: ARTICLE_ID,
          fullPath: "/?feed=for-you&topic=science",
          kind: "personal",
          topic: "science",
          snapshotId: SNAPSHOT_ID,
          loadedPages: 2,
          scrollY: 740,
        };
      },
    );
    expect(wrapper.text()).toContain("Fictional tidal laboratory report");
    expect(services.reading.open).toHaveBeenCalledExactlyOnceWith(
      ARTICLE_ID,
      SNAPSHOT_ID,
    );
    await wrapper.get('[data-action="back"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.fullPath).toBe(
      "/?feed=for-you&topic=science",
    );
  });

  it("keeps the original list source across similar-report navigation", async () => {
    const relatedId = "10000000-0000-4000-8000-000000000008";
    const related = {
      ...detail(),
      article_id: relatedId,
      title: "Fictional related report",
    };
    vi.mocked(services.reading.similar).mockResolvedValue([related]);
    vi.mocked(services.reading.detail).mockImplementation(async (id) =>
      id === relatedId
        ? {
            ...related,
            author: "Another Fictional Author",
            original_links: [],
            content_versions: [content()],
            allowed_actions: [],
          }
        : detail(),
    );
    const { wrapper, router } = await mountArticle(
      `/articles/${ARTICLE_ID}`,
      () => {
        useReaderStore().articleSource = {
          articleId: ARTICLE_ID,
          fullPath: "/discover?q=tidal",
          kind: "catalog",
          topic: null,
          snapshotId: null,
          loadedPages: 1,
          scrollY: 320,
        };
      },
    );
    await wrapper.get(`a[href="/articles/${relatedId}"]`).trigger("click");
    await flushPromises();
    expect(wrapper.get("h1").text()).toBe("Fictional related report");
    expect(services.reading.open).toHaveBeenLastCalledWith(relatedId, null);
    await wrapper.get('[data-action="back"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.fullPath).toBe("/discover?q=tidal");
  });

  it("keeps readable body when the open event fails and shows an independent notice", async () => {
    vi.mocked(services.reading.open).mockRejectedValueOnce(
      new Error("offline"),
    );
    const { wrapper } = await mountArticle();
    expect(wrapper.text()).toContain("A fictional paragraph.");
    expect(wrapper.get(".article-state--notice").text()).toContain(
      "阅读状态暂时无法记录",
    );
  });

  it("preserves metadata when content is expired and explains why", async () => {
    vi.mocked(services.reading.detail).mockResolvedValueOnce(
      detail({
        content_versions: [
          content({
            availability: "expired",
            blocks: [],
            retention_until: "2026-09-01T00:00:00Z",
          }),
        ],
      }),
    );
    const { wrapper } = await mountArticle();
    expect(wrapper.get("h1").text()).toBe("Fictional tidal laboratory report");
    expect(wrapper.text()).toContain("正文暂不可展示");
    expect(wrapper.text()).toContain("来源保留期限已结束");
    expect(wrapper.text()).toContain("A clearly fictional summary.");
  });

  it("keeps detail failure retryable without pretending content exists", async () => {
    vi.mocked(services.reading.detail).mockRejectedValueOnce(
      new Error("offline"),
    );
    const { wrapper } = await mountArticle();
    expect(wrapper.get('[role="alert"]').text()).toContain("文章暂时无法加载");
    expect(wrapper.find("h1").exists()).toBe(false);
    vi.mocked(services.reading.detail).mockResolvedValueOnce(detail());
    await wrapper.get('[data-action="retry-detail"]').trigger("click");
    await flushPromises();
    expect(wrapper.get("h1").text()).toBe("Fictional tidal laboratory report");
  });

  it("exposes readable content and aside panes for narrow screens", async () => {
    const { wrapper } = await mountArticle();
    const tabs = wrapper.findAll('.article-pane-tabs [role="tab"]');
    expect(tabs).toHaveLength(2);
    expect(tabs[0].attributes("aria-selected")).toBe("true");
    await tabs[1].trigger("click");
    expect(wrapper.get('[data-pane="aside"]').attributes("data-pane")).toBe(
      "aside",
    );
    expect(tabs[1].attributes("aria-selected")).toBe("true");
    const assistTabs = wrapper.findAll('.assist__tabs [role="tab"]');
    expect(assistTabs.map((tab) => tab.text())).toEqual([
      "AI 解读",
      "背景术语",
      "我的笔记",
      "材料范围",
    ]);
  });

  it("opens only a disclosure dialog for video placeholders", async () => {
    vi.mocked(services.reading.detail).mockResolvedValueOnce(
      detail({
        content_kind: "video_link",
        video_reference: { capability: "placeholder" },
      }),
    );
    const { wrapper } = await mountArticle();
    await wrapper.get('[data-action="video-info"]').trigger("click");
    expect(
      wrapper.get('[aria-label="视频尚未支持"]').attributes("open"),
    ).toBeDefined();
    expect(wrapper.text()).toContain("本阶段不提供播放或视频理解");
  });
});

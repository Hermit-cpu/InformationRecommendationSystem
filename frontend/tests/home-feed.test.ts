import { createPinia, setActivePinia } from "pinia";
import { enableAutoUnmount, flushPromises, mount } from "@vue/test-utils";
import type { DOMWrapper } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import ReaderLayout from "../src/app/ReaderLayout.vue";
import appRouter from "../src/app/router";
import HomePage from "../src/pages/reader/HomePage.vue";
import ArticleCard from "../src/features/feed/ArticleCard.vue";
import LeadStory from "../src/features/feed/LeadStory.vue";
import type { FeedItem, FeedSnapshot } from "../src/contracts/feed";
import { services } from "../src/services";
import { ReaderServiceError } from "../src/services/types";
import { useReaderStore } from "../src/stores/reader";

enableAutoUnmount(afterEach);

const OLD_ID = "11111111-1111-4111-8111-111111111111";
const NEW_ID = "22222222-2222-4222-8222-222222222222";
const WORLD_ID = "33333333-3333-4333-8333-333333333333";
const CURSOR = "opaque/+ token=next?not-an-offset";

function item(rank: number, topic = "science"): FeedItem {
  return {
    rank,
    article: {
      article_id: `10000000-0000-4000-8000-${String(rank).padStart(12, "0")}`,
      article_version_id: `20000000-0000-4000-8000-${String(rank).padStart(12, "0")}`,
      title: `Fictional report ${rank}`,
      summary: `Summary for fictional report ${rank}.`,
      topic: {
        code: topic,
        label: topic === "science" ? "科学" : "文化",
        dictionary_version: "1",
      },
      sources: [
        {
          id: "40000000-0000-4000-8000-000000000001",
          name: "Fictional journal",
          language: "en",
          availability: "available",
        },
      ],
      published_at: "2026-10-24T09:00:00Z",
      date_quality: "valid",
      first_seen_at: "2026-10-25T09:00:00Z",
      content_kind: "text_article",
      cover: null,
      viewer_state: {
        is_read: false,
        is_favorited: false,
        is_disliked: false,
        has_note: false,
      },
      availability: "active",
    },
    reasons: [
      {
        code: "TOPIC_MATCH",
        message: "Matches the demonstration topic.",
        basis: { topic },
      },
    ],
  };
}

function snapshot(overrides: Partial<FeedSnapshot> = {}): FeedSnapshot {
  return {
    snapshot_id: OLD_ID,
    state: "succeeded",
    generated_at: "2026-10-24T10:00:00Z",
    profile_revision: 1,
    profile_outdated: false,
    algorithm: "fixed-example",
    data_digest: "example-digest",
    items: [item(1), item(2, "culture"), item(3), item(4), item(5), item(6)],
    next_cursor: CURSOR,
    has_more: true,
    unread_exhausted: false,
    warnings: [],
    ...overrides,
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((yes, no) => {
    resolve = yes;
    reject = no;
  });
  return { promise, resolve, reject };
}

beforeEach(() => {
  vi.restoreAllMocks();
  setActivePinia(createPinia());
  vi.spyOn(services.feed, "latest").mockImplementation(async (kind) =>
    snapshot({ snapshot_id: kind === "world" ? WORLD_ID : OLD_ID }),
  );
  vi.spyOn(services.feed, "refresh").mockResolvedValue(
    snapshot({
      snapshot_id: NEW_ID,
      items: [item(8)],
      next_cursor: null,
      has_more: false,
      unread_exhausted: true,
    }),
  );
  vi.spyOn(services.feed, "page").mockResolvedValue(
    snapshot({ items: [item(7), item(8)], next_cursor: null, has_more: false }),
  );
});

describe("home snapshot state", () => {
  it("keeps the entire old snapshot and source scroll while refresh is pending and fails", async () => {
    const store = useReaderStore();
    await store.setView("personal", "science", "/?topic=science");
    store.rememberScroll(640);
    store.openArticle(item(1).article.article_id);
    const previous = store.snapshot;
    const source = { ...store.articleSource };
    const request = deferred<FeedSnapshot>();
    vi.mocked(services.feed.refresh).mockReturnValueOnce(request.promise);

    const refreshing = store.refresh();
    expect(store.refreshing).toBe(true);
    expect(store.snapshot).toBe(previous);
    request.reject(new Error("network"));
    await refreshing;

    expect(store.snapshot).toBe(previous);
    expect(store.snapshot?.next_cursor).toBe(CURSOR);
    expect(store.articleSource).toEqual(source);
    expect(store.error).toBe("推荐暂时无法刷新，请稍后重试");
    expect(store.refreshing).toBe(false);
  });

  it("retries refresh with an atomic replacement, never merging old ranks", async () => {
    const store = useReaderStore();
    await store.load();
    await store.loadMore();
    vi.mocked(services.feed.refresh).mockRejectedValueOnce(
      new Error("network"),
    );
    await store.refresh();
    await store.retry();

    expect(store.snapshot?.snapshot_id).toBe(NEW_ID);
    expect(store.snapshot?.items.map((entry) => entry.rank)).toEqual([8]);
    expect(store.snapshot?.next_cursor).toBeNull();
    expect(store.snapshot?.unread_exhausted).toBe(true);
    expect(store.loadedPages).toBe(1);
    expect(store.error).toBeNull();
  });

  it("appends only the current snapshot page using the untouched opaque cursor", async () => {
    const store = useReaderStore();
    await store.load();
    const request = deferred<FeedSnapshot>();
    vi.mocked(services.feed.page).mockReturnValueOnce(request.promise);
    const pending = store.loadMore();
    await store.loadMore();
    expect(services.feed.page).toHaveBeenCalledExactlyOnceWith(OLD_ID, CURSOR);
    request.resolve(
      snapshot({
        items: [item(7), item(8)],
        next_cursor: null,
        has_more: false,
      }),
    );
    await pending;
    await store.loadMore();

    expect(store.snapshot?.items.map((entry) => entry.rank)).toEqual([
      1, 2, 3, 4, 5, 6, 7, 8,
    ]);
    expect(store.loadedPages).toBe(2);
    expect(services.feed.page).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["different snapshot", { snapshot_id: NEW_ID, items: [item(7)] }],
    ["duplicate article", { items: [{ ...item(1), rank: 7 }] }],
    ["reversed ranks", { items: [item(8), item(7)] }],
    ["overlapping rank", { items: [{ ...item(8), rank: 6 }] }],
  ])(
    "rejects a page with %s without changing items or the cursor",
    async (_label, page) => {
      const store = useReaderStore();
      await store.load();
      const previous = store.snapshot;
      vi.mocked(services.feed.page).mockResolvedValueOnce(
        snapshot({ next_cursor: "opaque/advancing-page", ...page }),
      );
      await store.loadMore();
      expect(store.snapshot).toBe(previous);
      expect(store.snapshot?.next_cursor).toBe(CURSOR);
      expect(store.loadedPages).toBe(1);
      expect(store.error).toBeTruthy();
    },
  );

  it("discards an old page arriving after refresh replaces the snapshot", async () => {
    const store = useReaderStore();
    await store.load();
    const page = deferred<FeedSnapshot>();
    vi.mocked(services.feed.page).mockReturnValueOnce(page.promise);
    const pending = store.loadMore();
    await store.refresh();
    page.resolve(
      snapshot({ items: [item(7)], next_cursor: null, has_more: false }),
    );
    await pending;
    expect(store.snapshot?.snapshot_id).toBe(NEW_ID);
    expect(store.snapshot?.items.map((entry) => entry.rank)).toEqual([8]);
    expect(store.error).toBeNull();
  });

  it("discards a response from an abandoned tab even after switching back", async () => {
    const store = useReaderStore();
    const first = deferred<FeedSnapshot>();
    vi.mocked(services.feed.latest).mockReturnValueOnce(first.promise);
    const pending = store.load();
    await store.setView("world", null, "/?feed=world");
    expect(store.snapshot?.snapshot_id).toBe(WORLD_ID);
    await store.setView("personal", null, "/");
    first.resolve(snapshot({ snapshot_id: NEW_ID }));
    await pending;
    expect(store.snapshot?.snapshot_id).toBe(OLD_ID);
    expect(store.loading).toBe(false);
  });

  it("keeps each tab cached, preserves ranks while filtering, and never refreshes world as personal", async () => {
    const store = useReaderStore();
    await store.setView("personal", "culture", "/?topic=culture");
    await store.loadMore();
    expect(store.visibleItems.map((entry) => entry.rank)).toEqual([2]);
    await store.setView("world", null, "/?feed=world");
    await store.refresh();
    expect(services.feed.refresh).not.toHaveBeenCalled();
    await store.setView("personal", null, "/");
    expect(store.snapshot?.snapshot_id).toBe(OLD_ID);
    expect(store.snapshot?.items.map((entry) => entry.rank)).toEqual([
      1, 2, 3, 4, 5, 6, 7, 8,
    ]);
    expect(store.loadedPages).toBe(2);
    expect(services.feed.latest).toHaveBeenCalledTimes(2);
  });

  it("preserves the list on expiration and retries by explicitly replacing, not appending", async () => {
    const store = useReaderStore();
    await store.load();
    vi.mocked(services.feed.page).mockRejectedValueOnce(
      new ReaderServiceError({
        type: "about:blank",
        title: "Expired",
        detail: "Expired snapshot",
        status: 410,
        code: "SNAPSHOT_EXPIRED",
        request_id: "example-request",
        retryable: true,
      }),
    );
    await store.loadMore();
    expect(store.expired).toBe(true);
    expect(store.snapshot?.items).toHaveLength(6);
    await store.loadMore();
    expect(services.feed.page).toHaveBeenCalledTimes(1);
    await store.retry();
    expect(store.snapshot?.snapshot_id).toBe(NEW_ID);
    expect(store.expired).toBe(false);
  });

  it("records an article source without reading or reordering, and consumes it on return home", async () => {
    const store = useReaderStore();
    await store.setView("personal", "science", "/?feed=for-you&topic=science");
    await store.loadMore();
    store.rememberScroll(725);
    const open = vi.spyOn(services.reading, "open");
    expect(store.openArticle(item(7).article.article_id)).toEqual({
      name: "article",
      params: { articleId: item(7).article.article_id },
    });
    expect(store.articleSource).toEqual({
      articleId: item(7).article.article_id,
      fullPath: "/?feed=for-you&topic=science",
      kind: "personal",
      topic: "science",
      snapshotId: OLD_ID,
      loadedPages: 2,
      scrollY: 725,
    });
    expect(open).not.toHaveBeenCalled();
    expect(store.homeScrollPosition("/?feed=for-you&topic=science")).toBe(725);
    expect(store.articleSource).toBeNull();
    expect(store.snapshot?.items.map((entry) => entry.rank)).toEqual([
      1, 2, 3, 4, 5, 6, 7, 8,
    ]);
    expect(store.openArticle("not-in-the-snapshot")).toBeNull();
  });

  it("hides disliked articles from cached feeds without renumbering remaining ranks", () => {
    const store = useReaderStore();
    store.snapshot = snapshot({
      items: [item(1), item(2), item(3)],
      next_cursor: null,
      has_more: false,
    });

    store.hideFromFeeds(item(1).article.article_id);

    expect(store.snapshot?.items.map((entry) => entry.rank)).toEqual([2, 3]);
    expect(store.snapshot?.items).toHaveLength(2);
  });

  it("freezes the source snapshot when an article opens during a pending refresh", async () => {
    const store = useReaderStore();
    await store.load();
    const refresh = deferred<FeedSnapshot>();
    vi.mocked(services.feed.refresh).mockReturnValueOnce(refresh.promise);
    const pending = store.refresh();
    store.openArticle(item(1).article.article_id);
    refresh.resolve(snapshot({ snapshot_id: NEW_ID, items: [item(8)] }));
    await pending;
    expect(store.articleSource?.snapshotId).toBe(OLD_ID);
    expect(store.snapshot?.snapshot_id).toBe(OLD_ID);
    expect(store.refreshing).toBe(false);
  });
});

describe("home router scroll policy", () => {
  it("does not reset scrolling on same-page topic and tab replacements", async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: appRouter.options.routes,
    });
    await router.push("/");
    const from = router.currentRoute.value;
    await router.replace("/?topic=science&feed=world");
    const result = await appRouter.options.scrollBehavior!(
      router.currentRoute.value,
      from,
      null,
    );
    expect(result).toBe(false);
  });

  it("restores saved home source scrolling and ends the article chain on explicit return", async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: appRouter.options.routes,
    });
    const store = useReaderStore();
    await store.setView("personal", "science", "/?topic=science");
    store.rememberScroll(740);
    store.openArticle(item(1).article.article_id);
    await router.push(`/articles/${item(1).article.article_id}`);
    const from = router.currentRoute.value;
    await router.push("/?topic=science");
    const result = await appRouter.options.scrollBehavior!(
      router.currentRoute.value,
      from,
      null,
    );
    expect(result).toEqual({ left: 0, top: 740, behavior: "instant" });
    expect(store.articleSource).toBeNull();
    expect(store.snapshot?.snapshot_id).toBe(OLD_ID);
  });

  it("honors browser saved positions while also clearing the completed article chain", async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: appRouter.options.routes,
    });
    const store = useReaderStore();
    await store.load();
    store.rememberScroll(100);
    store.openArticle(item(1).article.article_id);
    await router.push(`/articles/${item(1).article.article_id}`);
    const from = router.currentRoute.value;
    await router.push("/");
    const result = await appRouter.options.scrollBehavior!(
      router.currentRoute.value,
      from,
      { left: 0, top: 600 },
    );
    expect(result).toMatchObject({ left: 0, top: 600 });
    expect(store.articleSource).toBeNull();
  });
});

async function mountHome(path = "/") {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: appRouter.options.routes,
  });
  const pinia = createPinia();
  setActivePinia(pinia);
  await router.push(path);
  await router.isReady();
  const wrapper = mount(ReaderLayout, { global: { plugins: [pinia, router] } });
  await flushPromises();
  return { wrapper, router, store: useReaderStore() };
}

function ranks(wrapper: Pick<DOMWrapper<Element>, "findAll">) {
  return wrapper
    .findAll("article[data-rank]")
    .map((card) => Number(card.attributes("data-rank")));
}

describe("home editorial feed", () => {
  it("replaces the home placeholder and assigns immutable ranks to editorial regions once", async () => {
    const { wrapper, router } = await mountHome();
    expect(router.resolve("/").matched[0]?.components?.default).toBe(
      ReaderLayout,
    );
    expect(router.resolve("/").matched[1]?.components?.default).toBe(HomePage);
    expect(ranks(wrapper.get('[aria-label="主报道"]'))).toEqual([1]);
    expect(ranks(wrapper.get('[aria-label="次要报道"]'))).toEqual([2, 3]);
    expect(ranks(wrapper.get('[aria-label="短讯"]'))).toEqual([4, 5, 6]);
    await wrapper.get('[data-action="load-more"]').trigger("click");
    await flushPromises();
    expect(ranks(wrapper.get('[aria-label="继续阅读"]'))).toEqual([7, 8]);
    expect(ranks(wrapper)).toEqual([1, 2, 3, 4, 5, 6, 7, 8]);
    expect(wrapper.text()).toContain("已展示当前快照的全部资讯");
    expect(wrapper.find('[data-action="load-more"]').exists()).toBe(false);
  });

  it("keeps the old cards visible through refresh pending/failure, then replaces on retry success", async () => {
    const { wrapper } = await mountHome();
    const refresh = deferred<FeedSnapshot>();
    vi.mocked(services.feed.refresh).mockReturnValueOnce(refresh.promise);
    await wrapper.get('[data-action="refresh"]').trigger("click");
    expect(ranks(wrapper)).toEqual([1, 2, 3, 4, 5, 6]);
    expect(wrapper.text()).toContain("正在刷新");
    refresh.reject(new Error("network"));
    await flushPromises();
    expect(wrapper.get('[role="alert"]').text()).toContain("推荐暂时无法刷新");
    expect(ranks(wrapper)).toEqual([1, 2, 3, 4, 5, 6]);
    await wrapper.get('[data-action="retry"]').trigger("click");
    await flushPromises();
    expect(ranks(wrapper)).toEqual([8]);
    expect(wrapper.text()).toContain("暂无更多未读资讯");
    expect(wrapper.find('[role="alert"]').exists()).toBe(false);
  });

  it("shows initial loading, a retryable failure, and the recovered feed", async () => {
    const latest = deferred<FeedSnapshot>();
    vi.mocked(services.feed.latest).mockReturnValueOnce(latest.promise);
    const { wrapper } = await mountHome();
    expect(wrapper.text()).toContain("正在载入资讯");
    expect(wrapper.find('[aria-hidden="true"].feed-skeleton').exists()).toBe(
      true,
    );
    latest.reject(new Error("offline"));
    await flushPromises();
    expect(wrapper.get('[role="alert"]').text()).toContain("资讯暂时无法加载");
    await wrapper.get('[data-action="retry"]').trigger("click");
    await flushPromises();
    expect(ranks(wrapper)).toEqual([1, 2, 3, 4, 5, 6]);
  });

  it("uses replace for tabs and topics, retaining cached pagination and original rank positions", async () => {
    const { wrapper, router, store } = await mountHome();
    const replace = vi.spyOn(router, "replace");
    const push = vi.spyOn(router, "push");
    await store.loadMore();
    const culture = wrapper
      .findAll(".section-nav button")
      .find((button) => button.text() === "文化")!;
    await culture.trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.query.topic).toBe("culture");
    expect(ranks(wrapper)).toEqual([2]);
    expect(wrapper.find('[aria-label="主报道"]').exists()).toBe(false);
    expect(ranks(wrapper.get('[aria-label="次要报道"]'))).toEqual([2]);
    await wrapper.get("#feed-tab-world").trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.query).toEqual({
      topic: "culture",
      feed: "world",
    });
    expect(wrapper.get("#feed-tab-world").attributes("aria-selected")).toBe(
      "true",
    );
    expect(wrapper.find(".article-card__reasons").exists()).toBe(false);
    expect(wrapper.find(".article-card__curation").exists()).toBe(false);
    expect(wrapper.find('[data-action="refresh"]').exists()).toBe(false);
    await wrapper.get("#feed-tab-personal").trigger("click");
    await flushPromises();
    expect(store.loadedPages).toBe(2);
    expect(wrapper.text()).not.toContain("示例理由");
    expect(wrapper.find(".article-card__reasons").exists()).toBe(false);
    expect(replace).toHaveBeenCalledTimes(3);
    expect(push).not.toHaveBeenCalled();
    expect(services.feed.latest).toHaveBeenCalledTimes(2);
  });

  it("supports arrow-key tab selection without introducing history entries", async () => {
    const { wrapper, router } = await mountHome();
    const replace = vi.spyOn(router, "replace");
    await wrapper
      .get("#feed-tab-personal")
      .trigger("keydown", { key: "ArrowRight" });
    await flushPromises();
    expect(router.currentRoute.value.query.feed).toBe("world");
    expect(wrapper.get("#feed-tab-world").attributes("tabindex")).toBe("0");
    expect(wrapper.get("#feed-tab-personal").attributes("tabindex")).toBe("-1");
    expect(replace).toHaveBeenCalledTimes(1);
  });

  it("opens a real article route and returns to the unchanged source snapshot, filter, and scroll", async () => {
    const { wrapper, router, store } = await mountHome("/?topic=science");
    await store.loadMore();
    await flushPromises();
    Object.defineProperty(window, "scrollY", {
      configurable: true,
      value: 815,
    });
    const link = wrapper.get(
      `a[href="/articles/${item(7).article.article_id}"]`,
    );
    await link.trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("article");
    expect(store.articleSource).toMatchObject({
      fullPath: "/?topic=science",
      snapshotId: OLD_ID,
      loadedPages: 2,
      scrollY: 815,
    });
    const source = store.articleSource!;
    await router.push(source.fullPath);
    await flushPromises();
    expect(ranks(wrapper)).toEqual([1, 3, 4, 5, 6, 7, 8]);
    expect(services.feed.latest).toHaveBeenCalledTimes(1);
    expect(store.homeScrollPosition(source.fullPath)).toBe(815);
    Object.defineProperty(window, "scrollY", { configurable: true, value: 0 });
  });

  it("does not steal the source chain for a modified article link click", async () => {
    const { wrapper, router, store } = await mountHome();
    const link = wrapper.get(
      `a[href="/articles/${item(1).article.article_id}"]`,
    );
    // After the component handler, suppress only jsdom's unsupported new-document navigation.
    link.element.addEventListener("click", (event) => event.preventDefault(), {
      once: true,
    });
    await link.trigger("click", { ctrlKey: true });
    expect(router.currentRoute.value.name).toBe("home");
    expect(store.articleSource).toBeNull();
  });

  it("shows a topic-empty state without losing the snapshot or hiding further pagination", async () => {
    const { wrapper, store } = await mountHome("/?topic=climate");
    expect(ranks(wrapper)).toEqual([]);
    expect(wrapper.text()).toContain("当前已载入的资讯中暂无此栏目报道");
    expect(store.snapshot?.items).toHaveLength(6);
    expect(wrapper.find('[data-action="load-more"]').exists()).toBe(true);
  });

  it("shows explicit expiration and replaces world data only after the user retries", async () => {
    const { wrapper } = await mountHome("/?feed=world");
    vi.mocked(services.feed.page).mockRejectedValueOnce(
      new ReaderServiceError({
        type: "about:blank",
        title: "Expired",
        detail: "Expired snapshot",
        status: 410,
        code: "SNAPSHOT_EXPIRED",
        request_id: "example-request",
        retryable: true,
      }),
    );
    await wrapper.get('[data-action="load-more"]').trigger("click");
    await flushPromises();
    expect(wrapper.get('[role="alert"]').text()).toContain("快照已过期");
    expect(ranks(wrapper)).toEqual([1, 2, 3, 4, 5, 6]);
    expect(wrapper.get('[data-action="retry"]').text()).toContain("重新读取");
    await wrapper.get('[data-action="retry"]').trigger("click");
    await flushPromises();
    expect(services.feed.latest).toHaveBeenLastCalledWith("world");
    expect(services.feed.refresh).not.toHaveBeenCalled();
    expect(wrapper.find('[role="alert"]').exists()).toBe(false);
  });

  it.each(["tab switch", "article return"])(
    "keeps world expiry recoverable after a pending retry is interrupted by %s",
    async (interruption) => {
      const { wrapper, router, store } = await mountHome("/?feed=world");
      const previous = store.snapshot;
      vi.mocked(services.feed.page).mockRejectedValueOnce(
        new ReaderServiceError({
          type: "about:blank",
          title: "Expired",
          detail: "Expired snapshot",
          status: 410,
          code: "SNAPSHOT_EXPIRED",
          request_id: "example-request",
          retryable: true,
        }),
      );
      await wrapper.get('[data-action="load-more"]').trigger("click");
      await flushPromises();
      expect(store.expired).toBe(true);

      const recovery = deferred<FeedSnapshot>();
      vi.mocked(services.feed.latest).mockReturnValueOnce(recovery.promise);
      await wrapper.get('[data-action="retry"]').trigger("click");
      expect(store.loading).toBe(true);
      expect(store.snapshot).toBe(previous);

      if (interruption === "tab switch") {
        await wrapper.get("#feed-tab-personal").trigger("click");
        await flushPromises();
        await wrapper.get("#feed-tab-world").trigger("click");
      } else {
        await wrapper
          .get(`a[href="/articles/${item(1).article.article_id}"]`)
          .trigger("click");
        await flushPromises();
        expect(router.currentRoute.value.name).toBe("article");
        await router.push(store.articleSource!.fullPath);
      }
      await flushPromises();
      recovery.resolve(snapshot({ snapshot_id: NEW_ID, items: [item(7)] }));
      await flushPromises();

      expect(store.snapshot).toBe(previous);
      expect(store.snapshot).toEqual(snapshot({ snapshot_id: WORLD_ID }));
      expect(store.loadedPages).toBe(1);
      expect(ranks(wrapper)).toEqual([1, 2, 3, 4, 5, 6]);
      expect(store.expired).toBe(true);
      expect(store.error).toBeNull();
      expect(store.busy).toBe(false);
      expect(wrapper.find('[data-action="refresh"]').exists()).toBe(false);
      expect(wrapper.find('[data-action="load-more"]').exists()).toBe(false);
      expect(wrapper.find('[data-action="retry"]').exists()).toBe(true);
      expect(wrapper.get('[role="alert"]').text()).toContain("快照已过期");
      expect(wrapper.get('[data-action="retry"]').text()).toContain("重新读取");
      expect(
        wrapper.get('[data-action="retry"]').attributes("disabled"),
      ).toBeUndefined();

      const nextRecovery = deferred<FeedSnapshot>();
      vi.mocked(services.feed.latest).mockReturnValueOnce(nextRecovery.promise);
      await wrapper.get('[data-action="retry"]').trigger("click");
      expect(
        wrapper.get('[data-action="retry"]').attributes("disabled"),
      ).toBeDefined();
      expect(store.snapshot).toBe(previous);
      expect(store.expired).toBe(true);
      nextRecovery.resolve(snapshot({ snapshot_id: NEW_ID, items: [item(8)] }));
      await flushPromises();

      expect(services.feed.latest).toHaveBeenLastCalledWith("world");
      expect(services.feed.refresh).not.toHaveBeenCalled();
      expect(store.snapshot?.snapshot_id).toBe(NEW_ID);
      expect(ranks(wrapper)).toEqual([8]);
      expect(store.expired).toBe(false);
      expect(store.error).toBeNull();
      expect(wrapper.find('[role="alert"]').exists()).toBe(false);
      expect(wrapper.find('[data-action="retry"]').exists()).toBe(false);
      expect(wrapper.find('[data-action="load-more"]').exists()).toBe(true);
      expect(previous).toEqual(snapshot({ snapshot_id: WORLD_ID }));
    },
  );
});

describe.each([
  ["article card", ArticleCard],
  ["lead story", LeadStory],
] as const)("%s media and metadata", (_name, component) => {
  async function mountCard(entry: FeedItem) {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: appRouter.options.routes,
    });
    await router.push("/");
    if (component === ArticleCard) {
      return mount(ArticleCard, {
        props: {
          article: entry.article,
          rank: entry.rank,
        },
        global: { plugins: [router] },
      });
    }
    return mount(LeadStory, {
      props: { item: entry },
      global: { plugins: [router] },
    });
  }

  it("renders missing dates honestly, read state, all sources, and no empty media slot", async () => {
    const entry = item(1);
    entry.article.published_at = null;
    entry.article.date_quality = "missing";
    entry.article.summary = null;
    entry.article.viewer_state.is_read = true;
    entry.article.sources.push({
      id: WORLD_ID,
      name: "Second fictional source",
      language: "en",
      availability: "available",
    });
    const wrapper = await mountCard(entry);
    expect(wrapper.text()).toContain("发布时间缺失");
    expect(wrapper.text()).toContain("已读");
    expect(wrapper.text()).toContain("Fictional journal");
    expect(wrapper.text()).toContain("Second fictional source");
    expect(wrapper.text()).not.toContain("示例理由");
    expect(wrapper.text()).not.toContain("2026-10-25");
    expect(wrapper.find("time").exists()).toBe(false);
    expect(wrapper.find(".article-card__media").exists()).toBe(false);
    expect(wrapper.find(".article-card__summary").exists()).toBe(false);
  });

  it("removes the entire media slot on error and can show a different cover later", async () => {
    const entry = item(1);
    entry.article.cover = {
      media_id: OLD_ID,
      url: "/local-editorial.svg",
      alt: "Editorial illustration",
      credit: "Local illustration",
      availability: "available",
    };
    const wrapper = await mountCard(entry);
    expect(wrapper.get("img").attributes("alt")).toBe("Editorial illustration");
    await wrapper.get("img").trigger("error");
    expect(wrapper.find(".article-card__media").exists()).toBe(false);
    expect(wrapper.find(".article-card--with-media").exists()).toBe(false);
    expect(wrapper.text()).toContain("Fictional report 1");
    const changedArticle = {
      ...entry.article,
      cover: { ...entry.article.cover!, url: "/different-local.svg" },
    };
    await wrapper.setProps(
      component === ArticleCard
        ? { article: changedArticle }
        : { item: { ...entry, article: changedArticle } },
    );
    expect(wrapper.get("img").attributes("src")).toBe("/different-local.svg");
  });
});

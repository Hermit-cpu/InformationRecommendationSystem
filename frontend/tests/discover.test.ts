import { createPinia, setActivePinia } from "pinia";
import { enableAutoUnmount, flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";
import ReaderLayout from "../src/app/ReaderLayout.vue";
import appRouter from "../src/app/router";
import type {
  ArticleCard,
  SourceSummary,
  Topic,
} from "../src/contracts/article";
import type { CursorPage } from "../src/contracts/common";
import { RequestSequence } from "../src/features/catalog/request-sequence";
import { services } from "../src/services";
import { useReaderStore } from "../src/stores/reader";

const SOURCE = "40000000-0000-4000-8000-000000000099";
const CURSOR = "opaque/+ next?token=not-an-offset";
const NEXT_CURSOR = "opaque/second+page=";
const topics: Topic[] = [
  { code: "ocean", label: "海洋研究", dictionary_version: "test-v1" },
];
const sources: SourceSummary[] = [
  {
    id: SOURCE,
    name: "Independent test source",
    language: "en",
    availability: "available",
  },
];

function article(number: number): ArticleCard {
  return {
    article_id: `10000000-0000-4000-8000-${String(number).padStart(12, "0")}`,
    article_version_id: `20000000-0000-4000-8000-${String(number).padStart(12, "0")}`,
    title: `Fictional discovery ${number}`,
    summary: "An independent fictional report.",
    topic: topics[0],
    sources,
    published_at: null,
    date_quality: "missing",
    first_seen_at: "2026-10-24T09:00:00Z",
    content_kind: "text_article",
    cover: null,
    availability: "active",
    viewer_state: {
      is_read: false,
      is_favorited: false,
      is_disliked: false,
      has_note: false,
    },
  };
}

function page(
  numbers = [1],
  cursor: string | null = null,
): CursorPage<ArticleCard> {
  return {
    items: numbers.map(article),
    next_cursor: cursor,
    has_more: cursor !== null,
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

enableAutoUnmount(afterEach);
beforeEach(() => {
  vi.restoreAllMocks();
  Object.defineProperty(window, "scrollY", { configurable: true, value: 0 });
  vi.spyOn(services.catalog, "topics").mockResolvedValue(topics);
  vi.spyOn(services.catalog, "sources").mockResolvedValue(sources);
  vi.spyOn(services.catalog, "list").mockResolvedValue(page());
});
afterEach(() => {
  Object.defineProperty(window, "scrollY", { configurable: true, value: 0 });
});

async function mountDiscover(path = "/discover") {
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: appRouter.options.routes,
  });
  await router.push(path);
  await router.isReady();
  const wrapper = mount(ReaderLayout, { global: { plugins: [pinia, router] } });
  await flushPromises();
  return { wrapper, router, store: useReaderStore() };
}

it("accepts only the newest request", () => {
  const sequence = new RequestSequence();
  const oldRequest = sequence.next();
  const newRequest = sequence.next();
  expect(sequence.isCurrent(oldRequest)).toBe(false);
  expect(sequence.isCurrent(newRequest)).toBe(true);
});

describe("discover route and filters", () => {
  it("reads every route criterion and renders service options and real catalog cards without feed provenance", async () => {
    const { wrapper } = await mountDiscover(
      `/discover?q=tidal&topic=ocean&source=${SOURCE}&kind=text_article&sort=relevance`,
    );
    expect(services.catalog.list).toHaveBeenLastCalledWith({
      q: "tidal",
      topic: "ocean",
      source_id: SOURCE,
      content_kind: "text_article",
      sort: "relevance",
      limit: 6,
    });
    expect(wrapper.get<HTMLInputElement>("#discover-q").element.value).toBe(
      "tidal",
    );
    expect(
      wrapper.get<HTMLSelectElement>("#discover-topic").element.value,
    ).toBe("ocean");
    expect(
      wrapper.get<HTMLSelectElement>("#discover-source").element.value,
    ).toBe(SOURCE);
    expect(wrapper.get<HTMLSelectElement>("#discover-kind").element.value).toBe(
      "text_article",
    );
    expect(wrapper.get<HTMLSelectElement>("#discover-sort").element.value).toBe(
      "relevance",
    );
    expect(wrapper.get('label[for="discover-source"]').text()).toBe("来源");
    expect(wrapper.text()).toContain("海洋研究");
    expect(wrapper.text()).toContain("Independent test source");
    expect(wrapper.text()).toContain("Fictional discovery 1");
    expect(wrapper.text()).toContain("发布时间缺失");
    expect(wrapper.get('[data-testid="loaded-count"]').text()).toBe(
      "已加载 1 篇资讯",
    );
    expect(wrapper.find("article[data-rank]").exists()).toBe(false);
    expect(wrapper.text()).not.toContain("示例理由");
    expect(wrapper.text()).not.toContain("编辑精选");
    expect(wrapper.find("article.article-card--catalog").exists()).toBe(true);
  });

  it.each(["", "q=%20%20&"])(
    "forces latest for an empty query and disables relevance (%s)",
    async (query) => {
      const { wrapper, router } = await mountDiscover(
        `/discover?${query}sort=relevance`,
      );
      expect(services.catalog.list).toHaveBeenCalledTimes(1);
      expect(services.catalog.list).toHaveBeenLastCalledWith({
        q: "",
        sort: "latest",
        limit: 6,
      });
      expect(router.currentRoute.value.query.sort).toBe("latest");
      expect(
        wrapper.get<HTMLSelectElement>("#discover-sort").element.value,
      ).toBe("latest");
      expect(
        wrapper
          .get('#discover-sort option[value="relevance"]')
          .attributes("disabled"),
      ).toBeDefined();
      await wrapper.get("#discover-q").setValue("ocean");
      await flushPromises();
      expect(
        wrapper
          .get('#discover-sort option[value="relevance"]')
          .attributes("disabled"),
      ).toBeUndefined();
    },
  );

  it("does not forward unsupported kind or sort values to the service", async () => {
    const { wrapper } = await mountDiscover(
      "/discover?q=tidal&kind=podcast&sort=random",
    );
    expect(services.catalog.list).toHaveBeenLastCalledWith({
      q: "tidal",
      sort: "latest",
      limit: 6,
    });
    expect(wrapper.get<HTMLSelectElement>("#discover-kind").element.value).toBe(
      "",
    );
  });

  it.each([
    ["q", "new search", "q", "new search"],
    ["topic", "ocean", "topic", "ocean"],
    ["source", SOURCE, "source_id", SOURCE],
    ["kind", "video_link", "content_kind", "video_link"],
    ["sort", "relevance", "sort", "relevance"],
  ])(
    "replaces the route and resets accumulated results/cursor when %s changes",
    async (control, value, param, expected) => {
      vi.mocked(services.catalog.list)
        .mockResolvedValueOnce(page([1], CURSOR))
        .mockResolvedValueOnce(page([2], NEXT_CURSOR));
      const { wrapper, router } = await mountDiscover("/discover?q=tidal");
      await wrapper.get('[data-action="load-more"]').trigger("click");
      await flushPromises();
      const replace = vi.spyOn(router, "replace");
      const push = vi.spyOn(router, "push");
      const newest = deferred<CursorPage<ArticleCard>>();
      vi.mocked(services.catalog.list).mockReturnValueOnce(newest.promise);
      await wrapper.get(`#discover-${control}`).setValue(value);
      await flushPromises();
      expect(replace).toHaveBeenCalledTimes(1);
      expect(push).not.toHaveBeenCalled();
      expect(router.currentRoute.value.query[control]).toBe(value);
      const params = vi.mocked(services.catalog.list).mock.calls.at(-1)![0];
      expect(params[param as keyof typeof params]).toBe(expected);
      expect(params.cursor).toBeUndefined();
      expect(wrapper.findAll("article")).toHaveLength(0);
      newest.resolve(page([3]));
      await flushPromises();
      expect(wrapper.findAll("article")).toHaveLength(1);
      expect(wrapper.text()).toContain("Fictional discovery 3");
      expect(wrapper.get('[data-testid="loaded-count"]').text()).toBe(
        "已加载 1 篇资讯",
      );
    },
  );

  it("clears relevance when search is cleared without losing other filters", async () => {
    const { wrapper, router } = await mountDiscover(
      "/discover?q=tidal&topic=ocean&sort=relevance",
    );
    await wrapper.get("#discover-q").setValue("");
    await flushPromises();
    expect(router.currentRoute.value.query).toEqual({
      topic: "ocean",
      sort: "latest",
    });
    expect(services.catalog.list).toHaveBeenLastCalledWith({
      q: "",
      topic: "ocean",
      sort: "latest",
      limit: 6,
    });
  });

  it("distinguishes empty results from failure and retries with all criteria intact", async () => {
    vi.mocked(services.catalog.list).mockRejectedValueOnce(
      new Error("offline"),
    );
    const path = `/discover?q=tidal&topic=ocean&source=${SOURCE}&kind=image_article&sort=relevance`;
    const { wrapper, router } = await mountDiscover(path);
    expect(wrapper.get('[role="alert"] p').text()).toBe("资讯暂时无法加载");
    expect(wrapper.text()).not.toContain("没有找到符合条件的资讯");
    const retry = deferred<CursorPage<ArticleCard>>();
    vi.mocked(services.catalog.list).mockReturnValueOnce(retry.promise);
    await wrapper.get('[data-action="retry"]').trigger("click");
    expect(
      wrapper.get('[data-action="retry"]').attributes("disabled"),
    ).toBeDefined();
    expect(wrapper.get<HTMLInputElement>("#discover-q").element.value).toBe(
      "tidal",
    );
    expect(vi.mocked(services.catalog.list).mock.calls[1]).toEqual(
      vi.mocked(services.catalog.list).mock.calls[0],
    );
    retry.resolve(page([]));
    await flushPromises();
    expect(wrapper.find('[role="alert"]').exists()).toBe(false);
    expect(wrapper.get('[data-testid="empty-results"]').text()).toBe(
      "没有找到符合条件的资讯",
    );
    expect(
      wrapper.get('[data-testid="empty-results"]').attributes("role"),
    ).toBe("status");
    expect(router.currentRoute.value.fullPath).toBe(path);
  });

  it("recovers failed option loading independently without removing the selected filters or results", async () => {
    vi.mocked(services.catalog.sources).mockRejectedValueOnce(
      new Error("offline"),
    );
    const { wrapper, router } = await mountDiscover(
      `/discover?topic=ocean&source=${SOURCE}`,
    );
    expect(wrapper.text()).toContain("Fictional discovery 1");
    expect(
      wrapper.get('[data-testid="options-error"]').attributes("role"),
    ).toBe("alert");
    expect(
      wrapper.get<HTMLSelectElement>("#discover-source").element.value,
    ).toBe(SOURCE);
    await wrapper.get('[data-action="retry-options"]').trigger("click");
    await flushPromises();
    expect(wrapper.find('[data-testid="options-error"]').exists()).toBe(false);
    expect(wrapper.get("#discover-source").text()).toContain(
      "Independent test source",
    );
    expect(router.currentRoute.value.query.source).toBe(SOURCE);
    expect(services.catalog.list).toHaveBeenCalledTimes(1);
  });
});

describe("discover component request ordering", () => {
  it.each(["success", "failure"])(
    "ignores stale %s while the newest request is pending and after it completes",
    async (outcome) => {
      const first = deferred<CursorPage<ArticleCard>>();
      const second = deferred<CursorPage<ArticleCard>>();
      const newest = deferred<CursorPage<ArticleCard>>();
      vi.mocked(services.catalog.list)
        .mockReturnValueOnce(first.promise)
        .mockReturnValueOnce(second.promise)
        .mockReturnValueOnce(newest.promise);
      const { wrapper } = await mountDiscover("/discover?q=first");
      expect(
        wrapper.get('[data-testid="catalog-loading"]').attributes("role"),
      ).toBe("status");
      expect(
        wrapper.find('.discover-skeleton[aria-hidden="true"]').exists(),
      ).toBe(true);
      await wrapper.get("#discover-q").setValue("second");
      await flushPromises();
      await wrapper.get("#discover-q").setValue("newest");
      await flushPromises();
      if (outcome === "success") first.resolve(page([8]));
      else first.reject(new Error("stale failure"));
      await flushPromises();
      expect(wrapper.find('[data-testid="catalog-loading"]').exists()).toBe(
        true,
      );
      expect(wrapper.find('[role="alert"]').exists()).toBe(false);
      expect(wrapper.text()).not.toContain("Fictional discovery 8");
      newest.resolve(page([3]));
      await flushPromises();
      if (outcome === "success") second.resolve(page([9]));
      else second.reject(new Error("another stale failure"));
      await flushPromises();
      expect(wrapper.find('[data-testid="catalog-loading"]').exists()).toBe(
        false,
      );
      expect(wrapper.find('[role="alert"]').exists()).toBe(false);
      expect(wrapper.text()).toContain("Fictional discovery 3");
      expect(wrapper.text()).not.toContain("Fictional discovery 9");
      expect(wrapper.get<HTMLInputElement>("#discover-q").element.value).toBe(
        "newest",
      );
    },
  );

  it("does not let an old success erase a newer error or make it look empty", async () => {
    const old = deferred<CursorPage<ArticleCard>>();
    vi.mocked(services.catalog.list)
      .mockReturnValueOnce(old.promise)
      .mockRejectedValueOnce(new Error("new failure"));
    const { wrapper } = await mountDiscover("/discover?q=old");
    await wrapper.get("#discover-q").setValue("new");
    await flushPromises();
    old.resolve(page([8]));
    await flushPromises();
    expect(wrapper.get('[role="alert"] p').text()).toBe("资讯暂时无法加载");
    expect(wrapper.text()).not.toContain("Fictional discovery 8");
    expect(wrapper.find('[data-testid="empty-results"]').exists()).toBe(false);
  });

  it("rejects a stale continuation response after criteria change", async () => {
    vi.mocked(services.catalog.list).mockResolvedValueOnce(page([1], CURSOR));
    const { wrapper } = await mountDiscover();
    const old = deferred<CursorPage<ArticleCard>>();
    vi.mocked(services.catalog.list)
      .mockReturnValueOnce(old.promise)
      .mockResolvedValueOnce(page([3]));
    await wrapper.get('[data-action="load-more"]').trigger("click");
    await wrapper.get("#discover-topic").setValue("ocean");
    await flushPromises();
    old.resolve(page([2], NEXT_CURSOR));
    await flushPromises();
    expect(wrapper.findAll("article")).toHaveLength(1);
    expect(wrapper.text()).toContain("Fictional discovery 3");
    expect(wrapper.text()).not.toContain("Fictional discovery 2");
    expect(wrapper.find('[data-action="load-more"]').exists()).toBe(false);
  });
});

describe("discover pagination and source memory", () => {
  it("passes the opaque cursor unchanged, guards double loading, and retries continuation without losing results", async () => {
    vi.mocked(services.catalog.list).mockResolvedValueOnce(page([1], CURSOR));
    const { wrapper, router } = await mountDiscover(
      "/discover?q=tidal&topic=ocean",
    );
    const push = vi.spyOn(router, "push");
    const replace = vi.spyOn(router, "replace");
    const pending = deferred<CursorPage<ArticleCard>>();
    vi.mocked(services.catalog.list).mockReturnValueOnce(pending.promise);
    await wrapper.get('[data-action="load-more"]').trigger("click");
    await wrapper.get('[data-action="load-more"]').trigger("click");
    expect(services.catalog.list).toHaveBeenCalledTimes(2);
    expect(services.catalog.list).toHaveBeenLastCalledWith({
      q: "tidal",
      topic: "ocean",
      sort: "latest",
      limit: 6,
      cursor: CURSOR,
    });
    expect(wrapper.text()).toContain("Fictional discovery 1");
    pending.reject(new Error("offline"));
    await flushPromises();
    expect(wrapper.get('[role="alert"] p').text()).toBe("资讯暂时无法加载");
    vi.mocked(services.catalog.list).mockResolvedValueOnce(page([2]));
    await wrapper.get('[data-action="retry"]').trigger("click");
    await flushPromises();
    expect(vi.mocked(services.catalog.list).mock.calls[2]).toEqual(
      vi.mocked(services.catalog.list).mock.calls[1],
    );
    expect(wrapper.findAll("article")).toHaveLength(2);
    expect(wrapper.get('[data-testid="loaded-count"]').text()).toBe(
      "已加载 2 篇资讯",
    );
    expect(wrapper.text()).toContain("已展示当前查询的全部资讯");
    expect(wrapper.find('[data-action="load-more"]').exists()).toBe(false);
    expect(push).not.toHaveBeenCalled();
    expect(replace).not.toHaveBeenCalled();
  });

  it.each(["success", "failure"])(
    "freezes catalog memory on detail open and restores results, filters, cursor and scroll despite late %s",
    async (outcome) => {
      vi.mocked(services.catalog.list)
        .mockResolvedValueOnce(page([1], CURSOR))
        .mockResolvedValueOnce(page([2], NEXT_CURSOR));
      const path = `/discover?q=tidal&topic=ocean&source=${SOURCE}&kind=text_article&sort=relevance`;
      const { wrapper, router, store } = await mountDiscover(path);
      await wrapper.get('[data-action="load-more"]').trigger("click");
      await flushPromises();
      const pending = deferred<CursorPage<ArticleCard>>();
      vi.mocked(services.catalog.list).mockReturnValueOnce(pending.promise);
      await wrapper.get('[data-action="load-more"]').trigger("click");
      const open = vi.spyOn(services.reading, "open");
      Object.defineProperty(window, "scrollY", {
        configurable: true,
        value: 830,
      });
      await wrapper
        .get(`a[href="/articles/${article(2).article_id}"]`)
        .trigger("click");
      await flushPromises();
      expect(router.currentRoute.value.name).toBe("article");
      expect(store.articleSource).toEqual({
        articleId: article(2).article_id,
        fullPath: path,
        kind: "catalog",
        topic: "ocean",
        snapshotId: null,
        loadedPages: 2,
        scrollY: 830,
      });
      const from = router.currentRoute.value;
      await router.push(store.articleSource!.fullPath);
      await flushPromises();
      if (outcome === "success") pending.resolve(page([3]));
      else pending.reject(new Error("late failure"));
      await flushPromises();
      expect(wrapper.findAll("article")).toHaveLength(2);
      expect(wrapper.find('[role="alert"]').exists()).toBe(false);
      expect(
        wrapper.get<HTMLSelectElement>("#discover-source").element.value,
      ).toBe(SOURCE);
      expect(
        wrapper.get<HTMLSelectElement>("#discover-sort").element.value,
      ).toBe("relevance");
      expect(services.catalog.list).toHaveBeenCalledTimes(3);
      expect(store.catalog?.result?.next_cursor).toBe(NEXT_CURSOR);
      expect(store.catalog?.loadedPages).toBe(2);
      expect(
        await appRouter.options.scrollBehavior!(
          router.currentRoute.value,
          from,
          null,
        ),
      ).toEqual({ left: 0, top: 830, behavior: "instant" });
      expect(store.articleSource).toBeNull();
      expect(store.catalog?.result?.items).toHaveLength(2);
      expect(open).toHaveBeenCalledExactlyOnceWith(article(2).article_id, null);
      vi.mocked(services.catalog.list).mockResolvedValueOnce(page([3]));
      await wrapper.get('[data-action="load-more"]').trigger("click");
      await flushPromises();
      expect(services.catalog.list).toHaveBeenLastCalledWith(
        expect.objectContaining({ cursor: NEXT_CURSOR }),
      );
      expect(wrapper.findAll("article")).toHaveLength(3);
    },
  );

  it("preserves same-path scrolling and honors browser saved positions while ending the source chain", async () => {
    const { wrapper, router, store } = await mountDiscover();
    const discover = router.currentRoute.value;
    await router.replace("/discover?topic=ocean");
    await flushPromises();
    expect(
      await appRouter.options.scrollBehavior!(
        router.currentRoute.value,
        discover,
        null,
      ),
    ).toBe(false);
    await wrapper
      .get(`a[href="/articles/${article(1).article_id}"]`)
      .trigger("click");
    await flushPromises();
    const from = router.currentRoute.value;
    await router.push("/discover?topic=ocean");
    await flushPromises();
    expect(
      await appRouter.options.scrollBehavior!(router.currentRoute.value, from, {
        left: 0,
        top: 450,
      }),
    ).toEqual({ left: 0, top: 450, behavior: "instant" });
    expect(store.articleSource).toBeNull();
  });

  it("does not record source memory for a modified article click", async () => {
    const { wrapper, router, store } = await mountDiscover();
    const link = wrapper.get(`a[href="/articles/${article(1).article_id}"]`);
    link.element.addEventListener("click", (event) => event.preventDefault(), {
      once: true,
    });
    await link.trigger("click", { ctrlKey: true });
    expect(router.currentRoute.value.name).toBe("discover");
    expect(store.articleSource).toBeNull();
  });
});

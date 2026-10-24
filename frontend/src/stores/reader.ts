import { computed, reactive, ref } from "vue";
import { defineStore } from "pinia";
import type { RouteLocationRaw } from "vue-router";
import type { CursorPage, UUID } from "../contracts/common";
import type { ArticleCard } from "../contracts/article";
import type { FeedItem, FeedSnapshot } from "../contracts/feed";
import { services } from "../services";
import { ReaderServiceError } from "../services/types";
import type { CatalogParams } from "../services/types";

export type FeedKind = "personal" | "world";
type Operation = "load" | "refresh" | "page";

interface SourceLocation {
  articleId: UUID;
  fullPath: string;
  topic: string | null;
  loadedPages: number;
  scrollY: number;
}

export type ArticleSource = SourceLocation &
  (
    | { kind: FeedKind; snapshotId: UUID }
    | { kind: "catalog" | "library"; snapshotId: null }
  );

export type CatalogCriteria = Omit<CatalogParams, "cursor">;

export interface CatalogMemory {
  fullPath: string;
  params: CatalogCriteria;
  result: CursorPage<ArticleCard> | null;
  loadedPages: number;
  scrollY: number;
}

interface FeedState {
  snapshot: FeedSnapshot | null;
  error: string | null;
  pending: Operation | null;
  failedOperation: Operation | null;
  expired: boolean;
  loadedPages: number;
}

function emptyFeed(): FeedState {
  return {
    snapshot: null,
    error: null,
    pending: null,
    failedOperation: null,
    expired: false,
    loadedPages: 0,
  };
}

// Validate in service order. Never repair a corrupt page by sorting or renumbering it.
function validItems(items: FeedItem[], previous: FeedItem[] = []): boolean {
  const ids = new Set(previous.map((item) => item.article.article_id));
  let rank = previous.at(-1)?.rank ?? 0;
  for (const item of items) {
    if (
      !Number.isInteger(item.rank) ||
      item.rank <= rank ||
      ids.has(item.article.article_id)
    )
      return false;
    ids.add(item.article.article_id);
    rank = item.rank;
  }
  return true;
}

export const useReaderStore = defineStore("reader", () => {
  const activeKind = ref<FeedKind>("personal");
  const topic = ref<string | null>(null);
  const fullPath = ref("/");
  const feeds = reactive<Record<FeedKind, FeedState>>({
    personal: emptyFeed(),
    world: emptyFeed(),
  });
  const scrollPositions = reactive<Record<string, number>>({});
  const articleSource = ref<ArticleSource | null>(null);
  const catalog = ref<CatalogMemory | null>(null);
  const libraryReturn = ref<{ path: string; scrollY: number } | null>(null);
  let requestSerial = 0;

  const current = computed(() => feeds[activeKind.value]);
  const snapshot = computed({
    get: () => current.value.snapshot,
    set: (value: FeedSnapshot | null) => {
      current.value.snapshot = value;
    },
  });
  const error = computed(() => current.value.error);
  const loading = computed(() => current.value.pending === "load");
  const refreshing = computed(() => current.value.pending === "refresh");
  const loadingMore = computed(() => current.value.pending === "page");
  const busy = computed(() => current.value.pending !== null);
  const expired = computed(() => current.value.expired);
  const loadedPages = computed(() => current.value.loadedPages);
  const visibleItems = computed(() =>
    (snapshot.value?.items ?? []).filter(
      (item) => !topic.value || item.article.topic?.code === topic.value,
    ),
  );

  async function request(operation: Operation): Promise<void> {
    const kind = activeKind.value;
    const state = feeds[kind];
    const previous = state.snapshot;
    const serial = ++requestSerial;
    const isCurrent = () =>
      serial === requestSerial && kind === activeKind.value;
    state.pending = operation;
    state.error = null;
    state.failedOperation = null;
    try {
      const result =
        operation === "refresh"
          ? await services.feed.refresh()
          : operation === "page" && previous
            ? await services.feed.page(
                previous.snapshot_id,
                previous.next_cursor,
              )
            : await services.feed.latest(kind);
      if (!isCurrent()) return;
      if (result.state !== "succeeded") {
        throw new Error(
          result.state === "failed"
            ? "generation-failed"
            : "generation-pending",
        );
      }
      if (
        operation === "page" &&
        (!previous ||
          state.snapshot?.snapshot_id !== previous.snapshot_id ||
          result.snapshot_id !== previous.snapshot_id)
      )
        throw new Error("snapshot-mismatch");
      if (
        !validItems(
          result.items,
          operation === "page" ? previous?.items : undefined,
        )
      ) {
        throw new Error("invalid-page-order");
      }
      if (
        result.has_more &&
        (!result.next_cursor ||
          (operation === "page" &&
            result.next_cursor === previous?.next_cursor))
      )
        throw new Error("invalid-page-cursor");

      // Commit only a complete, validated response. Failure leaves all snapshot fields untouched.
      state.snapshot =
        operation === "page" && previous
          ? { ...result, items: [...previous.items, ...result.items] }
          : result;
      state.loadedPages = operation === "page" ? state.loadedPages + 1 : 1;
      state.expired = false;
    } catch (cause) {
      if (!isCurrent()) return;
      state.failedOperation = operation;
      if (cause instanceof ReaderServiceError && cause.status === 410) {
        state.expired = true;
        state.error = "当前快照已过期，请重新读取资讯";
      } else if (
        cause instanceof Error &&
        cause.message === "generation-pending"
      ) {
        state.error = "推荐正在生成，请稍后重试；当前名单保持不变";
      } else {
        state.error =
          operation === "refresh"
            ? "推荐暂时无法刷新，请稍后重试"
            : operation === "page"
              ? "后续资讯暂时无法加载，当前名单保持不变，请重试"
              : "资讯暂时无法加载，请稍后重试";
      }
    } finally {
      if (isCurrent()) state.pending = null;
    }
  }

  async function load(): Promise<void> {
    if (!snapshot.value && !busy.value) await request("load");
  }

  async function reload(): Promise<void> {
    if (!loading.value && !refreshing.value) await request("load");
  }

  async function refresh(): Promise<void> {
    if (activeKind.value === "personal" && !refreshing.value)
      await request("refresh");
  }

  async function loadMore(): Promise<void> {
    if (
      busy.value ||
      expired.value ||
      !snapshot.value?.has_more ||
      !snapshot.value.next_cursor
    )
      return;
    await request("page");
  }

  async function retry(): Promise<void> {
    if (busy.value) return;
    if (expired.value) {
      if (activeKind.value === "personal") await refresh();
      else await reload();
    } else if (current.value.failedOperation === "refresh") await refresh();
    else if (current.value.failedOperation === "page") await loadMore();
    else await reload();
  }

  async function setView(
    kind: FeedKind,
    nextTopic: string | null,
    path: string,
  ): Promise<void> {
    if (kind !== activeKind.value) {
      // A response from an abandoned tab may not overwrite even that tab's cache on return.
      ++requestSerial;
      current.value.pending = null;
      activeKind.value = kind;
    }
    topic.value = nextTopic;
    fullPath.value = path;
    await load();
  }

  function rememberScroll(scrollY: number): void {
    scrollPositions[fullPath.value] = Number.isFinite(scrollY)
      ? Math.max(0, scrollY)
      : 0;
  }

  function openArticle(articleId: UUID): RouteLocationRaw | null {
    if (
      !snapshot.value?.items.some(
        (item) => item.article.article_id === articleId,
      )
    )
      return null;
    // Freeze the visible edition for the return journey, even if a request is still in flight.
    ++requestSerial;
    current.value.pending = null;
    articleSource.value = {
      articleId,
      fullPath: fullPath.value,
      kind: activeKind.value,
      topic: topic.value,
      snapshotId: snapshot.value.snapshot_id,
      loadedPages: loadedPages.value,
      scrollY: scrollPositions[fullPath.value] ?? 0,
    };
    return { name: "article", params: { articleId } };
  }

  function homeScrollPosition(path: string): number {
    const position =
      articleSource.value?.fullPath === path
        ? articleSource.value.scrollY
        : (scrollPositions[path] ?? 0);
    // Reaching the module home ends the article chain, but preserves home filters and feeds.
    articleSource.value = null;
    return position;
  }

  function rememberCatalogScroll(scrollY: number): void {
    if (catalog.value)
      catalog.value.scrollY = Number.isFinite(scrollY)
        ? Math.max(0, scrollY)
        : 0;
  }

  function openCatalogArticle(articleId: UUID): RouteLocationRaw | null {
    const memory = catalog.value;
    if (
      !memory?.result?.items.some((article) => article.article_id === articleId)
    )
      return null;
    articleSource.value = {
      articleId,
      fullPath: memory.fullPath,
      kind: "catalog",
      topic: memory.params.topic ?? null,
      snapshotId: null,
      loadedPages: memory.loadedPages,
      scrollY: memory.scrollY,
    };
    return { name: "article", params: { articleId } };
  }

  function catalogScrollPosition(path: string): number {
    const position =
      articleSource.value?.kind === "catalog" &&
      articleSource.value.fullPath === path
        ? articleSource.value.scrollY
        : catalog.value?.fullPath === path
          ? catalog.value.scrollY
          : 0;
    articleSource.value = null;
    return position;
  }

  function rememberLibrarySource(path: string, scrollY: number): void {
    libraryReturn.value = {
      path,
      scrollY: Number.isFinite(scrollY) ? Math.max(0, scrollY) : 0,
    };
  }

  function openLibraryArticle(articleId: UUID, path: string): RouteLocationRaw {
    articleSource.value = {
      articleId,
      fullPath: path,
      kind: "library",
      topic: null,
      snapshotId: null,
      loadedPages: 0,
      scrollY:
        libraryReturn.value?.path === path ? libraryReturn.value.scrollY : 0,
    };
    return { name: "article", params: { articleId } };
  }

  function libraryScrollPosition(path: string): number {
    const position =
      articleSource.value?.kind === "library" &&
      articleSource.value.fullPath === path
        ? articleSource.value.scrollY
        : libraryReturn.value?.path === path
          ? libraryReturn.value.scrollY
          : 0;
    articleSource.value = null;
    libraryReturn.value = null;
    return position;
  }

  function hideFromFeeds(articleId: UUID): void {
    for (const kind of ["personal", "world"] as const) {
      const state = feeds[kind];
      if (!state.snapshot) continue;
      state.snapshot = {
        ...state.snapshot,
        items: state.snapshot.items.filter(
          (item) => item.article.article_id !== articleId,
        ),
      };
    }
  }

  function reset(): void {
    ++requestSerial;
    activeKind.value = "personal";
    topic.value = null;
    fullPath.value = "/";
    feeds.personal = emptyFeed();
    feeds.world = emptyFeed();
    for (const key of Object.keys(scrollPositions)) {
      delete scrollPositions[key];
    }
    articleSource.value = null;
    catalog.value = null;
    libraryReturn.value = null;
  }

  return {
    activeKind,
    topic,
    fullPath,
    snapshot,
    error,
    loading,
    refreshing,
    loadingMore,
    busy,
    expired,
    loadedPages,
    visibleItems,
    articleSource,
    catalog,
    load,
    reload,
    refresh,
    loadMore,
    retry,
    setView,
    rememberScroll,
    openArticle,
    homeScrollPosition,
    rememberCatalogScroll,
    openCatalogArticle,
    catalogScrollPosition,
    rememberLibrarySource,
    openLibraryArticle,
    libraryScrollPosition,
    hideFromFeeds,
    reset,
  };
});

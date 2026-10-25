import type {
  AccountStatus,
  Role,
  Session,
  UserAccount,
} from "../../contracts/account";
import type { ArticleDetail } from "../../contracts/article";
import type { ViewerState } from "../../contracts/common";
import type {
  AIClaim,
  AIRun,
  AIScenario,
  Conversation,
  ConversationTurn,
  ModelConfig,
  TermCard,
} from "../../contracts/ai";
import type {
  Favorite,
  FavoriteGroup,
  Interests,
  Note,
} from "../../contracts/library";
import type {
  AIServices,
  AuthServices,
  DemoControlServices,
  LibraryServices,
  PreferencesServices,
} from "../types";
import { cardOf, clone, mockProblem } from "./shared";
import { ADMIN_DEMO_PASS, READER_DEMO_PASS } from "../demo-accounts";

interface MockUser extends UserAccount {
  password: string;
}

const USER_PREFIX = "90000000-0000-4000-8000-";
const GROUP_PREFIX = "71000000-0000-4000-8000-";
const NOTE_PREFIX = "81000000-0000-4000-8000-";
const CONFIG_PREFIX = "82000000-0000-4000-8000-";
const RUN_PREFIX = "83000000-0000-4000-8000-";
const CONVERSATION_PREFIX = "84000000-0000-4000-8000-";
const TURN_PREFIX = "85000000-0000-4000-8000-";
const FIXED_NOW = "2026-10-24T12:00:00Z";
const RETENTION = "2027-01-22T09:00:00Z";

function id(prefix: string, sequence: number): string {
  return `${prefix}${String(sequence).padStart(12, "0")}`;
}

function etag(kind: string, resourceId: string, revision: number): string {
  return `"mock-${kind}-${resourceId}-r${revision}"`;
}

function user(sequence: number, seed: Omit<MockUser, "id">): MockUser {
  return { ...seed, id: id(USER_PREFIX, sequence) };
}

const USERS: MockUser[] = [
  user(1, {
    username: "reader-a",
    display_name: "林澄",
    roles: ["reader"],
    status: "active",
    must_change_password: false,
    password: READER_DEMO_PASS,
  }),
  user(2, {
    username: "reader-b",
    display_name: "周遥",
    roles: ["reader"],
    status: "active",
    must_change_password: true,
    password: READER_DEMO_PASS,
  }),
  user(3, {
    username: "admin",
    display_name: "陈屿 · 管理员",
    roles: ["reader", "admin"],
    status: "active",
    must_change_password: false,
    password: ADMIN_DEMO_PASS,
  }),
];

const INITIAL_GROUPS = [
  { id: id(GROUP_PREFIX, 1), name: "能源与气候" },
  { id: id(GROUP_PREFIX, 2), name: "城市观察" },
  { id: id(GROUP_PREFIX, 3), name: "稍后精读" },
];

const ARTICLE_BY_SEQUENCE = [1, 3, 5, 8, 10, 11, 2, 4, 6, 7, 9, 12].map(
  (sequence) => id("10000000-0000-4000-8000-", sequence),
);

const ANON_READ = new Set<string>();

interface NoteRecord extends Note {
  username: string;
}

interface UserData {
  read: Set<string>;
  history: { articleId: string; lastOpenedAt: string }[];
  groups: FavoriteGroup[];
  favorites: Map<string, Favorite>;
  notes: Map<string, NoteRecord>;
  interests: Interests;
  feedback: Set<string>;
  modelConfig: ModelConfig | null;
  runs: Map<string, AIRun>;
  conversations: Map<string, Conversation>;
  turns: Map<string, ConversationTurn[]>;
}

const groupTemplate = (
  seed: (typeof INITIAL_GROUPS)[number],
  index: number,
) => ({
  ...seed,
  position: index + 1,
  count: 0,
  revision: 1,
  etag: etag("group", seed.id, 1),
});

function initialFavorite(
  articleId: string,
  groupIds: string[],
  revision = 1,
): Favorite {
  return {
    favorite_id: `favorite-${articleId.slice(-6)}`,
    article: cardOf(articleById(articleId)),
    group_ids: groupIds,
    revision,
    etag: etag("favorite", articleId, revision),
  };
}

const articleDetails = new Map<string, ArticleDetail>();

export function registerArticles(articles: ArticleDetail[]) {
  for (const article of articles) {
    articleDetails.set(article.article_id, article);
    if (article.viewer_state.is_read) ANON_READ.add(article.article_id);
  }
}

function articleById(articleId: string): ArticleDetail {
  const article = articleDetails.get(articleId);
  if (!article)
    throw mockProblem(
      404,
      "ARTICLE_NOT_FOUND",
      "Article not found",
      "The article is unavailable.",
    );
  return article;
}

function initialNote(
  articleId: string,
  body: string | null,
  status: Note["status"],
): NoteRecord {
  return {
    id: id(NOTE_PREFIX, Number(articleId.slice(-12))),
    article_id: articleId,
    body,
    status,
    revision: 1,
    updated_at: "2026-10-23T10:30:00Z",
    etag: etag("note", articleId, 1),
    username: "reader-a",
  };
}

function seedUser(sequence: number, hasData: boolean): UserData {
  const groups = INITIAL_GROUPS.map(groupTemplate);
  const favorites = new Map<string, Favorite>();
  const notes = new Map<string, NoteRecord>();
  const runs = new Map<string, AIRun>();
  const conversations = new Map<string, Conversation>();
  const turns = new Map<string, ConversationTurn[]>();
  if (hasData) {
    favorites.set(
      ARTICLE_BY_SEQUENCE[0],
      initialFavorite(ARTICLE_BY_SEQUENCE[0], [groups[0].id, groups[1].id]),
    );
    favorites.set(
      ARTICLE_BY_SEQUENCE[1],
      initialFavorite(ARTICLE_BY_SEQUENCE[1], [groups[0].id]),
    );
    favorites.set(
      ARTICLE_BY_SEQUENCE[2],
      initialFavorite(ARTICLE_BY_SEQUENCE[2], []),
    );
    notes.set(
      ARTICLE_BY_SEQUENCE[0],
      initialNote(
        ARTICLE_BY_SEQUENCE[0],
        "需要回看能源试验的引用与限制。",
        "active",
      ),
    );
    notes.set(
      ARTICLE_BY_SEQUENCE[3],
      initialNote(ARTICLE_BY_SEQUENCE[3], "", "deleted"),
    );
    notes.set(
      ARTICLE_BY_SEQUENCE[4],
      initialNote(
        ARTICLE_BY_SEQUENCE[4],
        "撤下文章仍保留的个人疑问。",
        "active",
      ),
    );
    groups[0].count = 2;
    groups[1].count = 1;
  }
  return {
    read: new Set(hasData ? [ARTICLE_BY_SEQUENCE[0]] : []),
    history: hasData
      ? [
          {
            articleId: ARTICLE_BY_SEQUENCE[0],
            lastOpenedAt: "2026-10-24T10:20:00Z",
          },
          {
            articleId: ARTICLE_BY_SEQUENCE[1],
            lastOpenedAt: "2026-10-23T16:10:00Z",
          },
          {
            articleId: ARTICLE_BY_SEQUENCE[3],
            lastOpenedAt: "2026-10-22T08:05:00Z",
          },
        ]
      : [],
    groups,
    favorites,
    notes,
    interests: {
      topics: hasData ? ["science", "technology"] : [],
      english_keywords: hasData ? ["tidal energy", "public library"] : [],
      dictionary_version: "reader-fixtures-2026-10",
      revision: hasData ? 2 : 1,
    },
    feedback: new Set(hasData ? [ARTICLE_BY_SEQUENCE[5]] : []),
    modelConfig: hasData
      ? {
          id: id(CONFIG_PREFIX, sequence),
          protocol: "openai_chat_completions",
          base_url: "https://example.invalid/v1",
          model_name: "fictional-demo-model",
          revision: 1,
          has_secret: true,
          secret_hint: "demo-••••",
          validation_revision: 1,
          validation_status: "succeeded",
          etag: etag("model", String(sequence), 1),
        }
      : null,
    runs,
    conversations,
    turns,
  };
}

function publicUser(value: MockUser): UserAccount {
  const { password: _password, ...account } = value;
  return clone(account);
}

function sessionOf(value: MockUser | null): Session {
  return {
    authenticated: value !== null,
    user: value ? publicUser(value) : null,
    must_change_password: value?.must_change_password ?? false,
  };
}

function includesAdmin(roles: Role[]): boolean {
  return roles.includes("admin");
}

export interface PersonalMockLayer {
  auth: AuthServices;
  preferences: PreferencesServices;
  library: LibraryServices;
  ai: AIServices;
  demo: DemoControlServices;
  viewerState(articleId: string): ViewerState;
  recordOpen(articleId: string): void;
  currentUser(): UserAccount | null;
}

export function createPersonalMockLayer(): PersonalMockLayer {
  const state = new Map<string, UserData>();
  for (const account of USERS) {
    state.set(
      account.username,
      seedUser(Number(account.id.slice(-2)), account.username === "reader-a"),
    );
  }
  let current: MockUser | null = null;
  let sequence = 0;
  let conversationSequence = 0;
  let turnSequence = 0;
  let aiScenario: AIScenario = "normal";

  function requireUser(): UserData {
    if (!current)
      throw mockProblem(
        401,
        "AUTH_REQUIRED",
        "Sign in required",
        "Sign in to access personal data.",
      );
    return state.get(current.username)!;
  }

  function viewerState(articleId: string): ViewerState {
    const data = current ? state.get(current.username)! : null;
    const favorite = data?.favorites.get(articleId);
    const note = data?.notes.get(articleId);
    return {
      is_read: data ? data.read.has(articleId) : ANON_READ.has(articleId),
      is_favorited: Boolean(favorite),
      is_disliked: data?.feedback.has(articleId) ?? false,
      has_note: note?.status === "active",
    };
  }

  function recordOpen(articleId: string): void {
    articleById(articleId);
    if (!current) {
      ANON_READ.add(articleId);
      return;
    }
    const data = requireUser();
    data.read.add(articleId);
    const existing = data.history.findIndex(
      (item) => item.articleId === articleId,
    );
    if (existing >= 0) data.history.splice(existing, 1);
    data.history.unshift({ articleId, lastOpenedAt: FIXED_NOW });
  }

  function groupCount(data: UserData, groupId: string): number {
    let count = 0;
    for (const favorite of data.favorites.values()) {
      if (favorite.group_ids.includes(groupId)) count += 1;
    }
    return count;
  }

  function applyGroupCounts(data: UserData): FavoriteGroup[] {
    return data.groups.map((group) => ({
      ...group,
      count: groupCount(data, group.id),
    }));
  }

  function touchFavorite(
    favorite: Favorite,
    groupIds = favorite.group_ids,
  ): Favorite {
    const revision = favorite.revision + 1;
    return {
      ...favorite,
      article: {
        ...favorite.article,
        viewer_state: viewerState(favorite.article.article_id),
      },
      group_ids: [...new Set(groupIds)],
      revision,
      etag: etag("favorite", favorite.article.article_id, revision),
    };
  }

  function findFavorite(articleId: string): Favorite {
    const favorite = requireUser().favorites.get(articleId);
    if (!favorite) {
      throw mockProblem(
        404,
        "FAVORITE_NOT_FOUND",
        "Favorite not found",
        "Save the article before changing its groups.",
      );
    }
    return favorite;
  }

  function noteFor(articleId: string): NoteRecord | null {
    return requireUser().notes.get(articleId) ?? null;
  }

  function ensureGroupName(name: string, exceptId?: string): string {
    const normalized = name.trim();
    if (!normalized)
      throw mockProblem(
        422,
        "INVALID_GROUP_NAME",
        "Invalid group name",
        "Enter a group name.",
      );
    if (normalized.length > 40)
      throw mockProblem(
        422,
        "INVALID_GROUP_NAME",
        "Invalid group name",
        "Keep the group name within 40 characters.",
      );
    if (
      requireUser().groups.some(
        (group) => group.id !== exceptId && group.name === normalized,
      )
    ) {
      throw mockProblem(
        409,
        "GROUP_NAME_EXISTS",
        "Group name exists",
        "Choose a different group name.",
      );
    }
    return normalized;
  }

  function buildRun(
    articleId: string,
    articleVersionId: string,
    count: number,
  ): AIRun {
    const article = articleById(articleId);
    const firstBlock = article.content_versions.find(
      (version) => version.blocks.length > 0,
    )?.blocks[0];
    const quote = firstBlock?.text.slice(0, 80) ?? article.title;
    const citation = firstBlock
      ? {
          segment_key: firstBlock.block_id,
          quote,
          start: 0,
          end: quote.length,
          validation_status: "text_match" as const,
        }
      : {
          segment_key: "summary",
          quote: article.summary ?? article.title,
          start: 0,
          end: (article.summary ?? article.title).length,
          validation_status: "unresolved" as const,
        };
    const claims: AIClaim[] = [
      {
        claim_id: `claim-${count}-1`,
        type: "article_statement",
        text: "报道描述了一项明确的虚构研究或社区行动，结论仅对应虚构材料。",
        citations: [citation],
      },
      {
        claim_id: `claim-${count}-2`,
        type: "model_explanation",
        text: "这是一段机器生成的中文说明，用于检查界面层级，不代表真实新闻解读。",
        citations: [],
      },
    ];
    const term: TermCard = {
      term: article.topic?.label ?? "Community",
      plain_explanation: "界面示例术语：用于展示模型补充与不确定性的呈现方式。",
      example: "示例：读者可先核对英文原句，再判断是否需要更多背景资料。",
      basis_type: "model_knowledge_unverified",
      citations: [citation],
      uncertainty: "该解释未经外部资料核实，不能替代事实核查。",
    };
    return {
      run_id: id(RUN_PREFIX, count),
      article_id: articleId,
      article_version_id: articleVersionId,
      operation: "article_explanation",
      state: "succeeded",
      machine_generated: true,
      output_language: "zh-CN",
      input: {
        input_id: id("86000000-0000-4000-8000-", count),
        scope: firstBlock ? "partial" : "summary",
        evidence_availability: "retained",
        truncated: true,
        warnings: [
          {
            code: "INPUT_TRUNCATED",
            message: "仅使用模拟材料片段，未发送全文。",
          },
        ],
      },
      claims,
      terms: [term],
      answer_blocks: [],
      usage: { input_tokens: null, output_tokens: null, source: "unavailable" },
      quality_status: "completed_with_warnings",
      retention_until: RETENTION,
      availability: "available",
    };
  }

  function expiredRun(articleId: string, articleVersionId: string): AIRun {
    return {
      run_id: id(RUN_PREFIX, 99),
      article_id: articleId,
      article_version_id: articleVersionId,
      operation: "article_explanation",
      state: "succeeded",
      machine_generated: true,
      output_language: "zh-CN",
      input: {
        input_id: id("86000000-0000-4000-8000-", 99),
        scope: "partial",
        evidence_availability: "expired",
        truncated: true,
        warnings: [],
      },
      claims: [],
      terms: [],
      answer_blocks: [],
      usage: { input_tokens: null, output_tokens: null, source: "unavailable" },
      quality_status: "completed",
      retention_until: "2026-01-01T00:00:00Z",
      availability: "expired",
    };
  }

  const auth: AuthServices = {
    async session() {
      return sessionOf(current);
    },
    async login(input) {
      const match = USERS.find(
        (item) =>
          item.username === input.username.trim() &&
          item.password === input.password,
      );
      if (!match || match.status !== "active") {
        throw mockProblem(
          401,
          "INVALID_CREDENTIALS",
          "Sign in failed",
          "The demo username or password is incorrect.",
        );
      }
      current = match;
      return sessionOf(current);
    },
    async logout() {
      current = null;
    },
    async changePassword(input) {
      if (!current)
        throw mockProblem(
          401,
          "AUTH_REQUIRED",
          "Sign in required",
          "Sign in before changing the password.",
        );
      if (current.password !== input.current_password) {
        throw mockProblem(
          403,
          "CURRENT_PASSWORD_INCORRECT",
          "Password not changed",
          "The current password is incorrect.",
        );
      }
      if (input.new_password.length < 8) {
        throw mockProblem(
          422,
          "PASSWORD_TOO_SHORT",
          "Password not changed",
          "Use at least 8 characters.",
        );
      }
      if (input.new_password === input.current_password) {
        throw mockProblem(
          422,
          "PASSWORD_UNCHANGED",
          "Password not changed",
          "Choose a different password.",
        );
      }
      current.password = input.new_password;
      current.must_change_password = false;
      current = null;
    },
  };

  const preferences: PreferencesServices = {
    async getInterests() {
      const data = requireUser();
      return {
        data: clone(data.interests),
        etag: etag("interests", current!.id, data.interests.revision),
      };
    },
    async saveInterests(topics, englishKeywords, currentEtag) {
      const data = requireUser();
      if (
        currentEtag !== etag("interests", current!.id, data.interests.revision)
      ) {
        throw mockProblem(
          412,
          "INTERESTS_VERSION_CONFLICT",
          "Interests changed",
          "Reload the latest interests before saving.",
        );
      }
      const cleanKeywords = [
        ...new Set(englishKeywords.map((item) => item.trim()).filter(Boolean)),
      ];
      if (cleanKeywords.some((item) => item.length > 60)) {
        throw mockProblem(
          422,
          "INVALID_KEYWORD",
          "Invalid keyword",
          "Keep each keyword within 60 characters.",
        );
      }
      const revision = data.interests.revision + 1;
      data.interests = {
        ...data.interests,
        topics: [...new Set(topics)],
        english_keywords: cleanKeywords,
        revision,
      };
      return {
        data: clone(data.interests),
        etag: etag("interests", current!.id, revision),
      };
    },
    async history() {
      const data = requireUser();
      const items = data.history.map((entry) => {
        const article = articleById(entry.articleId);
        return {
          article: cardOf(article, viewerState(entry.articleId)),
          last_opened_at: entry.lastOpenedAt,
          viewer_state: viewerState(entry.articleId),
        };
      });
      return { items, next_cursor: null, has_more: false };
    },
    async markUnread(articleId) {
      const data = requireUser();
      if (!data.history.some((entry) => entry.articleId === articleId)) {
        throw mockProblem(
          404,
          "HISTORY_NOT_FOUND",
          "History not found",
          "This article is not in your reading history.",
        );
      }
      data.read.delete(articleId);
      return {
        viewer_state: viewerState(articleId),
        group_ids: data.favorites.get(articleId)?.group_ids ?? [],
        note_status: noteFor(articleId)?.status ?? "none",
        feedback: data.feedback.has(articleId),
      };
    },
    async getFeedback() {
      const data = requireUser();
      const items = [...data.feedback].map((articleId, index) => ({
        article: cardOf(articleById(articleId), viewerState(articleId)),
        kind: "not_interested" as const,
        created_at: `2026-10-2${Math.min(index + 1, 9)}T10:00:00Z`,
      }));
      return { items, next_cursor: null, has_more: false };
    },
    async setFeedback(articleId) {
      const data = requireUser();
      articleById(articleId);
      data.feedback.add(articleId);
      return {
        viewer_state: viewerState(articleId),
        group_ids: data.favorites.get(articleId)?.group_ids ?? [],
        note_status: noteFor(articleId)?.status ?? "none",
        feedback: true,
      };
    },
    async removeFeedback(articleId) {
      const data = requireUser();
      data.feedback.delete(articleId);
      return {
        viewer_state: viewerState(articleId),
        group_ids: data.favorites.get(articleId)?.group_ids ?? [],
        note_status: noteFor(articleId)?.status ?? "none",
        feedback: false,
      };
    },
  };

  const library: LibraryServices = {
    async listGroups() {
      return clone(applyGroupCounts(requireUser()));
    },
    async listFavorites(params) {
      const data = requireUser();
      const q = (params.q ?? "").trim().toLowerCase();
      const matches = [...data.favorites.values()]
        .filter((favorite) => {
          if (params.group_id === "ungrouped" && favorite.group_ids.length > 0)
            return false;
          if (
            params.group_id &&
            params.group_id !== "ungrouped" &&
            !favorite.group_ids.includes(params.group_id)
          )
            return false;
          if (!q) return true;
          return `${favorite.article.title} ${favorite.article.summary ?? ""}`
            .toLowerCase()
            .includes(q);
        })
        .map((favorite) => ({
          ...favorite,
          article: {
            ...favorite.article,
            viewer_state: viewerState(favorite.article.article_id),
          },
        }));
      return { items: clone(matches), next_cursor: null, has_more: false };
    },
    async createGroup(name) {
      const data = requireUser();
      const normalized = ensureGroupName(name);
      const sequenceNumber =
        Math.max(
          0,
          ...data.groups.map((group) => Number(group.id.slice(-12))),
        ) + 1;
      const group: FavoriteGroup = {
        id: id(GROUP_PREFIX, sequenceNumber),
        name: normalized,
        position: data.groups.length + 1,
        count: 0,
        revision: 1,
        etag: etag("group", id(GROUP_PREFIX, sequenceNumber), 1),
      };
      data.groups.push(group);
      return clone(group);
    },
    async renameGroup(groupId, name, currentEtag) {
      const data = requireUser();
      const group = data.groups.find((item) => item.id === groupId);
      if (!group)
        throw mockProblem(
          404,
          "GROUP_NOT_FOUND",
          "Group not found",
          "The favorite group is unavailable.",
        );
      if (group.etag !== currentEtag)
        throw mockProblem(
          412,
          "GROUP_VERSION_CONFLICT",
          "Group changed",
          "Reload the group before renaming.",
        );
      group.name = ensureGroupName(name, groupId);
      group.revision += 1;
      group.etag = etag("group", group.id, group.revision);
      return clone({ ...group, count: groupCount(data, group.id) });
    },
    async deleteGroup(groupId, currentEtag) {
      const data = requireUser();
      const index = data.groups.findIndex((item) => item.id === groupId);
      if (index < 0)
        throw mockProblem(
          404,
          "GROUP_NOT_FOUND",
          "Group not found",
          "The favorite group is unavailable.",
        );
      const group = data.groups[index];
      if (group.etag !== currentEtag)
        throw mockProblem(
          412,
          "GROUP_VERSION_CONFLICT",
          "Group changed",
          "Reload the group before deleting.",
        );
      let removedRelations = 0;
      const affectedFavorites = new Set<string>();
      for (const favorite of data.favorites.values()) {
        if (!favorite.group_ids.includes(groupId)) continue;
        affectedFavorites.add(favorite.article.article_id);
        removedRelations += 1;
        const updated = touchFavorite(
          favorite,
          favorite.group_ids.filter((item) => item !== groupId),
        );
        data.favorites.set(updated.article.article_id, updated);
      }
      data.groups.splice(index, 1);
      data.groups.forEach((item, position) => {
        item.position = position + 1;
      });
      return {
        removed_relations: removedRelations,
        retained_favorites: affectedFavorites.size,
      };
    },
    async addFavorite(articleId) {
      const data = requireUser();
      const existing = data.favorites.get(articleId);
      if (existing)
        return clone({
          ...existing,
          article: {
            ...existing.article,
            viewer_state: viewerState(articleId),
          },
        });
      articleById(articleId);
      const favorite = initialFavorite(articleId, []);
      favorite.article.viewer_state = viewerState(articleId);
      data.favorites.set(articleId, favorite);
      return clone(favorite);
    },
    async removeFavorite(articleId) {
      const data = requireUser();
      const favorite = findFavorite(articleId);
      data.favorites.delete(articleId);
      return clone(favorite);
    },
    async setFavoriteGroups(articleId, groupIds, currentEtag) {
      const data = requireUser();
      const favorite = findFavorite(articleId);
      if (favorite.etag !== currentEtag)
        throw mockProblem(
          412,
          "FAVORITE_VERSION_CONFLICT",
          "Favorite changed",
          "Reload the favorite before changing groups.",
        );
      const unique = [...new Set(groupIds)];
      if (
        unique.some(
          (groupId) => !data.groups.some((group) => group.id === groupId),
        )
      ) {
        throw mockProblem(
          404,
          "GROUP_NOT_FOUND",
          "Group not found",
          "One of the selected groups is unavailable.",
        );
      }
      const updated = touchFavorite(favorite, unique);
      data.favorites.set(articleId, updated);
      return clone(updated);
    },
    async getNote(articleId) {
      requireUser();
      const note = noteFor(articleId);
      return note ? clone(note) : null;
    },
    async saveNote(articleId, body, currentEtag) {
      const data = requireUser();
      articleById(articleId);
      if (!body.trim())
        throw mockProblem(
          422,
          "NOTE_EMPTY",
          "Note not saved",
          "Write something before saving.",
        );
      if (body.length > 20000)
        throw mockProblem(
          422,
          "NOTE_TOO_LONG",
          "Note not saved",
          "Keep the note within 20,000 characters.",
        );
      const existing = noteFor(articleId);
      if (!existing && currentEtag !== null) {
        throw mockProblem(
          412,
          "NOTE_VERSION_CONFLICT",
          "Note changed",
          "Reload the note before saving.",
        );
      }
      if (existing?.status === "active" && currentEtag === null) {
        throw mockProblem(
          409,
          "NOTE_ALREADY_EXISTS",
          "Note exists",
          "Reload the existing note before editing it.",
        );
      }
      if (existing && existing.etag !== currentEtag) {
        throw mockProblem(
          412,
          "NOTE_VERSION_CONFLICT",
          "Note changed",
          "Another tab saved this note. Compare your draft before continuing.",
        );
      }
      const revision = (existing?.revision ?? 0) + 1;
      const note: NoteRecord = {
        id: existing?.id ?? id(NOTE_PREFIX, Number(articleId.slice(-12))),
        article_id: articleId,
        body,
        status: "active",
        revision,
        updated_at: FIXED_NOW,
        etag: etag("note", articleId, revision),
        username: current!.username,
      };
      data.notes.set(articleId, note);
      return clone(note);
    },
    async deleteNote(articleId, currentEtag) {
      const data = requireUser();
      const note = noteFor(articleId);
      if (!note || note.status !== "active")
        throw mockProblem(
          404,
          "NOTE_NOT_FOUND",
          "Note not found",
          "There is no active note to delete.",
        );
      if (note.etag !== currentEtag)
        throw mockProblem(
          412,
          "NOTE_VERSION_CONFLICT",
          "Note changed",
          "Reload the note before deleting.",
        );
      note.status = "deleted";
      note.body = null;
      note.revision += 1;
      note.updated_at = FIXED_NOW;
      note.etag = etag("note", articleId, note.revision);
      data.notes.set(articleId, note);
      return clone(note);
    },
    async listNotes(q = "") {
      const data = requireUser();
      const query = q.trim().toLowerCase();
      const items = [...data.notes.values()]
        .filter((note) => note.status === "active")
        .map((note) => ({
          note,
          article: cardOf(
            articleById(note.article_id),
            viewerState(note.article_id),
          ),
        }))
        .filter(
          (entry) =>
            !query ||
            `${entry.note.body ?? ""} ${entry.article.title}`
              .toLowerCase()
              .includes(query),
        )
        .map((entry) => clone(entry));
      return { items, next_cursor: null, has_more: false };
    },
    async getArticleState(articleId) {
      const data = requireUser();
      articleById(articleId);
      return {
        viewer_state: viewerState(articleId),
        group_ids: data.favorites.get(articleId)?.group_ids ?? [],
        note_status: noteFor(articleId)?.status ?? "none",
        feedback: data.feedback.has(articleId),
      };
    },
  };

  const ai: AIServices = {
    async protocols() {
      return [
        {
          id: "openai_chat_completions",
          name: "OpenAI Chat Completions 兼容",
          description: "首版模拟协议。当前未连接任何真实模型服务。",
        },
      ];
    },
    async getModelConfig() {
      const data = requireUser();
      return data.modelConfig
        ? { data: clone(data.modelConfig), etag: data.modelConfig.etag }
        : null;
    },
    async saveModelConfig(input, currentEtag) {
      const data = requireUser();
      const existing = data.modelConfig;
      if (existing && currentEtag !== existing.etag) {
        throw mockProblem(
          412,
          "MODEL_CONFIG_VERSION_CONFLICT",
          "Configuration changed",
          "Reload the configuration before saving.",
        );
      }
      if (!input.protocol || input.protocol !== "openai_chat_completions") {
        throw mockProblem(
          422,
          "UNSUPPORTED_PROTOCOL",
          "Unsupported protocol",
          "Choose a configured protocol.",
        );
      }
      if (!/^https:\/\//.test(input.base_url) || input.base_url.includes(" ")) {
        throw mockProblem(
          422,
          "INVALID_BASE_URL",
          "Invalid service address",
          "Use a valid HTTPS service address.",
        );
      }
      if (!input.model_name.trim()) {
        throw mockProblem(
          422,
          "INVALID_MODEL_NAME",
          "Invalid model name",
          "Enter the model name provided by the service.",
        );
      }
      const requiresNewSecret =
        !existing ||
        existing.protocol !== input.protocol ||
        existing.base_url !== input.base_url;
      if (requiresNewSecret && !input.api_key) {
        throw mockProblem(
          422,
          "API_KEY_REQUIRED",
          "New key required",
          "Enter a new demo key when the protocol or service address changes.",
        );
      }
      if (input.api_key && !input.api_key.startsWith("demo-")) {
        throw mockProblem(
          422,
          "DEMO_KEY_ONLY",
          "Demo key required",
          "Mock mode accepts demo- keys only and never stores a real credential.",
        );
      }
      const revision = (existing?.revision ?? 0) + 1;
      const config: ModelConfig = {
        id: existing?.id ?? id(CONFIG_PREFIX, sequence + 1),
        protocol: input.protocol,
        base_url: input.base_url,
        model_name: input.model_name,
        revision,
        has_secret: true,
        secret_hint: input.api_key
          ? `${input.api_key.slice(0, 5)}••••`
          : (existing?.secret_hint ?? null),
        validation_revision: null,
        validation_status: "unvalidated",
        etag: etag("model", String(revision), revision),
      };
      sequence += 1;
      data.modelConfig = config;
      return { data: clone(config), etag: config.etag };
    },
    async deleteModelConfig(currentEtag) {
      const data = requireUser();
      if (!data.modelConfig)
        throw mockProblem(
          404,
          "MODEL_CONFIG_NOT_FOUND",
          "Configuration not found",
          "There is no model configuration to delete.",
        );
      if (data.modelConfig.etag !== currentEtag)
        throw mockProblem(
          412,
          "MODEL_CONFIG_VERSION_CONFLICT",
          "Configuration changed",
          "Reload before deleting.",
        );
      data.modelConfig = null;
    },
    async validateModelConfig(revision) {
      const data = requireUser();
      if (!data.modelConfig)
        throw mockProblem(
          409,
          "MODEL_CONFIG_REQUIRED",
          "Configuration required",
          "Save a model configuration first.",
        );
      if (data.modelConfig.revision !== revision)
        throw mockProblem(
          412,
          "MODEL_CONFIG_VERSION_CONFLICT",
          "Configuration changed",
          "Reload before validating.",
        );
      const validationStatus = data.modelConfig.base_url.includes("fail")
        ? "failed"
        : data.modelConfig.base_url.includes("unknown")
          ? "unknown"
          : "succeeded";
      data.modelConfig = {
        ...data.modelConfig,
        validation_revision: revision,
        validation_status: validationStatus,
      };
      return { data: clone(data.modelConfig), etag: data.modelConfig.etag };
    },
    async getArticleRun(articleId, articleVersionId) {
      const data = requireUser();
      if (articleId === ARTICLE_BY_SEQUENCE[5])
        return expiredRun(articleId, articleVersionId);
      return clone(data.runs.get(`${articleId}:${articleVersionId}`) ?? null);
    },
    async generateExplanation(articleId, articleVersionId, mode) {
      const data = requireUser();
      if (!data.modelConfig) {
        throw mockProblem(
          409,
          "MODEL_CONFIG_REQUIRED",
          "Model configuration required",
          "Configure your own model service before generating an explanation.",
        );
      }
      const key = `${articleId}:${articleVersionId}`;
      const existing = data.runs.get(key);
      if (
        existing?.availability === "available" &&
        mode === "reuse_or_create" &&
        aiScenario === "normal"
      ) {
        return clone({ ...existing, reused: true });
      }
      const article = articleById(articleId);
      const hasMaterials = article.content_versions.some(
        (version) =>
          version.availability === "available" && version.blocks.length > 0,
      );
      if (!hasMaterials) {
        throw mockProblem(
          409,
          "MATERIAL_INSUFFICIENT",
          "Materials insufficient",
          "The available material is too limited for an explanation.",
        );
      }
      if (aiScenario === "failed") {
        throw mockProblem(
          503,
          "AI_RUN_FAILED",
          "Explanation failed",
          "固定的模拟生成失败；已有成功结果保持不变。",
          true,
        );
      }
      if (aiScenario === "uncertain") {
        throw mockProblem(
          503,
          "AI_RESULT_UNCERTAIN",
          "Explanation outcome uncertain",
          "固定模拟状态：请求可能已发送，结果和用量未知；不会自动重发。",
          false,
        );
      }
      sequence += 1;
      const run = buildRun(articleId, articleVersionId, sequence);
      if (aiScenario === "queued" || aiScenario === "running") {
        run.state = aiScenario;
        run.availability = "pending";
        run.claims = [];
        run.terms = [];
        run.input = {
          ...run.input,
          warnings: [
            {
              code: "TASK_NOT_FINISHED",
              message: "固定模拟任务状态；打开页面或刷新不会自动推进任务。",
            },
          ],
        };
      } else if (aiScenario === "evidence_unavailable") {
        run.input = {
          ...run.input,
          evidence_availability: "unavailable",
          warnings: [
            {
              code: "EVIDENCE_UNAVAILABLE",
              message: "原依据暂不可定位；不从当前网页拼出旧引用。",
            },
          ],
        };
        run.claims = run.claims.map((claim) => ({
          ...claim,
          citations: claim.citations.map((citation) => ({
            ...citation,
            validation_status: "unresolved" as const,
          })),
        }));
      } else if (aiScenario === "insufficient_input") {
        run.quality_status = "insufficient_input";
        run.input = {
          ...run.input,
          scope: "summary",
          warnings: [
            {
              code: "INSUFFICIENT_INPUT",
              message: "仅取得标题或摘要，材料不足以形成完整解读。",
            },
          ],
        };
        run.claims = [];
        run.terms = [];
      }
      data.runs.set(key, run);
      return clone(run);
    },
    async createConversation(rootRunId) {
      const data = requireUser();
      const run = [...data.runs.values()].find(
        (item) => item.run_id === rootRunId,
      );
      if (!run || run.availability !== "available") {
        throw mockProblem(
          409,
          "ROOT_RUN_UNAVAILABLE",
          "Explanation unavailable",
          "Generate a valid explanation before asking follow-up questions.",
        );
      }
      const existing = [...data.conversations.values()].find(
        (item) => item.root_run_id === rootRunId,
      );
      if (existing) return clone(existing);
      conversationSequence += 1;
      const conversation: Conversation = {
        id: id(CONVERSATION_PREFIX, conversationSequence),
        article_id: run.article_id,
        article_version_id: run.article_version_id,
        root_run_id: run.run_id,
        revision: 1,
        retention_until: run.retention_until!,
        availability: "available",
        can_ask: true,
        etag: etag("conversation", String(conversationSequence), 1),
      };
      data.conversations.set(conversation.id, conversation);
      data.turns.set(conversation.id, []);
      return clone(conversation);
    },
    async getConversationForRun(runId) {
      const data = requireUser();
      return clone(
        [...data.conversations.values()].find(
          (item) => item.root_run_id === runId,
        ) ?? null,
      );
    },
    async listTurns(conversationId) {
      const data = requireUser();
      if (!data.conversations.has(conversationId)) {
        throw mockProblem(
          404,
          "CONVERSATION_NOT_FOUND",
          "Conversation not found",
          "The conversation is unavailable.",
        );
      }
      return clone(data.turns.get(conversationId) ?? []);
    },
    async ask(conversationId, question, currentEtag) {
      const data = requireUser();
      const conversation = data.conversations.get(conversationId);
      if (!conversation)
        throw mockProblem(
          404,
          "CONVERSATION_NOT_FOUND",
          "Conversation not found",
          "The conversation is unavailable.",
        );
      if (conversation.etag !== currentEtag)
        throw mockProblem(
          412,
          "CONVERSATION_VERSION_CONFLICT",
          "Conversation changed",
          "Reload the conversation before asking again.",
        );
      if (!conversation.can_ask || conversation.availability !== "available") {
        throw mockProblem(
          409,
          "CONVERSATION_BUSY",
          "Conversation unavailable",
          "Wait for the current answer or start a new explanation.",
        );
      }
      const text = question.trim();
      if (!text)
        throw mockProblem(
          422,
          "QUESTION_REQUIRED",
          "Question required",
          "Enter a question before sending.",
        );
      if (text.length > 500)
        throw mockProblem(
          422,
          "QUESTION_TOO_LONG",
          "Question too long",
          "Keep the question within 500 characters.",
        );
      conversation.can_ask = false;
      conversation.revision += 1;
      conversation.etag = etag(
        "conversation",
        conversation.id,
        conversation.revision,
      );
      turnSequence += 1;
      sequence += 1;
      const run: AIRun = {
        run_id: id(RUN_PREFIX, sequence),
        article_id: conversation.article_id,
        article_version_id: conversation.article_version_id,
        operation: "article_followup",
        state: "succeeded",
        machine_generated: true,
        output_language: "zh-CN",
        input: {
          input_id: id("86000000-0000-4000-8000-", sequence),
          scope: "partial",
          evidence_availability: "retained",
          truncated: true,
          warnings: [
            { code: "HISTORY_TRIMMED", message: "仅纳入最近成功的模拟问答。" },
          ],
        },
        claims: [],
        terms: [],
        answer_blocks: [
          {
            type: "article_statement",
            text: "基于当前虚构材料的模拟回答：研究关注社区观测与能源试验的边界。",
            citations: [
              {
                segment_key: "p001",
                quote: articleById(conversation.article_id).title,
                start: 0,
                end: articleById(conversation.article_id).title.length,
                validation_status: "text_match",
              },
            ],
          },
          {
            type: "model_inference",
            text: "这是一段机器补充，不是原文陈述，也不能替代进一步核实。",
            citations: [],
          },
        ],
        usage: {
          input_tokens: null,
          output_tokens: null,
          source: "unavailable",
        },
        quality_status: "completed_with_warnings",
        retention_until: conversation.retention_until,
        availability: "available",
      };
      const turn: ConversationTurn = {
        id: id(TURN_PREFIX, turnSequence),
        seq: turnSequence,
        question: text,
        run,
        retry_of_turn_id: null,
        created_at: FIXED_NOW,
      };
      data.turns.get(conversationId)!.push(turn);
      conversation.can_ask = true;
      conversation.revision += 1;
      conversation.etag = etag(
        "conversation",
        conversation.id,
        conversation.revision,
      );
      return clone(turn);
    },
    async cancelRun(runId) {
      const data = requireUser();
      for (const run of data.runs.values()) {
        if (run.run_id === runId) {
          run.state = "cancelled";
          run.availability = "unavailable";
          return;
        }
      }
      throw mockProblem(
        404,
        "AI_RUN_NOT_FOUND",
        "Run not found",
        "The AI run is unavailable.",
      );
    },
  };

  const demo: DemoControlServices = {
    aiScenarios: [
      { id: "normal", label: "正常生成" },
      { id: "queued", label: "排队中" },
      { id: "running", label: "生成中" },
      { id: "failed", label: "生成失败" },
      { id: "uncertain", label: "结果未知" },
      { id: "evidence_unavailable", label: "依据不可定位" },
      { id: "insufficient_input", label: "材料不足" },
    ],
    getAIScenario: () => aiScenario,
    setAIScenario: (scenario) => {
      aiScenario = scenario;
    },
  };

  return {
    auth,
    preferences,
    library,
    ai,
    demo,
    viewerState,
    recordOpen,
    currentUser: () => (current ? publicUser(current) : null),
  };
}

export function roleOfCurrent(layer: PersonalMockLayer): Role[] {
  return layer.currentUser()?.roles ?? [];
}

export function assertAdminBoundary(layer: PersonalMockLayer): void {
  const user = layer.currentUser();
  if (!user || !includesAdmin(user.roles)) {
    throw mockProblem(
      403,
      "ADMIN_REQUIRED",
      "Administrator access required",
      "This workspace is limited to administrators.",
    );
  }
}

export type { AccountStatus };

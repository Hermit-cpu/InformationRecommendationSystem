import type {
  ArticleCard,
  ArticleDetail,
  SourceSummary,
  Topic,
} from "../contracts/article";
import type { CursorPage, Problem, UUID } from "../contracts/common";
import type { FeedSnapshot } from "../contracts/feed";
import type { Session } from "../contracts/account";
import type {
  ArticlePersonalState,
  Favorite,
  FavoriteGroup,
  FeedbackItem,
  GroupDeletionResult,
  HistoryItem,
  Interests,
  Note,
  NoteListItem,
  Versioned,
} from "../contracts/library";
import type {
  AIRun,
  AIScenario,
  Conversation,
  ConversationTurn,
  ModelConfig,
  ModelConfigInput,
  ModelProtocol,
} from "../contracts/ai";
import type {
  AdminAccount,
  AdminAccountInput,
  AdminArticle,
  AdminArticleOrigin,
  AdminJob,
  AdminOverview,
  AdminSource,
  AdminSourceInput,
  AdminSourceUpdateInput,
  AlgorithmConfig,
  AuditEvent,
  CleanupPreview,
  Curation,
  DatasetVersion,
  ExperimentCase,
  ExperimentComparison,
  ExperimentMetric,
  ExperimentRun,
  ExperimentRunInput,
  FeatureModel,
  IngestBatch,
  QualityReport,
  RuntimeConfig,
  TranslationConfig,
  TranslationConfigInput,
} from "../contracts/admin";

export interface CatalogParams {
  q: string;
  topic?: string;
  source_id?: UUID;
  content_kind?: ArticleCard["content_kind"];
  sort: "latest" | "relevance";
  cursor?: string;
  limit?: number;
}

export interface AuthServices {
  session(): Promise<Session>;
  login(input: { username: string; password: string }): Promise<Session>;
  logout(): Promise<void>;
  changePassword(input: {
    current_password: string;
    new_password: string;
  }): Promise<void>;
}

export interface PreferencesServices {
  getInterests(): Promise<Versioned<Interests>>;
  saveInterests(
    topics: string[],
    englishKeywords: string[],
    etag: string,
  ): Promise<Versioned<Interests>>;
  history(): Promise<CursorPage<HistoryItem>>;
  markUnread(articleId: UUID): Promise<ArticlePersonalState>;
  getFeedback(): Promise<CursorPage<FeedbackItem>>;
  setFeedback(articleId: UUID): Promise<ArticlePersonalState>;
  removeFeedback(articleId: UUID): Promise<ArticlePersonalState>;
}

export interface LibraryServices {
  listGroups(): Promise<FavoriteGroup[]>;
  listFavorites(params: {
    group_id?: UUID | "ungrouped";
    q?: string;
    cursor?: string;
  }): Promise<CursorPage<Favorite>>;
  createGroup(name: string): Promise<FavoriteGroup>;
  renameGroup(id: UUID, name: string, etag: string): Promise<FavoriteGroup>;
  deleteGroup(id: UUID, etag: string): Promise<GroupDeletionResult>;
  addFavorite(articleId: UUID): Promise<Favorite>;
  removeFavorite(articleId: UUID): Promise<Favorite>;
  setFavoriteGroups(
    articleId: UUID,
    groupIds: UUID[],
    etag: string,
  ): Promise<Favorite>;
  getNote(articleId: UUID): Promise<Note | null>;
  saveNote(articleId: UUID, body: string, etag: string | null): Promise<Note>;
  deleteNote(articleId: UUID, etag: string): Promise<Note>;
  listNotes(q?: string): Promise<CursorPage<NoteListItem>>;
  getArticleState(articleId: UUID): Promise<ArticlePersonalState>;
}

export interface AIServices {
  protocols(): Promise<ModelProtocol[]>;
  getModelConfig(): Promise<Versioned<ModelConfig> | null>;
  saveModelConfig(
    input: ModelConfigInput,
    etag: string | null,
  ): Promise<Versioned<ModelConfig>>;
  deleteModelConfig(etag: string): Promise<void>;
  validateModelConfig(revision: number): Promise<Versioned<ModelConfig>>;
  getArticleRun(articleId: UUID, articleVersionId: UUID): Promise<AIRun | null>;
  generateExplanation(
    articleId: UUID,
    articleVersionId: UUID,
    mode: "reuse_or_create" | "regenerate",
  ): Promise<AIRun>;
  createConversation(rootRunId: UUID): Promise<Conversation>;
  getConversationForRun(runId: UUID): Promise<Conversation | null>;
  listTurns(conversationId: UUID): Promise<ConversationTurn[]>;
  ask(
    conversationId: UUID,
    question: string,
    etag: string,
  ): Promise<ConversationTurn>;
  cancelRun(runId: UUID): Promise<void>;
}

export interface AdminServices {
  overview(): Promise<AdminOverview>;
  sources(): Promise<AdminSource[]>;
  createSource(input: AdminSourceInput): Promise<AdminSource>;
  updateSource(
    id: UUID,
    patch: AdminSourceUpdateInput,
    etag: string,
  ): Promise<AdminSource>;
  toggleSource(id: UUID, enabled: boolean, etag: string): Promise<AdminSource>;
  ingestSource(id: UUID): Promise<AdminJob>;
  batches(): Promise<IngestBatch[]>;
  articles(q?: string): Promise<AdminArticle[]>;
  articleOrigins(id: UUID): Promise<AdminArticleOrigin[]>;
  setDisplayState(
    id: UUID,
    state: AdminArticle["display_state"],
    reason: string,
    etag: string,
  ): Promise<AdminArticle>;
  quality(): Promise<QualityReport>;
  algorithmConfigs(): Promise<AlgorithmConfig[]>;
  createAlgorithm(
    algorithm: AlgorithmConfig["algorithm"],
    parameters: AlgorithmConfig["parameters"],
  ): Promise<AlgorithmConfig>;
  runtimeConfig(): Promise<RuntimeConfig>;
  updateRuntimeConfig(
    patch: Partial<
      Pick<
        RuntimeConfig,
        | "recommendations_algorithm_id"
        | "world_algorithm_id"
        | "feature_model_id"
      >
    >,
    etag: string,
  ): Promise<RuntimeConfig>;
  featureModels(): Promise<FeatureModel[]>;
  createFeatureModel(
    maxFeatures: number,
    activate: boolean,
  ): Promise<FeatureModel>;
  curations(): Promise<Curation[]>;
  createCuration(
    articleId: UUID,
    position: number,
    validUntil: string | null,
  ): Promise<Curation>;
  withdrawCuration(id: UUID, etag: string): Promise<Curation>;
  datasets(): Promise<DatasetVersion[]>;
  importDataset(datasetId: UUID): Promise<AdminJob>;
  experiments(): Promise<ExperimentRun[]>;
  createExperiment(input: ExperimentRunInput): Promise<ExperimentRun>;
  metrics(runId: UUID): Promise<ExperimentMetric[]>;
  cases(runId: UUID): Promise<ExperimentCase[]>;
  compare(runIds: UUID[]): Promise<ExperimentComparison>;
  jobs(): Promise<AdminJob[]>;
  retryJob(id: UUID): Promise<AdminJob>;
  cancelJob(id: UUID): Promise<AdminJob>;
  accounts(): Promise<AdminAccount[]>;
  createAccount(input: AdminAccountInput): Promise<AdminAccount>;
  updateAccount(
    id: UUID,
    patch: Partial<Pick<AdminAccount, "roles" | "status">>,
    etag: string,
  ): Promise<AdminAccount>;
  resetPassword(id: UUID, newPassword: string): Promise<{ message: string }>;
  cleanupPreview(scope: CleanupPreview["scope"]): Promise<CleanupPreview>;
  auditEvents(): Promise<AuditEvent[]>;
  translationConfig(): Promise<TranslationConfig>;
  updateTranslationConfig(
    input: TranslationConfigInput,
    etag: string | null,
  ): Promise<TranslationConfig>;
}

export interface DemoControlServices {
  aiScenarios: { id: AIScenario; label: string }[];
  getAIScenario(): AIScenario;
  setAIScenario(scenario: AIScenario): void;
}

export interface ReaderServices {
  demo?: DemoControlServices;
  auth: AuthServices;
  catalog: {
    list(params: CatalogParams): Promise<CursorPage<ArticleCard>>;
    topics(): Promise<Topic[]>;
    sources(): Promise<SourceSummary[]>;
  };
  feed: {
    latest(kind: "personal" | "world"): Promise<FeedSnapshot>;
    page(snapshotId: UUID, cursor: string | null): Promise<FeedSnapshot>;
    refresh(): Promise<FeedSnapshot>;
  };
  reading: {
    detail(articleId: UUID): Promise<ArticleDetail>;
    similar(articleId: UUID): Promise<ArticleCard[]>;
    open(
      articleId: UUID,
      snapshotId: UUID | null,
    ): Promise<{ is_read: boolean }>;
  };
  preferences: PreferencesServices;
  library: LibraryServices;
  ai: AIServices;
  admin: AdminServices;
}

export class ReaderServiceError extends Error implements Problem {
  readonly type: string;
  readonly title: string;
  readonly status: number;
  readonly code: string;
  readonly detail: string;
  readonly request_id: string;
  readonly retryable: boolean;
  readonly retry_after: number | string | null;

  constructor(problem: Problem, retryAfter: number | string | null = null) {
    super(problem.detail);
    this.name = "ReaderServiceError";
    this.type = problem.type;
    this.title = problem.title;
    this.status = problem.status;
    this.code = problem.code;
    this.detail = problem.detail;
    this.request_id = problem.request_id;
    this.retryable = problem.retryable;
    this.retry_after = retryAfter;
  }
}

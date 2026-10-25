import type { ArticleDetail } from "../../contracts/article";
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
  Curation,
  DatasetVersion,
  ExperimentRun,
  ExperimentRunInput,
  FeatureModel,
  IngestBatch,
  QualityReport,
  RuntimeConfig,
  TranslationConfig,
  TranslationConfigInput,
} from "../../contracts/admin";
import type { AdminServices } from "../types";
import { assertAdminBoundary, type PersonalMockLayer } from "./personal";
import { cardOf, clone, mockProblem } from "./shared";

const NOW = "2026-10-24T12:00:00Z";
const SOURCE_PREFIX = "a1000000-0000-4000-8000-";
const BATCH_PREFIX = "a2000000-0000-4000-8000-";
const JOB_PREFIX = "a3000000-0000-4000-8000-";
const CONFIG_PREFIX = "a4000000-0000-4000-8000-";
const CURATION_PREFIX = "a5000000-0000-4000-8000-";
const DATASET_PREFIX = "a6000000-0000-4000-8000-";
const EXPERIMENT_PREFIX = "a7000000-0000-4000-8000-";
const ACCOUNT_PREFIX = "a8000000-0000-4000-8000-";
const PREVIEW_PREFIX = "a9000000-0000-4000-8000-";
let translationConfig: TranslationConfig = {
  enabled: false,
  base_url: "",
  model: "",
  has_key: false,
  key_hint: null,
  revision: 0,
  etag: '"translation_config-1-r0"',
  updated_at: null,
};

function id(prefix: string, sequence: number): string {
  return `${prefix}${String(sequence).padStart(12, "0")}`;
}

function etag(kind: string, resourceId: string, revision: number): string {
  return `"mock-${kind}-${resourceId}-r${revision}"`;
}

const SOURCE_SEEDS: AdminSource[] = [
  {
    id: id(SOURCE_PREFIX, 1),
    name: "Northfield Review (Fictional)",
    feed_url: "https://example.invalid/northfield/feed.xml",
    enabled: true,
    schedule: "0 */2 * * *",
    rights_policy: "summary_allowed",
    revision: 1,
    etag: etag("source", id(SOURCE_PREFIX, 1), 1),
    last_job_id: id(JOB_PREFIX, 1),
    last_job_state: "succeeded",
    last_checked_at: "2026-10-24T10:00:00Z",
  },
  {
    id: id(SOURCE_PREFIX, 2),
    name: "Atlas Notebook (Fictional)",
    feed_url: "https://example.invalid/atlas/feed.xml",
    enabled: true,
    schedule: "15 */3 * * *",
    rights_policy: "metadata_only",
    revision: 1,
    etag: etag("source", id(SOURCE_PREFIX, 2), 1),
    last_job_id: id(JOB_PREFIX, 2),
    last_job_state: "failed",
    last_checked_at: "2026-10-24T09:30:00Z",
  },
  {
    id: id(SOURCE_PREFIX, 3),
    name: "Civic Wire (Fictional)",
    feed_url: "https://example.invalid/civic/feed.xml",
    enabled: true,
    schedule: "30 */4 * * *",
    rights_policy: "unverified",
    revision: 2,
    etag: etag("source", id(SOURCE_PREFIX, 3), 2),
    last_job_id: id(JOB_PREFIX, 3),
    last_job_state: "uncertain",
    last_checked_at: "2026-10-24T08:15:00Z",
  },
  {
    id: id(SOURCE_PREFIX, 4),
    name: "Harbor Archive (Fictional)",
    feed_url: "https://example.invalid/archive/feed.xml",
    enabled: false,
    schedule: "0 6 * * *",
    rights_policy: "metadata_only",
    revision: 1,
    etag: etag("source", id(SOURCE_PREFIX, 4), 1),
    last_job_id: null,
    last_job_state: null,
    last_checked_at: null,
  },
];

const BATCH_SEEDS: IngestBatch[] = [
  {
    id: id(BATCH_PREFIX, 1),
    job_id: id(JOB_PREFIX, 1),
    source_id: id(SOURCE_PREFIX, 1),
    source_name: "Northfield Review (Fictional)",
    state: "succeeded",
    processed_count: 18,
    inserted_count: 7,
    duplicate_count: 10,
    rejected_count: 1,
    started_at: "2026-10-24T09:55:00Z",
    finished_at: "2026-10-24T10:00:00Z",
    error_code: null,
  },
  {
    id: id(BATCH_PREFIX, 2),
    job_id: id(JOB_PREFIX, 2),
    source_id: id(SOURCE_PREFIX, 2),
    source_name: "Atlas Notebook (Fictional)",
    state: "failed",
    processed_count: 0,
    inserted_count: 0,
    duplicate_count: 0,
    rejected_count: 0,
    started_at: "2026-10-24T09:30:00Z",
    finished_at: "2026-10-24T09:31:00Z",
    error_code: "SOURCE_TIMEOUT",
  },
  {
    id: id(BATCH_PREFIX, 3),
    job_id: id(JOB_PREFIX, 3),
    source_id: id(SOURCE_PREFIX, 3),
    source_name: "Civic Wire (Fictional)",
    state: "uncertain",
    processed_count: 4,
    inserted_count: 2,
    duplicate_count: 2,
    rejected_count: 0,
    started_at: "2026-10-24T08:10:00Z",
    finished_at: null,
    error_code: "DISPATCH_UNKNOWN",
  },
];

const ALGORITHMS: AlgorithmConfig[] = [
  {
    id: id(CONFIG_PREFIX, 1),
    algorithm: "rule_based",
    schema_version: "algorithm-v1",
    parameters: { exploration_ratio: 0.1, recency_half_life_hours: 48 },
    config_hash: "mock-rule-2026-10",
    code_version: "mock-build-1",
    created_at: "2026-10-22T08:00:00Z",
    status: "ready",
  },
  {
    id: id(CONFIG_PREFIX, 2),
    algorithm: "content_based",
    schema_version: "algorithm-v1",
    parameters: {
      topic_weight: 0.6,
      keyword_weight: 0.3,
      exploration_ratio: 0.1,
    },
    config_hash: "mock-content-2026-10",
    code_version: "mock-build-1",
    created_at: "2026-10-22T09:00:00Z",
    status: "ready",
  },
  {
    id: id(CONFIG_PREFIX, 3),
    algorithm: "hybrid",
    schema_version: "algorithm-v1",
    parameters: {
      rule_weight: 0.45,
      content_weight: 0.45,
      exploration_ratio: 0.1,
    },
    config_hash: "mock-hybrid-2026-10",
    code_version: "mock-build-1",
    created_at: "2026-10-23T10:00:00Z",
    status: "active",
  },
];

const DATASETS: DatasetVersion[] = [
  {
    id: id(DATASET_PREFIX, 1),
    dataset_name: "MINDsmall · fictional manifest",
    manifest_hash: "sha256:mock-mind-small",
    split_description:
      "Official train / dev boundaries preserved; internal tuning only.",
    sample_count: 51282,
    quality_summary: "模拟质量摘要，未下载或核验原始数据。",
    status: "ready",
  },
  {
    id: id(DATASET_PREFIX, 2),
    dataset_name: "MINDlarge · fictional manifest",
    manifest_hash: "sha256:mock-mind-large",
    split_description: "Not prepared in this demonstration.",
    sample_count: 0,
    quality_summary: "未准备，不显示为成功。",
    status: "not_ready",
  },
  {
    id: id(DATASET_PREFIX, 3),
    dataset_name: "Online article snapshot · simulated",
    manifest_hash: "sha256:mock-online",
    split_description: "Simulated snapshot for feature-build interface only.",
    sample_count: 12,
    quality_summary: "固定模拟快照，不可用于真实指标。",
    status: "ready",
  },
];

const EXPERIMENT_SEEDS: ExperimentRun[] = [
  {
    id: id(EXPERIMENT_PREFIX, 1),
    dataset_version_id: id(DATASET_PREFIX, 1),
    protocol_id: "click-ranking-v1",
    protocol_hash: "protocol-a",
    algorithm: "content_based",
    parameters: { topic_weight: 0.6, keyword_weight: 0.3 },
    code_version: "mock-build-1",
    state: "succeeded",
    created_at: "2026-10-23T11:00:00Z",
  },
  {
    id: id(EXPERIMENT_PREFIX, 2),
    dataset_version_id: id(DATASET_PREFIX, 1),
    protocol_id: "click-ranking-v2",
    protocol_hash: "protocol-b",
    algorithm: "rule_based",
    parameters: { exploration_ratio: 0.1 },
    code_version: "mock-build-2",
    state: "succeeded",
    created_at: "2026-10-23T12:00:00Z",
  },
  {
    id: id(EXPERIMENT_PREFIX, 3),
    dataset_version_id: id(DATASET_PREFIX, 2),
    protocol_id: "click-ranking-v1",
    protocol_hash: "protocol-a",
    algorithm: "hybrid",
    parameters: { rule_weight: 0.45, content_weight: 0.45 },
    code_version: "mock-build-2",
    state: "succeeded",
    created_at: "2026-10-23T13:00:00Z",
  },
  {
    id: id(EXPERIMENT_PREFIX, 4),
    dataset_version_id: id(DATASET_PREFIX, 2),
    protocol_id: "click-ranking-v1",
    protocol_hash: "protocol-a",
    algorithm: "hybrid",
    parameters: { rule_weight: 0.45, content_weight: 0.45 },
    code_version: "mock-build-2",
    state: "failed",
    created_at: "2026-10-23T14:00:00Z",
  },
];

const JOB_SEEDS: AdminJob[] = [
  {
    job_id: id(JOB_PREFIX, 1),
    kind: "ingest",
    state: "succeeded",
    progress: 100,
    error_code: null,
    retryable: false,
    created_at: "2026-10-24T09:55:00Z",
    updated_at: "2026-10-24T10:00:00Z",
  },
  {
    job_id: id(JOB_PREFIX, 2),
    kind: "ingest",
    state: "failed",
    progress: null,
    error_code: "SOURCE_TIMEOUT",
    retryable: true,
    created_at: "2026-10-24T09:30:00Z",
    updated_at: "2026-10-24T09:31:00Z",
  },
  {
    job_id: id(JOB_PREFIX, 3),
    kind: "ingest",
    state: "uncertain",
    progress: null,
    error_code: "DISPATCH_UNKNOWN",
    retryable: false,
    created_at: "2026-10-24T08:10:00Z",
    updated_at: "2026-10-24T08:12:00Z",
  },
  {
    job_id: id(JOB_PREFIX, 4),
    kind: "feature_build",
    state: "running",
    progress: null,
    error_code: null,
    retryable: false,
    created_at: "2026-10-24T11:00:00Z",
    updated_at: "2026-10-24T11:03:00Z",
  },
];

function account(
  sequence: number,
  username: string,
  displayName: string,
  roles: AdminAccount["roles"],
): AdminAccount {
  const accountId = id(ACCOUNT_PREFIX, sequence);
  return {
    id: accountId,
    username,
    display_name: displayName,
    roles,
    status: "active",
    must_change_password: sequence === 2,
    revision: 1,
    etag: etag("account", accountId, 1),
  };
}

export function createAdminMockLayer(
  layer: PersonalMockLayer,
  articles: ArticleDetail[],
): AdminServices {
  const sources = clone(SOURCE_SEEDS);
  const batches = clone(BATCH_SEEDS);
  const algorithms = clone(ALGORITHMS);
  const datasets = clone(DATASETS);
  const experiments = clone(EXPERIMENT_SEEDS);
  const jobs = clone(JOB_SEEDS);
  const accounts: AdminAccount[] = [
    account(1, "reader-a", "林澄", ["reader"]),
    account(2, "reader-b", "周遥", ["reader"]),
    account(3, "admin", "陈屿 · 管理员", ["reader", "admin"]),
  ];
  const originMap = new Map<string, AdminArticleOrigin[]>(
    articles.map((article) => [
      article.article_id,
      article.sources.map((source, index) => ({
        source_id: source.id,
        source_name: source.name,
        url:
          article.original_links.find((link) => link.source_id === source.id)
            ?.url ?? null,
        relationship: index === 0 ? "independent_report" : "unknown",
      })),
    ]),
  );
  const articlesAdmin: AdminArticle[] = articles.map((article) => ({
    article: cardOf(article, layer.viewerState(article.article_id)),
    display_state:
      article.availability === "withdrawn" ? "withdrawn" : "active",
    reason: article.availability === "withdrawn" ? "固定撤下样例" : null,
    revision: 1,
    etag: etag("article", article.article_id, 1),
    origin_count: article.sources.length,
  }));
  const curations: Curation[] = [
    {
      id: id(CURATION_PREFIX, 1),
      article: cardOf(articles[1]),
      position: 1,
      valid_from: "2026-10-24T00:00:00Z",
      valid_until: "2026-10-31T00:00:00Z",
      state: "active",
      revision: 1,
      etag: etag("curation", id(CURATION_PREFIX, 1), 1),
    },
    {
      id: id(CURATION_PREFIX, 2),
      article: cardOf(articles[2]),
      position: 2,
      valid_from: "2026-10-20T00:00:00Z",
      valid_until: "2026-10-23T00:00:00Z",
      state: "expired",
      revision: 2,
      etag: etag("curation", id(CURATION_PREFIX, 2), 2),
    },
  ];
  const featureModels: FeatureModel[] = [
    {
      id: id(CONFIG_PREFIX, 90),
      status: "ready",
      document_count: 6,
      vocabulary_size: 128,
      feature_hash: "mock-feature-2026-10",
      parameters: { vectorizer: "tfidf-en-v1", min_df: 2 },
      created_at: NOW,
      active: true,
    },
  ];
  let runtime: RuntimeConfig = {
    recommendations_algorithm_id: id(CONFIG_PREFIX, 3),
    world_algorithm_id: id(CONFIG_PREFIX, 1),
    feature_model_id: id(CONFIG_PREFIX, 90),
    feature_model_version: "mock-feature-2026-10",
    revision: 3,
    etag: etag("runtime", "config", 3),
  };
  let sourceSequence = SOURCE_SEEDS.length;
  let jobSequence = JOB_SEEDS.length;
  let accountSequence = accounts.length;
  let experimentSequence = EXPERIMENT_SEEDS.length;
  let curationSequence = 2;
  let previewSequence = 0;

  function guard() {
    assertAdminBoundary(layer);
  }

  function sourceById(sourceId: string): AdminSource {
    const source = sources.find((item) => item.id === sourceId);
    if (!source)
      throw mockProblem(
        404,
        "SOURCE_NOT_FOUND",
        "Source not found",
        "The configured source is unavailable.",
      );
    return source;
  }

  return {
    async overview(): Promise<AdminOverview> {
      guard();
      return {
        simulated: true,
        generated_at: NOW,
        source_count: sources.length,
        active_source_count: sources.filter((source) => source.enabled).length,
        article_count: articlesAdmin.filter(
          (item) => item.display_state === "active",
        ).length,
        recent_processed_count: batches.reduce(
          (sum, batch) => sum + batch.processed_count,
          0,
        ),
        failed_jobs: jobs.filter(
          (job) => job.state === "failed" || job.state === "uncertain",
        ).length,
        recent_batches: clone(batches),
      };
    },
    async sources() {
      guard();
      return clone(sources);
    },
    async createSource(input: AdminSourceInput) {
      guard();
      if (
        !input.name.trim() ||
        !input.feed_url.startsWith("https://") ||
        !input.schedule.trim()
      ) {
        throw mockProblem(
          422,
          "INVALID_SOURCE",
          "Invalid source",
          "Provide a name, HTTPS feed URL and schedule.",
        );
      }
      sourceSequence += 1;
      const sourceId = id(SOURCE_PREFIX, sourceSequence);
      const created: AdminSource = {
        id: sourceId,
        name: input.name.trim(),
        feed_url: input.feed_url,
        enabled: false,
        schedule: input.schedule,
        rights_policy: input.rights_policy,
        revision: 1,
        etag: etag("source", sourceId, 1),
        last_job_id: null,
        last_job_state: null,
        last_checked_at: null,
      };
      sources.push(created);
      return clone(created);
    },
    async updateSource(sourceId, patch: AdminSourceUpdateInput, currentEtag) {
      guard();
      const source = sourceById(sourceId);
      if (source.etag !== currentEtag) {
        throw mockProblem(
          412,
          "SOURCE_VERSION_CONFLICT",
          "Source changed",
          "Reload the source before saving.",
        );
      }
      if (patch.feed_url && !patch.feed_url.startsWith("https://")) {
        throw mockProblem(
          422,
          "INVALID_SOURCE",
          "Invalid source",
          "Use a valid HTTPS feed URL.",
        );
      }
      if (patch.name !== undefined && !patch.name.trim()) {
        throw mockProblem(
          422,
          "INVALID_SOURCE",
          "Invalid source",
          "Enter a source name.",
        );
      }
      if (patch.name !== undefined) source.name = patch.name.trim();
      if (patch.feed_url !== undefined) source.feed_url = patch.feed_url;
      if (patch.schedule !== undefined) source.schedule = patch.schedule;
      if (patch.rights_policy !== undefined)
        source.rights_policy = patch.rights_policy;
      source.revision += 1;
      source.etag = etag("source", source.id, source.revision);
      return clone(source);
    },
    async toggleSource(sourceId, enabled, currentEtag) {
      guard();
      const source = sourceById(sourceId);
      if (source.etag !== currentEtag)
        throw mockProblem(
          412,
          "SOURCE_VERSION_CONFLICT",
          "Source changed",
          "Reload the source before saving.",
        );
      source.enabled = enabled;
      source.revision += 1;
      source.etag = etag("source", source.id, source.revision);
      return clone(source);
    },
    async ingestSource(sourceId) {
      guard();
      const source = sourceById(sourceId);
      jobSequence += 1;
      const job: AdminJob = {
        job_id: id(JOB_PREFIX, jobSequence),
        kind: "ingest",
        state: "queued",
        progress: 0,
        error_code: null,
        retryable: false,
        created_at: NOW,
        updated_at: NOW,
      };
      jobs.unshift(job);
      source.last_job_id = job.job_id;
      source.last_job_state = "queued";
      source.last_checked_at = NOW;
      return clone(job);
    },
    async batches() {
      guard();
      return clone(batches);
    },
    async articles(q = "") {
      guard();
      const query = q.trim().toLowerCase();
      return clone(
        articlesAdmin.filter(
          (item) => !query || item.article.title.toLowerCase().includes(query),
        ),
      );
    },
    async articleOrigins(articleId) {
      guard();
      if (
        !articlesAdmin.some((item) => item.article.article_id === articleId)
      ) {
        throw mockProblem(
          404,
          "ARTICLE_NOT_FOUND",
          "Article not found",
          "The article is unavailable.",
        );
      }
      return clone(originMap.get(articleId) ?? []);
    },
    async setDisplayState(articleId, state, reason, currentEtag) {
      guard();
      const target = articlesAdmin.find(
        (item) => item.article.article_id === articleId,
      );
      if (!target)
        throw mockProblem(
          404,
          "ARTICLE_NOT_FOUND",
          "Article not found",
          "The article is unavailable.",
        );
      if (target.etag !== currentEtag)
        throw mockProblem(
          412,
          "ARTICLE_VERSION_CONFLICT",
          "Article changed",
          "Reload the article before changing its state.",
        );
      if (!reason.trim())
        throw mockProblem(
          422,
          "REASON_REQUIRED",
          "Reason required",
          "Explain the display-state change.",
        );
      target.display_state = state;
      target.reason = reason.trim();
      target.revision += 1;
      target.etag = etag("article", articleId, target.revision);
      return clone(target);
    },
    async quality(): Promise<QualityReport> {
      guard();
      return {
        simulated: true,
        scope: "global",
        batch_id: null,
        quality_version: "mock-quality-2026-10",
        generated_at: NOW,
        before_count: 22,
        after_count: 9,
        duplicate_count: 10,
        rejected_count: 3,
        missing_dates: 2,
        missing_topics: 1,
        topic_distribution: [
          { key: "science", label: "Science", count: 3 },
          { key: "cities", label: "Cities", count: 2 },
          { key: "culture", label: "Culture", count: 2 },
          { key: "technology", label: "Technology", count: 1 },
          { key: "climate", label: "Climate", count: 1 },
        ],
        source_distribution: [
          { key: "northfield", label: "Northfield Review", count: 4 },
          { key: "atlas", label: "Atlas Notebook", count: 3 },
          { key: "civic", label: "Civic Wire", count: 2 },
        ],
      };
    },
    async algorithmConfigs() {
      guard();
      return clone(algorithms);
    },
    async createAlgorithm(algorithm, parameters) {
      guard();
      if (!Object.keys(parameters).length)
        throw mockProblem(
          422,
          "INVALID_PARAMETERS",
          "Invalid parameters",
          "Provide at least one supported parameter.",
        );
      const created: AlgorithmConfig = {
        id: id(CONFIG_PREFIX, 100 + algorithms.length),
        algorithm,
        schema_version: "algorithm-v1",
        parameters: clone(parameters),
        config_hash: `mock-${algorithm}-${algorithms.length + 1}`,
        code_version: "mock-build-1",
        created_at: NOW,
        status: "draft",
      };
      algorithms.push(created);
      return clone(created);
    },
    async runtimeConfig() {
      guard();
      return clone(runtime);
    },
    async featureModels() {
      guard();
      return clone(featureModels);
    },
    async createFeatureModel(maxFeatures, activate) {
      guard();
      const created: FeatureModel = {
        id: id(CONFIG_PREFIX, 200 + featureModels.length),
        status: "ready",
        document_count: 6,
        vocabulary_size: Math.min(maxFeatures, 128),
        feature_hash: `mock-feature-${featureModels.length + 1}`,
        parameters: { vectorizer: "tfidf-en-v1", max_features: maxFeatures },
        created_at: NOW,
        active: activate,
      };
      if (activate) {
        featureModels.forEach((item) => (item.active = false));
        runtime = {
          ...runtime,
          feature_model_id: created.id,
          feature_model_version: created.feature_hash,
          revision: runtime.revision + 1,
          etag: etag("runtime", "config", runtime.revision + 1),
        };
      }
      featureModels.push(created);
      return clone(created);
    },
    async updateRuntimeConfig(patch, currentEtag) {
      guard();
      if (runtime.etag !== currentEtag) {
        throw mockProblem(
          412,
          "RUNTIME_VERSION_CONFLICT",
          "Runtime configuration changed",
          "Reload before switching algorithm versions.",
        );
      }
      for (const algorithmId of [
        patch.recommendations_algorithm_id,
        patch.world_algorithm_id,
      ].filter(Boolean)) {
        const config = algorithms.find((item) => item.id === algorithmId);
        if (!config || config.status === "draft") {
          throw mockProblem(
            409,
            "ALGORITHM_NOT_READY",
            "Algorithm version not ready",
            "Only a ready or active version can be selected.",
          );
        }
      }
      runtime = {
        ...runtime,
        ...patch,
        revision: runtime.revision + 1,
        etag: etag("runtime", "config", runtime.revision + 1),
      };
      if (patch.recommendations_algorithm_id) {
        for (const config of algorithms) {
          if (config.id === patch.recommendations_algorithm_id)
            config.status = "active";
          else if (config.status === "active") config.status = "ready";
        }
      }
      return clone(runtime);
    },
    async curations() {
      guard();
      return clone(curations);
    },
    async createCuration(articleId, position, validUntil) {
      guard();
      const article = articles.find((item) => item.article_id === articleId);
      if (!article)
        throw mockProblem(
          404,
          "ARTICLE_NOT_FOUND",
          "Article not found",
          "Select an available article.",
        );
      if (position < 1 || position > 20)
        throw mockProblem(
          422,
          "INVALID_POSITION",
          "Invalid position",
          "Choose a position from 1 to 20.",
        );
      curationSequence += 1;
      const created: Curation = {
        id: id(CURATION_PREFIX, curationSequence),
        article: cardOf(article),
        position,
        valid_from: NOW,
        valid_until: validUntil,
        state: "active",
        revision: 1,
        etag: etag("curation", id(CURATION_PREFIX, curationSequence), 1),
      };
      curations.push(created);
      return clone(created);
    },
    async withdrawCuration(curationId, currentEtag) {
      guard();
      const curation = curations.find((item) => item.id === curationId);
      if (!curation)
        throw mockProblem(
          404,
          "CURATION_NOT_FOUND",
          "Curation not found",
          "The curation is unavailable.",
        );
      if (curation.etag !== currentEtag)
        throw mockProblem(
          412,
          "CURATION_VERSION_CONFLICT",
          "Curation changed",
          "Reload before withdrawing.",
        );
      curation.state = "withdrawn";
      curation.revision += 1;
      curation.etag = etag("curation", curation.id, curation.revision);
      return clone(curation);
    },
    async datasets() {
      guard();
      return clone(datasets);
    },
    async importDataset(datasetId) {
      guard();
      const dataset = datasets.find((item) => item.id === datasetId);
      if (!dataset) {
        throw mockProblem(
          404,
          "DATASET_NOT_FOUND",
          "Dataset not found",
          "Choose a registered dataset.",
        );
      }
      if (dataset.status === "ready") {
        throw mockProblem(
          409,
          "DATASET_ALREADY_READY",
          "Dataset already ready",
          "This dataset version is already prepared.",
        );
      }
      dataset.status = "preparing";
      jobSequence += 1;
      const job: AdminJob = {
        job_id: id(JOB_PREFIX, jobSequence),
        kind: "feature_build",
        state: "queued",
        progress: 0,
        error_code: null,
        retryable: false,
        created_at: NOW,
        updated_at: NOW,
      };
      jobs.unshift(job);
      return clone(job);
    },
    async experiments() {
      guard();
      return clone(experiments);
    },
    async createExperiment(input: ExperimentRunInput) {
      guard();
      const dataset = datasets.find(
        (item) => item.id === input.dataset_version_id,
      );
      if (!dataset || dataset.status !== "ready") {
        throw mockProblem(
          422,
          "DATASET_NOT_READY",
          "Experiment not created",
          "Choose a ready dataset version.",
        );
      }
      experimentSequence += 1;
      const run: ExperimentRun = {
        id: id(EXPERIMENT_PREFIX, experimentSequence),
        dataset_version_id: input.dataset_version_id,
        protocol_id: input.protocol_id,
        protocol_hash:
          input.protocol_id === "click-ranking-v1"
            ? "protocol-a"
            : "protocol-b",
        algorithm: input.algorithm,
        parameters: clone(input.parameters),
        code_version: "mock-build-1",
        state: "queued",
        created_at: NOW,
      };
      experiments.push(run);
      return clone(run);
    },
    async metrics(runId) {
      guard();
      const run = experiments.find((item) => item.id === runId);
      if (!run)
        throw mockProblem(
          404,
          "EXPERIMENT_NOT_FOUND",
          "Experiment not found",
          "The experiment is unavailable.",
        );
      if (run.state !== "succeeded") {
        return [
          {
            name: "AUC",
            k: null,
            aggregation: "macro",
            value: null,
            valid_count: 0,
            skipped_count: 0,
            reason: "实验未成功，不能计算指标。",
          },
          {
            name: "nDCG",
            k: 5,
            aggregation: "macro",
            value: null,
            valid_count: 0,
            skipped_count: 0,
            reason: "实验未成功，不能计算指标。",
          },
        ];
      }
      if (run.id === id(EXPERIMENT_PREFIX, 3)) {
        return [
          {
            name: "AUC",
            k: null,
            aggregation: "macro",
            value: null,
            valid_count: 12,
            skipped_count: 50270,
            reason: "有效样本不足，不能计算稳定指标。",
          },
          {
            name: "nDCG",
            k: 5,
            aggregation: "macro",
            value: null,
            valid_count: 12,
            skipped_count: 50270,
            reason: "有效样本不足。",
          },
        ];
      }
      return [
        {
          name: "AUC",
          k: null,
          aggregation: "macro",
          value: 0.61,
          valid_count: 2100,
          skipped_count: 48,
          reason: null,
        },
        {
          name: "nDCG",
          k: 5,
          aggregation: "macro",
          value: 0.34,
          valid_count: 2100,
          skipped_count: 48,
          reason: null,
        },
        {
          name: "Coverage",
          k: null,
          aggregation: "catalog",
          value: 0.72,
          valid_count: 2100,
          skipped_count: 48,
          reason: null,
        },
        {
          name: "Latency",
          k: null,
          aggregation: "p95_ms",
          value: 18.4,
          valid_count: 2148,
          skipped_count: 0,
          reason: null,
        },
      ];
    },
    async cases(runId) {
      guard();
      return [
        {
          id: `case-${runId.slice(-4)}-1`,
          run_id: runId,
          case_type: "boundary",
          sample_key: "mock-sample-001",
          description: "缺失发布日期，按明确缺失处理，不填充抓取时间。",
        },
        {
          id: `case-${runId.slice(-4)}-2`,
          run_id: runId,
          case_type: "failure",
          sample_key: "mock-sample-002",
          description: "候选不足，指标与失败样例均标为模拟。",
        },
      ];
    },
    async compare(runIds) {
      guard();
      if (runIds.length < 2)
        throw mockProblem(
          422,
          "COMPARISON_REQUIRES_TWO",
          "Comparison unavailable",
          "Choose at least two experiment runs.",
        );
      const selected = runIds.map((runId) =>
        experiments.find((item) => item.id === runId),
      );
      if (selected.some((item) => !item))
        throw mockProblem(
          404,
          "EXPERIMENT_NOT_FOUND",
          "Experiment not found",
          "One run is unavailable.",
        );
      const comparable =
        selected.every(
          (item) =>
            item!.dataset_version_id === selected[0]!.dataset_version_id,
        ) &&
        selected.every(
          (item) => item!.protocol_hash === selected[0]!.protocol_hash,
        );
      return {
        run_ids: clone(runIds),
        comparable,
        reason: comparable
          ? null
          : "数据集版本或协议口径不同，不能直接比较排名。",
        metrics: comparable
          ? [
              { name: "AUC", values: [0.61, 0.58] },
              { name: "nDCG@5", values: [0.34, 0.31] },
            ]
          : [],
      };
    },
    async jobs() {
      guard();
      return clone(jobs);
    },
    async retryJob(jobId) {
      guard();
      const job = jobs.find((item) => item.job_id === jobId);
      if (!job)
        throw mockProblem(
          404,
          "JOB_NOT_FOUND",
          "Job not found",
          "The task is unavailable.",
        );
      if (!job.retryable)
        throw mockProblem(
          409,
          "JOB_NOT_RETRYABLE",
          "Retry unavailable",
          "This state requires an explicit new request.",
        );
      jobSequence += 1;
      const retry: AdminJob = {
        ...job,
        job_id: id(JOB_PREFIX, jobSequence),
        state: "queued",
        progress: 0,
        error_code: null,
        retryable: false,
        created_at: NOW,
        updated_at: NOW,
      };
      jobs.unshift(retry);
      return clone(retry);
    },
    async cancelJob(jobId) {
      guard();
      const job = jobs.find((item) => item.job_id === jobId);
      if (!job) {
        throw mockProblem(
          404,
          "JOB_NOT_FOUND",
          "Job not found",
          "The task is unavailable.",
        );
      }
      if (!["queued", "running", "retry_wait"].includes(job.state)) {
        throw mockProblem(
          409,
          "JOB_NOT_CANCELLABLE",
          "Cancellation unavailable",
          "Only queued, running or retry-wait tasks can receive a cancellation request.",
        );
      }
      job.state = "cancel_requested";
      job.updated_at = NOW;
      return clone(job);
    },
    async accounts() {
      guard();
      return clone(accounts);
    },
    async createAccount(input: AdminAccountInput) {
      guard();
      if (!/^[a-z0-9-]{3,32}$/.test(input.username)) {
        throw mockProblem(
          422,
          "INVALID_USERNAME",
          "Invalid username",
          "Use 3-32 lowercase letters, numbers or hyphens.",
        );
      }
      if (accounts.some((item) => item.username === input.username)) {
        throw mockProblem(
          409,
          "USERNAME_EXISTS",
          "Username exists",
          "Choose a different username.",
        );
      }
      if (input.initial_password.length < 8) {
        throw mockProblem(
          422,
          "TEMPORARY_PASSWORD_TOO_SHORT",
          "Account not created",
          "Use a temporary password of at least 8 characters.",
        );
      }
      accountSequence += 1;
      const created = account(
        accountSequence,
        input.username,
        input.display_name.trim() || input.username,
        [input.role],
      );
      created.must_change_password = true;
      accounts.push(created);
      return clone(created);
    },
    async updateAccount(accountId, patch, currentEtag) {
      guard();
      const target = accounts.find((item) => item.id === accountId);
      if (!target)
        throw mockProblem(
          404,
          "USER_NOT_FOUND",
          "Account not found",
          "The account is unavailable.",
        );
      if (target.etag !== currentEtag)
        throw mockProblem(
          412,
          "USER_VERSION_CONFLICT",
          "Account changed",
          "Reload before saving.",
        );
      const removesAdmin =
        (patch.roles && !patch.roles.includes("admin")) ||
        patch.status === "disabled";
      if (removesAdmin && target.roles.includes("admin")) {
        const activeAdmins = accounts.filter(
          (item) => item.status === "active" && item.roles.includes("admin"),
        );
        if (activeAdmins.length === 1)
          throw mockProblem(
            409,
            "LAST_ADMIN",
            "Account not changed",
            "Keep at least one active administrator.",
          );
      }
      if (patch.roles) target.roles = [...new Set(patch.roles)];
      if (patch.status) target.status = patch.status;
      target.revision += 1;
      target.etag = etag("account", target.id, target.revision);
      return clone(target);
    },
    async resetPassword(accountId, _newPassword: string) {
      guard();
      const target = accounts.find((item) => item.id === accountId);
      if (!target)
        throw mockProblem(
          404,
          "USER_NOT_FOUND",
          "Account not found",
          "The account is unavailable.",
        );
      target.must_change_password = true;
      target.revision += 1;
      target.etag = etag("account", target.id, target.revision);
      return { message: "临时密码只在模拟操作中更新，不在界面回显。" };
    },
    async cleanupPreview(scope) {
      guard();
      previewSequence += 1;
      return {
        preview_id: id(PREVIEW_PREFIX, previewSequence),
        scope,
        affected_counts: {
          expired_results: 4,
          expired_inputs: 9,
          linked_conversations: 2,
        },
        retained_counts: { notes: 12, favorites: 8 },
        warnings: ["模拟预览；未执行任何删除。"],
        plan_digest: `mock-plan-${previewSequence}`,
        generated_at: NOW,
      };
    },
    async translationConfig() {
      guard();
      return clone(translationConfig);
    },
    async updateTranslationConfig(input: TranslationConfigInput, currentEtag) {
      guard();
      if ((currentEtag ?? translationConfig.etag) !== translationConfig.etag) {
        throw mockProblem(
          412,
          "REVISION_CONFLICT",
          "Translation config changed",
          "翻译配置已被另一个页面修改。",
        );
      }
      if (input.enabled && !input.api_key && !translationConfig.has_key) {
        throw mockProblem(
          422,
          "TRANSLATION_KEY_REQUIRED",
          "API key required",
          "首次启用翻译需要提供密钥。",
        );
      }
      translationConfig = {
        ...translationConfig,
        enabled: input.enabled,
        base_url: input.base_url,
        model: input.model,
        has_key: Boolean(input.api_key) || translationConfig.has_key,
        key_hint: input.api_key
          ? `…${input.api_key.slice(-4)}`
          : translationConfig.key_hint,
        revision: translationConfig.revision + 1,
        etag: `"translation_config-1-r${translationConfig.revision + 1}"`,
        updated_at: NOW,
      };
      return clone(translationConfig);
    },
    async auditEvents() {
      guard();
      const events: AuditEvent[] = [
        {
          id: "audit-1",
          actor: "admin",
          action: "source.failed",
          object_type: "source",
          summary: "虚构来源采集超时，未影响其他来源。",
          created_at: "2026-10-24T09:31:00Z",
        },
        {
          id: "audit-2",
          actor: "admin",
          action: "article.withdrawn",
          object_type: "article",
          summary: "固定撤下样例，个人笔记保留。",
          created_at: "2026-10-23T14:20:00Z",
        },
        {
          id: "audit-3",
          actor: "admin",
          action: "account.created",
          object_type: "user",
          summary: "创建模拟阅读账号，要求首次修改密码。",
          created_at: "2026-10-22T10:00:00Z",
        },
      ];
      return clone(events);
    },
  };
}

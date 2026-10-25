import type { ISODateTime, UUID } from "./common";
import type { ArticleCard } from "./article";
import type { AccountStatus, Role } from "./account";

export interface IngestBatch {
  id: UUID;
  job_id: UUID;
  source_id: UUID;
  source_name: string;
  state:
    "queued" | "running" | "succeeded" | "failed" | "cancelled" | "uncertain";
  processed_count: number;
  inserted_count: number;
  duplicate_count: number;
  rejected_count: number;
  started_at: ISODateTime | null;
  finished_at: ISODateTime | null;
  error_code: string | null;
}

export interface AdminOverview {
  /** 模拟层返回 true；真实后端返回 false，页面据此区分数据来源。 */
  simulated: boolean;
  generated_at: ISODateTime;
  source_count: number;
  active_source_count: number;
  article_count: number;
  recent_processed_count: number;
  failed_jobs: number;
  recent_batches: IngestBatch[];
}

export interface AdminSource {
  id: UUID;
  name: string;
  feed_url: string;
  enabled: boolean;
  default_topic?: string | null;
  schedule: string;
  rights_policy:
    "metadata_only" | "summary_allowed" | "full_text_allowed" | "unverified";
  revision: number;
  etag: string;
  last_job_id: UUID | null;
  last_job_state: AdminJobState | null;
  last_checked_at: ISODateTime | null;
}

export interface TranslationConfig {
  enabled: boolean;
  base_url: string;
  model: string;
  has_key: boolean;
  key_hint: string | null;
  revision: number;
  etag: string;
  updated_at: string | null;
}

export interface TranslationConfigInput {
  enabled: boolean;
  base_url: string;
  model: string;
  api_key?: string;
}

export interface AdminSourceInput {
  name: string;
  feed_url: string;
  default_topic?: string | null;
  schedule: string;
  rights_policy: AdminSource["rights_policy"];
}

export type AdminSourceUpdateInput = Partial<AdminSourceInput>;

export interface AdminArticleOrigin {
  source_id: UUID;
  source_name: string;
  url: string | null;
  relationship: "independent_report" | "syndicated" | "unknown" | "unverified";
}

export interface AdminArticle {
  article: ArticleCard;
  display_state: "active" | "withdrawn";
  reason: string | null;
  revision: number;
  etag: string;
  origin_count: number;
}

export interface QualityCount {
  key: string;
  label: string;
  count: number;
}

export interface QualityReport {
  /** 模拟层返回 true；真实后端返回 false。 */
  simulated: boolean;
  scope: "global" | "batch";
  batch_id: UUID | null;
  quality_version: string;
  generated_at: ISODateTime;
  before_count: number;
  after_count: number;
  duplicate_count: number;
  rejected_count: number;
  missing_dates: number;
  missing_topics: number;
  topic_distribution: QualityCount[];
  source_distribution: QualityCount[];
}

export interface AlgorithmConfig {
  id: UUID;
  algorithm: "rule_based" | "content_based" | "hybrid";
  schema_version: string;
  parameters: Record<string, unknown>;
  config_hash: string;
  code_version: string;
  created_at: ISODateTime;
  status: "draft" | "ready" | "active";
}

export interface FeatureModel {
  id: UUID;
  status: "pending" | "ready" | "failed";
  document_count: number;
  vocabulary_size: number;
  feature_hash: string;
  parameters: Record<string, unknown>;
  created_at: ISODateTime;
  active: boolean;
}

export interface RuntimeConfig {
  recommendations_algorithm_id: UUID;
  world_algorithm_id: UUID;
  feature_model_id: UUID | null;
  feature_model_version: string;
  revision: number;
  etag: string;
}

export interface Curation {
  id: UUID;
  article: ArticleCard;
  position: number;
  valid_from: ISODateTime;
  valid_until: ISODateTime | null;
  state: "active" | "withdrawn" | "expired";
  revision: number;
  etag: string;
}

export interface DatasetVersion {
  id: UUID;
  dataset_name: string;
  manifest_hash: string;
  split_description: string;
  sample_count: number;
  quality_summary: string;
  status: "not_ready" | "preparing" | "ready" | "failed";
}

export interface ExperimentRunInput {
  dataset_version_id: UUID;
  protocol_id: string;
  algorithm: AlgorithmConfig["algorithm"];
  parameters: Record<string, number | string | boolean>;
}

export interface ExperimentRun {
  id: UUID;
  dataset_version_id: UUID;
  protocol_id: string;
  protocol_hash: string;
  algorithm: AlgorithmConfig["algorithm"];
  parameters: Record<string, number | string | boolean>;
  code_version: string;
  state:
    "queued" | "running" | "succeeded" | "failed" | "cancelled" | "uncertain";
  created_at: ISODateTime;
}

export interface ExperimentMetric {
  name: string;
  k: number | null;
  aggregation: string;
  value: number | null;
  valid_count: number;
  skipped_count: number;
  reason: string | null;
}

export interface ExperimentCase {
  id: UUID;
  run_id: UUID;
  case_type: "failure" | "boundary";
  sample_key: string;
  description: string;
}

export interface ExperimentComparison {
  run_ids: UUID[];
  comparable: boolean;
  reason: string | null;
  metrics: { name: string; values: (number | null)[] }[];
}

export type AdminJobState =
  | "queued"
  | "running"
  | "retry_wait"
  | "succeeded"
  | "failed"
  | "cancel_requested"
  | "cancelled"
  | "uncertain";

export interface AdminJob {
  job_id: UUID;
  kind:
    | "ingest"
    | "feature_build"
    | "experiment"
    | "world_refresh"
    | "ai_validation";
  state: AdminJobState;
  progress: number | null;
  error_code: string | null;
  retryable: boolean;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface AdminAccount {
  id: UUID;
  username: string;
  display_name: string;
  roles: Role[];
  status: AccountStatus;
  must_change_password: boolean;
  revision: number;
  etag: string;
}

export interface AdminAccountInput {
  username: string;
  display_name: string;
  role: Role;
  initial_password: string;
}

export interface CleanupPreview {
  preview_id: UUID;
  scope:
    | "expired_ai_results"
    | "old_snapshots"
    | "stale_temp_files"
    | "failed_experiment_artifacts";
  affected_counts: Record<string, number>;
  retained_counts: Record<string, number>;
  warnings: string[];
  plan_digest: string;
  generated_at: ISODateTime;
}

export interface AuditEvent {
  id: UUID;
  actor: string;
  action: string;
  object_type: string;
  summary: string;
  created_at: ISODateTime;
}

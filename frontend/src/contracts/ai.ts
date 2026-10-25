import type { ISODateTime, UUID, Warning } from "./common";

export type AIScenario =
  | "normal"
  | "queued"
  | "running"
  | "failed"
  | "uncertain"
  | "evidence_unavailable"
  | "insufficient_input";

export interface ModelProtocol {
  id: string;
  name: string;
  description: string;
}

export type ModelValidationStatus =
  "unvalidated" | "validating" | "succeeded" | "failed" | "unknown";

export interface ModelConfig {
  id: UUID;
  protocol: string;
  base_url: string;
  model_name: string;
  revision: number;
  has_secret: boolean;
  secret_hint: string | null;
  validation_revision: number | null;
  validation_status: ModelValidationStatus;
  validation_error?: string | null;
  etag: string;
}

export interface ModelConfigInput {
  protocol: string;
  base_url: string;
  model_name: string;
  api_key?: string;
  acknowledge_possible_usage: boolean;
}

export interface AIInputSummary {
  input_id: UUID;
  scope: "full" | "partial" | "summary";
  evidence_availability: "retained" | "unavailable" | "expired";
  truncated: boolean;
  warnings: Warning[];
}

export interface Citation {
  segment_key: string;
  quote: string;
  start: number;
  end: number;
  validation_status: "text_match" | "unresolved";
}

export type AIClaimType =
  | "article_statement"
  | "author_opinion"
  | "model_explanation"
  | "model_inference";

export interface AIClaim {
  claim_id: string;
  type: AIClaimType;
  text: string;
  citations: Citation[];
}

export interface TermCard {
  term: string;
  plain_explanation: string;
  example: string | null;
  basis_type: "article_derived" | "model_knowledge_unverified";
  citations: Citation[];
  uncertainty: string | null;
}

export interface AnswerBlock {
  type: "article_statement" | "explanation" | "model_inference";
  text: string;
  citations: Citation[];
}

export interface AIUsage {
  input_tokens: number | null;
  output_tokens: number | null;
  source: "provider" | "unavailable";
}

export type AIRunState =
  "queued" | "running" | "succeeded" | "failed" | "cancelled" | "uncertain";

export type AIAvailability =
  "pending" | "available" | "expired" | "deleted" | "unavailable";

export interface AIRun {
  run_id: UUID;
  article_id: UUID;
  article_version_id: UUID;
  operation: "article_explanation" | "article_followup";
  state: AIRunState;
  machine_generated: boolean;
  output_language: string;
  input: AIInputSummary;
  claims: AIClaim[];
  terms: TermCard[];
  answer_blocks: AnswerBlock[];
  usage: AIUsage;
  quality_status:
    | "pending"
    | "completed"
    | "completed_with_warnings"
    | "insufficient_input"
    | "failed"
    | "expired";
  retention_until: ISODateTime | null;
  availability: AIAvailability;
  reused?: boolean;
}

export interface Conversation {
  id: UUID;
  article_id: UUID;
  article_version_id: UUID;
  root_run_id: UUID;
  revision: number;
  retention_until: ISODateTime;
  availability: "available" | "expired" | "deleted";
  can_ask: boolean;
  etag: string;
}

export interface ConversationTurn {
  id: UUID;
  seq: number;
  question: string | null;
  run: AIRun | null;
  retry_of_turn_id: UUID | null;
  created_at: ISODateTime;
}

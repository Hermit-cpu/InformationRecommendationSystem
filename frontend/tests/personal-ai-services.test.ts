import { describe, expect, it } from "vitest";
import { createMockServices } from "../src/services/mock/services";
import {
  MOCK_MODEL_KEY,
  READER_DEMO_PASS,
} from "../src/services/demo-accounts";

const ARTICLE = "10000000-0000-4000-8000-000000000001";
const ARTICLE_TWO = "10000000-0000-4000-8000-000000000002";

async function asReaderA() {
  const services = createMockServices();
  await services.auth.login({
    username: "reader-a",
    password: READER_DEMO_PASS,
  });
  return services;
}

describe("account and personal library mock services", () => {
  it("rejects invalid demo credentials without revealing which field failed", async () => {
    const services = createMockServices();
    await expect(
      services.auth.login({ username: "reader-a", password: "wrong" }),
    ).rejects.toMatchObject({
      status: 401,
      code: "INVALID_CREDENTIALS",
    });
    expect((await services.auth.session()).authenticated).toBe(false);
  });

  it("keeps favorites, groups and notes isolated between users", async () => {
    const services = createMockServices();
    const readerA = await services.auth.login({
      username: "reader-a",
      password: READER_DEMO_PASS,
    });
    expect(readerA.user?.username).toBe("reader-a");
    const favorite = await services.library.addFavorite(ARTICLE);
    expect(favorite.article.viewer_state.is_favorited).toBe(true);
    await services.library.saveNote(ARTICLE_TWO, "Reader A private note", null);

    await services.auth.logout();
    await services.auth.login({
      username: "reader-b",
      password: READER_DEMO_PASS,
    });
    const readerBFavorites = await services.library.listFavorites({});
    const readerBNote = await services.library.getNote(ARTICLE_TWO);
    expect(readerBFavorites.items).toHaveLength(0);
    expect(readerBNote).toBeNull();
  });

  it("stores one favorite in multiple groups and preserves it when a group is deleted", async () => {
    const services = await asReaderA();
    const groups = await services.library.listGroups();
    const [first, second] = groups;
    let favorite = await services.library.addFavorite(ARTICLE);
    favorite = await services.library.setFavoriteGroups(
      ARTICLE,
      [first.id, second.id],
      favorite.etag,
    );
    expect(favorite.group_ids).toEqual(
      expect.arrayContaining([first.id, second.id]),
    );

    const deleted = await services.library.deleteGroup(second.id, second.etag);
    expect(deleted.removed_relations).toBeGreaterThan(0);
    favorite = (
      await services.library.listFavorites({ q: "Fictional" })
    ).items.find((item) => item.article.article_id === ARTICLE)!;
    expect(favorite.group_ids).toEqual([first.id]);
    expect((await services.library.getNote(ARTICLE))?.status).toBe("active");
  });

  it("rejects a stale note revision and keeps the stored body", async () => {
    const services = await asReaderA();
    const note = await services.library.saveNote(
      ARTICLE_TWO,
      "First version",
      null,
    );
    await services.library.saveNote(ARTICLE_TWO, "Newer version", note.etag);
    await expect(
      services.library.saveNote(ARTICLE_TWO, "Stale overwrite", note.etag),
    ).rejects.toMatchObject({
      status: 412,
      code: "NOTE_VERSION_CONFLICT",
    });
    expect((await services.library.getNote(ARTICLE_TWO))?.body).toBe(
      "Newer version",
    );
  });

  it("keeps feedback and read state independent", async () => {
    const services = await asReaderA();
    const state = await services.preferences.setFeedback(ARTICLE);
    expect(state.viewer_state.is_disliked).toBe(true);
    await services.preferences.markUnread(ARTICLE);
    expect(
      (await services.library.getArticleState(ARTICLE)).viewer_state
        .is_disliked,
    ).toBe(true);
    await services.preferences.removeFeedback(ARTICLE);
    const restored = await services.library.getArticleState(ARTICLE);
    expect(restored.viewer_state.is_disliked).toBe(false);
  });
});

describe("AI mock services", () => {
  it("requires an explicit model configuration before generation", async () => {
    const services = createMockServices();
    await services.auth.login({
      username: "reader-b",
      password: READER_DEMO_PASS,
    });
    const detail = await services.reading.detail(ARTICLE);
    await expect(
      services.ai.generateExplanation(
        ARTICLE,
        detail.article_version_id,
        "reuse_or_create",
      ),
    ).rejects.toMatchObject({ status: 409, code: "MODEL_CONFIG_REQUIRED" });
  });

  it("returns an existing explanation without generating and supports a conversation", async () => {
    const services = await asReaderA();
    const detail = await services.reading.detail(ARTICLE);
    const first = await services.ai.generateExplanation(
      ARTICLE,
      detail.article_version_id,
      "reuse_or_create",
    );
    expect(first.state).toBe("succeeded");
    expect(first.machine_generated).toBe(true);
    expect(first.claims.length).toBeGreaterThan(0);
    expect(first.terms.length).toBeGreaterThan(0);
    expect(first.availability).toBe("available");

    const reused = await services.ai.generateExplanation(
      ARTICLE,
      detail.article_version_id,
      "reuse_or_create",
    );
    expect(reused.run_id).toBe(first.run_id);
    expect(reused.reused).toBe(true);

    const conversation = await services.ai.createConversation(first.run_id);
    const turn = await services.ai.ask(
      conversation.id,
      "What does the study measure?",
      conversation.etag,
    );
    expect(turn.seq).toBe(1);
    expect(turn.run?.state).toBe("succeeded");
    expect(turn.run?.answer_blocks.length).toBeGreaterThan(0);
    expect((await services.ai.listTurns(conversation.id))[0].id).toBe(turn.id);
  });

  it("exposes deterministic pending, failed, uncertain and evidence scenarios", async () => {
    const services = await asReaderA();
    const demo = services.demo!;
    const detail = await services.reading.detail(ARTICLE);

    demo.setAIScenario("queued");
    const queued = await services.ai.generateExplanation(
      ARTICLE,
      detail.article_version_id,
      "regenerate",
    );
    expect(queued.state).toBe("queued");
    expect(queued.availability).toBe("pending");
    expect(queued.claims).toEqual([]);

    demo.setAIScenario("failed");
    await expect(
      services.ai.generateExplanation(
        ARTICLE,
        detail.article_version_id,
        "regenerate",
      ),
    ).rejects.toMatchObject({ code: "AI_RUN_FAILED" });

    demo.setAIScenario("uncertain");
    await expect(
      services.ai.generateExplanation(
        ARTICLE,
        detail.article_version_id,
        "regenerate",
      ),
    ).rejects.toMatchObject({ code: "AI_RESULT_UNCERTAIN", retryable: false });

    demo.setAIScenario("evidence_unavailable");
    const unavailable = await services.ai.generateExplanation(
      ARTICLE,
      detail.article_version_id,
      "regenerate",
    );
    expect(unavailable.input.evidence_availability).toBe("unavailable");
    expect(
      unavailable.claims
        .flatMap((claim) => claim.citations)
        .every((citation) => citation.validation_status === "unresolved"),
    ).toBe(true);
  });

  it("reports a failed model validation without treating it as success", async () => {
    const services = await asReaderA();
    const current = await services.ai.getModelConfig();
    const saved = await services.ai.saveModelConfig(
      {
        protocol: "openai_chat_completions",
        base_url: "https://fail.example.invalid/v1",
        model_name: "fictional-demo-model",
        api_key: MOCK_MODEL_KEY,
        acknowledge_possible_usage: false,
      },
      current?.etag ?? null,
    );
    const validated = await services.ai.validateModelConfig(
      saved.data.revision,
    );
    expect(validated.data.validation_status).toBe("failed");
  });

  it("does not reuse an expired explanation", async () => {
    const services = await asReaderA();
    const expired = await services.ai.getArticleRun(
      "10000000-0000-4000-8000-000000000011",
      "20000000-0000-4000-8000-000000000011",
    );
    expect(expired?.state).toBe("succeeded");
    expect(expired?.availability).toBe("expired");
    expect(expired?.claims).toEqual([]);
  });
});

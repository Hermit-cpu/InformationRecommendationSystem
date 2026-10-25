import { mkdirSync, writeFileSync } from "node:fs";

const operations = [
  ["/auth/session", "get", "getSession", "auth", "读取当前会话", false, false],
  ["/auth/login", "post", "login", "auth", "登录", false, true],
  ["/auth/logout", "post", "logout", "auth", "退出当前会话", true, true],
  ["/me/password", "put", "changePassword", "auth", "修改密码并撤销旧会话", true, true],
  ["/topics", "get", "listTopics", "catalog", "读取主题词典", false, false],
  ["/sources", "get", "listSources", "catalog", "读取可展示来源", false, false],
  ["/articles", "get", "listArticles", "catalog", "搜索与筛选资讯", false, false],
  ["/articles/{article_id}", "get", "getArticle", "catalog", "读取文章详情", false, false],
  ["/articles/{article_id}/content-versions/{content_id}", "get", "getArticleContentVersion", "catalog", "读取受控正文版本", false, false],
  ["/articles/{article_id}/similar", "get", "listSimilarArticles", "catalog", "读取相似独立报道", false, false],
  ["/me/reading-events", "post", "recordReadingEvent", "reading", "提交详情打开事件", true, true],
  ["/me/articles/{article_id}/state", "get", "getArticlePersonalState", "reading", "读取个人文章状态", true, false],
  ["/me/articles/{article_id}/read-state", "put", "markArticleUnread", "reading", "标为未读", true, true],
  ["/me/history", "get", "listHistory", "reading", "读取阅读历史", true, false],
  ["/me/feedback", "get", "listFeedback", "preferences", "读取有效负反馈", true, false],
  ["/me/articles/{article_id}/feedback", "put", "setFeedback", "preferences", "设置不感兴趣", true, true],
  ["/me/articles/{article_id}/feedback", "delete", "removeFeedback", "preferences", "撤销不感兴趣", true, true],
  ["/me/interests", "get", "getInterests", "preferences", "读取兴趣设置", true, false],
  ["/me/interests", "put", "saveInterests", "preferences", "完整替换兴趣设置", true, true],
  ["/feeds/world", "get", "getWorldFeed", "feed", "读取公共要闻", false, false],
  ["/me/recommendation-snapshots", "post", "createRecommendationSnapshot", "feed", "创建推荐快照任务", true, true],
  ["/me/recommendation-snapshots/latest", "get", "getLatestRecommendationSnapshot", "feed", "读取最新个人推荐", true, false],
  ["/me/recommendation-snapshots/{snapshot_id}", "get", "getRecommendationSnapshot", "feed", "按快照翻页", true, false],
  ["/me/favorites", "get", "listFavorites", "library", "读取收藏", true, false],
  ["/me/favorite-groups", "get", "listFavoriteGroups", "library", "读取收藏分组", true, false],
  ["/me/favorite-groups", "post", "createFavoriteGroup", "library", "创建收藏分组", true, true],
  ["/me/favorite-groups/{group_id}", "patch", "updateFavoriteGroup", "library", "重命名收藏分组", true, true],
  ["/me/favorite-groups/{group_id}", "delete", "deleteFavoriteGroup", "library", "删除收藏分组", true, true],
  ["/me/articles/{article_id}/favorite", "put", "addFavorite", "library", "收藏文章", true, true],
  ["/me/articles/{article_id}/favorite", "delete", "removeFavorite", "library", "取消收藏", true, true],
  ["/me/articles/{article_id}/favorite/groups", "put", "setFavoriteGroups", "library", "原子替换收藏分组", true, true],
  ["/me/notes", "get", "listNotes", "library", "读取个人笔记", true, false],
  ["/me/articles/{article_id}/note", "get", "getNote", "library", "读取单篇笔记", true, false],
  ["/me/articles/{article_id}/note", "put", "saveNote", "library", "保存单篇笔记", true, true],
  ["/me/articles/{article_id}/note", "delete", "deleteNote", "library", "删除单篇笔记", true, true],
  ["/model-protocols", "get", "listModelProtocols", "ai", "读取协议清单", false, false],
  ["/me/model-config", "get", "getModelConfig", "ai", "读取个人模型配置", true, false],
  ["/me/model-config", "put", "saveModelConfig", "ai", "保存个人模型配置", true, true],
  ["/me/model-config", "delete", "deleteModelConfig", "ai", "删除个人模型配置", true, true],
  ["/me/model-config/validations", "post", "validateModelConfig", "ai", "提交模型配置校验任务", true, true],
  ["/me/ai-runs", "get", "listAIRuns", "ai", "查回个人AI结果", true, false],
  ["/me/ai-runs", "post", "createAIRun", "ai", "生成或复用文章解读", true, true],
  ["/me/ai-runs/{run_id}", "get", "getAIRun", "ai", "读取AI结果", true, false],
  ["/me/ai-runs/{run_id}", "delete", "deleteAIRun", "ai", "删除本人AI结果", true, true],
  ["/me/ai-runs/{run_id}/input", "get", "getAIRunInput", "ai", "读取AI实际输入片段", true, false],
  ["/me/ai-runs/{run_id}/cancellations", "post", "cancelAIRun", "ai", "提交AI任务取消意图", true, true],
  ["/me/article-conversations", "post", "createConversation", "ai", "创建文章对话", true, true],
  ["/me/article-conversations", "get", "findConversation", "ai", "查回文章对话", true, false],
  ["/me/article-conversations/{conversation_id}", "get", "getConversation", "ai", "读取文章对话", true, false],
  ["/me/article-conversations/{conversation_id}", "delete", "deleteConversation", "ai", "删除文章对话", true, true],
  ["/me/article-conversations/{conversation_id}/turns", "get", "listConversationTurns", "ai", "读取对话轮次", true, false],
  ["/me/article-conversations/{conversation_id}/turns", "post", "createConversationTurn", "ai", "提交追问", true, true],
  ["/me/jobs", "get", "listMyJobs", "jobs", "读取本人任务", true, false],
  ["/me/jobs/{job_id}", "get", "getMyJob", "jobs", "读取本人任务状态", true, false],
  ["/me/jobs/{job_id}/cancellations", "post", "cancelMyJob", "jobs", "提交本人任务取消意图", true, true],
  ["/me/jobs/{job_id}/retries", "post", "retryMyJob", "jobs", "重试本人任务", true, true],
  ["/admin/overview", "get", "getAdminOverview", "admin", "管理总览", true, false],
  ["/admin/sources", "get", "listAdminSources", "admin", "读取来源配置", true, false],
  ["/admin/sources", "post", "createAdminSource", "admin", "创建来源配置", true, true],
  ["/admin/sources/{source_id}", "patch", "updateAdminSource", "admin", "修改来源配置", true, true],
  ["/admin/sources/{source_id}/ingest-jobs", "post", "createIngestJob", "admin", "提交采集任务", true, true],
  ["/admin/ingest-batches", "get", "listIngestBatches", "admin", "读取采集批次", true, false],
  ["/admin/data-quality", "get", "getDataQuality", "admin", "读取质量统计", true, false],
  ["/admin/articles", "get", "listAdminArticles", "admin", "管理资讯查询", true, false],
  ["/admin/articles/{article_id}/origins", "get", "listArticleOrigins", "admin", "读取资讯出处", true, false],
  ["/admin/articles/{article_id}/display-state", "patch", "updateArticleDisplayState", "admin", "撤下或恢复资讯", true, true],
  ["/admin/algorithm-configs", "get", "listAlgorithmConfigs", "admin", "读取算法版本", true, false],
  ["/admin/algorithm-configs", "post", "createAlgorithmConfig", "admin", "创建算法参数版本", true, true],
  ["/admin/runtime-config", "get", "getRuntimeConfig", "admin", "读取运行时策略", true, false],
  ["/admin/runtime-config", "patch", "updateRuntimeConfig", "admin", "切换运行时策略版本", true, true],
  ["/admin/feature-models", "get", "listFeatureModels", "admin", "读取TF-IDF特征模型版本", true, false],
  ["/admin/feature-models", "post", "createFeatureModel", "admin", "构建并可选启用特征模型", true, true],
  ["/admin/curations", "get", "listCurations", "admin", "读取要闻精选", true, false],
  ["/admin/curations", "post", "createCuration", "admin", "创建要闻精选", true, true],
  ["/admin/curations/{curation_id}", "patch", "updateCuration", "admin", "修改或撤回精选", true, true],
  ["/admin/datasets/{dataset_id}/import-jobs", "post", "createDatasetImportJob", "admin", "提交数据集导入任务", true, true],
  ["/admin/dataset-versions", "get", "listDatasetVersions", "admin", "读取数据版本", true, false],
  ["/admin/experiment-runs", "get", "listExperimentRuns", "admin", "读取实验运行", true, false],
  ["/admin/experiment-runs", "post", "createExperimentRun", "admin", "创建实验运行", true, true],
  ["/admin/experiment-runs/{run_id}/metrics", "get", "listExperimentMetrics", "admin", "读取实验指标", true, false],
  ["/admin/experiment-runs/{run_id}/cases", "get", "listExperimentCases", "admin", "读取失败与边界样例", true, false],
  ["/admin/experiment-comparisons", "get", "compareExperimentRuns", "admin", "比较同口径实验", true, false],
  ["/admin/jobs", "get", "listAdminJobs", "admin", "读取系统任务", true, false],
  ["/admin/jobs/{job_id}", "get", "getAdminJob", "admin", "读取系统任务详情与尝试", true, false],
  ["/admin/jobs/{job_id}/cancellations", "post", "cancelAdminJob", "admin", "请求取消系统任务", true, true],
  ["/admin/jobs/{job_id}/retries", "post", "retryAdminJob", "admin", "重试系统任务", true, true],
  ["/admin/users", "get", "listAdminUsers", "admin", "读取账号", true, false],
  ["/admin/users", "post", "createAdminUser", "admin", "创建账号与临时密码", true, true],
  ["/admin/users/{user_id}", "patch", "updateAdminUser", "admin", "修改账号角色或状态", true, true],
  ["/admin/users/{user_id}/password-resets", "post", "resetAdminUserPassword", "admin", "重置临时密码", true, true],
  ["/admin/translation-config", "get", "getTranslationConfig", "admin", "读取翻译配置", true, false],
  ["/admin/translation-config", "put", "saveTranslationConfig", "admin", "保存翻译配置", true, true],
  ["/admin/audit-events", "get", "listAuditEvents", "admin", "读取脱敏审计", true, false],
  ["/admin/cleanup-previews", "post", "createCleanupPreview", "admin", "创建清理影响预览", true, true],
];

const errorResponse = (description) => ({
  description,
  content: {
    "application/problem+json": {
      schema: { $ref: "#/components/schemas/Problem" },
    },
  },
});

const publicOperations = new Set([
  "getSession",
  "login",
  "listTopics",
  "listSources",
  "listArticles",
  "getArticle",
  "listSimilarArticles",
  "getWorldFeed",
  "listModelProtocols",
]);
const paths = {};
const operationIds = new Set();
for (const [path, method, operationId, tag, summary, _admin, mutating] of operations) {
  if (operationIds.has(operationId)) throw new Error(`duplicate ${operationId}`);
  operationIds.add(operationId);
  const parameters = [...path.matchAll(/\{([^}]+)\}/g)].map((match) => ({
    name: match[1],
    in: "path",
    required: true,
    schema: { type: "string" },
  }));
  if (mutating) {
    parameters.push({
      name: "Idempotency-Key",
      in: "header",
      required: false,
      schema: { type: "string", format: "uuid" },
    });
  }
  paths[path] ||= {};
  paths[path][method] = {
    operationId,
    tags: [tag],
    summary,
    ...(parameters.length ? { parameters } : {}),
    security: publicOperations.has(operationId) ? [] : [{ cookieAuth: [] }],
    responses: {
      "200": { description: "Successful response" },
      "202": {
        description: "Accepted asynchronous task",
        content: {
          "application/json": {
            schema: { $ref: "#/components/schemas/TaskRef" },
          },
        },
      },
      "400": errorResponse("Invalid request"),
      "401": errorResponse("Authentication required"),
      "403": errorResponse("Permission denied"),
      "404": errorResponse("Resource not available"),
      "409": errorResponse("State conflict"),
      "410": errorResponse("Snapshot or evidence expired"),
      "412": errorResponse("Version precondition failed"),
      "422": errorResponse("Validation failed"),
      "429": errorResponse("Rate limited"),
      "503": errorResponse("Temporarily unavailable"),
    },
  };
}

const schema = {
  openapi: "3.1.0",
  info: {
    title: "THE READER API",
    version: "0.1.0",
    description:
      "Frontend-consumed integration contract. Paths do not prove a live backend, database or model integration.",
  },
  servers: [{ url: "/api/v1", description: "Same-origin API base" }],
  tags: ["auth", "catalog", "reading", "preferences", "feed", "library", "ai", "jobs", "admin"].map(
    (name) => ({ name }),
  ),
  security: [{ cookieAuth: [] }],
  paths,
  components: {
    securitySchemes: {
      cookieAuth: { type: "apiKey", in: "cookie", name: "session" },
    },
    schemas: {
      Problem: {
        type: "object",
        required: ["type", "title", "status", "code", "detail", "request_id", "retryable"],
        properties: {
          type: { type: "string" },
          title: { type: "string" },
          status: { type: "integer" },
          code: { type: "string" },
          detail: { type: "string" },
          request_id: { type: "string" },
          retryable: { type: "boolean" },
          retry_after: { type: ["integer", "string", "null"] },
        },
        additionalProperties: true,
      },
      TaskRef: {
        type: "object",
        required: ["job_id", "state"],
        properties: {
          job_id: { type: "string", format: "uuid" },
          state: { type: "string" },
          result_ref: {
            type: ["object", "null"],
            additionalProperties: true,
          },
        },
        additionalProperties: true,
      },
      Session: { type: "object", additionalProperties: true },
      ArticleCard: { type: "object", additionalProperties: true },
      ArticleDetail: { type: "object", additionalProperties: true },
      FeedSnapshot: { type: "object", additionalProperties: true },
      Favorite: { type: "object", additionalProperties: true },
      Note: { type: "object", additionalProperties: true },
      Interests: { type: "object", additionalProperties: true },
      ModelConfig: { type: "object", additionalProperties: true },
      AIRun: { type: "object", additionalProperties: true },
      ConversationTurn: { type: "object", additionalProperties: true },
      AdminJob: { type: "object", additionalProperties: true },
      AdminSource: { type: "object", additionalProperties: true },
      AdminArticle: { type: "object", additionalProperties: true },
      ExperimentRun: { type: "object", additionalProperties: true },
      RuntimeConfig: { type: "object", additionalProperties: true },
      CleanupPreview: { type: "object", additionalProperties: true },
    },
  },
};

mkdirSync("docs/api", { recursive: true });
writeFileSync(
  "docs/api/openapi.json",
  `${JSON.stringify(schema, null, 2)}\n`,
  "utf8",
);
console.log(`wrote docs/api/openapi.json: ${operations.length} operations`);

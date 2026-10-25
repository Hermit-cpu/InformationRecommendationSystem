# 阶段6 真实模型最小联调记录

日期：2026年10月25日。用途：T06.7 最小真实解读与连续追问验证。数据来自本机真实后端、真实 PostgreSQL、真实 DeepSeek API；不是模拟响应。

## 配置

- 协议：OpenAI 兼容 Chat Completions
- Base URL：`https://api.deepseek.com/v1`
- 模型：`deepseek-flash`
- 配置 revision：2
- 显式校验：成功
- 密钥未写入本文、日志或 Git；只保存加密密文

首次校验失败的原因：用户填写的 `DeepSeek-V4.1-Flash-1017` 不在供应商 `/models` 列表。供应商实际列出 `deepseek-flash`、`deepseek-v4-pro`；改为 `deepseek-flash` 后校验成功。

## 解读

- 文章：`Almost 1,000 arrested as clashes follow another day of mass protests across France`
- 运行：`18adc765-5878-455e-93d5-30e9ffec3095`
- 输入范围：summary（当前来源为摘要许可）
- 状态：succeeded；quality_status：completed
- 用量：input_tokens 260，output_tokens 1665，source provider
- 结果：claims 3、terms 3
- 引用：抽查 claim 引文均为 `text_match`，包括 `Hundreds of thousands took part in demon…` 和 `with protests also taking place in other…`

## 连续追问

- 根解读：上述 run
- 问题：`这篇文章的核心事实是什么？请只依据本文材料回答。`
- 追问运行：`54eafbdf-8d6c-47b7-b99b-20aa0af62257`
- 状态：succeeded；quality_status：completed
- 用量：input_tokens 750，output_tokens 688，source provider
- 回答块：1；引文均 `text_match`
- 到期：`2027-01-23T05:03:22Z`，与根解读共用，不因追问续期

## 本次修复

- 校验配置会先保存当前表单修改，避免“页面显示正确但数据库仍是旧模型”的假失败。
- 校验失败响应附带脱敏的 `validation_error`，页面可显示具体 provider 错误类别。
- 真实模式残留的“演示密钥”文案改为 API Key。
- 供应商模型列表只用于诊断，不硬编码到业务代码；模型名仍由用户配置。

## 边界

- 这是一次单篇、摘要范围的最小联调，不代表所有文章、全文来源或所有 OpenAI 兼容服务都通过。
- 未验证长文本、图片/视频理解、外部联网、工具调用或模型横向对比。
- 未把私人笔记、AI 历史回答或密钥发送给模型。
- 中文输出为模型生成，引用核对只证明引文出现在实际输入片段，不证明事实真实性。

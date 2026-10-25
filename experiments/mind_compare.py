"""MINDsmall 三方法首轮离线对比。

用法：
    backend/.venv/Scripts/python experiments/mind_compare.py \
      --data-dir docs/datasets/mindsmall \
      --out-dir experiments/mind

默认对 train/dev 做确定性抽样，并在报告中明确样本量；--train-sample 0/--dev-sample 0
表示使用全量（更慢）。所有方法使用同一候选清单；dev 只做 transform，不参与词表/热度拟合。
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.reco.text import (  # noqa: E402
    TfidfModel,
    article_text,
    combine,
    cosine,
    fit_tfidf,
    vectorize,
)

METHODS = ("popularity", "content", "hybrid")
TUNE_WEIGHTS = (0.2, 0.4, 0.6, 0.8)


def load_news(path: Path) -> dict[str, tuple[str, str, str]]:
    news: dict[str, tuple[str, str, str]] = {}
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 5:
                continue
            news[parts[0]] = (parts[2], parts[3], parts[4])
    return news


def _parse_time(value: str) -> datetime | None:
    for fmt in ("%m/%d/%Y %I:%M:%S %p", "%m/%d/%Y %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def sample_behaviors(path: Path, limit: int, seed: int) -> list[dict]:
    """Reservoir 抽样后按曝光时间排序；limit=0 使用全量。"""
    rng = random.Random(seed)
    reservoir: list[str] = []
    count = 0
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            count += 1
            if limit <= 0 or len(reservoir) < limit:
                reservoir.append(line)
            else:
                pick = rng.randrange(count)
                if pick < limit:
                    reservoir[pick] = line
    rows: list[dict] = []
    for line in reservoir:
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 5:
            continue
        when = _parse_time(parts[2])
        if when is None:
            continue
        candidates = []
        for token in parts[4].split():
            if "-" not in token:
                continue
            news_id, label = token.rsplit("-", 1)
            if label in ("0", "1"):
                candidates.append((news_id, int(label)))
        if not candidates:
            continue
        history = [news_id for news_id in parts[3].split() if news_id != "-1"]
        rows.append(
            {
                "impression_id": parts[0],
                "user_id": parts[1],
                "when": when,
                "history": history,
                "candidates": candidates,
            }
        )
    rows.sort(key=lambda row: (row["when"], row["impression_id"]))
    return rows


def _news_documents(
    news: dict[str, tuple[str, str, str]], ids: set[str]
) -> list[tuple[str, str]]:
    return [
        (news_id, article_text(news[news_id][1], news[news_id][2]))
        for news_id in sorted(ids)
        if news_id in news
    ]


def _fit(
    news: dict[str, tuple[str, str, str]], behavior_rows: list[dict]
) -> tuple[TfidfModel, dict[str, dict[int, float]]]:
    ids: set[str] = set()
    for row in behavior_rows:
        ids.update(row["history"])
        ids.update(news_id for news_id, _ in row["candidates"])
    documents = [text for _, text in _news_documents(news, ids)]
    model = fit_tfidf(documents, max_features=20000)
    vectors = {
        news_id: vectorize(article_text(news[news_id][1], news[news_id][2]), model)
        for news_id in ids
        if news_id in news
    }
    return model, vectors


def _popularity(rows: list[dict]) -> dict[str, float]:
    counts: Counter[str] = Counter()
    for row in rows:
        for news_id, label in row["candidates"]:
            if label == 1:
                counts[news_id] += 1
    if not counts:
        return {}
    maximum = max(counts.values())
    return {news_id: count / maximum for news_id, count in counts.items()}


def _profile(
    history: list[str], vectors: dict[str, dict[int, float]]
) -> dict[int, float]:
    # 只使用该曝光之前的历史；截断极长历史以控制首轮耗时。
    return combine(
        [(vectors[news_id], 1.0) for news_id in history[-100:] if news_id in vectors]
    )


def _scores(
    row: dict,
    news: dict[str, tuple[str, str, str]],
    vectors: dict[str, dict[int, float]],
    popularity: dict[str, float],
    weight: float,
) -> dict[str, list[tuple[float, str, int]]]:
    profile = _profile(row["history"], vectors)
    candidates = [
        (news_id, label)
        for news_id, label in row["candidates"]
        if news_id in news
    ]
    result: dict[str, list[tuple[float, str, int]]] = {
        "popularity": [],
        "content": [],
        "hybrid": [],
    }
    for news_id, label in candidates:
        content = cosine(profile, vectors.get(news_id, {}))
        popular = popularity.get(news_id, 0.0)
        result["popularity"].append((popular, news_id, label))
        result["content"].append((content, news_id, label))
        result["hybrid"].append(
            (weight * content + (1.0 - weight) * popular, news_id, label)
        )
    for method in METHODS:
        result[method].sort(key=lambda item: (-item[0], item[1]))
    return result


def _auc(ranked: list[tuple[float, str, int]]) -> float | None:
    positives = [score for score, _, label in ranked if label == 1]
    negatives = [score for score, _, label in ranked if label == 0]
    if not positives or not negatives:
        return None
    wins = 0.0
    for positive in positives:
        for negative in negatives:
            if positive > negative:
                wins += 1.0
            elif positive == negative:
                wins += 0.5
    return wins / (len(positives) * len(negatives))


def _ndcg(ranked: list[tuple[float, str, int]], k: int = 5) -> float | None:
    positives = sum(1 for _, _, label in ranked if label == 1)
    if positives == 0:
        return None
    dcg = sum(
        1.0 / math.log2(index + 2)
        for index, (_, _, label) in enumerate(ranked[:k])
        if label == 1
    )
    idcg = sum(1.0 / math.log2(index + 2) for index in range(min(positives, k)))
    return dcg / idcg if idcg else None


def _precision_recall(
    ranked: list[tuple[float, str, int]], k: int = 5
) -> tuple[float | None, float | None, int]:
    positives = sum(1 for _, _, label in ranked if label == 1)
    if positives == 0:
        return None, None, 0
    hits = sum(1 for _, _, label in ranked[:k] if label == 1)
    return hits / min(k, len(ranked)), hits / positives, hits


def evaluate(
    rows: list[dict],
    news: dict[str, tuple[str, str, str]],
    vectors: dict[str, dict[int, float]],
    popularity: dict[str, float],
    weight: float,
) -> dict:
    stats = {
        method: {
            "auc_sum": 0.0,
            "auc_n": 0,
            "ndcg5_sum": 0.0,
            "ndcg5_n": 0,
            "precision5_sum": 0.0,
            "recall5_sum": 0.0,
            "precision_n": 0,
            "diversity_sum": 0.0,
            "diversity_n": 0,
            "times": [],
        }
        for method in METHODS
    }
    evaluated = 0
    skipped_single = 0
    cold_start = 0
    oov = 0
    recommended: set[str] = set()
    candidate_set: set[str] = set()
    for row in rows:
        valid_candidates = [
            (news_id, label)
            for news_id, label in row["candidates"]
            if news_id in news
        ]
        if len(valid_candidates) < 2:
            skipped_single += 1
            continue
        evaluated += 1
        if not _profile(row["history"], vectors):
            cold_start += 1
        for news_id, _ in valid_candidates:
            candidate_set.add(news_id)
            if not vectors.get(news_id):
                oov += 1
        started = time.perf_counter()
        ranked = _scores(row, news, vectors, popularity, weight)
        elapsed = time.perf_counter() - started
        for method in METHODS:
            method_rows = ranked[method]
            recommended.update(
                news_id for _, news_id, _ in method_rows[:10]
            )
            auc = _auc(method_rows)
            if auc is not None:
                stats[method]["auc_sum"] += auc
                stats[method]["auc_n"] += 1
            ndcg = _ndcg(method_rows)
            if ndcg is not None:
                stats[method]["ndcg5_sum"] += ndcg
                stats[method]["ndcg5_n"] += 1
            precision, recall, _ = _precision_recall(method_rows)
            if precision is not None and recall is not None:
                stats[method]["precision5_sum"] += precision
                stats[method]["recall5_sum"] += recall
                stats[method]["precision_n"] += 1
            categories = [
                news[news_id][0] for _, news_id, _ in method_rows[:5]
            ]
            if len(categories) >= 2 and all(categories):
                different = sum(
                    1
                    for left in range(len(categories))
                    for right in range(left + 1, len(categories))
                    if categories[left] != categories[right]
                )
                total = len(categories) * (len(categories) - 1) / 2
                stats[method]["diversity_sum"] += different / total
                stats[method]["diversity_n"] += 1
            stats[method]["times"].append(elapsed)

    output = {
        "evaluated_impressions": evaluated,
        "skipped_single_label": skipped_single,
        "cold_start_impressions": cold_start,
        "candidate_rows": len(candidate_set),
        "oov_candidate_rows": oov,
        "coverage": len(recommended) / len(candidate_set) if candidate_set else 0.0,
        "methods": {},
    }
    for method in METHODS:
        item = stats[method]
        times = sorted(item["times"])
        output["methods"][method] = {
            "auc": item["auc_sum"] / item["auc_n"] if item["auc_n"] else None,
            "auc_samples": item["auc_n"],
            "ndcg@5": item["ndcg5_sum"] / item["ndcg5_n"]
            if item["ndcg5_n"]
            else None,
            "ndcg_samples": item["ndcg5_n"],
            "precision@5": item["precision5_sum"] / item["precision_n"]
            if item["precision_n"]
            else None,
            "recall@5": item["recall5_sum"] / item["precision_n"]
            if item["precision_n"]
            else None,
            "diversity": item["diversity_sum"] / item["diversity_n"]
            if item["diversity_n"]
            else None,
            "diversity_samples": item["diversity_n"],
            "mean_score_ms": sum(times) / len(times) * 1000 if times else 0.0,
            "p95_score_ms": times[int(len(times) * 0.95)] * 1000
            if times
            else 0.0,
        }
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--data-dir", type=Path, default=ROOT / "docs/datasets/mindsmall"
    )
    parser.add_argument("--out-dir", type=Path, default=ROOT / "experiments/mind")
    parser.add_argument("--train-sample", type=int, default=50000)
    parser.add_argument("--dev-sample", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    train_dir = args.data_dir / "MINDsmall_train"
    dev_dir = args.data_dir / "MINDsmall_dev"
    train_news = load_news(train_dir / "news.tsv")
    dev_news = load_news(dev_dir / "news.tsv")
    train_rows = sample_behaviors(
        train_dir / "behaviors.tsv", args.train_sample, args.seed
    )
    dev_rows = sample_behaviors(
        dev_dir / "behaviors.tsv", args.dev_sample, args.seed + 1
    )
    if not train_rows or not dev_rows:
        raise SystemExit("no usable behavior rows")

    fit_count = min(
        max(1, int(len(train_rows) * 0.9)), max(1, len(train_rows) - 1)
    )
    boundary = train_rows[fit_count]["when"]
    fit_rows = [row for row in train_rows if row["when"] < boundary]
    tune_rows = [row for row in train_rows if row["when"] >= boundary]
    tuning_model, tuning_vectors = _fit(train_news, fit_rows)
    tuning_popularity = _popularity(fit_rows)

    tuning = []
    for weight in TUNE_WEIGHTS:
        metrics = evaluate(
            tune_rows,
            train_news,
            tuning_vectors,
            tuning_popularity,
            weight,
        )
        tuning.append({"content_weight": weight, "metrics": metrics})
    chosen = max(
        tuning,
        key=lambda item: (
            item["metrics"]["methods"]["hybrid"]["auc"] or -1,
            item["metrics"]["methods"]["hybrid"]["ndcg@5"] or -1,
        ),
    )
    chosen_weight = chosen["content_weight"]

    final_model, final_vectors = _fit(train_news, train_rows)
    final_popularity = _popularity(train_rows)
    combined_news = {**train_news, **dev_news}
    dev_vectors = {
        news_id: vectorize(
            article_text(combined_news[news_id][1], combined_news[news_id][2]),
            final_model,
        )
        for news_id in combined_news
    }
    final_metrics = evaluate(
        dev_rows,
        combined_news,
        dev_vectors,
        final_popularity,
        chosen_weight,
    )

    quality_path = args.out_dir / "quality-report.json"
    quality = (
        json.loads(quality_path.read_text(encoding="utf-8"))
        if quality_path.exists()
        else {}
    )
    report = {
        "dataset": "MINDsmall",
        "protocol_version": "mind-first-round-v1",
        "seed": args.seed,
        "sampling": {
            "train_rows_sampled": len(train_rows),
            "train_rows_requested": args.train_sample,
            "dev_rows_sampled": len(dev_rows),
            "dev_rows_requested": args.dev_sample,
            "method": "reservoir sampling then chronological sort",
            "note": "抽样结果，不是官方全量榜单；--train-sample 0/--dev-sample 0 可跑全量。",
        },
        "internal_split": {
            "boundary": boundary.isoformat(),
            "fit_impressions": len(fit_rows),
            "tune_impressions": len(tune_rows),
            "method": "train sample sorted by impression time; first 90% fit, last 10% tune",
        },
        "features": {
            "vectorizer": "tfidf-en-v1",
            "vocabulary_size": len(final_model.vocabulary),
            "preprocessor_version": "tfidf-en-v1",
        },
        "tuning": {
            "candidates": [
                {
                    "content_weight": item["content_weight"],
                    "auc": item["metrics"]["methods"]["hybrid"]["auc"],
                    "ndcg@5": item["metrics"]["methods"]["hybrid"]["ndcg@5"],
                }
                for item in tuning
            ],
            "chosen_content_weight": chosen_weight,
        },
        "dev": final_metrics,
        "data_hashes": {
            "train_behaviors": quality.get("official_train", {})
            .get("files", {})
            .get("behaviors.tsv", {})
            .get("sha256"),
            "train_news": quality.get("official_train", {})
            .get("files", {})
            .get("news.tsv", {})
            .get("sha256"),
            "dev_behaviors": quality.get("official_dev", {})
            .get("files", {})
            .get("behaviors.tsv", {})
            .get("sha256"),
            "dev_news": quality.get("official_dev", {})
            .get("files", {})
            .get("news.tsv", {})
            .get("sha256"),
        },
        "notes": [
            "MIND没有可直接使用的新闻发布时间；本轮不使用新鲜度项。",
            "MIND不提供收藏、不感兴趣、笔记或AI对话；这些在线信号不进入本轮。",
            "热度只统计fit/ train 抽样内的点击，不使用dev标签。",
            "dev仅transform冻结词表和参数；未参与拟合或调参。",
            "首轮抽样指标不能冒充官方全量榜单或线上效果。",
        ],
    }
    out = args.out_dir / "first-round-results.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# MINDsmall 三方法首轮对比",
        "",
        f"- 协议：{report['protocol_version']}",
        f"- 抽样：train {len(train_rows)} / dev {len(dev_rows)}（{report['sampling']['note']}）",
        f"- 内部调参：{len(fit_rows)} / {len(tune_rows)}，边界 {boundary.isoformat()}",
        f"- 词表：{len(final_model.vocabulary)}；冻结内容权重：{chosen_weight}",
        "",
        "| 方法 | AUC | nDCG@5 | Precision@5 | Recall@5 | 类别多样性 | 覆盖率 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for method in METHODS:
        item = final_metrics["methods"][method]
        def fmt(value):
            return "-" if value is None else f"{value:.4f}"
        lines.append(
            f"| {method} | {fmt(item['auc'])} | {fmt(item['ndcg@5'])} | "
            f"{fmt(item['precision@5'])} | {fmt(item['recall@5'])} | "
            f"{fmt(item['diversity'])} | {final_metrics['coverage']:.4f} |"
        )
    lines.extend(
        [
            "",
            f"- dev 有效曝光：{final_metrics['evaluated_impressions']}；"
            f"冷启动：{final_metrics['cold_start_impressions']}；"
            f"OOV候选行：{final_metrics['oov_candidate_rows']}",
            "",
            "## 限制",
            "",
            "- 这是确定性抽样首轮结果，不是官方全量榜单。",
            "- MIND没有文章发布时间，本轮不评价新鲜度。",
            "- MIND没有收藏/负反馈/笔记/AI对话，不能据此声称这些在线信号有效。",
            "- 调参仅使用 train 内部较早段；官方 dev 未参与词表、热度或权重选择。",
        ]
    )
    (args.out_dir / "first-round-report.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    print(f"wrote {out}")
    for method in METHODS:
        item = final_metrics["methods"][method]
        print(method, "AUC", item["auc"], "nDCG@5", item["ndcg@5"])


if __name__ == "__main__":
    main()

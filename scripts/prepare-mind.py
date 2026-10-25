"""准备 MINDsmall 的散列、质量报告和 train 内部划分清单。

不会下载数据集，也不会改写官方文件。用法：
    python scripts/prepare-mind.py --data-dir /path/to/MINDsmall --out-dir experiments/mind

要求目录中有 MINDsmall_train/ 与 MINDsmall_dev/（behaviors.tsv、news.tsv）。
输出只写到 --out-dir，官方 train/dev 原件保持不变。
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_split(root: Path, name: str) -> dict:
    split = root / name
    behaviors = split / "behaviors.tsv"
    news = split / "news.tsv"
    if not behaviors.exists() or not news.exists():
        raise SystemExit(f"missing {behaviors} or {news}")
    users: set[str] = set()
    impressions = 0
    with behaviors.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 5:
                continue
            # MIND behaviors: impression_id, user_id, time, history, impressions
            users.add(parts[1])
            impressions += len(parts[4].split())
    news_rows = 0
    categories: Counter[str] = Counter()
    with news.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3:
                continue
            news_rows += 1
            categories[parts[2]] += 1
    return {
        "split": name,
        "files": {
            "behaviors.tsv": {
                "sha256": sha256(behaviors),
                "bytes": behaviors.stat().st_size,
            },
            "news.tsv": {
                "sha256": sha256(news),
                "bytes": news.stat().st_size,
            },
        },
        "users": len(users),
        "impressions": impressions,
        "news_rows": news_rows,
        "top_categories": categories.most_common(10),
    }


def internal_split(users: list[str], ratio: float = 0.9) -> dict:
    ordered = sorted(users, key=lambda value: hashlib.sha256(value.encode()).hexdigest())
    cut = int(len(ordered) * ratio)
    return {
        "method": "sha256(user_id) sorted; official dev untouched",
        "train_users": ordered[:cut],
        "internal_valid_users": ordered[cut:],
        "train_user_count": cut,
        "internal_valid_user_count": len(ordered) - cut,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args()

    train = inspect_split(args.data_dir, "MINDsmall_train")
    dev = inspect_split(args.data_dir, "MINDsmall_dev")
    train_users: set[str] = set()
    behavior_path = args.data_dir / "MINDsmall_train" / "behaviors.tsv"
    with behavior_path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 5:
                train_users.add(parts[1])

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "quality-report.json").write_text(
        json.dumps(
            {
                "dataset": "MINDsmall",
                "official_train": train,
                "official_dev": dev,
                "notes": [
                    "官方 train/dev 原件未修改。",
                    "实验匿名 ID 与新闻不写入业务库。",
                    "内部划分只用于调参，官方 dev 保留给最终比较。",
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (args.out_dir / "train-internal-split.json").write_text(
        json.dumps(internal_split(sorted(train_users)), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"wrote {args.out_dir / 'quality-report.json'}")
    print(f"wrote {args.out_dir / 'train-internal-split.json'}")


if __name__ == "__main__":
    main()

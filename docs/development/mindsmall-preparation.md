# MINDsmall 数据准备记录

日期：2026年10月25日。数据集：MINDsmall（官方 train/dev 原件，未改写）。

## 文件与散列

| 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
| `MINDsmall_train/behaviors.tsv` | 92,019,716 | `a424547c8fa17c9ea4879c2110221c2b2f2709f4f7615ede0b0d8e4765158658` |
| `MINDsmall_train/news.tsv` | 41,202,121 | `cd49d7da275e9c405f627d75a0de9d4ec6ad43ff8a8db5d23a447591676e09d6` |
| `MINDsmall_dev/behaviors.tsv` | 42,838,544 | `b6c460e33b1a8693252ded6e626da7d3ccf78920eea2ec11889020bb7d8443ef` |
| `MINDsmall_dev/news.tsv` | 33,519,092 | `e5d144667558c449d16084fe6bfa01940c2f5d5785ea9f9110292bc3b94eb822` |

## 规模与质量

| 分片 | 用户 | 曝光 | 新闻 |
| --- | ---: | ---: | ---: |
| official train | 50,000 | 5,843,444 | 51,282 |
| official dev | 50,000 | 2,740,998 | 42,416 |

类别以 `newsus`、`football_nfl`、`newspolitics` 等为主；完整分布见 `experiments/mind/quality-report.json`。

## 内部划分

- 方法：按 `sha256(user_id)` 排序，前 90% 作为 train 内部调参，后 10% 作为内部验证。
- 结果：train 45,000 用户，内部验证 5,000 用户。
- **官方 dev 未参与内部划分**，保留给最终比较。
- 清单：`experiments/mind/train-internal-split.json`。

## 复现命令

```bash
backend/.venv/Scripts/python scripts/prepare-mind.py \
  --data-dir docs/datasets/mindsmall \
  --out-dir experiments/mind
```

## 边界

- 未使用 MINDlarge；MINDsmall 与 MINDlarge 的指标不可直接比较。
- 原始 zip 与解压目录位于 `docs/datasets/mindsmall/`，已由本地 `.gitignore` 排除，不进入业务库或 Git。
- 本记录只证明数据准备、散列、质量统计和内部划分；不代表推荐算法或实验效果已经完成。

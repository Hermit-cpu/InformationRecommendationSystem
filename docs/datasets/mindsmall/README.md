# MINDsmall 数据集放置说明

这个目录只用于本地离线实验数据，不进入业务库，也不随 Git 提交。

## 官方入口

- 数据集说明：<https://msnews.github.io/>
- 下载页（官方页面链接的 Hugging Face 数据集）：<https://huggingface.co/datasets/yjw1029/MIND>
- 许可文件：<https://github.com/msnews/MIND/blob/master/MSR%20License_Data.pdf>

下载 `MINDsmall_train.zip` 与 `MINDsmall_dev.zip` 前需要登录并接受数据集条款。下载后把压缩包放在本目录，或解压成：

> 本阶段不使用 `MINDlarge_*`。MINDlarge 规模更大、训练/评估更慢，且与 MINDsmall 的指标不可直接比较；如果以后要做规模实验，需要单独增加 `--prefix`/数据集尺寸配置并重新跑全部方法。

```text
docs/datasets/mindsmall/
  MINDsmall_train/
    behaviors.tsv
    news.tsv
  MINDsmall_dev/
    behaviors.tsv
    news.tsv
```

## 生成质量报告与内部划分

在仓库根目录执行：

```bash
backend/.venv/Scripts/python scripts/prepare-mind.py \
  --data-dir docs/datasets/mindsmall \
  --out-dir experiments/mind
```

脚本只读取官方 train/dev 原件，不会修改它们；输出：

- `experiments/mind/quality-report.json`：文件散列、行数、用户/曝光统计、类别分布
- `experiments/mind/train-internal-split.json`：按匿名用户 ID 散列产生的 train 内部调参/验证清单

官方 `MINDsmall_dev` 保留给最终比较，不能拿内部调参结果冒充最终测试结果。

# Magneto 项目结构与文件说明

面向入门读者的查阅手册，帮助快速理解仓库中每个目录与脚本的职责。本指南按目录层级列出主要文件，并提炼核心思路与典型调用链。

---

## 顶层目录速览

| 路径 | 作用 |
| --- | --- |
| `README.md` | 中文版项目介绍与运行指南 |
| `PROJECT_GUIDE.md` | 当前文件，概述结构与说明 |
| `.gitignore` / `requirements.txt` / `LICENSE` / `DISCLAIMER.md` | 常规工程元信息 |
| `algorithms/` | 核心算法、微调与基础工具 |
| `experiments/` | 基准及消融实验脚本 |
| `results_visualization/` | 评测结果可视化的 Jupyter Notebook |

---

## `algorithms/` 目录

| 路径 | 描述 |
| --- | --- |
| `download.py` | 从官方 Box 链接下载微调模型并缓存到本地 |
| `topk_metrics.py` | 定义 `RecallAtTopK` 指标，供评测与可视化使用 |
| `magneto/` | Magneto 打包发行目录，包含 PyPI 安装脚本、示例与核心库 |

### `algorithms/magneto/`

| 文件 / 目录 | 描述 |
| --- | --- |
| `README.md` | PyPI 说明，展示最简调用方式 |
| `setup.py` / `requirements.txt` | 打包依赖信息 |
| `examples/hello_world.py` | 使用 `Magneto` 对两个简单 DataFrame 进行匹配的演示 |
| `finetune/` | 生成合成数据、训练列表示模型以及评估脚本 |
| `magneto/` | 核心模块，封装检索、匹配、重排序与工具函数 |

#### `finetune/` 关键文件

| 文件 | 说明 |
| --- | --- |
| `dataset.py` | `CustomDataset`，负责读取合成列、序列化文本并标注类别 |
| `train.py` | 微调脚本，支持 Triplet Loss 与 SimCLR Loss，可选择不同序列化策略 |
| `train_utils.py` | 平衡采样器、SimCLR 损失实现及模型名称映射 |
| `eval.py` | 提供 top-k、召回率、MRR 等验证指标 |
| `data_generation/synthetic_data_gen.py` | 使用 OpenAI API / 规则策略生成语义与拼写扰动列 |

#### `magneto/` 核心库

| 文件 | 描述 |
| --- | --- |
| `__init__.py` | 暴露 `Magneto` 主类与版本号 |
| `magneto.py` | 主流程：依次执行字符串相似度、向量检索、完全匹配、二分图重排、LLM 重排 |
| `basic_matcher.py` | 纯字符串候选生成，结合字符对齐与模糊匹配 |
| `embedding_matcher.py` | 调用 SentenceTransformer/本地权重生成列向量并计算余弦相似度 |
| `bp_reranker.py` | 二分图（匈牙利算法）重排序器，确保一对一最佳匹配 |
| `llm_reranker.py` | 基于 LiteLLM 的 LLM 重排器，构造提示并解析 JSON 得分 |
| `retriever.py` | 单独的检索器封装，载入微调模型生成列级向量 |
| `column_encoder.py` | 提供多种列序列化模式与采样策略 |
| `utils/` | 数据结构、取样、清洗、类型判定、余弦相似度等辅助函数 |

`utils` 子目录详解：

| 文件 | 说明 |
| --- | --- |
| `constants.py` | 空值 / 主键 / 二值字段的常见表示集合 |
| `base_column.py` / `base_table.py` | 源自 Valentine 的抽象列、表接口 |
| `dataframe_column.py` / `dataframe_table.py` | 基于 Pandas DataFrame 的实际实现 |
| `utils.py` | 列清洗、取样、类型检测、Valentine 结果格式转换等通用函数 |
| `retriever_utils.py` | 检索流程使用的采样、清洗、数据集路径工具 |
| `embedding_utils.py` | 余弦相似度计算封装，提供简单 / 进阶两个版本 |

---

## `experiments/` 目录

| 子目录 | 说明 |
| --- | --- |
| `ablations/` | 消融实验脚本，包括二分图、编码采样、多策略组合，以及 `gpt_matcher` 子目录中的 GPT 重排实验 |
| `benchmarks/` | GDC 与 Valentine 的完整基准脚本，包含运行配置、结果记录、指标计算工具 |

`experiments/benchmarks` 主要文件：

| 文件 | 描述 |
| --- | --- |
| `benchmark_utils.py` | 提供排序、MRR、Recall@K、结果记录等评测工具 |
| `gdc_benchmark.py` | 针对 GDC 数据集的批量运行脚本，可选择 `Magneto`/`MagnetoFT`/`MagnetoGPT` 等模式 |
| `valentine_benchmark.py` | 针对 Valentine 数据集，同时支持 Coma、Magneto 系列等算法 |
| `gdc_ablations.py` | 在 GDC 数据集上运行多种配置以对比 |

---

## `results_visualization/`

该目录由多份 `.ipynb` 组成，用于：

- 展示主结果 (`1_main_results.ipynb`, `1_main_results_gdc.ipynb`)
- 展示超参网格搜索、二分图分析、GPT 重排、可扩展性等主题（文件名即主题）

所有 Notebook 都依赖前述 `results/` 目录中生成的 CSV。

---

## 阅读建议与调用路径

1. **快速体验**：参考 `algorithms/magneto/examples/hello_world.py`，感受最小化 Demo。
2. **核心流程**：从 `magneto/magneto.py` 的 `get_matches` 入口阅读，查看字符串匹配 → 向量检索 → 重排序的执行顺序。
3. **模型微调**：若需复现自定义模型，按 `finetune/dataset.py` → `train.py` → `eval.py` 的顺序理解数据、训练与评估。
4. **实验脚本**：根据需求运行 `experiments/benchmarks` 或 `experiments/ablations`，其中 `benchmark_utils.py` 提供了输出指标的基础函数。

---

如需进一步了解某段代码，可结合中文注释与 README/本指南交叉查阅，逐步深入。祝学习顺利！


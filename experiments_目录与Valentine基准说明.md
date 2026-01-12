## experiments 目录总览

`experiments/` 目录包含两类脚本：

- **`benchmarks/`**：用于在标准数据集上跑完整基准实验，复现实验结果（主结果）。
- **`ablations/`**：用于做消融实验（ablation），研究某一组件/超参数对性能的影响。

整体命名约定：

- **`*_benchmark.py`**：在完整数据集上跑“主实验”，输出综合指标表。
- **`*_ablations.py` / `run_*_ablation_*.py`**：改动单一因素做对比（如 TopK、编码策略、重排方式）。
- **`run_*_gdc.py` / `run_*_valentine.py`**：说明在哪个基准（GDC / Valentine）上运行。

---

## benchmarks/ 子目录

### 1. `benchmark_utils.py`

**作用**：为所有基准脚本提供通用的评测工具函数。

- **`extract_matchings(json_data)`**：从 JSON 标注文件中解析出 `(source_column, target_column)` 的成对匹配（ground truth）。
- **`sort_matches(matches)`**：把匹配结果按“源列名”分组并排序，方便计算 MRR 等排名指标。
- **`compute_mean_ranking_reciprocal(matches, ground_truth)`**：标准 MRR 计算，对每个 `(源列, 目标列)` 只看第一个命中位置。
- **`compute_mean_ranking_reciprocal_adjusted(matches, ground_truth)`**：改进版 MRR，先按源列聚合所有 GT，只对“有标注的列”计算平均。
- **`calculate_recall_at_k(matches, ground_truth)`**：计算给定 `matches` 在 Top-K（外部控制）下的召回率。
- **`create_result_file(result_folder, result_file, header)`**：创建结果 CSV 文件（若已存在则追加），写入表头。
- **`record_result(result_file, result)`**：向结果 CSV 中追加一行实验记录。

> 简单理解：`benchmark_utils.py` 就是“**评价指标 + 结果落盘工具库**”。

---

### 2. `gdc_benchmark.py`

**作用**：在 GDC 数据集上跑主基准实验（你之前运行的就是这个）。

- 通过 `get_matcher()` 构造不同变体：`Magneto`、`MagnetoFT`、`MagnetoGPT`、`MagnetoFTGPT`、`GPT`。
- 在 `run_benchmark()` 中：
  - 依次遍历 `data/gdc/ground-truth` 下的每个研究（`Cao.csv`、`Clark.csv` 等）。
  - 读取对应的 source 表、统一 target 表、ground truth（对齐对）。
  - 调用 matcher 的 `get_matches(df_source, df_target)` 得到匹配结果。
  - 计算 MRR、Recall@20、Precision / Recall / F1 等一整套指标。
  - 把**完整匹配对**和**一对一匹配结果**分别落盘到 `results/benchmarks/gdc_studies/`。

命名关键词：

- `gdc_benchmark`：在 **GDC** 数据集上跑 **benchmark**。
- `gdc_studies`：GDC 研究级别数据（10 个研究）。

---

### 3. `gdc_ablations.py`

**作用**：研究 GDC 上 **LLM TopK 重排的消融**。

- `get_matcher(topk)`：
  - `topk == 0`：只用 `Magneto`（无 LLM 重排）。
  - `topk > 0`：`Magneto` + `gpt-4o-mini` 作为 GPT 重排器，且只对 TopK 候选调用 LLM。
- `run_benchmark()`：
  - 对每个 ground truth 文件循环 `topk in [0, 3, 5, 10]`。
  - 比较不同 TopK 下的 MRR、Recall@20、运行时间。

命名关键词：

- `ablations`：表示**消融实验**，不是主结果，而是为了分析“某个设计是否有用”。

---

### 4. `valentine_benchmark.py`

**作用**：在 **Valentine 数据集家族** 上跑主基准实验，支持多种数据来源：

- `OpenData`
- `Magellan`
- `ChEMBL`
- `TPC-DI`
- `Wikidata`（Musicians）

#### 4.1 命名与结构

- `run_valentine_benchmark_one_level(...)`：
  - 用于 **单层目录结构** 的数据集：
    - `Magellan`
    - `Wikidata/Musicians`
  - 每个子文件夹下直接有 `xxx_source.csv` / `xxx_target.csv` / `xxx_mapping.json`。
- `run_valentine_benchmark_three_levels(...)`：
  - 用于 **三层目录（多级类型）** 的数据集：
    - `OpenData`
    - `ChEMBL`
    - `TPC-DI`
  - 结构是：`ROOT / <type> / <table_folder> / {source,target,mapping}`。
  - `type` 就是 `Joinable` / `Semantically-Joinable` / `Unionable` / `View-Unionable`。
- `main()`：
  - 解析命令行参数 `--dataset`（opendata/magellan/chembl/tpc/wikidata）。
  - 把小写映射到大写展示名（如 `opendata` → `OpenData`）。
  - 选择对应 root 路径。
  - 如果数据集是 `Wikidata` 或 `Magellan` → 调 `run_valentine_benchmark_one_level`。
  - 否则（OpenData / ChEMBL / TPC-DI）→ 调 `run_valentine_benchmark_three_levels`。

#### 4.2 多层（多类型）数据集是如何处理匹配的？

以 OpenData 为例，目录结构大致是：

```text
data/Valentine-datasets/OpenData/
  ├─ Joinable/
  │   ├─ <table1>/
  │   │   ├─ <table1>_source.csv
  │   │   ├─ <table1>_target.csv
  │   │   └─ <table1>_mapping.json
  │   └─ ...
  ├─ Semantically-Joinable/
  ├─ Unionable/
  └─ View-Unionable/
```

在 `run_valentine_benchmark_three_levels` 中，核心流程是：

1. **确定模型名称**
   - 通过 `dataset_dict` / `dataset_name`：
     - `OpenData` → `opendata`
     - `ChEMBL` → `chembl`
     - `TPC-DI` → `tpc`
     - `Wikidata` → `wikidata`
   - 只用一种微调权重：
     - `mpnet-{dataset_name}-{MODE}-semantic-16-0.5.pth`

2. **创建结果文件**
   - 结果路径：`results/benchmarks/valentine/<DATASET>/`
   - 文件名：`<DATASET>-<model_name去后缀>_results_1.csv`
   - 表头多了一个 `type` 字段，用来区分 Joinable / Unionable 等子基准。

3. **三层遍历目录**

   对于每个 `type`（即数据类型）：

   ```python
   for type in os.listdir(ROOT):
       for table_folder in os.listdir(os.path.join(ROOT, type)):
           source_file  = ROOT/type/table_folder/table_folder + '_source.csv'
           target_file  = ROOT/type/table_folder/table_folder + '_target.csv'
           mapping_file = ROOT/type/table_folder/table_folder + '_mapping.json'
   ```

   - `type`：Joinable / Semantically-Joinable / Unionable / View-Unionable。
   - `table_folder`：具体的一个匹配任务，如 `miller2_both_50_1_ac1_ev`。
   - `mapping_file` 中存放该任务的 ground truth。

4. **读取数据与 Ground Truth**

   ```python
   ground_truth = extract_matchings(open(mapping_file).read())
   df_source = pd.read_csv(source_file)
   df_target = pd.read_csv(target_file)
   ```

   - `extract_matchings` 来自 `benchmark_utils.py`，从 JSON mapping 中解析出 (source_column, target_column) 对。

5. **统计基础信息**

   ```python
   ncols_src = str(df_source.shape[1])
   ncols_tgt = str(df_target.shape[1])
   nrows_src = str(df_source.shape[0])
   nrows_tgt = str(df_target.shape[0])
   nmatches  = len(ground_truth)
   if len(ground_truth) == 0:
       continue
   ```

6. **对每个表运行多种匹配器**

   ```python
   matchers = ["Magneto", "MagnetoGPT", "MagnetoFT", "MagnetoFTGPT"]
   for matcher in matchers:
       method_name = matcher
       matcher     = get_matcher(matcher, model_name, MODE)
       matches     = matcher.get_matches(df_source, df_target)
   ```

   - `get_matcher` 会根据 `method` 名称和 `model_name` 返回不同配置的 `Magneto`：
     - `Magneto`：只用默认 embedding（未微调）。
     - `MagnetoFT`：加载 `models/<model_name>` 中的微调权重。
     - `MagnetoGPT`：只用 LLM 重排（默认 GPT 配置）。
     - `MagnetoFTGPT`：微调 embedding + LLM 重排。

7. **计算指标**

   ```python
   mrr_score  = compute_mean_ranking_reciprocal(matches, ground_truth)
   all_metrics = matches.get_metrics(ground_truth)
   recallAtGT  = all_metrics["RecallAtSizeofGroundTruth"]

   one2one_matches = matches.one_to_one()
   one2one_metrics = one2one_matches.get_metrics(ground_truth)
   ```

   - `matches` 是一个“多对多”匹配集，先整体打分，再通过 `.one_to_one()` 约束为一对一，分别评估。

8. **记录结果**

   ```python
   result = [
       BENCHMARK,
       DATASET,
       type,               # 关键：区分 Joinable / Unionable 等
       source_file_name,
       target_file_name,
       ncols_src, ncols_tgt,
       nrows_src, nrows_tgt,
       nmatches,
       method_name,
       runtime,
       mrr_score,
       all_metrics["Precision"],
       all_metrics["F1Score"],
       all_metrics["Recall"],
       all_metrics["PrecisionTop10Percent"],
       all_metrics["RecallAtSizeofGroundTruth"],
       one2one_metrics["Precision"],
       one2one_metrics["F1Score"],
       one2one_metrics["Recall"],
       one2one_metrics["PrecisionTop10Percent"],
       one2one_metrics["RecallAtSizeofGroundTruth"],
   ]
   record_result(result_file, result)
   ```

**总结一句话**：  
> `run_valentine_benchmark_three_levels` 就是：  
> **“遍历每个 type 下的每个 table 任务 → 读 source/target/mapping → 调用 Magneto 系列匹配器 → 计算多种指标 → 将结果按 type 维度写入一个总 CSV”**。

---

## ablations/ 子目录（简要）

这里只做快速命名解释，方便你阅读：

- **`run_bp_gdc.py` / `run_bp_valentine.py`**
  - 研究 **BP（二分图/匈牙利算法）重排器** 的效果；
  - 对比启用/关闭 BP 对最终一对一匹配的影响。

- **`run_encoding_sampling_ablation_gdc.py` / `run_encoding_sampling_ablation_valentine.py`**
  - 研究 **列编码模式（encoding_mode）与采样策略（sampling_mode, sampling_size）** 对性能的影响；
  - 不同序列化方式（只 header / header+values / verbose 等）对匹配质量的贡献。

- **`run_multistrategy_ablation_gdc.py` / `run_multistrategy_ablation_valentine.py`**
  - 对 `Magneto` 内部的多策略匹配（字符串相似度 strsim / 向量 embedding / 完全相等 equal）做网格搜索；
  - 不同 `strategy_order` 的排列组合，用来找“先用哪个策略、更适合哪种数据集”。

- **`gpt_matcher/run_gpt_reranker_gdc.py` / `run_gpt_reranker_valentine.py`**
  - 专门研究 GPT/LLM 重排（不一定用 Magneto 的前置检索）；
  - 用于对比“只用 GPT 做匹配”和“Magneto + GPT 重排”的差异。

---

## 快速记忆小抄

- **`*_benchmark.py`**：**主结果**，面向整套数据集（GDC / Valentine）。
- **`gdc_*`**：基于 GDC 肿瘤研究数据。
- **`valentine_*`**：基于 Valentine 五大数据集家族（OpenData / Magellan / ChEMBL / TPC-DI / Wikidata）。
- **`*_ablations.py` / `run_*_ablation_*.py`**：**只改一个因素**看效果的“切片实验”。
- **`run_valentine_benchmark_three_levels`**：**多层目录 + 多类型子基准**的核心入口。

如果你之后想深挖某个脚本，可以按这个顺序看：

1. 先看 `benchmark_utils.py` 理解指标。
2. 再看 `gdc_benchmark.py`，熟悉 GDC 上标准流程。
3. 最后看 `valentine_benchmark.py` 的 `run_valentine_benchmark_three_levels`，类比 GDC 就很容易读懂。



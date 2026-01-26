# FAA 航空数据集 Similarity Flooding 混合匹配测试指南

## 1. 概述

本指南介绍如何使用 **Similarity Flooding (SF) 混合匹配器** 对 FAA 航空数据集进行模式匹配评估。该方法结合了：

1. **Magneto 嵌入匹配**：利用预训练语言模型计算列的语义相似度
2. **Similarity Flooding 算法**：通过模式图传播相似度，利用外键约束增强匹配
3. **匈牙利算法**：最终一对一匹配优化

### 1.1 核心创新

传统的单表匹配方法（如 Magneto）忽略了数据库结构信息。本方案通过 Similarity Flooding 算法：

- **构建模式图**：将数据库 schema 建模为有向图，包含表、列、类型、约束节点
- **外键传播**：相似度通过外键关系传播，增强结构一致性
- **语义初始化**：使用 Magneto 嵌入而非简单的 Levenshtein 距离作为初始映射

## 2. 算法架构

### 2.1 模式图结构

```
5 种节点类型：
├── Table Node (表节点)
├── Column Node (列节点)
├── ColumnType Node (数据类型节点)
├── Constraint Node (约束节点：PK/FK)
└── Literal Node (字面量节点：名称)

9 种边标签：
├── name        : NodeID → Literal (表名/列名)
├── type        : NodeID → TypeMarker
├── column      : Table → Column
├── SQLtype     : Column → ColumnType
├── is_pk       : PK Constraint → Column (主键)
├── fk_source_table : FK → Source Table (外键源表)
├── fk_target_table : FK → Target Table (外键目标表)
├── fk_source_col   : FK → Source Column (外键源列)
└── fk_target_col   : FK → Target Column (外键目标列)
```

### 2.2 算法流程

```
┌─────────────────────────────────────────────────────────┐
│  1. 解析 SQL Schema (PLM/ERP/MES/MRO → Dossier)        │
│     └── 提取表、列、主键、外键                           │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│  2. 构建模式图 (Schema Graph)                           │
│     └── 创建节点和边 (5节点类型 + 9边标签)               │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│  3. 计算初始映射 (Initial Mapping)                      │
│     └── Magneto 嵌入相似度 (替代 Levenshtein)           │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│  4. 构建传播图 (Propagation Graph)                      │
│     └── 只有标签相同的边才能传播相似度                   │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│  5. Fixpoint 迭代计算                                   │
│     └── 相似度通过图边传播直到收敛                       │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│  6. 匈牙利算法 (Hungarian Algorithm)                    │
│     └── 提取最优一对一匹配                              │
└─────────────────────────────────────────────────────────┘
```

## 3. 环境配置

### 3.1 依赖安装

```bash
# 安装依赖
pip install networkx pandas numpy torch sentence-transformers fuzzywuzzy scipy valentine

# 可选：安装 python-Levenshtein 加速模糊匹配
pip install python-Levenshtein
```

### 3.2 目录结构

```
magneto-test-1/
├── algorithms/
│   ├── magneto/           # Magneto 匹配器
│   └── similarity_flooding/  # SF 算法实现
│       ├── __init__.py
│       ├── node.py
│       ├── node_pair.py
│       ├── propagation_graph.py
│       ├── schema_graph.py
│       ├── sql_schema_parser.py
│       └── sf_matcher.py
├── data/
│   ├── database/init-scripts/   # SQL Schema 文件
│   └── magneto_faa/             # FAA 数据集
├── experiments/benchmarks/
│   └── faa_benchmark_sf.py      # SF 基准测试脚本
└── results/benchmarks/          # 测试结果
```

## 4. 运行测试

### 4.1 基本运行

```bash
# 使用默认配置运行 SF 混合匹配
python experiments/benchmarks/faa_benchmark_sf.py

# 指定嵌入模型
python experiments/benchmarks/faa_benchmark_sf.py --embedding_model mpnet

# 使用微调模型
python experiments/benchmarks/faa_benchmark_sf.py --embedding_model models/faa_finetuned

# 禁用 SF（仅运行 Magneto 对比）
python experiments/benchmarks/faa_benchmark_sf.py --no_sf
```

### 4.2 完整参数

```bash
python experiments/benchmarks/faa_benchmark_sf.py \
    --mode header_values_default \       # 列编码模式
    --embedding_model mpnet \            # 嵌入模型
    --llm_model none \                   # LLM 重排器（可选）
    --eval_mode known_table \            # 评估模式
    --use_sf                             # 启用 SF（默认）
```

### 4.3 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--mode` | 列编码模式 | `header_values_default` |
| `--embedding_model` | 嵌入模型名称或路径 | `mpnet` |
| `--llm_model` | LLM 重排器模型 | `none` |
| `--eval_mode` | `known_table` 或 `unknown_table` | `known_table` |
| `--use_sf` | 启用 Similarity Flooding | `True` |
| `--no_sf` | 禁用 SF（仅运行 Magneto） | `False` |

## 5. 支持的嵌入模型

| 模型名 | HuggingFace 路径 | 说明 |
|--------|------------------|------|
| `mpnet` | `sentence-transformers/all-mpnet-base-v2` | 推荐，平衡性能 |
| `roberta` | `sentence-transformers/all-roberta-large-v1` | 更大模型 |
| `e5` | `intfloat/e5-base` | E5 嵌入 |
| `minilm` | `sentence-transformers/all-MiniLM-L6-v2` | 轻量级 |

## 6. 输出结果

### 6.1 结果文件

运行完成后，结果保存在：
```
results/benchmarks/faa_aviation_sf/{experiment_name}/
├── {experiment_name}.csv               # 汇总指标
├── {source_table}-Magneto-matches.csv  # Magneto 匹配结果
├── {source_table}-MagnetoSF-matches.csv # SF 匹配结果
├── {source_table}-Magneto-one2one-matches.csv
└── {source_table}-MagnetoSF-one2one-matches.csv
```

### 6.2 评估指标

| 指标 | 说明 |
|------|------|
| `MRR` | Mean Reciprocal Rank |
| `Recall@20` | Top-20 召回率 |
| `All_Precision` | 全部匹配精确率 |
| `All_Recall` | 全部匹配召回率 |
| `All_F1Score` | F1 分数 |
| `All_RecallAtSizeofGroundTruth` | GT 大小处召回率 |
| `One2One_*` | 一对一匹配指标 |

## 7. 与原始 Magneto 对比

### 7.1 方法对比

| 维度 | Magneto | Magneto + SF |
|------|---------|--------------|
| 输入 | 表对 DataFrame | 表对 DataFrame + Schema Graph |
| 初始相似度 | 嵌入余弦相似度 | 嵌入余弦相似度 |
| 结构利用 | ❌ 无 | ✅ 外键约束传播 |
| 算法 | Top-K + 匈牙利 | SF 传播 + 匈牙利 |
| 适用场景 | 单表匹配 | 多表联合匹配 |

### 7.2 预期效果

- **外键关联的列**：SF 方法通过传播应提升这些列的匹配精度
- **孤立表**：与 Magneto 效果相当
- **复杂依赖**：多级外键关系场景下优势更明显

## 8. 高级配置

### 8.1 SF 算法参数

在 `sf_matcher.py` 中可调整：

```python
SimilarityFloodingMatcher(
    source_schema=source_schema,
    target_schema=target_schema,
    embedding_model="mpnet",
    coeff_policy="inverse_average",  # 传播系数策略
    formula="formula_c",              # SF 公式
    fk_weight_multiplier=2.0,         # FK 边权重倍数
    max_iterations=100,               # 最大迭代次数
    convergence_threshold=1e-4,       # 收敛阈值
    use_bp_reranker=True,             # 使用匈牙利算法
)
```

### 8.2 传播公式

| 公式 | 说明 |
|------|------|
| `basic` | σ(i+1) = normalize(σ(i) + Σ w·σ_neighbor(i)) |
| `formula_a` | σ(i+1) = normalize(σ₀ + Σ w·σ_neighbor(i)) |
| `formula_b` | σ(i+1) = normalize(Σ w·σ₀_neighbor) |
| `formula_c` | σ(i+1) = normalize(σ(i) + σ₀ + Σ w·(σ_neighbor(i) + σ₀_neighbor)) |

## 9. 常见问题

### Q1: 为什么 SF 结果和 Magneto 差不多？

- **外键数量少**：如果源表和目标表的外键约束较少，传播效果有限
- **Schema 不匹配**：确保 SQL schema 正确解析
- **迭代不足**：尝试增加 `max_iterations`

### Q2: 运行速度慢？

- SF 需要构建传播图，复杂度为 O(E₁ × E₂)
- 建议先用 `--no_sf` 验证 Magneto baseline
- 可减少 `max_iterations` 或增大 `convergence_threshold`

### Q3: 如何查看模式图统计？

```python
from algorithms.similarity_flooding.schema_graph import SchemaGraph
from algorithms.similarity_flooding.sql_schema_parser import parse_schema

schema = parse_schema("data/database/init-scripts/05_dossier_schema.sql", "dossier")
graph_builder = SchemaGraph(schema)
graph_builder.print_stats()
```

## 10. 参考文献

1. Melnik, S., Garcia-Molina, H., & Rahm, E. (2002). **Similarity flooding: A versatile graph matching algorithm and its application to schema matching**. ICDE.

2. Koutras, C., et al. (2021). **Valentine: Evaluating matching techniques for dataset discovery**. ICDE.

3. Zhang, A., et al. (2023). **Magneto: A Schema Matching Library**. VLDB.


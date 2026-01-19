# FAA 航空数据集基准测试指南

## 📋 概述

本指南介绍如何在 FAA 航空领域数据集上运行 Magneto 基准测试。

---

## 🎯 数据集信息

### 数据规模

| 项目 | 数量 | 说明 |
|------|------|------|
| **源数据库** | 4个 | PLM, ERP, MES, MRO |
| **源表数量** | 48张 | 来自不同业务系统 |
| **目标表数量** | 13张 | Dossier 统一数据模型 |
| **测试表数量** | 23张 | 有 ground truth 的表 |
| **列映射数量** | 141对 | 正确匹配对 |

### 数据特点

- **简单匹配 (40%)**: 列名完全相同或高度相似
  - 例: `manufacture_year` ↔ `manufacture_year`
  
- **中等匹配 (40%)**: 需要语义理解
  - 例: `serial_num` ↔ `serial_number` (缩写)
  - 例: `engine_code` ↔ `powerplant_ref` (同义词)
  
- **困难匹配 (20%)**: 需要航空领域知识
  - 例: `certification_class` ↔ `airworthiness_classification`
  - 例: `tc_holder_organization` ↔ `certification_holder`

---

## 🚀 快速开始

### 1. Known Table 模式（快速验证，默认）

已知表映射关系，只评估列匹配（~2-5分钟）：

```powershell
# Windows PowerShell
python experiments\benchmarks\faa_benchmark.py `
    --mode header_values_default `
    --embedding_model mpnet `
    --llm_model ollama/qwen2.5:32b `
    --eval_mode known_table
```

```bash
# Linux/macOS
python experiments/benchmarks/faa_benchmark.py \
    --mode header_values_default \
    --embedding_model mpnet \
    --llm_model ollama/qwen2.5:32b \
    --eval_mode known_table
```

### 2. Unknown Table 模式（用于GNN训练）

未知表映射关系，匹配所有表对（~1-2小时）：

```bash
python experiments/benchmarks/faa_benchmark.py \
    --mode header_values_default \
    --embedding_model mpnet \
    --llm_model ollama/qwen2.5:32b \
    --eval_mode unknown_table
```

**计算量对比**：

| 模式 | 表对数量 | 运行时间（仅Magneto） | 运行时间（+LLM） |
|------|---------|---------------------|-----------------|
| Known Table | 22对 | 2-5分钟 | 10-20分钟 |
| Unknown Table | 48×13=624对 | 1-2小时 | 10-20小时 |

**Unknown Table 模式的用途**：
- ✅ 为 GNN 提供所有可能的候选匹配边
- ✅ 评估表名上下文的价值（能否找到正确的目标表）
- ✅ 更真实的场景（不提前知道表映射关系）

### 3. 生成多层级汇总

运行完基准测试后，生成汇总文件：

```bash
cd experiments/benchmarks
python generate_faa_summary.py --result_dir ../../results/benchmarks/faa_aviation/faa_aviation-mpnet-***
```

---

## ⚙️ 参数说明

### `--eval_mode` - 评估模式（新增）

| 模式 | 说明 | 用途 |
|------|------|------|
| `known_table` | 已知表映射关系，只评估列匹配 | **默认** - 快速验证 |
| `unknown_table` | 未知表映射，匹配所有表对（48×13=624对） | GNN训练 + 真实场景评估 |

### `--mode` - 列编码模式

控制如何序列化列信息（列名 + 列值）：

| 模式 | 说明 | 推荐场景 |
|------|------|----------|
| `header_values_default` | 列名 + 采样值 | **推荐** |
| `header_values_verbose_with_table` | **表名上下文** + 列名 + 采样值 | 多表场景（微调后使用） |
| `header_values_verbose` | 列名 + 10个采样值 | 需要更多上下文 |
| `header_values_repeat` | 列名重复 + 采样值 | GDC 论文中的设置 |
| `header_only` | 仅列名 | 快速测试 |

### `--embedding_model` - 嵌入模型

| 模型 | 说明 |
|------|------|
| `mpnet` | **推荐** - 性能最好的预训练模型 |
| `mpnet-faa-*.pth` | 微调后的模型（需先训练） |
| `roberta` | RoBERTa 预训练模型 |
| `e5` | E5 嵌入模型 |
| `arctic` | Arctic 嵌入模型 |
| `minilm` | MiniLM - 速度快但精度略低 |

### `--llm_model` - LLM 重排模型

| 模型 | 说明 | 成本 |
|------|------|------|
| `ollama/qwen2.5:32b` | **推荐** - 本地运行，效果好 | 免费 |
| `ollama/llama3:8b` | 本地运行，速度快 | 免费 |
| `gpt-4o-mini` | OpenAI 商用模型 | 付费 |
| `gpt-4o` | 最强但最贵 | 付费 |

---

## 📊 结果输出

运行后会在 `results/benchmarks/faa_aviation/` 目录生成以下文件：

### 1. 表级详细结果

```
faa_aviation-mpnet-header_values_default-ollama_qwen2.5_32b/
└── faa_aviation-mpnet-header_values_default-ollama_qwen2.5_32b.csv
```

**包含指标**（23个字段）：
- 基础信息：`source_table`, `target_table`, `ncols_src`, `nmatches`, `runtime`
- 排名指标：`mrr`, `Recall@20`
- All类指标：`All_Precision`, `All_Recall`, `All_F1Score`, `All_RecallAtSizeofGroundTruth`
- One2One类指标：`One2One_Precision`, `One2One_Recall`, `One2One_F1Score`, `One2One_RecallAtSizeofGroundTruth`

### 2. 多层级汇总（新增）

生成汇总文件：

```bash
cd experiments/benchmarks
python generate_faa_summary.py --result_dir ../../results/benchmarks/faa_aviation/faa_aviation-mpnet-***
```

**输出目录结构**：

```
faa_aviation-mpnet-***/
├── faa_aviation-***.csv                    # 原始表级结果
├── _summary/                                # 汇总文件夹
│   ├── table_level_summary.csv             # 表级（精简13列）
│   ├── database_level_summary.csv          # 数据库级（PLM/ERP/MES/MRO）
│   └── task_level_summary.csv              # 任务级（整体）
└── ...（各表的详细匹配文件）
```

#### 2.1 表级汇总（table_level_summary.csv）

精简版，只保留关键指标：

```csv
source_database,source_table,target_table,method,ncols_src,nmatches,mrr,recall_at_20,one2one_recall_at_gt,one2one_f1,runtime
```

#### 2.2 数据库级汇总（database_level_summary.csv）

**聚合方法**：
- MRR, Recall: 按 `nmatches` 加权平均
- Precision/Recall/F1: 从TP/FP/FN重新计算（不是简单平均）
- Runtime: 求和

```csv
source_database,method,num_tables,total_gt_matches,weighted_avg_mrr,overall_one2one_f1,total_runtime_seconds
PLM,Magneto,5,31,1.000,0.788,66.5
PLM,MagnetoGPT,5,31,0.972,0.783,274.4
ERP,Magneto,7,40,0.963,0.738,62.8
ERP,MagnetoGPT,7,40,0.965,0.791,315.5
MES,Magneto,4,27,1.000,0.902,38.8
MES,MagnetoGPT,4,27,1.000,0.931,188.0
MRO,Magneto,6,32,0.925,0.649,58.2
MRO,MagnetoGPT,6,32,1.000,0.625,466.3
```

#### 2.3 任务级汇总（task_level_summary.csv）

全局聚合（跨所有数据库）：

```csv
method,total_databases,total_tables,total_gt_matches,weighted_avg_mrr,overall_one2one_f1,total_runtime_minutes
Magneto,4,22,130,0.970,0.755,3.77
MagnetoGPT,4,22,130,0.982,0.772,20.74
```

### 3. 详细匹配文件

每个源表生成两个文件：

```
plm_aircraft_item_master-Magneto-matches.csv          # 所有匹配对
plm_aircraft_item_master-Magneto-one2one-matches.csv  # 一对一匹配
```

---

## 📈 预期结果

根据数据集的难度分布，预期指标：

### Magneto (仅 mpnet)

| 指标 | 预期范围 | 说明 |
|------|---------|------|
| **MRR** | 0.50 - 0.65 | 中等，因为有 20% 困难匹配 |
| **RecallAtGT** | 0.35 - 0.50 | 简单匹配效果好 |
| **Recall@20** | 0.70 - 0.85 | 前20个候选覆盖率高 |

### MagnetoGPT (mpnet + llama3:8b)

| 指标 | 预期范围 | 提升 |
|------|---------|------|
| **MRR** | 0.60 - 0.75 | +10-15% ⬆️ |
| **RecallAtGT** | 0.45 - 0.60 | +10-15% ⬆️ |
| **Recall@20** | 0.75 - 0.90 | +5-10% ⬆️ |

**LLM 重排的优势**：
- ✅ 理解航空术语（engine ↔ powerplant）
- ✅ 识别缩写（tc ↔ type_certificate）
- ✅ 领域知识（certification ↔ airworthiness）

---

## ⏱️ 预计运行时间

### 硬件配置
- **GPU**: NVIDIA RTX 5090 (远程服务器)
- **连接**: Tailscale VPN

### 时间估算

| 阶段 | 每表平均时间 | 23表总时间 |
|------|-------------|-----------|
| **Magneto** (仅检索) | 5-10秒 | 2-4分钟 |
| **MagnetoGPT** (含LLM) | 3-8分钟 | 1-3小时 |

**影响因素**：
- 源表列数（10-50列）
- 目标表列数（10-20列）
- LLM 推理速度

---

## 🔧 故障排除

### 1. Ollama 连接失败

**错误**：`Connection refused` 或 `Timeout`

**解决方案**：
```powershell
# 检查 Tailscale 连接状态
tailscale status

# 测试 Ollama 连接
python test_litellm_ollama.py
```

### 2. 找不到目标表

**错误**：`Warning: 目标文件不存在`

**解决方案**：检查 `_all_mappings.csv` 中的目标表名是否正确

### 3. Ground Truth 格式错误

**错误**：`没有有效的 ground truth`

**解决方案**：确保 ground truth 文件格式为：
```csv
source_column,target_column
item_id,aircraft_identifier
serial_num,aircraft_serial_number
```

### 4. 内存不足

**解决方案**：
- 减少批处理大小
- 使用更小的嵌入模型（minilm）
- 分批运行（修改脚本，指定特定表）

---

## 📝 进阶使用

### 1. 使用微调后的模型

```bash
# 先微调模型（参考 FAA_数据生成与微调指南.md）
cd algorithms/magneto/finetune
python train.py --dataset faa --serialization header_values_verbose_with_table

# 使用微调模型运行benchmark
cd ../../experiments/benchmarks
python faa_benchmark.py \
    --mode header_values_verbose_with_table \
    --embedding_model mpnet-faa-header_values_verbose_with_table-exact_semantic-64-0.5.pth
```

### 2. 生成汇总分析

```bash
# 运行完benchmark后，生成汇总
python generate_faa_summary.py --result_dir ../../results/benchmarks/faa_aviation/faa_aviation-mpnet-***
```

**汇总文件说明**：
- `table_level_summary.csv`: 每个表的关键指标（精简版）
- `database_level_summary.csv`: PLM/ERP/MES/MRO 四个数据库的聚合指标
- `task_level_summary.csv`: 整个FAA任务的总体表现

**聚合方法**（重要）：
- ✅ 使用加权平均（按列匹配数量加权），不是简单平均
- ✅ Precision/Recall/F1 从TP/FP/FN重新计算
- ✅ 避免了"表数量不同导致的偏差"问题

### 3. Unknown Table 模式（为GNN准备）

生成所有可能的表对匹配（用于构建GNN的候选匹配边）：

```bash
python faa_benchmark.py \
    --mode header_values_verbose_with_table \
    --embedding_model mpnet-faa-*.pth \
    --eval_mode unknown_table
```

**输出**：
- 48个源表 × 13个目标表 = 624个表对的匹配结果
- 用于构建 GNN 异构图的候选匹配边

### 4. 使用不同的 LLM

```powershell
# 使用 qwen2.5:32b（更强但更慢）
python experiments\benchmarks\faa_benchmark.py `
    --embedding_model mpnet `
    --llm_model ollama/qwen2.5:32b

# 使用 GPT-4o-mini（需要 OpenAI API Key）
$env:OPENAI_API_KEY="your-api-key"
python experiments\benchmarks\faa_benchmark.py `
    --embedding_model mpnet `
    --llm_model gpt-4o-mini
```

---

## 📊 结果分析

### 1. 查看数据库级汇总（推荐）

```python
import pandas as pd

# 读取数据库级汇总
db_summary = pd.read_csv('results/benchmarks/faa_aviation/faa_aviation-***/_ summary/database_level_summary.csv')

print(db_summary[['source_database', 'method', 'num_tables', 'total_gt_matches', 
                   'weighted_avg_mrr', 'overall_one2one_f1']])
```

**示例输出**：
```
source_database     method  num_tables  total_gt_matches  weighted_avg_mrr  overall_one2one_f1
PLM                Magneto           5                31            1.0000              0.7879
PLM             MagnetoGPT           5                31            0.9718              0.7826
ERP                Magneto           7                40            0.9625              0.7381
ERP             MagnetoGPT           7                40            0.9646              0.7912
MES                Magneto           4                27            1.0000              0.9020
MES             MagnetoGPT           4                27            1.0000              0.9310
MRO                Magneto           6                32            0.9250              0.6494
MRO             MagnetoGPT           6                32            1.0000              0.6250
```

### 2. 查看任务级总体表现

```python
# 读取任务级汇总
task_summary = pd.read_csv('results/benchmarks/faa_aviation/faa_aviation-***/_summary/task_level_summary.csv')

print(task_summary[['method', 'total_tables', 'weighted_avg_mrr', 
                    'overall_one2one_f1', 'total_runtime_minutes']])
```

**示例输出**：
```
method        total_tables  weighted_avg_mrr  overall_one2one_f1  total_runtime_minutes
Magneto                 22            0.9700              0.7554                   3.77
MagnetoGPT              22            0.9824              0.7718                  20.74
```

### 3. 对比不同数据库的难度

```python
# 按数据库对比F1分数
import matplotlib.pyplot as plt

db_summary_magneto = db_summary[db_summary['method'] == 'Magneto']
plt.bar(db_summary_magneto['source_database'], db_summary_magneto['overall_one2one_f1'])
plt.ylabel('Overall One2One F1')
plt.title('不同数据库的匹配难度')
plt.show()
```

### 4. 找出困难案例（查看表级详细结果）

```python
# 读取原始详细结果
df = pd.read_csv('results/benchmarks/faa_aviation/faa_aviation-***/faa_aviation-***.csv')

# MRR < 0.8 的表
difficult_cases = df[df['mrr'] < 0.8]
print(difficult_cases[['source_table', 'target_table', 'method', 'mrr', 'One2One_RecallAtSizeofGroundTruth']])
```

---

## 🎓 与 GDC 数据集的对比

| 维度 | GDC (医学) | FAA (航空) |
|------|-----------|-----------|
| **源表数量** | 10张 | 48张 |
| **目标表数量** | 1张（大表） | 13张 |
| **列映射数量** | ~300对 | 141对 |
| **领域特点** | 医学术语密集 | 工程+法规术语 |
| **困难度** | ⭐⭐⭐⭐ | ⭐⭐⭐ |

**FAA 数据集的优势**：
- ✅ 更符合真实企业多系统集成场景
- ✅ 包含不同领域（PLM, ERP, MES, MRO）
- ✅ 难度分级清晰（简单/中等/困难）

---

## 📞 支持

如有问题，请：
1. 检查本文档的故障排除部分
2. 查看 `experiments/benchmarks/gdc_benchmark.py` 参考实现
3. 检查 Ollama 服务器日志

---

**生成时间**: 2026-01-08  
**版本**: v1.0  
**作者**: Magneto 项目团队


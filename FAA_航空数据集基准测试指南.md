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

### 1. 运行基准测试

使用**未微调的 mpnet** 和 **ollama/llama3:8b**：

```powershell
# Windows PowerShell
python experiments\benchmarks\faa_benchmark.py `
    --mode header_values_default `
    --embedding_model mpnet `
    --llm_model ollama/llama3:8b
```

```bash
# Linux/macOS
python experiments/benchmarks/faa_benchmark.py \
    --mode header_values_default \
    --embedding_model mpnet \
    --llm_model ollama/llama3:8b
```

### 2. 仅运行 Magneto（不使用 LLM 重排）

如果只想测试 mpnet 的检索效果，不加 LLM：

```powershell
python experiments\benchmarks\faa_benchmark.py `
    --mode header_values_default `
    --embedding_model mpnet `
    --llm_model none
```

**注意**: 由于代码逻辑，你需要修改脚本第 162 行的 matchers 列表为 `["Magneto"]`

---

## ⚙️ 参数说明

### `--mode` - 列编码模式

控制如何序列化列信息（列名 + 列值）：

| 模式 | 说明 | 推荐场景 |
|------|------|----------|
| `header_values_default` | 列名 + 3个采样值 | **推荐** - 平衡速度和效果 |
| `header_values_verbose` | 列名 + 10个采样值 | 需要更多上下文信息 |
| `header_values_repeat` | 列名重复 + 采样值 | GDC 论文中的设置 |
| `header_only` | 仅列名 | 快速测试 |

### `--embedding_model` - 嵌入模型

| 模型 | 说明 |
|------|------|
| `mpnet` | **推荐** - 性能最好的预训练模型 |
| `roberta` | RoBERTa 预训练模型 |
| `e5` | E5 嵌入模型 |
| `arctic` | Arctic 嵌入模型 |
| `minilm` | MiniLM - 速度快但精度略低 |

### `--llm_model` - LLM 重排模型

| 模型 | 说明 | 成本 |
|------|------|------|
| `ollama/llama3:8b` | **推荐** - 本地运行，免费 | 免费 |
| `ollama/qwen2.5:32b` | 更强但更慢 | 免费 |
| `gpt-4o-mini` | OpenAI 商用模型 | 付费 |
| `gpt-4o` | 最强但最贵 | 付费 |

---

## 📊 结果输出

运行后会在 `results/benchmarks/faa_aviation/` 目录生成以下文件：

### 1. 主结果文件

```
faa_aviation-mpnet-header_values_default-ollama_llama3_8b.csv
```

**字段说明**：

| 字段 | 说明 |
|------|------|
| `source_database` | 源数据库 (PLM/ERP/MES/MRO) |
| `source_table` | 源表名 |
| `target_table` | 目标表名 |
| `method` | 匹配方法 (Magneto/MagnetoGPT) |
| `mrr` | 平均倒数排名 (越高越好) |
| `RecallAtGT` | 标准召回率 |
| `Recall@20` | 前20召回率 |
| `runtime` | 运行时间(秒) |

### 2. 详细匹配文件

每个源表会生成两个文件：

```
plm_aircraft_item_master-Magneto-matches.csv          # 所有匹配对
plm_aircraft_item_master-Magneto-one2one-matches.csv  # 一对一匹配
```

**匹配文件字段**：
- `source_column`: 源列名
- `target_column`: 目标列名
- `score`: 匹配分数
- `is_correct`: 是否正确（one2one 文件）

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

### 1. 只测试特定表

修改 `faa_benchmark.py` 第 174 行，添加过滤条件：

```python
for gt_file in sorted(os.listdir(gt_path)):
    if not gt_file.endswith(".csv") or gt_file.startswith("_"):
        continue
    
    # 只测试 PLM 系统的表
    if not gt_file.startswith("plm_"):
        continue
    
    # 或只测试一个表
    if gt_file != "plm_aircraft_item_master.csv":
        continue
```

### 2. 使用不同的 LLM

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

### 3. 调整 Top-K

修改 `Magneto` 初始化，添加 `topk` 参数：

```python
matcher = Magneto(
    encoding_mode=mode,
    embedding_model=embedding_model,
    llm_model=llm_model,
    use_bp_reranker=False,
    use_gpt_reranker=True,
    topk=10  # 只对前10个候选进行 LLM 重排
)
```

---

## 📊 结果分析

### 1. 查看整体统计

```python
import pandas as pd

# 读取结果
df = pd.read_csv('results/benchmarks/faa_aviation/faa_aviation-mpnet-header_values_default-ollama_llama3_8b.csv')

# 按方法统计
print(df.groupby('method')[['mrr', 'RecallAtGT', 'Recall@20', 'runtime']].mean())

# 按源数据库统计
print(df.groupby('source_database')[['mrr', 'RecallAtGT']].mean())
```

### 2. 对比 Magneto vs MagnetoGPT

```python
magneto = df[df['method'] == 'Magneto']
magneto_gpt = df[df['method'] == 'MagnetoGPT']

print(f"MRR 提升: {magneto_gpt['mrr'].mean() - magneto['mrr'].mean():.4f}")
print(f"RecallAtGT 提升: {magneto_gpt['RecallAtGT'].mean() - magneto['RecallAtGT'].mean():.4f}")
```

### 3. 找出困难案例

```python
# MRR < 0.4 的表
difficult_cases = df[df['mrr'] < 0.4]
print(difficult_cases[['source_table', 'method', 'mrr', 'RecallAtGT']])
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


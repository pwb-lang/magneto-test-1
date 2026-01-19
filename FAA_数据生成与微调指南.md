# FAA 数据生成与 MPNet 微调指南

> 为 FAA 航空数据集生成 LLM 增强的训练数据，微调 MPNet 模型，支持表名作为列的上下文信息

---

## 核心设计：表名上下文

### 为什么需要表名上下文？

**FAA 数据集特点**：
- 13 个 target 表（aircraft_dossier, material_dossier, personnel_dossier, ...）
- 表名有语义（aircraft=飞机, material=物料）
- 多个表可能有相同的列名（如 `status`, `id`）

**示例问题**：
```
# 三个表都有 status 列，但含义不同
aircraft_dossier.status         → 飞机状态（Active, Retired）
material_dossier.status         → 物料状态（In Stock, Out of Stock）
quality_inspection_dossier.status → 检验状态（Pass, Fail）
```

**解决方案**：表名作为上下文

```
❌ 错误格式: aircraft_maintenance_log.id
   问题: 表名太长会干扰，Token分布失衡

✅ 正确格式: Table: aircraft_dossier [SEP] Column: aircraft_identifier [SEP] Type: varchar [SEP] Values: N12345, N67890
   优点: 结构化，表名和列名分离且有明确边界
```

---

## 数据格式说明

### 1. faa_unique_columns.json

**新格式**（包含表名元数据）:
```json
{
  "aircraft_identifier": {
    "table": "aircraft_dossier",
    "values": ["N12345", "N67890", "N11223"]
  },
  "material_id": {
    "table": "material_dossier",
    "values": ["MAT001", "MAT002", "MAT003"]
  }
}
```

### 2. faa_synthetic_matches.json

**增强后的训练数据**:
```json
{
  "aircraft_identifier": {
    "table": "aircraft_dossier",
    "original": {
      "aircraft_identifier": ["N12345", "N67890", "N11223"]
    },
    "exact": {
      "aircraft_identifier_1": ["N12345", "N11223"],
      "aircraft_identifiet_2": ["N67890", "N11223"]
    },
    "semantic": {
      "aircraft_id": ["N12345", "N67890"],
      "registration_number": ["N12345", "N67890", "N11223"],
      "tail_number": ["N11223", "N67890"]
    }
  }
}
```

**每个列的训练样本**：
- 1 original + 2 exact + 3 semantic = **6 个变体**
- 130 列 × 6 = **780 个训练样本**

### 3. 序列化格式（Training & Inference一致）

```
[CLS] Table: aircraft_dossier [SEP] Column: aircraft_identifier [SEP] Type: varchar [SEP] Values: N12345 [SEP] N67890 [SEP] N11223 [SEP]
```

---

## 执行流程

### 前置准备

```bash
# 设置 OpenAI API Key
$env:OPENAI_API_KEY="your-api-key"  # Windows
export OPENAI_API_KEY="your-api-key"  # Linux/Mac

# 确认Python环境
python --version  # 需要 3.8+
```

### Step 1: 提取唯一列和值（~30秒）

```bash
cd algorithms/magneto/finetune/data_generation
python generate_faa_unique_columns.py
```

**输出**：`data/unique_columns/faa_unique_columns.json`（~130列）

### Step 2: LLM 生成语义变体（~30-60分钟）

#### 方式1: 使用 OpenAI 模型

```bash
# 设置 API Key
export OPENAI_API_KEY="sk-your-openai-key"  # Linux/Mac
$env:OPENAI_API_KEY="sk-your-openai-key"   # Windows

# 运行（使用默认 OpenAI API）
python synthetic_data_gen.py --dataset faa --model gpt-4o-mini
```

#### 方式2: 使用 DeepSeek（推荐，便宜）

```bash
# 设置 DeepSeek API Key
export OPENAI_API_KEY="sk-your-deepseek-key"  # Linux/Mac
$env:OPENAI_API_KEY="sk-your-deepseek-key"   # Windows

# 指定 DeepSeek API 地址
python synthetic_data_gen.py \
    --dataset faa \
    --model deepseek-chat \
    --api_base https://api.deepseek.com
```

#### 方式3: 完全自定义

```bash
python synthetic_data_gen.py \
    --dataset faa \
    --model gpt-5-mini \
    --api_key "sk-your-key" \
    --api_base "https://your-api-endpoint.com"
```

**命令行参数说明**：

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--dataset` | 数据集名称 | `gdc` |
| `--model` | LLM模型名称 | `gpt-4o-mini` |
| `--api_key` | API密钥 | 从环境变量 `OPENAI_API_KEY` 读取 |
| `--api_base` | API地址 | `None`（使用 OpenAI 官方地址） |

**支持的模型**：
- **OpenAI**: `gpt-4o-mini`, `gpt-5-mini`, `gpt-4-turbo`
- **DeepSeek**: `deepseek-chat`, `deepseek-coder`（需设置 `--api_base`）
- **Claude**: `claude-3-5-sonnet-20241022`（需设置对应的 API Base）
- 其他兼容 OpenAI SDK 的模型

**费用对比**（130次调用）：
- OpenAI gpt-4o-mini: ~$0.50-1.00
- DeepSeek: ~$0.10-0.20（便宜5倍）
- GPT-5-mini: 价格待定

**过程**：
- 调用 130 次 API
- 每列生成 3 个语义变体
- 支持断点续传（中断后可继续）

**输出**：`data/synthetic/faa_synthetic_matches.json`（~780 个训练样本）

### Step 3: 微调 MPNet 模型（~10-30分钟）

```bash
cd algorithms/magneto/finetune

python train.py \
    --dataset faa \
    --model_type mpnet \
    --serialization header_values_verbose_with_table \
    --augmentation exact_semantic \
    --epochs 30 \
    --batch_size 64 \
    --margin 0.5
```

**输出**：`algorithms/magneto/finetune/models/mpnet-faa-*.pth`（~420 MB）

### Step 4: 运行基准测试

```bash
cd experiments/benchmarks

python faa_benchmark.py \
    --mode header_values_verbose_with_table \
    --embedding_model mpnet-faa-header_values_verbose_with_table-exact_semantic-64-0.5.pth
```

**输出**：`results/benchmarks/faa_aviation/`（CSV 结果文件）

---

## 关键参数说明

### 序列化方式

| 参数值 | 格式示例 | 说明 |
|--------|---------|------|
| `header_values_verbose_with_table` | `Table: aircraft_dossier [SEP] Column: aircraft_identifier [SEP] ...` | **推荐**：多表场景 |
| `header_values_repeat_with_table` | `aircraft_dossier [x3] [SEP] aircraft_identifier [x3] [SEP] ...` | 强调表名和列名 |
| `header_values_verbose`（原版） | `Column: aircraft_identifier [SEP] ...` | 单表场景（无表名）|

### 数据增强类型

| 参数值 | 说明 |
|--------|------|
| `exact` | 结构增强（采样、字符扰动） |
| `semantic` | LLM语义增强（同义词、缩写） |
| `exact_semantic` | **推荐**：两者结合 |

---

## 代码修改清单

| 文件 | 修改内容 |
|------|---------|
| `algorithms/magneto/finetune/data_generation/generate_faa_unique_columns.py` | 生成带表名元数据的 JSON |
| `algorithms/magneto/finetune/data_generation/synthetic_data_gen.py` | 支持新格式，使用 gpt-5-mini |
| `algorithms/magneto/finetune/dataset.py` | 读取表名元数据并序列化 |
| `algorithms/magneto/magneto/column_encoder.py` | 添加 `_serialize_*_with_table()` 方法 |
| `algorithms/magneto/magneto/embedding_matcher.py` | 接受 `source_table_name`, `target_table_name` |
| `algorithms/magneto/magneto/magneto.py` | `get_matches()` 接受表名参数 |
| `experiments/benchmarks/faa_benchmark.py` | 从文件名提取表名并传递 |

---

## 常见问题

### Q1: API 调用失败？

**错误**: `openai.error.AuthenticationError`

**解决**:
```bash
# 检查 API Key
echo $env:OPENAI_API_KEY

# 检查余额
# https://platform.openai.com/account/usage
```

### Q2: GPU 内存不足？

**错误**: `RuntimeError: CUDA out of memory`

**解决**:
```bash
# 减小batch size
python train.py --batch_size 32 ...
```

### Q3: 训练数据量够吗？

**当前**: 130列 × 6变体 = 780 样本

**建议**:
- 如果效果不够，可混合 GDC 数据一起训练
- 或增加 source 表数据（需谨慎标注）

### Q4: 如何验证表名上下文是否生效？

**检查生成的数据**:
```python
import json
with open('data/synthetic/faa_synthetic_matches.json') as f:
    data = json.load(f)

# 查看第一个列
first_col = list(data.keys())[0]
print(f"列名: {first_col}")
print(f"表名: {data[first_col]['table']}")
print(f"变体: {list(data[first_col]['semantic'].keys())}")
```

**预期输出**:
```
列名: aircraft_identifier
表名: aircraft_dossier
变体: ['aircraft_id', 'registration_number', 'tail_number']
```

---

## 预期效果

### 数据量

- **列数**: ~130
- **训练样本**: ~780（6个变体/列）
- **API调用**: 130 次（可选 gpt-4o-mini/deepseek-chat/gpt-5-mini）
- **费用**: $0.50-1.00

### 性能提升

| 指标 | Baseline（未微调） | 微调后（with table） | 提升 |
|------|------------------|-------------------|-----|
| MRR | ~0.60 | ~0.75+ | +25% |
| Recall@GT | ~0.35 | ~0.50+ | +43% |

### 训练时间

- GPU（推荐）: 10-30分钟
- CPU: 2-4小时

---

## 下一步：GNN 集成

完成 MPNet 微调后，可以继续图神经网络部分：

1. **提取外键关系**
```bash
python extract_fk_relations.py  # 从 SQL schema 提取
```

2. **构建异构图**
```python
from torch_geometric.data import HeteroData

# 使用微调后的MPNet生成列embedding
# 添加外键边
# GNN传播，融合结构信息
```

3. **对比实验**
- Magneto（baseline）
- Magneto + 微调MPNet
- Magneto + 微调MPNet + GNN

详见：[算法创新与期刊论文方向.md](算法创新与期刊论文方向.md) 的方向1

---

## 完整命令速查

```bash
# 一键执行（需要先设置API Key）
cd algorithms/magneto/finetune/data_generation
python generate_faa_unique_columns.py
python synthetic_data_gen.py --dataset faa --model deepseek-chat

cd ../
python train.py --dataset faa --serialization header_values_verbose_with_table

cd ../../experiments/benchmarks
python faa_benchmark.py --mode header_values_verbose_with_table --embedding_model mpnet-faa-header_values_verbose_with_table-exact_semantic-64-0.5.pth
```

---

生成日期: 2026-01-15  
版本: 2.0（精简版）

# FAA 航空数据集基准测试 - 快速上手

> **目标**: 使用未微调的 mpnet + ollama/llama3:8b 在 FAA 航空数据集上测试 Magneto

---

## 🎯 一句话总结

我已经为你创建了完整的 FAA 基准测试脚本 `experiments/benchmarks/faa_benchmark.py`，仿照 GDC 基准的实现，可以直接在你的航空数据集上运行。

---

## 📁 已创建的文件

| 文件 | 说明 |
|------|------|
| `experiments/benchmarks/faa_benchmark.py` | ⭐ **主脚本** - FAA 基准测试 |
| `test_faa_single.py` | 🧪 快速测试 - 单表验证 |
| `FAA_航空数据集基准测试指南.md` | 📖 完整文档 - 详细说明 |
| `FAA基准测试_快速上手.md` | 🚀 本文档 - 快速上手 |

---

## 🚀 三步运行

### 第一步：测试连接和单表（推荐）

```powershell
python test_faa_single.py
```

**这个脚本会**：
1. ✅ 测试 Ollama 连接是否正常
2. ✅ 在 `plm_aircraft_item_master` 单表上运行测试
3. ✅ 显示 Magneto vs MagnetoGPT 的对比结果
4. ✅ 预计耗时: 3-5 分钟

**预期输出示例**：
```
🔌 测试 Ollama 连接
✅ Ollama 连接成功！

🧪 测试单表匹配: plm_aircraft_item_master
  源表: 17 列, 201 行
  目标表: 15 列, 201 行
  Ground Truth: 8 个匹配对

📊 Magneto 结果:
  MRR:        0.6521
  RecallAtGT: 0.5000
  运行时间:    3.2 秒

📊 MagnetoGPT 结果:
  MRR:        0.7854
  RecallAtGT: 0.6250
  运行时间:    245.8 秒 (4.1 分钟)

📈 对比结果
  MRR 提升:        +0.1333 (+20.4%)
  RecallAtGT 提升: +0.1250
```

---

### 第二步：运行完整基准测试

```powershell
python experiments\benchmarks\faa_benchmark.py `
    --mode header_values_default `
    --embedding_model mpnet `
    --llm_model ollama/llama3:8b
```

**这个脚本会**：
- ✅ 遍历 23 个有 ground truth 的源表
- ✅ 每个表运行 Magneto 和 MagnetoGPT
- ✅ 自动确定每个源表对应的目标表
- ✅ 保存详细结果到 CSV
- ✅ 预计耗时: **1-3 小时**

---

### 第三步：查看结果

结果保存在：
```
results/benchmarks/faa_aviation/
```

**主要文件**：
```
faa_aviation-mpnet-header_values_default-ollama_llama3_8b.csv
```

**快速分析**：

```python
import pandas as pd

# 读取结果
df = pd.read_csv('results/benchmarks/faa_aviation/faa_aviation-mpnet-header_values_default-ollama_llama3_8b.csv')

# 查看平均指标
print("平均指标:")
print(df.groupby('method')[['mrr', 'RecallAtGT', 'Recall@20', 'runtime']].mean())

# 查看每个数据库的表现
print("\n按数据库统计:")
print(df.groupby('source_database')[['mrr', 'RecallAtGT']].mean())

# 找出最佳和最差案例
print("\n最佳案例 (MRR Top 5):")
print(df.nlargest(5, 'mrr')[['source_table', 'method', 'mrr']])

print("\n最差案例 (MRR Bottom 5):")
print(df.nsmallest(5, 'mrr')[['source_table', 'method', 'mrr']])
```

---

## 📊 数据集结构

```
data/magneto_faa/
├── source-tables/      # 48 个源表
│   ├── plm_*.csv      # PLM 系统 (11张)
│   ├── erp_*.csv      # ERP 系统 (17张)
│   ├── mes_*.csv      # MES 系统 (10张)
│   └── mro_*.csv      # MRO 系统 (10张)
├── target-tables/      # 13 个目标表
│   └── dossier_*.csv  # Dossier 系统
└── ground-truth/       # 23 个测试表的真值
    ├── _all_mappings.csv  # 完整映射（含难度标注）
    └── *.csv              # 每个表的映射对
```

---

## ⚙️ 配置说明

### 当前配置（推荐）

| 参数 | 值 | 说明 |
|------|---|------|
| `--embedding_model` | `mpnet` | 未微调的预训练模型 |
| `--llm_model` | `ollama/llama3:8b` | 本地 LLM（通过 Tailscale） |
| `--mode` | `header_values_default` | 列名+3个采样值 |

### 其他可选配置

**更快但效果略差**：
```powershell
--embedding_model minilm --llm_model ollama/llama3:8b
```

**更慢但效果更好**：
```powershell
--embedding_model mpnet --llm_model ollama/qwen2.5:32b
```

**仅测试检索（不用 LLM）**：
- 修改脚本第 242 行：`matchers = ["Magneto"]`
- 运行时可以忽略 `--llm_model` 参数

---

## 📈 预期结果

### 基于数据集难度分布

| 难度 | 占比 | 示例 |
|------|------|------|
| 简单 | 40% | `manufacture_year` ↔ `manufacture_year` |
| 中等 | 40% | `serial_num` ↔ `serial_number` |
| 困难 | 20% | `certification_class` ↔ `airworthiness_classification` |

### 预期指标范围

| 指标 | Magneto | MagnetoGPT | 提升 |
|------|---------|-----------|------|
| **MRR** | 0.50-0.65 | 0.60-0.75 | +10-15% |
| **RecallAtGT** | 0.35-0.50 | 0.45-0.60 | +10-15% |
| **Recall@20** | 0.70-0.85 | 0.75-0.90 | +5-10% |

---

## 🔧 故障排除

### ❌ Ollama 连接失败

**症状**：
```
❌ Ollama 连接失败: Connection refused
```

**检查清单**：
1. Tailscale 是否连接
   ```powershell
   tailscale status
   ```

2. 远程服务器 Ollama 是否运行
   ```bash
   # 在远程服务器上
   ollama list
   ollama ps
   ```

3. 测试连接
   ```powershell
   python test_litellm_ollama.py
   ```

4. 检查 IP 地址（在 `test_faa_single.py` 中）
   ```python
   api_base="http://100.104.88.100:11434"  # 确认这个IP是否正确
   ```

---

### ❌ 找不到目标表

**症状**：
```
Warning: 目标文件不存在 data/magneto_faa/target-tables/dossier_xxx.csv
```

**解决方法**：
1. 检查目标表文件是否存在
   ```powershell
   dir data\magneto_faa\target-tables\
   ```

2. 查看映射关系
   ```powershell
   type data\magneto_faa\ground-truth\_all_mappings.csv | more
   ```

---

### ❌ 内存不足

**症状**：程序运行缓慢或崩溃

**解决方法**：

1. **分批运行**：修改 `faa_benchmark.py`，只测试部分表
   ```python
   # 第 174 行附近
   for gt_file in sorted(os.listdir(gt_path)):
       # 只测试 PLM 系统
       if not gt_file.startswith("plm_"):
           continue
   ```

2. **减少采样数量**：使用 `header_only` 模式
   ```powershell
   --mode header_only
   ```

3. **使用更小的模型**
   ```powershell
   --embedding_model minilm
   ```

---

## 📊 结果文件说明

### 1. 主结果 CSV

```
faa_aviation-mpnet-header_values_default-ollama_llama3_8b.csv
```

**关键字段**：
- `source_database`: PLM/ERP/MES/MRO
- `source_table`: 源表名
- `target_table`: 目标表名
- `method`: Magneto 或 MagnetoGPT
- `mrr`: 平均倒数排名（越高越好）
- `RecallAtGT`: 标准召回率
- `runtime`: 运行时间（秒）

### 2. 详细匹配文件

每个源表生成两个文件：
```
plm_aircraft_item_master-Magneto-matches.csv          # 所有匹配对（带分数）
plm_aircraft_item_master-Magneto-one2one-matches.csv  # 一对一匹配（含正确性标记）
```

**用途**：
- 查看具体哪些列被正确匹配
- 分析错误案例
- 调试和改进

---

## 🎓 与 GDC 基准的对比

| 项目 | GDC (医学) | FAA (航空) |
|------|-----------|-----------|
| **源表数** | 10 | 48 |
| **目标表数** | 1（大表） | 13 |
| **测试表数** | 10 | 23 |
| **列映射数** | ~300 | 141 |
| **领域** | 医学肿瘤研究 | 航空工程 |
| **难度** | ⭐⭐⭐⭐ | ⭐⭐⭐ |

**关键差异**：
- ✅ FAA 更接近真实企业多系统集成场景
- ✅ 包含 4 个不同业务系统（PLM/ERP/MES/MRO）
- ✅ 目标是多个 Dossier 表而非单一大表
- ✅ 难度分级明确（简单/中等/困难）

---

## 💡 下一步建议

### 完成基准测试后

1. **分析结果**
   - 哪些表现好？哪些表现差？
   - PLM/ERP/MES/MRO 哪个系统最难匹配？
   - LLM 对哪类匹配提升最大？

2. **领域微调**（可选）
   - 如果效果不理想，可以考虑微调 mpnet
   - 使用 FAA 数据集中的合成数据训练
   - 参考 `algorithms/magneto/finetune/`

3. **对比不同 LLM**
   - llama3:8b vs qwen2.5:32b
   - 本地模型 vs GPT-4o-mini
   - 效果 vs 成本 trade-off

4. **优化超参数**
   - 调整 `topk`（LLM 重排的候选数）
   - 尝试不同的 `encoding_mode`
   - 测试不同的采样策略

---

## 📞 需要帮助？

1. **查看详细文档**
   ```
   FAA_航空数据集基准测试指南.md
   ```

2. **参考 GDC 实现**
   ```
   experiments/benchmarks/gdc_benchmark.py
   ```

3. **运行快速测试**
   ```powershell
   python test_faa_single.py
   ```

---

## ✅ 检查清单

运行前确认：

- [ ] Tailscale 已连接
- [ ] 远程服务器 Ollama 正常运行
- [ ] `data/magneto_faa/` 数据完整
- [ ] Python 环境已激活 (`py310-magneto`)
- [ ] 依赖包已安装 (`requirements.txt`)
- [ ] 测试脚本运行成功 (`test_faa_single.py`)

---

## 🎉 开始吧！

```powershell
# 第一步：快速测试
python test_faa_single.py

# 第二步：完整基准（如果测试成功）
python experiments\benchmarks\faa_benchmark.py `
    --embedding_model mpnet `
    --llm_model ollama/llama3:8b

# 第三步：分析结果
python -c "import pandas as pd; df=pd.read_csv('results/benchmarks/faa_aviation/faa_aviation-mpnet-header_values_default-ollama_llama3_8b.csv'); print(df.groupby('method')[['mrr','RecallAtGT','runtime']].mean())"
```

**预祝实验成功！** 🚀✈️

---

**创建时间**: 2026-01-08  
**脚本版本**: v1.0  
**基于**: GDC Benchmark 实现


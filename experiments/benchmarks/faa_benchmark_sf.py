"""
FAA 航空数据集 Similarity Flooding 混合匹配基准测试

本基准测试结合了：
1. Magneto 基于嵌入的列匹配
2. Valentine 的 Similarity Flooding 算法进行约束传播
3. 匈牙利算法进行一对一匹配

SF 算法通过模式图边传播相似度，利用外键关系改进多表匹配。
"""

import os
import sys
import pandas as pd
import time
import datetime
import pprint
import argparse
from typing import Dict, List, Optional, Tuple
from multiprocessing import Pool
from functools import partial

pp = pprint.PrettyPrinter(indent=4, sort_dicts=True)

project_path = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
sys.path.append(os.path.join(project_path))

from experiments.benchmarks.benchmark_utils import (
    compute_mean_ranking_reciprocal_adjusted,
    create_result_file,
    record_result,
    calculate_recall_at_k,
)
from algorithms.magneto.magneto import Magneto
from algorithms.similarity_flooding.sql_schema_parser import (
    SQLSchemaParser, SchemaInfo, parse_schema
)
from algorithms.similarity_flooding.sf_matcher import SimilarityFloodingMatcher
from algorithms.similarity_flooding.schema_graph import SchemaGraph

# Valentine 指标计算
try:
    from valentine import MatcherResults
except ImportError:
    # 如果 valentine 未安装，使用备选实现
    class MatcherResults(dict):
        def get_metrics(self, ground_truth):
            return {
                "Precision": 0, "F1Score": 0, "Recall": 0,
                "PrecisionTop10Percent": 0, "RecallAtSizeofGroundTruth": 0
            }
        def one_to_one(self):
            return MatcherResults({})


def load_sql_schemas(schema_dir: str) -> Dict[str, SchemaInfo]:
    """
    从 init-scripts 目录加载所有 SQL schema 文件
    
    Args:
        schema_dir: SQL schema 文件所在目录路径
        
    Returns:
        字典，映射 schema 名称到 SchemaInfo
    """
    schemas = {}
    
    # 文件前缀到 schema 名称的映射
    schema_mapping = {
        "01_plm": "plm",
        "02_erp": "erp", 
        "03_mes": "mes",
        "04_mro": "mro",
        "05_dossier": "dossier"
    }
    
    for filename in os.listdir(schema_dir):
        if filename.endswith("_schema.sql"):
            for prefix, name in schema_mapping.items():
                if filename.startswith(prefix):
                    filepath = os.path.join(schema_dir, filename)
                    print(f"加载 schema: {filepath}")
                    schema = parse_schema(filepath, name)
                    schemas[name] = schema
                    
                    # 打印 schema 统计信息
                    print(f"  - 表数量: {len(schema.tables)}")
                    total_cols = sum(len(t.columns) for t in schema.tables.values())
                    total_fks = sum(len(t.foreign_keys) for t in schema.tables.values())
                    print(f"  - 列数量: {total_cols}")
                    print(f"  - 外键数量: {total_fks}")
                    break
    
    return schemas


def get_source_schema_for_table(table_name: str, schemas: Dict[str, SchemaInfo]) -> Tuple[str, SchemaInfo]:
    """
    获取包含指定表的源 schema
    
    Args:
        table_name: 带前缀的表名（如 "plm_aircraft_item_master"）
        schemas: 已加载的 schema 字典
        
    Returns:
        元组 (schema_name, SchemaInfo)
    """
    # 从表名提取前缀
    prefix = table_name.split("_")[0].lower()
    
    if prefix in schemas:
        return prefix, schemas[prefix]
    
    # 备选：搜索所有 schema
    for name, schema in schemas.items():
        pure_table = table_name.replace(f"{prefix}_", "")
        if pure_table in schema.tables:
            return name, schema
    
    return None, None


def get_matcher(
    method: str,
    embedding_model: str = None,
    mode: str = "header_values_default",
    llm_model: str = None,
    source_schema: SchemaInfo = None,
    target_schema: SchemaInfo = None,
):
    """
    根据方法名返回对应的匹配器实例
    
    Args:
        method: 匹配器名称 (Magneto, MagnetoSF, MagnetoFT, MagnetoFTSF, MagnetoGPT, MagnetoFTGPT)
        embedding_model: 嵌入模型名称或路径
        mode: 列编码模式
        llm_model: LLM 模型名称
        source_schema: 源 schema（SF 匹配器需要）
        target_schema: 目标 schema（SF 匹配器需要）
    """
    if method == "Magneto":
        return Magneto(encoding_mode=mode, embedding_model=embedding_model)
    
    elif method == "MagnetoFT":
        model_path = os.path.join(project_path, "models", embedding_model)
        return Magneto(encoding_mode=mode, embedding_model=model_path)
    
    elif method == "MagnetoSF":
        # Similarity Flooding 匹配器
        if source_schema is None or target_schema is None:
            raise ValueError("MagnetoSF 需要 source_schema 和 target_schema")
        
        return SimilarityFloodingMatcher(
            source_schema=source_schema,
            target_schema=target_schema,
            embedding_model=embedding_model or "mpnet",
            encoding_mode=mode,
            use_bp_reranker=True,
        )
    
    elif method == "MagnetoFTSF":
        # 微调版 Similarity Flooding 匹配器
        if source_schema is None or target_schema is None:
            raise ValueError("MagnetoFTSF 需要 source_schema 和 target_schema")
        
        model_path = os.path.join(project_path, "models", embedding_model)
        return SimilarityFloodingMatcher(
            source_schema=source_schema,
            target_schema=target_schema,
            embedding_model=model_path,
            encoding_mode=mode,
            use_bp_reranker=True,
        )
    
    elif method == "MagnetoGPT":
        return Magneto(
            encoding_mode=mode,
            embedding_model=embedding_model,
            llm_model=llm_model,
            use_bp_reranker=False,
            use_gpt_reranker=True,
        )
    
    elif method == "MagnetoFTGPT":
        model_path = os.path.join(project_path, "models", embedding_model)
        return Magneto(
            encoding_mode=mode,
            embedding_model=model_path,
            llm_model=llm_model,
            use_bp_reranker=False,
            use_gpt_reranker=True,
        )
    
    else:
        raise ValueError(f"未知方法: {method}")


def load_faa_mappings(all_mappings_file: str) -> Dict[str, str]:
    """
    加载完整的 FAA 映射信息，构建源表到目标表的映射关系
    
    Returns:
        dict: {source_table: target_table} 映射字典
    """
    df = pd.read_csv(all_mappings_file)
    
    # 构建源表到目标表的映射（添加 dossier_ 前缀）
    source_to_target = {}
    for _, row in df.iterrows():
        source_table = row['source_table']
        target_table = row['target_table']
        
        # 统一添加前缀和后缀
        source_key = f"{row['source_database'].lower()}_{source_table}"
        target_key = f"dossier_{target_table}"
        
        if source_key not in source_to_target:
            source_to_target[source_key] = set()
        source_to_target[source_key].add(target_key)
    
    # 转换为主目标表（每个源表取第一个目标表）
    source_to_main_target = {}
    for src, targets in source_to_target.items():
        source_to_main_target[src] = list(targets)[0]
    
    return source_to_main_target


def process_table_pair_worker(
    args_tuple,
    matcher_name,
    embedding_model,
    MODE,
    llm_model,
    schema_dir,
    studies_path,
    target_path,
    gt_dict
):
    """
    Worker函数：在子进程中处理单个表对
    
    Args:
        args_tuple: (source_file, target_file, source_schema_name)
        其他参数: 匹配所需的配置
        
    Returns:
        dict: 包含匹配结果和元信息
    """
    source_file, target_file, source_schema_name = args_tuple
    
    try:
        # 1. 解析表名
        source_table_base = source_file.replace(".csv", "")
        target_table_name = target_file.replace(".csv", "")
        source_database = source_table_base.split("_")[0].upper()
        source_table_pure = source_table_base.replace(f"{source_database.lower()}_", "")
        target_table_pure = target_table_name.replace("dossier_", "")
        
        # 2. 加载数据
        df_source = pd.read_csv(os.path.join(studies_path, source_file))
        df_target = pd.read_csv(os.path.join(target_path, target_file))
        
        # 3. 检查Ground Truth
        table_pair_key = (source_table_base, target_table_name)
        has_gt = table_pair_key in gt_dict
        ground_truth = gt_dict.get(table_pair_key, [])
        
        # 4. 创建Matcher（每个进程独立加载schema和模型）
        from algorithms.similarity_flooding.sql_schema_parser import parse_schema
        
        # 根据schema名称找到对应的SQL文件
        schema_file_map = {
            "plm": "01_plm_schema.sql",
            "erp": "02_erp_schema.sql",
            "mes": "03_mes_schema.sql",
            "mro": "04_mro_schema.sql"
        }
        
        source_schema_file = schema_file_map.get(source_schema_name)
        if not source_schema_file:
            return {
                'source_table': source_table_base,
                'target_table': target_table_name,
                'has_gt': False,
                'ground_truth': [],
                'matches': {},
                'runtime': 0,
                'error': f"未知的源schema: {source_schema_name}"
            }
        
        source_schema = parse_schema(
            os.path.join(schema_dir, source_schema_file),
            source_schema_name
        )
        target_schema = parse_schema(
            os.path.join(schema_dir, "05_dossier_schema.sql"),
            "dossier"
        )
        
        matcher = get_matcher(
            matcher_name,
            embedding_model,
            MODE,
            llm_model,
            source_schema=source_schema,
            target_schema=target_schema,
        )
        
        # 5. 执行匹配
        start_time = time.time()
        source_dfs = {source_table_pure: df_source}
        target_dfs = {target_table_pure: df_target}
        
        matches_result = matcher.get_matches_with_hungarian(
            source_dfs,
            target_dfs,
            source_table_name=source_table_pure,
            target_table_name=target_table_pure
        )
        
        runtime = time.time() - start_time
        
        # 6. 转换结果格式
        if hasattr(matches_result, 'items'):
            matches = dict(matches_result)
        else:
            matches = matches_result
        
        return {
            'source_table': source_table_base,
            'target_table': target_table_name,
            'has_gt': has_gt,
            'ground_truth': ground_truth,
            'matches': matches,
            'runtime': runtime,
            'error': None
        }
        
    except Exception as e:
        import traceback
        return {
            'source_table': source_table_base if 'source_table_base' in locals() else source_file,
            'target_table': target_table_name if 'target_table_name' in locals() else target_file,
            'has_gt': False,
            'ground_truth': [],
            'matches': {},
            'runtime': 0,
            'error': f"{str(e)}\n{traceback.format_exc()}"
        }


def run_benchmark_sf_known_table(
    BENCHMARK: str = "faa_aviation_sf",
    DATASET: str = "faa_aviation",
    ROOT: str = "data/magneto_faa",
    MODE: str = "header_values_default",
    embedding_model: str = "mpnet",
    llm_model: str = "none",
    use_sf: bool = True,
    gpt_only: bool = False,
):
    """
    Known Table 模式：已知表映射关系，只评估列匹配
    输出每个表对的匹配结果（多行）
    
    Args:
        BENCHMARK: 基准名称
        DATASET: 数据集名称
        ROOT: 数据集根目录
        MODE: 列编码模式
        embedding_model: 嵌入模型名称
        llm_model: LLM 模型名称
        use_sf: 是否使用 Similarity Flooding
        gpt_only: 是否仅运行 GPT 模式
    """
    
    HEADER = [
        "benchmark",
        "dataset", 
        "source_database",
        "source_table",
        "target_table",
        "ncols_src",
        "ncols_tgt",
        "nrows_src",
        "nrows_tgt",
        "nmatches",
        "method",
        "runtime",
        "mrr",
        "Recall@20",
        "All_Precision",
        "All_F1Score",
        "All_Recall",
        "All_PrecisionTop10Percent",
        "All_RecallAtSizeofGroundTruth",
        "One2One_Precision",
        "One2One_F1Score",
        "One2One_Recall",
        "One2One_PrecisionTop10Percent",
        "One2One_RecallAtSizeofGroundTruth",
    ]
    
    results_dir = os.path.join(project_path, "results", "benchmarks", BENCHMARK)
    safe_llm_model = llm_model.replace("/", "_").replace(":", "_")
    safe_embedding_model = embedding_model.replace("/", "_").replace(":", "_").replace("\\", "_")
    
    sf_suffix = "-sf" if use_sf else ""
    experiment_name = f"{DATASET}-{safe_embedding_model}-{MODE}-{safe_llm_model}-known_table{sf_suffix}"
    
    results_dir = os.path.join(results_dir, experiment_name)
    
    if not os.path.exists(results_dir):
        os.makedirs(results_dir)
    
    result_file = os.path.join(results_dir, f"{experiment_name}.csv")
    print(f"结果文件: {result_file}")
    
    create_result_file(results_dir, result_file, HEADER)
    
    # 加载 SQL schema
    schema_dir = os.path.join(project_path, "data", "database", "init-scripts")
    print(f"\n{'='*60}")
    print("加载 SQL Schema 用于 Similarity Flooding...")
    print(f"{'='*60}\n")
    
    schemas = load_sql_schemas(schema_dir)
    target_schema = schemas.get("dossier")
    
    if target_schema is None:
        print("错误: 无法加载 dossier schema!")
        return
    
    print(f"\n成功加载 {len(schemas)} 个 schema。")
    
    # 加载映射
    all_mappings_file = os.path.join(ROOT, "ground-truth", "_all_mappings.csv")
    source_to_target = load_faa_mappings(all_mappings_file)
    
    print(f"\n发现 {len(source_to_target)} 个源表到目标表的映射关系\n")
    
    studies_path = os.path.join(ROOT, "source-tables")
    target_path = os.path.join(ROOT, "target-tables")
    gt_path = os.path.join(ROOT, "ground-truth")
    
    # 确定要运行的匹配器
    skip_gpt = llm_model is None or llm_model.lower() == "none"
    
    if gpt_only:
        matchers = ["MagnetoGPT"]
    elif use_sf:
        if embedding_model in ["mpnet", "roberta", "e5", "arctic", "minilm"]:
            matchers = ["Magneto", "MagnetoSF"]
        else:
            matchers = ["MagnetoFT", "MagnetoFTSF"]
    else:
        if embedding_model in ["mpnet", "roberta", "e5", "arctic", "minilm"]:
            matchers = ["Magneto"] if skip_gpt else ["Magneto", "MagnetoGPT"]
        else:
            matchers = ["MagnetoFT"] if skip_gpt else ["MagnetoFT", "MagnetoFTGPT"]
    
    # 处理每个 ground truth 文件
    for gt_file in sorted(os.listdir(gt_path)):
        if not gt_file.endswith(".csv") or gt_file.startswith("_"):
            continue
        
        print(f"\n{'='*80}")
        print(f"处理 {gt_file}")
        print(f"{'='*80}\n")
        
        source_table_base = gt_file.replace(".csv", "")
        
        if source_table_base not in source_to_target:
            print(f"警告: 无法找到 {source_table_base} 的目标表映射，跳过")
            continue
        
        target_table_name = source_to_target[source_table_base]
        
        source_file = os.path.join(studies_path, f"{source_table_base}.csv")
        target_file = os.path.join(target_path, f"{target_table_name}.csv")
        
        if not os.path.exists(source_file):
            print(f"警告: 源文件不存在 {source_file}，跳过")
            continue
        
        if not os.path.exists(target_file):
            print(f"警告: 目标文件不存在 {target_file}，跳过")
            continue
        
        df_source = pd.read_csv(source_file)
        df_target = pd.read_csv(target_file)
        
        gt_df = pd.read_csv(os.path.join(gt_path, gt_file))
        gt_df.dropna(inplace=True)
        
        ground_truth = list(gt_df.itertuples(index=False, name=None))
        
        if len(ground_truth) == 0:
            print(f"警告: {gt_file} 没有有效的 ground truth，跳过")
            continue
        
        source_database = source_table_base.split("_")[0].upper()
        source_table_pure = source_table_base.replace(f"{source_database.lower()}_", "")
        target_table_pure = target_table_name.replace("dossier_", "")
        
        print(f"源表: {source_table_base} ({df_source.shape[1]} 列, {df_source.shape[0]} 行)")
        print(f"  → 表名上下文: {source_table_pure}")
        print(f"目标表: {target_table_name} ({df_target.shape[1]} 列, {df_target.shape[0]} 行)")
        print(f"  → 表名上下文: {target_table_pure}")
        print(f"Ground Truth: {len(ground_truth)} 个匹配对\n")
        
        # 获取源 schema
        source_schema_name, source_schema = get_source_schema_for_table(
            source_table_base, schemas
        )
        
        if source_schema is None:
            print(f"警告: 无法找到 {source_table_base} 的 schema，仅使用 Magneto")
            matchers_for_table = [m for m in matchers if "SF" not in m]
        else:
            matchers_for_table = matchers
            print(f"使用源 schema: {source_schema_name}")
        
        for matcher_name in matchers_for_table:
            print(f"\n运行匹配器: {matcher_name}")
            print(f"  - 嵌入模型: {embedding_model}")
            print(f"  - LLM 模型: {llm_model}")
            
            # 检查是否已运行
            if os.path.exists(result_file):
                df_existing = pd.read_csv(result_file)
                if not df_existing[
                    (df_existing["method"] == matcher_name)
                    & (df_existing["source_table"] == source_table_base)
                ].empty:
                    print(f"  ⏭️  跳过 {matcher_name} - {source_table_base}（结果已存在）")
                    continue
            
            try:
                start_time = time.time()
                
                if "SF" in matcher_name:
                    # Similarity Flooding 匹配器
                    matcher = get_matcher(
                        matcher_name,
                        embedding_model,
                        MODE,
                        llm_model,
                        source_schema=source_schema,
                        target_schema=target_schema,
                    )
                    
                    # SF 需要将表数据作为字典提供
                    source_dfs = {source_table_pure: df_source}
                    target_dfs = {target_table_pure: df_target}
                    
                    matches_result = matcher.get_matches_with_hungarian(
                        source_dfs,
                        target_dfs,
                        source_table_name=source_table_pure,
                        target_table_name=target_table_pure
                    )
                    
                    # 转换为字典
                    if hasattr(matches_result, 'items'):
                        matches = dict(matches_result)
                    else:
                        matches = matches_result
                    
                else:
                    # 标准 Magneto 匹配器
                    matcher = get_matcher(
                        matcher_name, embedding_model, MODE, llm_model
                    )
                    matches = matcher.get_matches(
                        df_source, df_target,
                        source_table_name=source_table_pure,
                        target_table_name=target_table_pure
                    )
                
                end_time = time.time()
                runtime = end_time - start_time
                
                # 导出完整匹配对
                match_rows = []
                for ((src_table, src_col), (tgt_table, tgt_col)), score in matches.items():
                    match_rows.append({
                        "source_table": src_table,
                        "source_column": src_col,
                        "target_table": tgt_table,
                        "target_column": tgt_col,
                        "score": score,
                    })
                
                if match_rows:
                    match_df = pd.DataFrame(match_rows)
                    match_file = os.path.join(
                        results_dir,
                        f"{source_table_base}-{matcher_name}-matches.csv",
                    )
                    match_df.to_csv(match_file, index=False)
                
                # 计算指标
                matches_for_metrics = MatcherResults(matches)
                
                mrr_score = compute_mean_ranking_reciprocal_adjusted(
                    matches_for_metrics, ground_truth
                )
                
                recall_at_k = calculate_recall_at_k(matches_for_metrics, ground_truth)
                
                all_metrics = matches_for_metrics.get_metrics(ground_truth)
                recallAtGT = all_metrics["RecallAtSizeofGroundTruth"]
                
                print(f"  📊 结果:")
                print(f"     MRR: {mrr_score:.4f}")
                print(f"     RecallAtGT: {recallAtGT:.4f}")
                print(f"     Recall@20: {recall_at_k:.4f}")
                print(f"     运行时间: {runtime:.2f}秒")
                
                one2one_matches = matches_for_metrics.one_to_one()
                one2one_metrics = one2one_matches.get_metrics(ground_truth)
                
                # 导出一对一匹配结果
                gt_set = set(ground_truth)
                one2one_rows = []
                for ((src_table, src_col), (tgt_table, tgt_col)), score in one2one_matches.items():
                    one2one_rows.append({
                        "source_table": src_table,
                        "source_column": src_col,
                        "target_table": tgt_table,
                        "target_column": tgt_col,
                        "score": score,
                        "is_correct": (src_col, tgt_col) in gt_set,
                    })
                
                if one2one_rows:
                    one2one_df = pd.DataFrame(one2one_rows)
                    one2one_file = os.path.join(
                        results_dir,
                        f"{source_table_base}-{matcher_name}-one2one-matches.csv",
                    )
                    one2one_df.to_csv(one2one_file, index=False)
                
                ncols_src = str(df_source.shape[1])
                ncols_tgt = str(df_target.shape[1])
                nrows_src = str(df_source.shape[0])
                nrows_tgt = str(df_target.shape[0])
                nmatches = len(ground_truth)
                
                result = [
                    BENCHMARK,
                    DATASET,
                    source_database,
                    source_table_base,
                    target_table_name,
                    ncols_src,
                    ncols_tgt,
                    nrows_src,
                    nrows_tgt,
                    nmatches,
                    matcher_name,
                    runtime,
                    mrr_score,
                    recall_at_k,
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
                
            except Exception as e:
                print(f"  ❌ 运行 {matcher_name} 出错: {str(e)}")
                import traceback
                traceback.print_exc()
                continue
    
    print(f"\n\n{'='*80}")
    print(f"✅ FAA SF 基准测试完成（Known Table 模式）！")
    print(f"{'='*80}")
    print(f"结果已保存到: {result_file}")


def run_benchmark_sf_unknown_table(
    BENCHMARK: str = "faa_aviation_sf",
    DATASET: str = "faa_aviation",
    ROOT: str = "data/magneto_faa",
    MODE: str = "header_values_default",
    embedding_model: str = "mpnet",
    llm_model: str = "none",
    use_sf: bool = True,
    gpt_only: bool = False,
):
    """
    Unknown Table 模式：未知表映射关系，每个源表匹配所有目标表
    输出整个任务的总体表现（1行汇总结果）
    
    Args:
        BENCHMARK: 基准名称
        DATASET: 数据集名称
        ROOT: 数据集根目录
        MODE: 列编码模式
        embedding_model: 嵌入模型名称
        llm_model: LLM 模型名称
        use_sf: 是否使用 Similarity Flooding
        gpt_only: 是否仅运行 GPT 模式
    """
    
    HEADER = [
        "benchmark",
        "dataset",
        "method",
        "total_table_pairs",
        "gt_table_pairs",
        "total_gt_matches",
        "total_runtime_seconds",
        "mrr",
        "Recall@20",
        "All_Precision",
        "All_F1Score",
        "All_Recall",
        "All_PrecisionTop10Percent",
        "All_RecallAtSizeofGroundTruth",
        "One2One_Precision",
        "One2One_F1Score",
        "One2One_Recall",
        "One2One_PrecisionTop10Percent",
        "One2One_RecallAtSizeofGroundTruth",
    ]
    
    results_dir = os.path.join(project_path, "results", "benchmarks", BENCHMARK)
    safe_llm_model = llm_model.replace("/", "_").replace(":", "_")
    safe_embedding_model = embedding_model.replace("/", "_").replace(":", "_").replace("\\", "_")
    
    sf_suffix = "-sf" if use_sf else ""
    experiment_name = f"{DATASET}-{safe_embedding_model}-{MODE}-{safe_llm_model}-unknown_table{sf_suffix}"
    
    results_dir = os.path.join(results_dir, experiment_name)
    
    if not os.path.exists(results_dir):
        os.makedirs(results_dir)
    
    result_file = os.path.join(results_dir, f"{experiment_name}.csv")
    print(f"结果文件: {result_file}")
    
    create_result_file(results_dir, result_file, HEADER)
    
    # 加载 SQL schema
    schema_dir = os.path.join(project_path, "data", "database", "init-scripts")
    print(f"\n{'='*60}")
    print("加载 SQL Schema 用于 Similarity Flooding...")
    print(f"{'='*60}\n")
    
    schemas = load_sql_schemas(schema_dir)
    target_schema = schemas.get("dossier")
    
    if target_schema is None:
        print("错误: 无法加载 dossier schema!")
        return
    
    print(f"\n成功加载 {len(schemas)} 个 schema。")
    
    # 加载所有源表和目标表
    studies_path = os.path.join(ROOT, "source-tables")
    target_path = os.path.join(ROOT, "target-tables")
    gt_path = os.path.join(ROOT, "ground-truth")
    
    # 加载 ground truth 用于评估（但不用于选择表对）
    all_mappings_file = os.path.join(ROOT, "ground-truth", "_all_mappings.csv")
    ground_truth_df = pd.read_csv(all_mappings_file)
    
    # 构建 ground truth 字典 {(source_table, target_table): [(src_col, tgt_col), ...]}
    gt_dict = {}
    for _, row in ground_truth_df.iterrows():
        src_table = f"{row['source_database'].lower()}_{row['source_table']}"
        tgt_table = f"dossier_{row['target_table']}"
        key = (src_table, tgt_table)
        if key not in gt_dict:
            gt_dict[key] = []
        gt_dict[key].append((row['source_column'], row['target_column']))
    
    # 获取所有源表
    source_files = [f for f in os.listdir(studies_path) if f.endswith('.csv')]
    # 获取所有目标表
    target_files = [f for f in os.listdir(target_path) if f.endswith('.csv')]
    
    print(f"\n{'='*80}")
    print(f"Unknown Table 模式：全表对匹配")
    print(f"{'='*80}")
    print(f"源表数量: {len(source_files)}")
    print(f"目标表数量: {len(target_files)}")
    print(f"总表对数: {len(source_files) * len(target_files)}")
    print(f"{'='*80}\n")
    
    # 确定要运行的匹配器
    skip_gpt = llm_model is None or llm_model.lower() == "none"
    
    if gpt_only:
        matchers = ["MagnetoGPT"]
    elif use_sf:
        if embedding_model in ["mpnet", "roberta", "e5", "arctic", "minilm"]:
            matchers = ["Magneto", "MagnetoSF"]
        else:
            matchers = ["MagnetoFT", "MagnetoFTSF"]
    else:
        if embedding_model in ["mpnet", "roberta", "e5", "arctic", "minilm"]:
            matchers = ["Magneto"] if skip_gpt else ["Magneto", "MagnetoGPT"]
        else:
            matchers = ["MagnetoFT"] if skip_gpt else ["MagnetoFT", "MagnetoFTGPT"]
    
    total_table_pairs = len(source_files) * len(target_files)
    
    # 对每个匹配器运行完整评估
    for matcher_name in matchers:
        print(f"\n{'='*80}")
        print(f"运行匹配器: {matcher_name}")
        print(f"{'='*80}\n")
        
        # 检查是否已运行
        if os.path.exists(result_file):
            df_existing = pd.read_csv(result_file)
            if not df_existing[df_existing["method"] == matcher_name].empty:
                print(f"  ⏭️  跳过 {matcher_name}（已存在）")
                continue
        
        # 初始化累积变量
        all_matches = {}  # 合并所有有GT表对的匹配结果
        all_ground_truth = []  # 合并所有有GT表对的GT
        total_runtime = 0
        gt_pair_count = 0
        
        # SF匹配器使用4进程并行，Magneto使用串行（已足够快）
        if "SF" in matcher_name:
            # === 4进程并行处理 SF 匹配器 ===
            print(f"\n{'='*80}")
            print(f"使用 4进程并行 处理 {matcher_name}")
            print(f"{'='*80}\n")
            
            # 构建所有表对的参数列表
            table_pair_args = []
            for source_file in sorted(source_files):
                source_schema_name = source_file.split("_")[0]
                for target_file in sorted(target_files):
                    table_pair_args.append((
                        source_file,
                        target_file,
                        source_schema_name
                    ))
            
            print(f"准备并行处理 {len(table_pair_args)} 个表对...\n")
            
            # 创建worker函数（预填充固定参数）
            worker_func = partial(
                process_table_pair_worker,
                matcher_name=matcher_name,
                embedding_model=embedding_model,
                MODE=MODE,
                llm_model=llm_model,
                schema_dir=schema_dir,
                studies_path=studies_path,
                target_path=target_path,
                gt_dict=gt_dict
            )
            
            # 使用4进程并行处理
            print("开始4进程并行计算...\n")
            with Pool(processes=4) as pool:
                results = pool.map(worker_func, table_pair_args)
            
            # 合并结果
            print(f"\n{'='*80}")
            print(f"并行处理完成，开始合并结果...")
            print(f"{'='*80}\n")
            
            for result in results:
                if result['error']:
                    print(f"❌ {result['source_table']} <-> {result['target_table']}: {result['error'][:100]}")
                    continue
                
                print(f"✓ {result['source_table']} <-> {result['target_table']} "
                      f"[GT: {len(result['ground_truth'])}] - {result['runtime']:.2f}秒")
                
                if result['has_gt'] and len(result['ground_truth']) > 0:
                    gt_pair_count += 1
                    all_matches.update(result['matches'])
                    all_ground_truth.extend(result['ground_truth'])
                    total_runtime += result['runtime']
        
        else:
            # === 串行处理非SF匹配器（Magneto等） ===
            base_matcher = get_matcher(matcher_name, embedding_model, MODE, llm_model)
            
            for source_file in sorted(source_files):
                source_table_base = source_file.replace(".csv", "")
                source_database = source_table_base.split("_")[0].upper()
                source_table_pure = source_table_base.replace(f"{source_database.lower()}_", "")
                
                df_source = pd.read_csv(os.path.join(studies_path, source_file))
                
                for target_file in sorted(target_files):
                    target_table_name = target_file.replace(".csv", "")
                    target_table_pure = target_table_name.replace("dossier_", "")
                    
                    df_target = pd.read_csv(os.path.join(target_path, target_file))
                    
                    # 检查是否有 ground truth
                    table_pair_key = (source_table_base, target_table_name)
                    has_gt = table_pair_key in gt_dict
                    ground_truth = gt_dict.get(table_pair_key, [])
                    
                    print(f"匹配: {source_table_base} <-> {target_table_name}", end="")
                    if has_gt:
                        print(f" [GT: {len(ground_truth)}]", end="")
                    
                    try:
                        start_time = time.time()
                        matches = base_matcher.get_matches(
                            df_source, df_target,
                            source_table_name=source_table_pure,
                            target_table_name=target_table_pure
                        )
                        
                        runtime = time.time() - start_time
                        total_runtime += runtime
                        
                        print(f" - {runtime:.2f}秒")
                        
                        # 如果有 ground truth，累积到总结果中
                        if has_gt and len(ground_truth) > 0:
                            gt_pair_count += 1
                            all_matches.update(matches)
                            all_ground_truth.extend(ground_truth)
                            
                    except Exception as e:
                        print(f" - 错误: {str(e)}")
                        continue
        
        # 统一计算指标（将整个任务作为一个大匹配问题）
        print(f"\n{'='*80}")
        print(f"计算整体指标...")
        print(f"{'='*80}\n")
        
        # 将合并后的字典转换为 MatcherResults 对象
        all_matches_results = MatcherResults(all_matches)
        
        mrr_score = compute_mean_ranking_reciprocal_adjusted(all_matches_results, all_ground_truth)
        recall_at_k = calculate_recall_at_k(all_matches_results, all_ground_truth)
        all_metrics = all_matches_results.get_metrics(all_ground_truth)
        one2one_matches = all_matches_results.one_to_one()
        one2one_metrics = one2one_matches.get_metrics(all_ground_truth)
        
        print(f"  📊 整体结果:")
        print(f"     总表对数: {total_table_pairs}")
        print(f"     有GT表对数: {gt_pair_count}")
        print(f"     总GT匹配数: {len(all_ground_truth)}")
        print(f"     总运行时间: {total_runtime:.2f}秒")
        print(f"     MRR: {mrr_score:.4f}")
        print(f"     Recall@20: {recall_at_k:.4f}")
        print(f"     All RecallAtGT: {all_metrics['RecallAtSizeofGroundTruth']:.4f}")
        print(f"     One2One RecallAtGT: {one2one_metrics['RecallAtSizeofGroundTruth']:.4f}")
        
        # 输出1行结果
        result = [
            BENCHMARK,
            DATASET,
            matcher_name,
            total_table_pairs,
            gt_pair_count,
            len(all_ground_truth),
            total_runtime,
            mrr_score,
            recall_at_k,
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
        print(f"\n  ✓ {matcher_name} 完成！")
    
    print(f"\n\n{'='*80}")
    print(f"✅ FAA SF 基准测试完成（Unknown Table 模式）！")
    print(f"{'='*80}")
    print(f"结果已保存到: {result_file}")
    print(f"总表对数: {len(source_files) * len(target_files)}")


def run_benchmark(
    BENCHMARK: str = "faa_aviation_sf",
    DATASET: str = "faa_aviation",
    ROOT: str = "data/magneto_faa",
    MODE: str = "header_values_default",
    embedding_model: str = "mpnet",
    llm_model: str = "none",
    use_sf: bool = True,
    gpt_only: bool = False,
    eval_mode: str = "known_table",
):
    """
    运行 FAA 航空数据集 SF 基准测试（支持两种模式）
    
    Args:
        BENCHMARK: 基准名称
        DATASET: 数据集名称
        ROOT: 数据集根目录
        MODE: 列编码模式
        embedding_model: 嵌入模型名称
        llm_model: LLM 模型名称
        use_sf: 是否使用 Similarity Flooding
        gpt_only: 是否仅运行 GPT 模式
        eval_mode: 评估模式
            - "known_table": 已知表映射，只评估列匹配（快速）
            - "unknown_table": 未知表映射，匹配所有表对（任务级汇总）
    """
    if eval_mode == "known_table":
        return run_benchmark_sf_known_table(
            BENCHMARK, DATASET, ROOT, MODE, 
            embedding_model, llm_model, use_sf, gpt_only
        )
    elif eval_mode == "unknown_table":
        return run_benchmark_sf_unknown_table(
            BENCHMARK, DATASET, ROOT, MODE,
            embedding_model, llm_model, use_sf, gpt_only
        )
    else:
        raise ValueError(f"未知 eval_mode: {eval_mode}。使用 'known_table' 或 'unknown_table'")


def main():
    parser = argparse.ArgumentParser(description="运行 FAA 航空数据集 Similarity Flooding 基准测试")
    
    parser.add_argument(
        "--mode",
        type=str,
        help="列序列化模式",
        default="header_values_default",
    )
    parser.add_argument(
        "--embedding_model",
        type=str,
        help="嵌入模型名称或权重路径",
        default="mpnet",
    )
    parser.add_argument(
        "--llm_model",
        type=str,
        help="LLM 重排序器名称",
        default="none",
    )
    parser.add_argument(
        "--use_sf",
        action="store_true",
        default=True,
        help="启用 Similarity Flooding（默认开启）",
    )
    parser.add_argument(
        "--no_sf",
        action="store_true",
        help="禁用 Similarity Flooding（仅运行 Magneto）",
    )
    parser.add_argument(
        "--gpt_only",
        action="store_true",
        help="启用仅 GPT 重排模式",
    )
    parser.add_argument(
        "--eval_mode",
        type=str,
        choices=["known_table", "unknown_table"],
        default="known_table",
        help="评估模式：known_table（已知表映射，快速）或 unknown_table（未知表映射，任务级汇总）",
    )
    
    args = parser.parse_args()
    
    use_sf = not args.no_sf
    
    run_benchmark(
        MODE=args.mode,
        embedding_model=args.embedding_model,
        llm_model=args.llm_model,
        use_sf=use_sf,
        gpt_only=args.gpt_only,
        eval_mode=args.eval_mode,
    )


if __name__ == "__main__":
    main()

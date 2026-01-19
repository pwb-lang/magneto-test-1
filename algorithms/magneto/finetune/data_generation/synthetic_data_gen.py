import argparse
from openai import OpenAI
import json
import random
import os
import sys
import tqdm
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


class SemanticGenerator:
    def __init__(self, api_key, api_base=None):
        """
        初始化语义生成器
        
        Args:
            api_key: API密钥
            api_base: API地址（可选）
                - OpenAI: None（使用默认）
                - DeepSeek: "https://api.deepseek.com"
                - 其他兼容OpenAI的API
        """
        self.api_key = api_key
        
        # 支持自定义 API Base URL
        if api_base:
            self.client = OpenAI(api_key=self.api_key, base_url=api_base)
            print(f"  使用自定义 API: {api_base}")
        else:
            self.client = OpenAI(api_key=self.api_key)
            print(f"  使用 OpenAI 官方 API")

    def _generate_prompt(self, column_name, column_values, table_name=None):
        # 构造提示词（只针对列名生成变体，表名在元数据中）
        display_name = f"{table_name}.{column_name}" if table_name else column_name
        
        if len(column_values) > 0:
            prompt = f"Given the table column '{display_name}' with values {column_values}, \
generate three alternative column names that adhere to typical database naming conventions such as underscores and abbreviations. \
Additionally, provide distinct, technically correct synonyms, variants, or abbreviations for the listed values \
For columns with numerical or datetime data, generate random numbers or dates appropriate to the column's semantic meaning. \
Ensure that each set does not exceed 15 values. \
Format your output as follows: \
alternative_name_1, value1, value2, value3, ...; alternative_name_2, value1, value2, value3, ...; alternative_name_3, value1, value2, value3, ... \
Ensure your response excludes additional information and quotations."
        else:
            prompt = f"Given the table column '{display_name}', generate three alternative column names that adhere to typical database naming conventions such as underscores and abbreviations. \
Additionally, suggest distinct, technically accurate values appropriate for the data type of the column. \
Ensure that each set does not exceed 15 values. \
Format your output as follows: \
alternative_name_1, value1, value2, value3, ...; alternative_name_2, value1, value2, value3, ...; alternative_name_3, value1, value2, value3, ... \
Ensure your response excludes additional information and quotations."
        return prompt

    def get_semantic_matches(
        self, column_name, column_values, table_name=None, model="gpt-4o-mini"
    ):
        """生成语义变体，只对列名变化，不改变表名"""
        prompt = self._generate_prompt(column_name, column_values, table_name)
        messages = [
            {
                "role": "system",
                "content": "You are an AI trained for generating alternative table column names and appropriate value variants",
            },
            {
                "role": "user",
                "content": prompt,
            },
        ]
        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.3,
        )
        matches_content = response.choices[0].message.content
        matches = matches_content.split("; ")
        alternative_name_values = {}
        
        for match in matches:
            match = match.replace("\n", "")
            alternative_name, values = match.split(", ", 1)
            values = values.split(", ")
            # 变体列名不包含表名（表名在元数据中）
            alternative_name_values[alternative_name] = values
        
        return alternative_name_values


class ExactGenerator:
    def __init__(self, threshold=1):
        self.threshold = threshold

    def get_exact_matches(self, column_name, column_values, table_name=None):
        """生成精确变体（结构增强），不改变表名"""
        value_size = len(column_values)
        
        # with probability(0.3) replace a random character in the column name
        if random.random() < 0.3 or value_size < self.threshold:
            alternative_column_name = list(column_name)
            alternative_column_name[
                random.randint(0, len(alternative_column_name) - 1)
            ] = random.choice("abcdefghijklmnopqrstuvwxyz0123456789 ")
            alternative_column_name = "".join(alternative_column_name)
        else:
            alternative_column_name = column_name
        
        if value_size < self.threshold:
            return {
                f"{column_name}_1": [],
                f"{alternative_column_name}_2": [],
            }
        return {
            f"{column_name}_1": random.sample(
                column_values, random.randint(1, min(value_size, 15))
            ),
            f"{alternative_column_name}_2": random.sample(
                column_values, random.randint(1, min(value_size, 15))
            ),
        }


def generate_matches(dataset, unique_columns_with_meta, llm_model="gpt-4o-mini", api_key=None, api_base=None):
    """
    生成训练数据的匹配对
    
    Args:
        dataset: 数据集名称
        unique_columns_with_meta: {column_name: {"table": table_name, "values": [...]}}
        llm_model: LLM模型名称（如 gpt-4o-mini, deepseek-chat, gpt-5-mini）
        api_key: API密钥
        api_base: API地址（如 DeepSeek: "https://api.deepseek.com"）
    """
    from pathlib import Path
    
    # 使用项目根目录的data/synthetic路径
    project_root = Path(__file__).parent.parent.parent.parent.parent
    output_dir = project_root / "data" / "synthetic"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    file_path = output_dir / f"{dataset}_synthetic_matches.json"
    matches = {}
    
    if file_path.exists():
        with open(file_path, "r", encoding='utf-8') as file:
            matches = json.load(file)
        print(f"加载已有数据: {len(matches)} 个列")

    exact_generator = ExactGenerator()
    semantic_generator = SemanticGenerator(api_key, api_base)
    
    total_columns = len(unique_columns_with_meta)
    processed = len(matches)
    
    print(f"\n开始生成训练数据:")
    print(f"  LLM 模型: {llm_model}")
    print(f"  总列数: {total_columns}")
    print(f"  已完成: {processed}")
    print(f"  待处理: {total_columns - processed}")
    print(f"  输出文件: {file_path}")
    print(f"\n注意: 每个列需要调用一次 API，预计费用 ${total_columns * 0.01:.2f}")
    print("="*60)

    for column_name, col_meta in tqdm.tqdm(unique_columns_with_meta.items(), desc="生成训练数据"):
        if column_name in matches:
            continue

        table_name = col_meta["table"]
        column_values = col_meta["values"]

        # 初始化该列的增强数据，添加table元数据
        matches[column_name] = {
            "table": table_name,  # 保存表名元数据
            "exact": {}, 
            "semantic": {}, 
            "original": {}
        }

        values = (
            column_values
            if len(column_values) < 15
            else random.sample(column_values, 15)
        )
        matches[column_name]["original"] = {column_name: values}

        # 生成精确匹配变体（结构增强）
        exact_matches = exact_generator.get_exact_matches(column_name, column_values, table_name)
        if exact_matches:
            matches[column_name]["exact"].update(exact_matches)

        # 生成语义匹配变体（LLM增强）
        try:
            while True:
                semantic_matches = semantic_generator.get_semantic_matches(
                    column_name, column_values, table_name, model=llm_model
                )
                if len(semantic_matches) == 3:
                    break
            if semantic_matches:
                matches[column_name]["semantic"].update(semantic_matches)
        except Exception as e:
            print(f"\n警告: 列 {column_name} ({table_name}) 生成语义变体失败: {e}")
            # 继续处理其他列

        # 每处理一个列就保存一次（防止中断丢失数据）
        with open(file_path, "w", encoding='utf-8') as file:
            json.dump(matches, file, indent=2, ensure_ascii=False)
    
    print(f"\n生成完成! 共 {len(matches)} 个列的训练数据")
    print(f"保存路径: {file_path}")


def extract_unique_columns(file_path):

    df = pd.read_csv(file_path, low_memory=False)

    unique_columns = {}

    for column in df.columns:
        value_counts = df[column].value_counts()
        if len(value_counts) > 50:
            value_counts = value_counts.head(50)
        unique_columns[column] = value_counts.index.tolist()

    return unique_columns


def main():
    parser = argparse.ArgumentParser(
        description="使用LLM生成列的语义变体，用于训练数据增强"
    )
    parser.add_argument(
        "--dataset",
        default="gdc",
        help="数据集名称 (gdc, wikidata, magellan, faa, chembl, opendata, tpc)",
    )
    parser.add_argument(
        "--model",
        default="gpt-4o-mini",
        help="LLM模型名称（如 gpt-4o-mini, deepseek-chat, gpt-5-mini）",
    )
    parser.add_argument(
        "--api_key",
        default=None,
        help="API密钥（默认从环境变量 OPENAI_API_KEY 读取）",
    )
    parser.add_argument(
        "--api_base",
        default=None,
        help="API地址（如 DeepSeek: https://api.deepseek.com，默认使用OpenAI官方地址）",
    )
    args = parser.parse_args()
    
    dataset = args.dataset
    llm_model = args.model
    api_key = args.api_key or os.environ.get("OPENAI_API_KEY")
    api_base = args.api_base
    
    # 检查 API Key
    if not api_key:
        print("错误: 未设置 API Key")
        print("请通过以下方式之一提供:")
        print("  1. 环境变量: export OPENAI_API_KEY='your-key'")
        print("  2. 命令行参数: --api_key 'your-key'")
        exit(1)
    
    print(f"数据集: {dataset}")
    print(f"LLM 模型: {llm_model}")
    if api_base:
        print(f"API 地址: {api_base}")

    # 支持从 data/unique_columns/ 读取的数据集
    if dataset in ["faa"]:  # FAA使用新格式（带表名元数据）
        from pathlib import Path
        project_root = Path(__file__).parent.parent.parent.parent.parent
        unique_cols_path = project_root / "data" / "unique_columns" / f"{dataset}_unique_columns.json"
        
        try:
            with open(unique_cols_path, "r", encoding='utf-8') as f:
                unique_columns_with_meta = json.load(f)
            print(f"成功加载 {len(unique_columns_with_meta)} 个列从 {unique_cols_path}")
            print(f"数据格式: 新格式（包含表名元数据）")
        except FileNotFoundError:
            print(f"错误: 文件不存在 {unique_cols_path}")
            print(f"请先运行 generate_faa_unique_columns.py 生成该文件")
            exit()
        
        generate_matches(dataset, unique_columns_with_meta, llm_model, api_key, api_base)
        
    elif dataset in ["gdc", "wikidata", "magellan"]:  # 旧格式（无表名）
        from pathlib import Path
        project_root = Path(__file__).parent.parent.parent.parent.parent
        unique_cols_path = project_root / "data" / "unique_columns" / f"{dataset}_unique_columns.json"
        
        try:
            with open(unique_cols_path, "r", encoding='utf-8') as f:
                unique_columns = json.load(f)
            print(f"成功加载 {len(unique_columns)} 个列从 {unique_cols_path}")
            print(f"数据格式: 旧格式（无表名）")
            
            # 转换为新格式
            unique_columns_with_meta = {
                col: {"table": None, "values": vals}
                for col, vals in unique_columns.items()
            }
            generate_matches(dataset, unique_columns_with_meta, llm_model, api_key, api_base)
        except FileNotFoundError:
            print(f"错误: 文件不存在 {unique_cols_path}")
            exit()
    else:
        # Valentine其他数据集
        dataset_dict = {
            "chembl": "Chembl",
            "opendata": "Opendata-base",
            "tpc": "TPCH-base",
        }
        file_path = f"model_generation_valentine/{dataset_dict[dataset]}.csv"
        unique_columns = extract_unique_columns(file_path)
        
        # 转换为新格式
        unique_columns_with_meta = {
            col: {"table": None, "values": vals}
            for col, vals in unique_columns.items()
        }
        generate_matches(dataset, unique_columns_with_meta, llm_model, api_key, api_base)


if __name__ == "__main__":
    main()

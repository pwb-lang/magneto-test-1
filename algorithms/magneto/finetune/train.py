import argparse
import json
import torch
import numpy as np
from torch.utils.data import DataLoader
from sentence_transformers import SentenceTransformer, losses

from tqdm import tqdm

import os
import sys

# 获取当前脚本所在目录 (algorithms/magneto/finetune)
current_dir = os.path.dirname(os.path.abspath(__file__))
# 获取项目根目录 (向上3级)
project_root = os.path.abspath(os.path.join(current_dir, "../../../"))

# 将项目根目录添加到 sys.path，以便能导入 algorithms 包
if project_root not in sys.path:
    sys.path.append(project_root)

# 将当前目录添加到 sys.path，以便能导入 dataset 等同级模块
if current_dir not in sys.path:
    sys.path.append(current_dir)

from train_utils import SimCLRLoss, BalancedBatchSampler, sentence_transformer_map
from eval import evaluate_metrics
from dataset import CustomDataset


def train_model(
    model,
    num_classes,
    data_loader,
    optimizer,
    model_path,
    loss_type="triplet",
    margin=1,
    epochs=100,
):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    model.train()

    best_accuracy = 0
    if loss_type == "triplet":
        loss_fn = losses.BatchHardTripletLoss(
            model=model,
            margin=margin,
            distance_metric=losses.BatchHardTripletLossDistanceFunction.cosine_distance,
        )
    elif loss_type == "simclr":
        loss_fn = SimCLRLoss(
            model=model,
            temperature=0.5,
        )

    for epoch in range(epochs):
        total_loss = 0
        for batch in tqdm(data_loader, desc=f"Epoch {epoch+1}/{epochs}", unit="batch"):

            texts, labels = batch
            labels = torch.tensor(labels, dtype=torch.float, device=device)

            optimizer.zero_grad()

            sentence_features = model.tokenize(texts)
            sentence_features = [
                {k: v.to(device) for k, v in sentence_features.items()}
            ]
            loss = loss_fn(sentence_features, labels)

            loss.backward()
            optimizer.step()
            total_loss += loss.item()

        avg_loss = total_loss / len(data_loader)
        # 可改为 evaluate_recall_at_ground_truth(model, data_loader, device)
        # 或 evaluate_top_k(model, data_loader, device, k=1)
        accuracy, recall_at_ground_truth, mrr = evaluate_metrics(
            model, data_loader, device, fixed_k=1
        )
        # print(f"Epoch {epoch+1}, Loss: {avg_loss}, Val Accuracy: {validation_accuracy}")
        print(
            f"Epoch {epoch+1}, Loss: {avg_loss}, Val Accuracy: {accuracy}, Recall at Ground Truth: {recall_at_ground_truth}, MRR: {mrr}"
        )
        # 若需要自定义指标，可调整该融合方式
        validation_accuracy = (recall_at_ground_truth + mrr) / 2
        # Save best model
        if validation_accuracy > best_accuracy:
            best_accuracy = validation_accuracy
            torch.save(model.state_dict(), model_path)
            print(f"Saved new best model with accuracy: {best_accuracy}")

    print("Training complete with best accuracy:", best_accuracy)


def main():
    parser = argparse.ArgumentParser(
        description="使用预训练模型匹配源表与目标表的列。"
    )
    parser.add_argument(
        "--dataset",
        default="gdc",
        help="数据集名称，用于选择对应合成列",
    )
    parser.add_argument(
        "--model_type",
        default="mpnet",
        help="底座模型，可选 roberta / mpnet",
    )
    parser.add_argument(
        "--serialization",
        default="header_values_repeat",
        help=(
            "列序列化方式，支持 header_values_default/header_values_prefix/"
            "header_values_repeat/header_only/header_values_verbose 等"
        ),
    )
    parser.add_argument(
        "--augmentation",
        default="exact_semantic",
        help="增广类型，可选 exact / semantic / exact_semantic",
    )
    parser.add_argument(
        "--epochs",
        type=int,
        default=30,
        help="训练轮数",
    )
    parser.add_argument(
        "--batch_size",
        type=int,
        default=64,
        help="训练批大小",
    )
    parser.add_argument(
        "--loss_type",
        default="triplet",
        choices=["triplet", "simclr"],
        help="损失类型，可选 triplet 或 simclr",
    )
    parser.add_argument(
        "--margin",
        type=float,
        default=0.5,
        help="Triplet Loss 的 margin",
    )

    args = parser.parse_args()

    # 使用项目根目录下的 data 路径
    file_path = os.path.join(project_root, f"data/synthetic/{args.dataset}_synthetic_matches.json")
    if not os.path.exists(file_path):
        # 如果找不到，尝试相对于当前目录查找（兼容旧习惯）
        file_path = f"data/synthetic/{args.dataset}_synthetic_matches.json"
    
    print(f"Loading data from: {file_path}")
    with open(file_path, "r", encoding='utf-8') as file:
        data = json.load(file)

    dataset = CustomDataset(
        data,
        model_type=args.model_type,
        serialization=args.serialization,  # 使用命令行参数
        augmentation=args.augmentation,    # 使用命令行参数
    )

    labels = dataset.labels
    n_classes = len(np.unique(labels))
    balanced_sampler = BalancedBatchSampler(
        labels, batch_size=args.batch_size, n_samples_per_class=2
    )
    data_loader = DataLoader(
        dataset,
        batch_sampler=balanced_sampler,
        collate_fn=lambda x: ([d[0] for d in x], [d[1] for d in x]),
    )

    model = SentenceTransformer(sentence_transformer_map[args.model_type])
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-5, weight_decay=0.5)

    # 使用项目根目录下的 models 路径
    models_dir = os.path.join(project_root, "models")
    if not os.path.exists(models_dir):
        os.makedirs(models_dir)

    loss_type = args.loss_type
    model_path = (
        os.path.join(models_dir, f"{args.model_type}-{args.dataset}-{args.serialization}-{args.augmentation}-{str(args.batch_size)}-{str(args.margin)}.pth")
        if loss_type == "triplet"
        else os.path.join(models_dir, f"{args.model_type}-{args.dataset}-{args.serialization}-{args.augmentation}-simclr.pth")
    )
    print(f"Training model using {args.model_type} on {args.dataset} dataset")
    print(f"Epochs: {args.epochs}, Batch size: {args.batch_size}")
    train_model(
        model,
        n_classes,
        data_loader,
        optimizer,
        model_path,
        loss_type=loss_type,
        epochs=args.epochs,
    )


if __name__ == "__main__":
    main()

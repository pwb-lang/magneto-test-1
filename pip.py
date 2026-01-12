from sentence_transformers import SentenceTransformer

model = SentenceTransformer("sentence-transformers/all-mpnet-base-v2")
embeddings = model.encode(["患者年龄", "性别", "诊断结果"])

print("向量形状：", embeddings.shape)
print("前两个向量余弦相似度：", float(embeddings[0] @ embeddings[1]))
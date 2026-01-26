# **关系数据库模式匹配中的结构化图传播算法研究：针对PostgreSQL环境的Similarity Flooding实现蓝图**

## **执行摘要**

在异构数据集成领域，模式匹配（Schema Matching）始终是一个核心挑战。当前的学术前沿——如Magneto框架所代表的方法——主要集中于利用大语言模型（LLMs）和小语言模型（SLMs）来解决扁平化、非结构化数据（如CSV文件）中的语义模糊问题。然而，这种基于语义嵌入（Embedding）和文本生成的路径，往往忽视了关系数据库管理系统（RDBMS）中蕴含的丰富结构化信息。

本研究报告针对特定的技术场景：基于Docker容器化的PostgreSQL数据库环境，具备完整的参照完整性约束（主键与外键）。在此场景下，单纯依赖文本相似度或向量嵌入是对数据拓扑价值的浪费。本报告提出并论证了一种基于经典Similarity Flooding（SF）算法的深度实现方案，专门针对能够导出JSON元数据的PostgreSQL环境进行适配。

通过将数据库模式（Schema）转换为有向标记图（Directed Labeled Graph），利用外键（Foreign Key）作为强拓扑连接，并以Levenshtein距离作为初始相似度注入（Initial Mapping），我们可以构建一个迭代的“不动点计算”（Fixpoint Computation）系统。该系统利用图的同构性（Isomorphism）来传播相似度，使得即使在列名模糊（如 id 对 user\_ref）的情况下，也能通过结构上下文（如“被订单表引用的列”）推导出正确的匹配关系。

## ---

**1\. 绪论：从文本语义到结构拓扑的范式转移**

### **1.1 Magneto范式的局限性与RDBMS的结构优势**

在当前的数据管理文献中，以Magneto为代表的框架通过“检索（Retrieval）- 重排序（Reranking）”的两阶段管道处理模式匹配问题 1。Magneto利用预训练语言模型（如MPNet）生成列的向量表示，并通过LLM（如GPT-4）进行最终判定。这种方法在处理“野外数据”（Data in the wild），即缺乏规范约束的CSV文件或Web表格时表现优异，因为它能够捕捉“PatientAge”与“AgeAtDiagnosis”之间的语义关联。

然而，用户的场景与Magneto存在本质区别。PostgreSQL数据库不仅仅是数据的容器，它是逻辑约束的集合。在Docker环境中模拟的数据库通过系统目录（System Catalog，如pg\_catalog）严格定义了实体间的关系。

* **Magneto的盲区**：扁平文件匹配器通常将表格视为孤立的实体，忽略了表与表之间的引用关系。  
* **结构化数据的优势**：在RDBMS中，外键（Foreign Key, FK）不仅是约束，更是语义桥梁。如果表A与表B存在FK关系，而表A'与表B'也存在FK关系，且A与A'相似，那么B与B'相似的概率将显著提升。这就是“相似度泛滥”（Similarity Flooding）的核心假设：**如果两个节点的邻居是相似的，那么这两个节点也是相似的** 2。

### **1.2 研究目标与技术路径**

本报告旨在为用户提供一套详尽的技术蓝图，用于模仿并实现Melnik等人提出的Similarity Flooding算法。不同于通用的图匹配，本方案专门针对PostgreSQL导出的JSON元数据进行优化。核心任务是将SQL的DDL（数据定义语言）构造精确映射为图论中的**节点（Nodes）和边（Edges）**，并定义\*\*初始映射（Initial Mapping）\*\*的计算逻辑。

## ---

**2\. 节点构建策略：将SQL元数据映射为图元素**

Similarity Flooding算法的第一步是将源模式（Source Schema, ![][image1]）和目标模式（Target Schema, ![][image2]）转换为有向标记图 ![][image3] 和 ![][image4]。在Melnik的原始论文及后续的OIM（Open Information Model）规范中，图的节点并不直接等同于“表”或“列”的名称，而是分为**标识符节点（Identifier Nodes）和字面量节点（Literal Nodes）** 2。

针对PostgreSQL导出的JSON数据，我们需要构建以下五类核心节点。

### **2.1 标识符节点（Identifier Nodes）**

标识符节点代表了模式中的抽象实体。它们是相似度传播的载体，通常没有内在的文本含义，其语义由其连接关系定义。

| 节点类型 | 对应SQL元素 | 建模逻辑与JSON映射建议 |
| :---- | :---- | :---- |
| **Table Node** | 关系表 (Relation) | 为JSON中的每个表对象分配一个全局唯一的整数ID。例如，Table\_Users 映射为节点 N1。 |
| **Column Node** | 属性列 (Attribute) | 为每个字段分配唯一ID。注意：不同表中的同名列（如多个表都有 created\_at）必须是**不同**的节点，否则会破坏拓扑结构。 |
| **Type Node** | 数据类型 (Data Type) | **关键差异点**：数据类型应被视为**共享节点**。如果源模式和目标模式都包含 INTEGER 类型，它们应该指向同一个（或预先匹配的）Type Node。这允许“类型兼容性”作为相似度传播的一个通道 5。 |
| **Constraint Node** | 主键/外键约束 | **推荐的高级实现**：不要仅仅用边来表示约束。创建一个显式的节点（如 FK\_Node\_12）来代表一个外键关系。这对于处理复合主键（Composite Keys）至关重要，因为一个约束可能涉及多个列。 |

### **2.2 字面量节点（Literal Nodes）**

字面量节点存储实际的字符串值（如表名、列名）。这是Levenshtein距离计算的唯一场所。

* **设计原则**：将名称从实体中分离。Table Node 本身不包含字符串 "Users"，而是通过一条 name 边连接到 Literal Node "Users"。  
* **优势**：这种分离允许算法处理同义词。如果 "Client" 和 "Customer" 在字面量层被判定为相似，这种相似度会通过边传播回对应的Table Node。

### **2.3 JSON到节点的转换示例**

假设PostgreSQL导出的JSON片段如下：

JSON

{  
  "table": "orders",  
  "columns": \[  
    {"name": "id", "type": "uuid", "pk": true},  
    {"name": "user\_id", "type": "int", "fk": "users.id"}  
  \]  
}

**图节点构建：**

1. 创建一个 **Table Node** (T\_Orders)。  
2. 创建一个 **Literal Node** (L\_Orders \= "orders")。  
3. 创建两个 **Column Node** (C\_ID, C\_UserID)。  
4. 创建两个 **Literal Node** (L\_ID="id", L\_UserID="user\_id")。  
5. 引用（或创建）两个 **Type Node** (Type\_UUID, Type\_INT)。  
6. 创建一个 **Constraint Node** (FK\_Ord\_Usr) 代表外键约束。

## ---

**3\. 边与模式关系的构建：定义传播路径**

边（Edges）定义了相似度如何在节点间流动。Similarity Flooding算法要求 ![][image3] 和 ![][image4] 中的边必须具有\*\*相同的标签（Label）\*\*才能在成对连接图（PCG）中形成映射 6。如果源图使用标签 has\_col 而目标图使用 contains\_column，算法将彻底失效。因此，必须制定严格的标签标准化协议。

### **3.1 基础结构边（Schema Containment & Attributes）**

| 边标签 (Label) | 源节点 (Source) | 目标节点 (Target) | 语义描述 |
| :---- | :---- | :---- | :---- |
| **has\_column** | Table Node | Column Node | 定义表的包含关系。相似度从表流向列，反之亦然。 |
| **name** | Table/Column | Literal Node | 连接实体与其名称。这是初始Levenshtein分数的入口。 |
| **has\_type** | Column Node | Type Node | 定义列的数据类型约束。 |
| **is\_key** | Constraint(PK) | Column Node | 定义列为主键的一部分。 |

### **3.2 外键关系的深度建模（The Foreign Key Topology）**

用户特别询问了如何模仿外键关系。在简单的实现中，外键可能只是一条从表到表的边。但在高精度匹配中，特别是为了复现Melnik的SQL2Graph逻辑，我们需要构建一个**子图结构**来表达外键 2。

**推荐的FK子图结构：**

不要简单地画一条线。应构建以下四类边来完整描述一个外键关系 ![][image5]（从 表A.列a 指向 表B.列b）：

1. **fk\_source\_table**: Constraint Node (R) ![][image6] Table Node (A)  
2. **fk\_target\_table**: Constraint Node (R) ![][image6] Table Node (B)  
3. **fk\_source\_col**: Constraint Node (R) ![][image6] Column Node (a)  
4. **fk\_target\_col**: Constraint Node (R) ![][image6] Column Node (b)

**这种结构的深刻含义：**

在成对连接图（PCG）中，如果源模式的FK结构与目标模式的FK结构相同，算法会形成一个强连通的传播环路。

* **情景**：源模式有 Orders \-\> Users，目标模式有 Purchases \-\> Customers。  
* **传播流**：如果算法猜测 Orders ![][image7] Purchases 且 Users ![][image7] Customers，那么中间的 FK Constraint Node 也会获得高相似度。进而，这个高相似度会通过 fk\_source\_col 和 fk\_target\_col 边，强力推动 Orders.user\_id 与 Purchases.customer\_id 的匹配。  
* **结论**：这种结构利用拓扑一致性解决了列名可能完全不同（如 user\_ref vs cust\_id）的问题，这是单纯基于文本的Magneto难以做到的。

### **3.3 边的方向性与逆向边（Inverse Edges）**

Similarity Flooding的一个关键步骤是构建**诱导传播图（Induced Propagation Graph, IPG）**。在IPG中，每条原始边都会被添加一条**逆向边** 7。

* 正向边允许相似度从“表”流向“列”（上下文影响内容）。  
* 逆向边允许相似度从“列”流向“表”（内容影响上下文）。  
* **实施建议**：在构建图的阶段，只需构建正向边。在算法的矩阵构建阶段，自动生成逆向边（即矩阵转置或显式添加 ![][image8] 边）。

## ---

**4\. 初始分数与Levenshtein距离的集成策略**

初始映射（Initial Mapping, ![][image9]）是整个不动点迭代的“启动能量”。如果 ![][image9] 全为0，算法将不会产生任何结果。用户选择使用Levenshtein距离是一个符合经典SF实现的决定，但需要注意其在图模型中的具体应用位置。

### **4.1 仅在字面量节点上计算**

不要尝试计算 Table Node 之间的Levenshtein距离，因为它们是抽象ID。计算仅发生在 Literal Node 之间。

**计算公式：**

对于源图中的字面量节点 ![][image10] 和目标图中的字面量节点 ![][image11]：

![][image12]  
该公式将距离转换为 $$ 的相似度区间，其中1表示完全匹配。

### **4.2 初始概率分布矩阵 (![][image9])**

![][image9] 是一个维度为 ![][image13] 的矩阵（或向量，取决于展平方式）。

* 对于所有 ![][image14] 对，填入上述计算的相似度。  
* 对于所有非字面量节点对（如表对表、列对列），初始值设为 **0**（或者一个极小的常数 ![][image15]，如0.01，以防止断连，但经典SF通常依赖传播）。  
* **特殊处理 \- 类型节点**：对于 Type Node，如果两端都是 INTEGER，初始相似度应设为 **1.0**。这是强约束，能够引导列的匹配（整数列更倾向于匹配整数列）。

### **4.3 第一次迭代的传播效应**

在算法运行的第一轮迭代中，Literal Node 上的高分值会通过 name 边的逆向边（label\_of），传播给对应的 Table Node 或 Column Node。

* *效果*：如果 L\_Orders ![][image7] L\_Purchases (Score 0.8)，那么在Iteration 1后，Table\_Orders 与 Table\_Purchases 这一对节点将获得分数提升。这正是将文本相似度转化为结构相似度的关键一步。

## ---

**5\. 算法实现核心：成对连接图与不动点计算**

### **5.1 成对连接图 (PCG) 的构建原理**

PCG是SF算法的核心数据结构。它的节点是源图节点与目标图节点的**对（Pair）**。

* ![][image16]  
* 仅当 ![][image3] 中存在边 ![][image17] 且 ![][image4] 中存在边 ![][image18] 时，PCG中才存在一条边：![][image19]。

**针对Docker数据的意义**：

这意味着，只有当源表和目标表都具有相同类型的结构关系时（例如，都有一个指向整数类型的 has\_type 边，或者都有一个作为外键源头的 fk\_source\_table 边），相似度才会传播。外键关系的存在极大地修剪了PCG的搜索空间，排除了结构不兼容的匹配，从而提高了精度。

### **5.2 传播系数（Propagation Coefficients）与加权**

在IPG中，每条边都有一个权重 ![][image20]，决定了源节点对有多少相似度“流”向目标节点对。Melnik建议使用**加权平均**策略：

![][image21]  
或者更精细地，根据边类型进行归一化。

**针对PostgreSQL的优化策略**：

建议对外键相关的边（references, fk\_source\_col）赋予**更高的权重**。

* 理由：外键是强语义约束，比单纯的列名相似度更可靠。如果两个列都参与了相似的外键结构，它们匹配的概率应被放大。可以手动设置一个增强因子（如 ![][image22]），在归一化前提升FK边的权重 7。

### **5.3 迭代公式与收敛**

迭代计算遵循以下线性代数形式：

![][image23]  
其中：

* ![][image24] 是IPG的邻接矩阵（包含权重）。  
* ![][image25] 是第 ![][image26] 次迭代的相似度向量。  
* 加法 ![][image9] 确保了原始的文本相似度（Levenshtein）在每一轮都持续发挥作用，防止随着迭代次数增加，结构相似度完全掩盖了名称相似度。

通常迭代 10-20 次即可收敛，或当 ![][image27] 时停止。

## ---

**6\. 与Magneto方法的深度对比与集成建议**

### **6.1 结构主义 vs. 联结主义**

用户的数据处于Docker化的PostgreSQL中，这是典型的\*\*结构主义（Structuralist）\*\*场景。

* **Magneto (联结主义)**：依赖于海量文本训练出的LLM/SLM，擅长处理语义模糊（如 "DoB" vs "BirthDate"），但在处理结构约束时是“盲目”的。它不知道某个字段是外键，除非将DDL作为文本提示（Prompt）喂给它，这受限于上下文窗口且不仅昂贵，而且容易产生幻觉 1。  
* **Similarity Flooding (结构主义)**：显式利用拓扑结构。对于PostgreSQL数据，SF能精确捕捉到“这张表有两个入度外键和一个出度外键”这样的指纹特征。

### **6.2 为什么本方案更适合用户场景**

由于用户已经有了JSON格式的主外键文件，SF方案能够：

1. **零训练成本**：不需要微调BERT或RoBERTa模型。  
2. **确定性解释**：匹配结果完全基于图的拓扑和名称距离，易于调试。  
3. **利用完整元数据**：Magneto往往只看表头和样本数据，而SF方案将PK/FK约束直接转化为计算图的一部分。

### **6.3 混合增强（Hybrid Implementation Suggestion）**

虽然SF在结构上占优，但Levenshtein距离在语义上较弱（例如无法匹配 "Client" 和 "Customer"）。

**高级建议**：用户可以借鉴Magneto的思路来**增强 ![][image9]**。

* 不要仅使用Levenshtein计算初始矩阵。  
* 对于 Literal Node，可以使用轻量级Embedding（如FastText或OpenAI小模型）计算余弦相似度。  
* 将这个基于Embedding的相似度作为 ![][image9] 注入到SF的图传播过程中。  
* 这样，你得到了Magneto的语义理解能力 \+ Similarity Flooding的结构推理能力。这就是“图神经网络（GNN）”在模式匹配中的雏形，也是目前最前沿的解决方案 9。

## ---

**7\. 结论**

在Docker PostgreSQL环境中复现Similarity Flooding算法，核心在于**将JSON元数据高保真地翻译为有向标记图**。通过将外键建模为包含 source 和 target 边的独立节点，而非简单的连线，可以最大化地利用关系数据库的拓扑信息。

此时，Levenshtein距离不再是唯一的判断标准，而是作为“种子”，通过外键和类型的“骨架”流遍整个模式图。这种方法对于具有复杂关系约束的数据集，其准确性将远超仅基于内容的匹配方法。

### **关键实施清单**

1. \[ \] **解析器开发**：编写Python脚本，解析JSON，利用NetworkX构建包含 Table, Column, Type, Constraint 节点的图。  
2. \[ \] **标签统一**：确保源库和目标库生成的图使用完全一致的边标签（如 has\_col）。  
3. \[ \] **矩阵初始化**：计算所有字面量节点的Levenshtein相似度，构建稀疏矩阵 ![][image9]。  
4. \[ \] **传播迭代**：实现矩阵乘法循环，包含归一化步骤。  
5. \[ \] **过滤器应用**：在收敛后的矩阵上应用“稳定婚姻算法”（Stable Marriage Algorithm）提取最佳匹配对。

通过执行此蓝图，用户将能够构建一个工业级的、针对关系数据库优化的模式匹配引擎。

---

**参考文献标识：**

7

#### **引用的著作**

1. Valentine\_ Evaluating Matching Techniques for Dataset Discovery.pdf  
2. Similarity Flooding: A Versatile Graph Matching Algorithm and its Application to Schema Matching \- Stanford University, 访问时间为 一月 25, 2026， [http://ilpubs.stanford.edu/730/1/2002-1.pdf](http://ilpubs.stanford.edu/730/1/2002-1.pdf)  
3. Similarity flooding: a versatile graph matchin algorithm and its application to schema matching \- Data Engineering, 2002\. Procee, 访问时间为 一月 25, 2026， [https://old.dbs.uni-leipzig.de/file/icde2002-sf.pdf](https://old.dbs.uni-leipzig.de/file/icde2002-sf.pdf)  
4. MANAGEMENT OF XML DATA BY MEANS OF SCHEMA MATCHING, 访问时间为 一月 25, 2026， [https://opendata.uni-halle.de/bitstream/1981185920/11117/1/ph.d\_thesis\_alsayed\_algergawy.pdf](https://opendata.uni-halle.de/bitstream/1981185920/11117/1/ph.d_thesis_alsayed_algergawy.pdf)  
5. Similarity Flooding \- CS.HUJI, 访问时间为 一月 25, 2026， [https://www.cs.huji.ac.il/course/2004/sdbi/2002/similarityFlooding.ppt](https://www.cs.huji.ac.il/course/2004/sdbi/2002/similarityFlooding.ppt)  
6. Similarity Flooding: A versatile Graph Matching Algorithm and its Application to Schema Matching, 访问时间为 一月 25, 2026， [https://cs.uwaterloo.ca/\~tozsu/courses/cs856/F05/Presentations/Week3/SimilarityFlooding.pdf](https://cs.uwaterloo.ca/~tozsu/courses/cs856/F05/Presentations/Week3/SimilarityFlooding.pdf)  
7. Similarity Flooding Algorithm \- InfoVis CyberInfrastructure \- Indiana University, 访问时间为 一月 25, 2026， [https://iv.cns.iu.edu/sw/simflooding.html](https://iv.cns.iu.edu/sw/simflooding.html)  
8. Data Integration: Schema Mapping \- University at Buffalo, 访问时间为 一月 25, 2026， [https://cse.buffalo.edu/\~chomicki/636/handout-mapping.pdf](https://cse.buffalo.edu/~chomicki/636/handout-mapping.pdf)  
9. What Makes Entities Similar? A Similarity Flooding Perspective for Multi-sourced Knowledge Graph Embeddings \- Proceedings of Machine Learning Research, 访问时间为 一月 25, 2026， [https://proceedings.mlr.press/v202/sun23d/sun23d.pdf](https://proceedings.mlr.press/v202/sun23d/sun23d.pdf)

[image1]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA0AAAAaCAYAAABsONZfAAABD0lEQVR4Xu3SsUoDQRDG8U9MUElAEBvbkEYLERQEqwgWWggp0sXe3kLxAUR8AwmIVVSIlvYilqIWvoCSzsIHCKj/uSFx93JJm0I/+DXDzuze7kl/J2NYxTuusIBpHKIQrOtlCqd4whwqeMQLzuUDo1jBpt3LJ3ezjg52g1ovdXxjO1W3HW8xm6onOZA3NZAP6nbkJWUczbKBL3njJzYxGa3IiE23Xayp6wMr4aKsjGMeJ/ptvEMxWDM0a/JjvskvI4pNOcZMqm4f3tSAphIu1X+EHK414HhbeFX/O5TRxk6qnuRI/sH7it+ihQvFb5bE3uEGe3jAs/zaz+T/WuYPOoFF+Q523cuooRou+s9I8wOcCyxO0aENQAAAAABJRU5ErkJggg==>

[image2]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA4AAAAaCAYAAACHD21cAAAAzUlEQVR4Xu3Suw5BQRDG8RENQaGRaBSiUUtUSgWNQq3wDEqt6JRKj6DVKXgID0BcEolWIy7/sQjjcmjxJb9iZ/Zsds45Ir8TP2KIv0H36f5jCthhiykmWD5Y7zEWd4D40EYHQS2cUj7VrlPBEBFd5NG6aYuEMUDG1ItonBdVZC8tlyQWiJp6SdxNnkZP1nl0jI/SFPfgRwmhj7VteOU838g2vKJvWb9p1za8Uhc3X802XiWAHjbImd7LpDDHDAnTu0saK3HXs+wv98+X5QAIOijZV1Fz/wAAAABJRU5ErkJggg==>

[image3]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABcAAAAaCAYAAABctMd+AAABYklEQVR4Xu2UPyiFURiHX2FQ/uRPSRRKSimbQTLqLjZKWWwWFotJWWQwMdoMBqKURVmURRgsFjGQyWJHeN7e7+B73Xt8VynlPvUM3/ee+zvvOd85V6TEX6IbF/Ecb3Efh7AM63AeG95HF4EGP+M6DmAL9uEeLuEObohNlBkdPIaP2OZqSiOe4CtOuVqUfnzAa+xIl1KM4AU2+UIhqsSWrB1Nu5pHw7exwhcKkcMXvMNOV/O0Yrt/GWNVrOuiOspCNR6Khc+mS5mpFDtRX9CXN2Lhup+f0dNxgMe4lriLZ9iVjOnBK5xLnlPU46nkD9eOmsWOZfjgK2INlSdjdOV6H/KG6x7rXusPJ1wtUINH+ISDrqYUDFfGxcK3xLr19MrHHdCVeKLhGqj7qRMsJM+BWrGrHjtN0XBFL9KyWMi92GSbeCm2shmcDIMd34YH9B9vGEfFTkL4cDEyh/+EXw0v8R94A2g/Qe/pvckYAAAAAElFTkSuQmCC>

[image4]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABcAAAAaCAYAAABctMd+AAABkklEQVR4Xu2UPShGYRTHjzDI90dJlI+klLIZJAvJoiRKMdgspOxKSQYTG1kMBqKURFl8LMJgsSgDibLYEf7/znOve8/7vtd9sxjeX/3qfe957nnO8zznuSIZ/hNNcB5ewwd4CDthFiyGM7DMH50GTPwB12E7rIKtcA8uwB24ITpRbDh4CL7BGhMj5fACfsFxE4ukDb7CO1gXDoXogzewwgZSkSe6ZFY0YWIWJt+GOTaQil74CR9hvYlZqmGtfRjFsmjVaVUUhwJ4LJp8OhyKTZfoOSV0D9vsXjQ59zMIu+MInsNV5y68go1uTD8chifwQPQO+JTCS0mePBdWirald+BLogVliybad2Mb4LOYFuUec6/54kgwEKAQnsF32BF4zuSn7re3vWt+1MFlMfmWaLWWFvm5A1xJMlj5k2iuEEzI/eQEs+6/R5HoVY/qJh7knOjngncmAT5cFE3yIjrZJrwVrWYSjnmDDQNwBebbgIX72AMHYbPowf3GlOhqS2C3if0JfpPYTby1XN1oOJwhQxy+Ab09RSc/awHuAAAAAElFTkSuQmCC>

[image5]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA8AAAAaCAYAAABozQZiAAABM0lEQVR4Xu2TvyuFURjHH6EoklJS6LKZDIxsDAabjdEk3cVgk8UfwCgyKyuD6ZZFmf0BSt0MMpHIj8/XOaf3ed/3XtdouN/61Nv3PM95zjnP85q11QtLsFJgGcahOwstqwL7cAlfUIdDOIUHeIFN6IzxDbVqIXnPeap6Ev015+fUD1cWqk4W1rSZkrVJR2HtR0pQYg36nD8A1/ABi87PSQ+m3Q+cpyPvwitsWJOqUjpazbLH0kmOYSILK6sHzuEJ5mEEqvAGW/ZLRWkU7uEGBqPXBWfwCFPRa6gF+IQj56XkZ5hxfknbFu6rPicNwa21SE73LQbpW57vu2YhN2VjcGehiqolzcF7XNMDqt8akmEtpnvquB61SLtrUC5izI6F9q0r8a/SkMxa+MOmrUXL2vp3+gZLjj+qiQsfmQAAAABJRU5ErkJggg==>

[image6]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABMAAAAXCAYAAADpwXTaAAAAcUlEQVR4XmNgGAWjIApdgBLgAsSM6ILkAh4gVkEXpASsAWJudEFyQQ4QLwNiIWRBFiDOA+JZJOLZQHwViL8BcTUDxBwwEABiSRKxIRAfB+IKBip4dxUQW6ELkgNAySIcXZBcoMgASR5UAdHoAqNguAEACYURtbhBtt0AAAAASUVORK5CYII=>

[image7]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA8AAAAYCAYAAAAlBadpAAAA2klEQVR4Xu3RsWoCQRDG8RERFEWLCL6AVRoL0cJai7RpBRUt4gMoWIZU2gmWFoIvIJb6CFbpRaztxcLG/Ie9OTdyLxDiBz+4mZ09du9EnvmjSSCP+OOCF13TuTBaDHHFDZegTvlDQUro+o0+ViiKe/Mr1tj7QySGEd6skcQXXqwRRAcbWKKGKubYIGdDaXSsiMgEJ5wxRfb3sruzDul9zUwiBkkZbb/xgYXcj14Qt/ko7vgWfR6gbg099icy1vBSwQ49NLEV9yHDv6Cb362ISAvfOGAsbv6Zf5QfyLod9wZWXvoAAAAASUVORK5CYII=>

[image8]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAC0AAAAZCAYAAACl8achAAACfUlEQVR4Xu2WT6jMURTHj1Dkf14kSmQjNpJSj52FDQs2wp6FFUlZ6G0ssKLkLUiUSBYUZWFhIYmyUCJRo1CUZGEhhe/H+d35XWfu85uZ9GYzn/o273fOzL3n3HvO+T2zIUN65pQ0JxonkY3SMWl6dJSYKd2KxgGRYtkfHZG90qNoHCCbpZfRmDPPPOAD0TFAZkv3ozFnk/RRWh8dA+aItCAaE8elJ1b+Ag2x2DzzBH/Pz567Yaq0SFooTQm+idgibYhGmCHdkW5I04JvmXRXui19NV8E3kktaWn13ATlx/o3pU/SocrOfuekh9LcypazUtoTjcDpcsrng50FT5s3xGrps/l1AZt8s+7L6bB5o49Iz6Xr5uuTdEu6YuXTXyIdjUbA8dbqgBIEetH8Jsj2l7S98tEDz8zLpgkCJUg++d0Pq/fi5n5K+6rnCGV4KRphoqCp5VnmM5MSeWF1kHlCTVDL6WV1Rvoira2e2ZMkSKZEY9DFa7D6lHdktnHrvjQS6ZTzfVpW9xKJkWAOt0OiHaR5WMzI/DRi/Z61zqYdNa9dbqfENvPk+UykUqGv2J8gczjQg8HWhia8Z+UNd0nfrb5CymVd7f4DZfPGPKixv11tUv2macBeKQma/aR1NiMHlSZWBzQCY4wRF2FcXTO/ygtWfkuRyGXzoKj1EvQI4+29+anyBn4qPTbvmeX1V9uQ4IpoTNBYH6St0ZHBy4Tr+lfzMVdPRGOAdbgZkkgvrtKanDoHEMuwDQ5K5Gp09Agjkbr+H3DCr6MxskZ6FY09QBmR9Kro6BMalPneyG7z+uyHMWlnNPYJjf7AynVehPET5+VkQn3n/5wNGdItvwHWy2VD2QTd/QAAAABJRU5ErkJggg==>

[image9]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABMAAAAaCAYAAABVX2cEAAABJUlEQVR4XmNgGASAEYhtgJgDXYJUADKoFIh1gXg9EJuhSpMGLIH4AJQNct06IOaEy5IIihgQhhkD8W0g1oTLkggmMaAa9gSITeGyJIKFDKiGfQViX7gsiYCq3kSOABcg3syAIwK0gHg7EP/Hgu8CsTgDJGnUM0CSxmogNgHrRANBQPwLiK8A8Swo+xIQRwJxCBBbMUAMAgEQrc+AI9GCEt57IK4BYmaoWCsQv2UgMTxA/gX5+zoDxBswUM4AiSlQIBMNQM79xABxCTIApSeQOEieaABKI6AABoUZDAgC8WkgPgHE/EjiBIEnA8QFyN7xAOIfQOyHJEYUkGWAJLwEJDFQ+JUxIGKPJOAExPcZIOkGhMMZyDQIBlgZILEpjC4xCkYBhQAAh70zzRo0sFYAAAAASUVORK5CYII=>

[image10]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABUAAAAZCAYAAADe1WXtAAAA2UlEQVR4XmNgGAW0BgJA3AHEf4H4PxCfB+JZQFwPxDxI6sgCn4D4KhCLoEtQAkCuXArEjOgSlACQoenogpQAQSD+BsSm6BKUAE0GGoRnEAMNwnMSA2nhyYcugA5A4XmaAXd4mgFxDhCzALELEM8AYmMUFVhANAMk5rF5XRuINwAxP5KYJAMRhoK8DjIUHXAD8QogbkATJ2ioMBCfA+LfSGLMQGwFxKeA+CsDpgE4DQWFzT8GiAvx4R1AzAnVAwM4DaUEDH5DOYC4FIi3APFhBkhxCSo2R8FQAgD1FSfl8BL8wAAAAABJRU5ErkJggg==>

[image11]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABUAAAAZCAYAAADe1WXtAAABEklEQVR4XmNgGAW0BgJA3AHEf4H4PxCfB+JZQFwPxDxI6sgCn4D4KhCLoEtQAkCuXArEjOgSlACQoenogpQAQSD+BsSm6BKUAE0GGoRnEAMNwnMSA3HhCbJUAYj50cQxACg8TzPgDk8zIM4BYlYg7gLiIiB+DsTFDHh8Fs0AiXlsCrSBeAMDxGUWQPwaiB2A2JgBkq494SrRAMjrIEPRATcQrwDiBjRxEAA55AkQK6JLgIAwEJ8D4t9IYsxAbAXEp4D4KwPEVejgEBDHogu6APE/BogL8eEdQMwJ1QMDoLCNY8AeXGQBkIH5ULYOEKsjyZEFQC7LBuJABoiBPQyQTEMRcGBAFI8gfBeIxZEVjIIhAABBlzFEsd5TSwAAAABJRU5ErkJggg==>

[image12]: <data:image/png;base64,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>

[image13]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAFMAAAAZCAYAAABNcRIKAAADKElEQVR4Xu2YTahNURTHl3zkM3JFSpGkZEIGSpn4GBhQvmJgzgRFUiTpUUpKmJAJJcXA4NEbMHgyMDRkwMCAgZIohvj/rXPYd9299jv7vHMUzq/+de5e5+5193/vtc/ZV6Sjo+M/Yhe0zjY2SNv9x2g75wFouW0kx6GtxfVU6Bg0An0v9Bw6XcTJJOgI9L6Iv4UuQb3gnpCw/z+FzTkHOg89E/3No9Ah0bGUzIAuQF+hl9BJaFoQD7kCrbGNxCYmC6E30BdxvgTOQdehyTZgiPXfNl5OjoXj4vhi0Ny70AQbMGSZOQt6Cn2DNpkYWQk9gubbQIRY/23j5VwEfYBW2EDBZuiebYyQZSbL/aFoSdgYVyJX5A7T7hHrP8ZYK5wssA0OXs554lfbbGhY4jFLlpnkpqiZjIdsg25JtcETr3/LTElP0E7ogW108HIyR2yBkKPQGRm7xEm2mSdEE18O2ljWLG+WeVW8/mOMiJpmYRsrhaunCl5OGsUx7TftOdsWyTaTCZn4tuiPoDhznMEcvP5jzJVBQ3ONJKmcHBMXSgkrjJXGiqtKtplsK18jWB788rDEB8Uf5D0hvf49QkMpXrMth1ROjolbWAm3FvtWwjFuhJZIvOyzzeTN3Kxfi278d6D1fXfoU5Gz/EoG99YSr/8UPdF3QorXuaRy0szHou+VLGtO1rK+O0SuQnuhJ6Jxu4CyzaSBNJKG7hadJQ/OdBNmchXskd9lTfE6LPsqpHJ+Fn3X3C7xSuPni8U1K3IUuvErqmSbWXbEmeRpJ0VTZoZGltQxNJWTRvL9mSc3W2mWpdA70VUakm0mVwkfPjSTM5iiCTOZ774MrhSSa2gqJw8jHBOPwLH9sISxIdGx2WNltpmEr0UfodU2YGjCTO5fMSNLGDtrGx1SOTkpL0RPQyn4YLomurdaapnJB8xa2xihCTObJJWT4/GOkyUboMOiT3j+SWKP1LXMrMrfZGYVTomu3MXQQWhff7gdM7eIGvlJdGNf1R/+yXj6r8t4cvZE99RQHGdIK2ZWoe3+Y7Sd0zVzilT/06IObfcfo+2c06GJtrGjo+Of5Qcyjq/QNxTCLwAAAABJRU5ErkJggg==>

[image14]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEIAAAAZCAYAAACFHfjcAAACvUlEQVR4Xu2Xy6tPURTHlzwir0QeIRIDMVBKCROPgYH3xMDMgBEjlFK/kpAMlEdKeUxEygCZGFyUlAEGJqKQiIn/AN9v65xr+zp7/875/fa9dXU+9e3e1jq/39l7rbXXXj+zlpaWmsyDzkCT1TGCGQedgFaoI8YEaL8aA/ZCX6Ff0HfoOnQRWho+lJGF0Dnoofk7qQHoADRm8Kn6bIJeQDPVoeyBpqtReAT9hDaqYwjZbB6EB9B48TVhLHQbOq6OkKnQczVWwIr4bH6EhguWNQNxVB09sBX6pMaQtdA3NVbAaug3M03ge/i+XFU4F/qgxhBGneenG7kyU5dFlrcKy8COUgcpnXfUIfC5XJmpC9+VuwqZ9GlqJDSyGq6oQ2BGcmWmLqy+3FV4xCJ7mAN9NH8gBbPTJDO8pngl90rT/sCGv8H82k2xBVqpRlI3ECypWGa4iJPQFGgHdAt6a/7dvdKtP+yEthX/b4fOQ7uhx+bridE1ELFNknJRVQti1m9CqwMbX/TK+gtE6trkcHTNfLDipp9AZwvfJEsf830WGQL5wQHzSTFG2bT0WLD7cuLkQsIspAKxBjoETVRHQOpYzIaemWe/CiYt5iOs/FlqLGEEOTVWwc2eNs9OyHzoUmHXY5UKxHvzz3TEHrLEfIxnFXJjJZwO35nPApwJFK6Vk2OqNzHhmtBBWC48iyEzoDf2Z86P6Qe0vPhMSSoQN8wzfVUdBfr9VWI/qJoF2DcuqzGgvCGj8Mx8UWMfpAJBmGVWWU7WQwfNq0aPUwnXldwnmw6PB//moFsgOPOzT+RiFXTMvJkvMP8BWUUHuqdGZZlFrpWGnIKempf/ffMNh2eSTZW3zOLA1g/8xfza/j46/MWqsKe9hNapo4q7lm40OehAu9Q4xLDSL0CHrbq3/AMfYkMZrY4RzP+4p5aW4eA3A12PtwadhK4AAAAASUVORK5CYII=>

[image15]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAgAAAAYCAYAAADH2bwQAAAAdklEQVR4XmNgGAUkAUYgLgbiX0DMiiYHBsFA/BeIm9ElQIAfiE8A8T8g3gzEs4C4F4glYQo0gfgtEN8A4hggDgFiVyDmhCkwBuKvQLwQJoAOpIH4ARAvZYA4FisAGdcJxC+BeCUDxE1WKCqggAOIhRnwmDRMAQB08hCnkvXt3gAAAABJRU5ErkJggg==>

[image16]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAIEAAAAZCAYAAAAWlU1+AAAEuElEQVR4Xu2ZbchlUxTH/zKKZryE5gUJKYm8pBmZBvOBIlHeBo1vMiPJB5qmmZKI8kkaE0US5TWFvM4QT0MMPhhKTUrNyEuUlDIhb+tnne2eu+45555z5j6eq/av/t2evc9z77prr73W2vtKmUwmk8lkMs7+pnWm10x/mT423W5aUHpmnukW0/emr033mQ4rzU8TJ5uuqNHy0nN1nGb6Vu6LPaZnTOcMPSFtkc//YXrLdMnw9H8Cdj6iZltPUEdbl5h2m86IEyXuNu0XB6eExaZH5Y55yHSjRoNgZXp4DOvljnssThQcZ/rUtCxOzAETtfVA0zum8+JEwUmmN+LglMCu+MB0fpzoyWVyx74iz5SRe003xME5osnWfdTRVt6AN7o4Tsh3P7uLD5w2jpKXMoJ0UrAR/jTNaLgsJl5Q9XhbDogDgUPjQANNtp6pHraSUkgvEerI45rOUkDabx3pLaEk/iwvj5TJMjj07DDWledNB8fBAsYb63agzlbs5HM627rRtCmMLZSXgUnutElB9npYXvcmCdnlK9MPphPDHAFHmt0brpJn3RgI/M14F+psxU5KQWdb15qe0OAfeb3DdOu/T0wXRDvZK+7WveVw02fyjntpafx409bS333BrzEQUgBcnh5qSZWtyU4CpDP0AzMa1BBSzUsajliOizfLe4SyyCDlpnJf00XyL0bD+arpXA2nOpxB3XrS9L7pbdMxputLzzQxW0HA+87IG67UI/G9H5AvXoRsOa7OR8qBcHTxyt9dd26VrVV2sh5kipVhfAQW/QvTIvmXekr1NYW7hG3yAMHwI0zPyp3FcY0SgjHpPoFn1mlwBJ0vP9JRt44txoCIblsTeU8+Y0WcmAAEF47lfgQ4eZT7Ivxzqfxs/rn6BSL2X2v6vXjtGgCJaGvs31gjNuoaeclvbPBZfJqMK02vy3dlFUfKg6W8WCz+c6bNpg9VfZmEo/ii1CvqGGkrcpe6dbMpuB5U993YBA7FsTh0Q6GqRSKod6h7EHAC4FST0j+vVX1CG6Kt0c5V8ks+Lo/gJ9Opg+lhcD5vxs0gkVkHaX+3Bg0ZH3qBfEfQoNxUjEeIzlTDCJZoLHBf0RVSHSXqI3ULoCZIrfjiF3m6rQpq6BMEMQASKRC6Em0dx3Y1BBuLwpvRBzTtKo6Rv5nek38oTQjN40EabaYizPFMY0rqCQvFF/yyRk8PHh1LspPr1qZLqD5BgH/rvj+BULtANbS1Fci+9GaN/Gg6PQ6WSJdK8SiZIENUOYQAo1EkamOgsHgsEM7EQfQXcw1NFFmNMkOpq6NPEFwYBwJNWbiKtrYSXDThY6Fbb4J+YJfqI/kbVZ/biUB6AZz2naqbOZqWPuVgNiATsqvG3d71CYJJ08ZWGvE75QGD7+n/ekM/wELHS5TEJxqNZCLwtuIVg9nt/BJZ7gkYpxn9vzENQTAOejFOc5z0sJN+jN6sF4eYdpp+lXeipwxP/wM/5tD43S//5Y4mkQXn2JjgEuNd04umq02r5WmK415XrtFo7a8TF2GTAl/cI78D4e7+ZfkpJf6IMw1cJ+/1kt6UZ4ZZhW6dhV4ud1YVZAEuWc6SRyf/k8lkMplMJpOZI/4GP1/3XIic+moAAAAASUVORK5CYII=>

[image17]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEkAAAAdCAYAAADmbEE9AAADJklEQVR4Xu2YTahNURTH/z7z/YjwwgCliHwrhSiJlIFSPgZMPJIMCCkjUlLINyH3JV9RlBggLgpRnomRyRsopZCBCYX//6293zl333PvuwZyt3f+9atz9t733HvWXWvttTbw99VIDpKzZEIwF8qvnRpOZKg72ULOk9XBXJSaTd6QYeFEhmaSkeFgBTWQZ2RJOBGjNpAbsH+/I60hvcLBChoPM/6YcCI2dSGXyNZgXIYYGIxJ58hgZBtKY0NT98vJA9I3NRalhpCXZI6770Y2k/1kGyxcdrq5QeQV2Uhuk1lufDgpkD1kHRIDHiX73HXUCkPtLSykpBGkhUx39xq/465lgGZYvvlOTsCStBK79F+GWk93/w72gpK86zEsvHog8Yz+5CnM4+RlRdLPPtIuH2pK3rXkurqVD7UFMEPpReU52uplsL0wI84n82AGklHmus9pl1tGHrnPSgrXAUgMqnnviVGqN7lGDiOpZfRyu8kBcorcdfcywmRyk1wn49x6eUqBbIeF4zE3rrx1FZan9D1RS/+8wictvbjCS9LO5K8lXcvLQmknDENOz9Xzc+XK9U+kUF0L201rlcJYLZMPez0js6DVQu06sUsv+ATl+auSlsLKjefkNayiX0l+kQtI5UfVHC/IPZQ2l+rGP5MVqbEYpB10F+kTTgQaBStB5DUqer/BygnVb7ouwhlbk0IFmSpjVcGSXE3Vrypk1TsxSb99ITlNmlC+u3r5nXUi+UKOI/Ecb5c2+YWqgj+lFslYrajevWv8UJ2iNuYD7B3OoLQxDiVj/CSL3b1scAQZRapf6CWX+4Hy7j0tPWxaHaPcdBlW8ZclYScfQe+RpJrR5CKCvJZe6KX2QEaSseRpsR1HqOVZD4uQSpEgyRBFhzfKJljyLlF6oeSN1goLO7UD7fEZgVbBTgvkGV2DuVB61yuwIxod1UgFZOyOPklrobQISXZX5lePpeQWix6SSai9ZZkCO51QKdCMKsfHM8hHcgu2cAf5Su7DDsey+ql6lH7nSfx50yuDKrlXS/BtUu5JH6nqWp4Ui4G8xqLjMMuVK1euXLk6sX4DKH+YpQ7jQnYAAAAASUVORK5CYII=>

[image18]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEkAAAAdCAYAAADmbEE9AAADXUlEQVR4Xu2YS6hNURjHP8+8H5FHiAgRybMIUQakDJQBChOPgQxIIiNSUijyJteAiJKEkrgoRHkMZGByB0oURhTy+P/ut9Y9565zzj3nDnTP1vnXr/Zea5997/7299xm/16DxX5xSoxP9lLFayenG0XUUWwSZ8SKZC+TmileioHpRhFNF0PTxRLqLR6JRelGFrVeXDF/++W0UnRJF0tonLnxR6YbWVM7cV5sTtYxRJ9kDZ0W/ay4oVgbkHe+VNwR3fPWMqn+4qmYHc47iI1ir9hiHi7bwl5f8UxsENfFjLA+SNSJXWKN5Qx4SOwJx5lWGmqvzUMKDREvxNRwzvqNcIwBzpnnmx/iiHmSJrGj/zLUOofzt+YPiPCu++bh1clyntFTPDT3OLysXvTwnzQphhrJu5JcV7WKoTbf3FA8KJ5Dqcdgu82NOE/MNTcQRpkTfkeVWyLuhd8iwrWX5QzKfvTETKqruCQOWq6X4eF2in3imLgZzjHCJHFVXBZjwvV4Sp3Yah6Oh8M6eeuieZ7i72RavHnCJ188OOGFqEzxGHGMl6WiEqYhx325f0011dQmIlRXm1fTSkUYU0yKNbAFyu+C+WOUZjrcLMU9//cDK8xfpbTYvN24Ld5Ybm5kyP4sloXzxhuvEk/EO7HDvHm7Zt6jUIWy1ItQQbeLbulGomHmLQjOQNP7XcwKe7QiPy1MCngPne2EsEnv8c18Gqckvw9rWTISz7RAHBfrrLC6RsXKSnP7SZw1dxgmgQbLmxRY5Cax7DIWMDrQCJYTNzhQpRAJvOAGccKaD8ap8KI/5o0pwsC/LTdTFogbR4uWE9dMqWLITRfMO/5SSZkXjceQZmI+wjgYCWMVFZtYNgp3zOKnCEaeteah1FKqIMHXB2Kyx2gN5mHXKNzwuXhlnsBiPopiyMw3Wha03PxrAZ7RPtlLhYeRYvhEw6ca9CusNXnfQvN4pAQOF18tNzCONp+lWornatRdMdEqb12miY/ilnlFxx7N8hHWZuLGxegXuPCxecXjw9eIpiuzIfLkUWv90Eta4Rs8fSKtAN/lmylegHvFJhIqSd7VqFFWPswQOYivEB/E2LCGHXCO1hr5vxUh+cU8J5NScJaT5mmnpjyRt0g5NM6VjjI11VRTTW2mv3tVoyuEndmuAAAAAElFTkSuQmCC>

[image19]: <data:image/png;base64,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>

[image20]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA4AAAAbCAYAAABMU775AAAA/0lEQVR4Xu3Rv0pCYRjH8ScyEDIiCkGcBJdGySVwaOgKmroBaW9QdPcCFMRFFAUvoKHJhoMtQV5Bk64u0tAUhd/nvM/R99QdyPnBB94/55z3ec4rkiSJJYMsDv9uWA5wjrS/eIcp5ughZesz9G18gx8MxX1ECpjgFB0skbOHv/Bo4xLWCMRVJ1Xc4wzveJZdOb+4tbGmjlE0OcYRKvjGQ7RBFsh7c20pqiCMvvyCV5zY2iVa2ydcKwNceGvh3/wQrwxyJe6EKNeoefMw2pP2FohrXP9aA03b11baKNo8ljJW4sp9QhefGONN4qf/i16+lq0Xrafq6Xo1sUtPsj/ZABLcIvI4SouwAAAAAElFTkSuQmCC>

[image21]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAmwAAAA1CAYAAAD8i7czAAAL+klEQVR4Xu3daYgsVxmH8Te44L7jGs2NJFFJXMCNaAQVExVRxChu0Q8KGiWIGtwXrsR8cN9BNBIU4hpcCC6oaKOiccElGCIukEiMiERRMGhc68mp986Zt6vnzsztnpmMzw8Ot/t09alzqpv0P6dO1URIkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkqQ94PFD+eNQ/jaUB5bXJEmStIcY2CRJkvY4A5skSdIeZ2CTJEna4wxskiRJe5yBTZIkaY8zsEmSJO1hNxjKNUN5WH1BkqRlOXoobyt1NxrK60rdMp0+lKNq5Q54wFDeWCuX4MbR2q52a5ySJGmf+c5QHlLqPjiUV5a6ZSIQ0v5OhxnGekytXJKp45jjlCRJ2rYzhnL7UnfcUB5R6laBfV9cK1eEYHhOtAC1KrT96ZgPoVPHWJIkaVNOGcofSt1th/LDUrcqBJvzh3LD+sImEYJuWisXePZQLq+VK3C3aPvqMc4LY/vjlCRJ+9AthnKnWjm6Q7QF0jg35sMZIe7PpY7t7xjzM0ebwfsooF836V7DC6OtodsO2jqpVi5AYKL06nHa7CzYomML+nRBzB+rK2P745QkSfvM3aMFD4IQV6wRIL4YLagRIv47lFeN2xLWzhsfJ0Lcb0odp/R4P6f7mCViFmkqlFQZkI4fyg+iBRb2zx/LTtwG4Snd8636xFCeUCsn/H4oL++e98cpb8XAbRkIcYuw3YeH8t6hHBjrmCGk7d5UOKPtReP8xVB+u0F59dqmkiRpPyCAEKoISwQrggMBIk/HEdIyOFwRa+EtfXQos+45QY3CzFtu+5ho+zmcs8Z/ee9ro4UhFubf5dAW7XHtw1Ywvq/H4cMjgemJ3fN6nEBY3cjbo42dY3jrse7SWH+8MHU/rqljnZix4zgsKnVWssfsJ+O3WCxrhf9JlaQ9jzDCTBYISv/sXiOQsU4NUyGiBjYQ2AgmuV6MkLPRacFeDUXVRoGNRfw1vNRy12hjvN/4nkVqYAPH6T/d8/d0jzdCW4nj/KTuObYa2CRJ0v+h2VjqY2ahTh4fg3oCWo9QQbjoEXQyAIIASOjL954wlDuvvXwd9sV2p4z/Jt7TzxgRbPpTpFv1mVib7drIVGCajSU9o3v88KG8onueCIk5bo7BLOZPo3JKuQbav8bicR5uhq22L0mS9gHWVV0+Pma2Jy8seGisv63FedFOH/QIFfWiA04D5kzUzaOFN2778dbxOW2wlqzHhQa0w600MuwxQ3fqoS0awuB9St1WLFoXVtFHxtujz3ls7h3rgxGhqw+pidlGZgwJpNxfjfVsFadj6mnMq+PIxilJkvYhAkXO8uRVnnl1aCJAXFXq8iKFqTVhtEfgo9RA8q7yHP1Vl/neHgFpVuq2gvFM9XMKobPewgSLjg3uWStGjJ3ZNQLfseU1Zgz7WUwwzoOlbr/brRsj7zW3i3ablwOlfhVuFe0CFma8dxqfNTfbXhW+R7Rf/xvCmthV3QhbkvYM1pcx65QXJCRmrWoQOZzNrv/qEWzqFamrsp1wWNemHT2Un0ULoidFm0GsgeRgzN8bjnGeWOr2uzNj/jjspi8N5dpauQMORNtvXdO4bISWX0abIZ+a4V01Zqrz9j2r8oVo36sez6mXpP8Ln4v5H9fvx+ZDxnNiPrhsBj8sm1l/tiz08Z3jv4dzMNrfAe0R1L4xlDdEOxXK6eDeB2L6z1Dt5yvWLor5NXYHh/KVUrddD4759rfjvjF/On6nsOZx1YFtNpbdwNrPumZzFRb9TxdrU3fyvyOStGsIMHnlaG8ZP5SLrLLtjXDqc2qsR4pjOHVadTfGyanup8b8jYD5UWPNYP/jykwMFzbkjAyP+9d5ztg4FVVPa3Ofv1nMj5GZRy426dHGgaE8MtbP/twm1k5Jsw376/tNW7V90Jfsz2nRTgcmntcrgtkHbSce897cZ90Hz3Psz4/58J7oA/uaCgw5lqnA1i8vODvW+j/VHseLv1HLqU6uip4yGwvyM6Vtjm//mdEux6f/jPOz5X1s3x8njls9Nj2WDdT7EKLud7M4Xtk3+lP3zdIGQnyPdaVcKS5J0vUGYe0n0ULGv4fy0rH+9dFOP1P/o2g/3IQILkrh4gpCQl4NnLctYeaC5y+KNkvI+qifj6+9f3wtC6Ek8QNe1/99bShfjdaPK6MFoWz/imghgTZ4PmtvmdtHYkaXq4MpnIp7c7SbIhMQaP8l0cb5yWjj5Ee/b4Nx8/i50U6nfXkofx9fAzOnHKuPRDvNyOl+rvKt2B9jYX/XxNrMLevWuMk046H8NNYCG9tk/3kv/SeUZv/79ghyuGQoL4h20+b+OKT83PKz43jymIuCvjmUH4/b0T7jov38DiC35zY350e7qOYt0W6VwzHg2Cy6uIcA1d/mBi+L9hnyeWfg+lO0i542wpXmHBc+j6dFm+Xn+Pf4XtU//caSDvpcl3ZIkrQnvSPW/6C/KdrtSVhDV69m7e8/x3tyRoqA0f8Az2ItfBGq+HFPPJ/F/CxIrTsY7Yc9EYguGx+zXQY28Hg2Ps7ntf1+jDwm+OEfsX6chKAcZ701De/pf/gZd860zcbHWV9nx3BstHCVs4UE5dx3hp/Ut5EhFbVPtT2uLGa2ifCXs46sUZsyG0tiP9kHZrv4DnB8ehybx42P6cu53Wv0K48P/e8/9x77qa/xWfe3vGEGbDPr6vLCJb5vF0QLmL9ae/k6tEd/qv47JEnSnsZsTZ3tAMElQ02qoWejwJY/hNsNbNxSpYae3P8yAhvjy8f9OPtAVMMR2/WnTTOw5W1q+sB2/9yok+19aCwEDLY9aqyvbef46euiPtX2CFjZHoWrJO91aOv1ZmNJdXz9fhPP81Y3bNsfu/qdqKEsTQU2Tm8T2s4anzP2PgwukoGO9y76SyoGNknS9d63Y2cCWwaoPrBxMUeiH7fsnk8Ftpz52mxgI0jlVYifHcrvop1KPGGsw5EGtuwjs06cVmYfOetTESoYA4Gqx2m5jQIbM2bZ/2/F+v5PtcfFQHmq7+nRxjw1UzUbS6rjWxTYclbwSAIbM4M9Ztf4n4f8DpwfbdZsqt8V2zAbx6wc+u8RqK+zxbg01t4jSdKexm1HLhvKcePzR0f7+6eEANYQsXAdx0SbxUn8OOcaJWZ1WD+VCF+0C/7lxzl/RPPUJiGEH+VEqOhnpVgrRWjLNVOnjwWEEdqkbfpJX747vgbeR/v8abMMitxPL2eiTou1drlCl3Em1j/lOBlfH1hYpJ5jZr/MaOVidsINa7d4L6cFFy2eZwyviTajxDanjvX0mcCSOB6PGh9zXLL/L47W/1Tbe1+0IEsdfaSwrq+GOvA5UVI/PvAejk/9DuTY2Jb3pP47wbEhYE5hPIyvl3/Kjs+W/RJEOaVL8AOndfme9W4Wbc3lGbH2OXEczjy0RUPw7U+vg+/FVIiTJGnPYuH2v6ItpucHMsPMM6MFhU9FC0h9CGFx/uXjaxdG+8Hkvcye8JjSP+6Dz1+G8r2hPLaruzrmF6kTPq6KNgt0yfqXrlunRNjgViD0rZ/dIQTRfh9G6G/fl2vHen7gGSdjZyxnRxsnoSe3nUX7Kx398zou1o/1dVxoccz4WvXrsXBhQQYpPgNm0Qh9n4+2iJ52OKYEk9r//lj17RHo6DsXbBAAZ9Fm5ar+s2EmjFLHBI4P3wGOT/8d6LfnuOeFKJRndY8zcPUynFWMie8S4ZXPfjbWgVnFfg1loh328byhfCza94E+9wjQx5Y6Zu/6PysnSZI2gR/mVd0QmQDTn+oDM2P1lOt20TYBpsfM06zUbRdt1/4TnpbV/91A30+ulYexnRttE9QIsz1m8fiLIxmWJUnSJrHu6qJauSS0zQxVYpbonFjeXfZPjHb6rw8AFw/l3d3zI8Fxqf1nBm9Z/d8NHKvzYmu31eAWJVvFTCJXzPYIi1MzfJIkaZM+HtM3lF2G44fy5Ji/gnRZuBUG673uUV9YEvp/Uqyu/zuNU8acAl0VTjM/qNQRdrnnm7NrkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkrbif06s9vUok1VzAAAAAElFTkSuQmCC>

[image22]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACgAAAAWCAYAAACyjt6wAAABdklEQVR4Xu2VvytGURjHH2EQkR8lkQz+AMUoSVF6Y0AMGExKJiU7k9WilMGizJLFYGcViYFiN1gsfJ/OefKcp3Nf997uW4b7qU+3873nnr7vvfe8l6ik5H8wBM/gG/yGM+HpquyQu0b8gNPBjALoheOwk/IVvIUn8Bi2hqeLJ09BNg0dNjA02SBGLQvOwjYbeji/sGGMPAX34DZ8gKuwMZjxSx25EraklJs3eZQ8BV/hJKyHj/CIkksuUVgyUzkma0HesWNqvElujRWVafguSsl+f+Qx56nIUrAZVuCgyvhaXuMGtqtcw5vlEp7641+bJyBLwXVy8+9gl8+k4DVs8ZlGyskj5WPsvUykWkG+YyNqPAe/4C5s8NkyuTUOZJJBlxNSl+T3gBdftCc8W/AZdvtxHzyHAzIBXMF3Ch+7wHePf1QMKRllGH6SK6d9gT1q3ig8pHCHTsB7uA834BO5T2eMNRsYCv9ECvzop+ACJf+9lJSU1IIf8+xLopc9lg4AAAAASUVORK5CYII=>

[image23]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAmwAAAAoCAYAAABDw6Z2AAAHEklEQVR4Xu3cWai1UxzH8b8MkXnIEPISylRkHkOEZEguZLrgAuXCkITwlhQiMxGJkgsKRbxS7zZcCOGCiFyQIQq5IDPr29qrs86yzznPPnvvc07n/X7q37uf9ez37Gc4tX5nrfXsCEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJEmSJElS31Gp7mwb57BZ26BFd0SqtdrGCdsj1cOpdmx3LAM3pnq8bZQkaTE92Tb0rddsr5PquFRfNe0aP8LXeW3jDHZKdXCqe1Ot2+ybtDdSbdw2LgM7pPqwaTs21e1NmyRJC2KbyKMzG6Vav9l3drNdfNA2aOw+TbVf2zgA9+/z/mtGhO6p9k3ahqnO6b/m92c5uSLVM6nWjukjl1umOrfaliRpQVyd6sJUd6R6otm3WIFti1Rn9mv7qn3/VLul2i7ydNxiOS3VralWNO3jcmKqvdvGGXBNfum/JrD1pnZN3KmpLoh8DK81+8aBqfdnU/2b6pFmHxgFY98Xqa5q9o3qo1QXpdoz1SHNvreabUmSJoopTkYRrq3aDo/c6VOM8pTXD5U3xOQD24rI07S/p3q1aidYvp/q71QnVe0L7bHIIYmgAoLDt1O7R8I9eSrVBu2OGRBcf+i/JrDNNL1dYyS1HU2dj5tT3R85QHc17PQpo78/pXqxaWfU64bIga2M8o0Tv3vvxOB1gSsjj2xKkrQg6AzfjrwujXVQl0/fvWgjbCAE9CKHM9Zn1U5pthdDHdjo1LmW40D4+KdtnEUJeGA0itG5uXD9GFkdxS6Rfw8IjO9GnkLsgnV2w2DUtxd5FK3GgzIHRg5Vmzf7RsU1ZXSNUHtGTN3ngoC+kFPPkqQ1HJ0Snf1eqW5LdcD03f8LbHRgTD0RKG6JyT4tWgLbTaleT7VptW+pBbZxIgiUEbOudo8cau+Kbg8djCOwEfK5L1unWh3d78mwge35yCOHZdq34POpSQSnrVIdGjmI3xf/v6as11uuD1tIkhbJlZEDFiMgT6daFXlt2D71m2bQPiXaFUHuhVRfzlLsn00JbGB6iirqcHB+5KdWGZl6M/LoB+jkmS57OfKaIzp3Qgptl0SeYvsk8rEwJfxo5GnNOhheFvm6ERq+r9pRAhvHyehPHSj4jB8j/+x6/dW+kQMyo5rtE4hFr181jumlyKNNHA/3k3t4ev2mIXAdugY2jvPuVNen+i3y55887R3Dea5tmAOfxx8WXMeC9YP88cA9nO9aRkaUf458btw/zo1ryoMUXUwqsEuS1kCMfhBY6vVQ7dTSUlUHNgILozmMIDHqUQLbzpE77bIei3VtdcdOp8o+Rkh42g+9yNN5KGGrTKnRAddBhvV8pQOnndBXtB12CWwcH1N1eCXywnysjOlTnYwMDQobHE+vaWNa+NJqe9h7SIDm+9JKMYVJ1W2DnvK8OKZPsXKOXYNeUX8G9fWAtpkw0sVasfrBCgI5v8/ci7mmjln/OOhhBc6La1rUP7+r9v5LkjRvBJh6QTbhpXwFxFJXBzYcFLmTPT6mAhvnx0haUTreErIGdcK9mFokXwJbCSttYMOKyOGKgFOP7LUddvksrvGWkYMb4ZF/0YscMOrQNKjDHxTYGPkrIRPDTplyDJxrKaaZqbqtHGfBNSTw1OvDykjtMAhc9eesarbLvRiEdYGsJyOkMYq6SeQHDcADD3U4H4QnnxmBbXFerH0ruoS/Vnv/JUmaNzrXukNklKbLd3uNis6f0NJ2zHWxfza8p9e00dHSSc8V2MqI2yiBbddU30SeOgPtXQIb+D+fRv4ZvOfeyCOBv1bvmUkvpocJglN9jowuvVJtz0eXKVGCVh3u2X4wcoAaRdcpUT6HKWCU8MjUdPm9IcTW12kYnFd9/h9HPrdhEJoHjZBKkjQ0wsIx/deHxfi+emIhDApshE2+4qEEJ0JEvfib0cR2SrTVi26BrV03dW3kzyV8YbbAxghamXLjKUOm5ZiGq38eoXbQOkLCGcdUey9yUGFa95qYCpHz1SWwEZg4bqaTCYm8rtf3zVfXwHZCqs+qba4Lo6sF1/KBansYnAtP1IJzIwwOc278QfBR5ClbSZLGgs5ltmmnpYggRIdMtaGLDrYe6To28sMDdOiscSvToWyXn1FGqAgppa1+TfWq13wmQeW6yIFwVaqjU/0V+alB9pf3Hllt8zmESF7zkALF6zKNyLH9EXmkaHW/rcU04J9tY+R1aGXkcFRdAltBUGyfkhxF18A2aQRm7tV8zo2Rta7XT5IkLVMrwy9mXcqG+WJjSZK0TO2c6qy2UUvGd22DJElaMzFtemXbqEV3cIy+hlCSJC0T28bUwngtDQQ1vpxZkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkiRJkqQl6T8JN1Lud/N4zwAAAABJRU5ErkJggg==>

[image24]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABUAAAAZCAYAAADe1WXtAAABSElEQVR4Xu2SsSuFURjGX4MihqtEVlksdxH+AYtBNovNZFauv0DJJBtZJH+BlMFgU8wWm1Img4GSwvPznnM753T7fItBfU/9ut933vd7z32ec8wa/bUGxKZ4F1/iUgxlHbmGzftexLHYEa2sI9G1eBR3YrSopVozH7pdFnrpQJyLJzFZ1KKmzId9ioWi1lOr5nZexUxRQ/3mA2eteuOuyHBabJlbW8rLP2IN6/ThiLOoFLuOmP9bhm7kZRsTe+aHRE+tPGM+/JLXflLrEx0xH96p1coz7kyWZHpqPgwxjKG84+bWauRJNifheUI8iCtzq4Bt7CPyfLYaeS6Kw/BMM4fAhyti1/zUo7BOPL8K64QfdSQ+xI35vYyK1rlOlWqLe7GcrMVrtZ6soZj3RbHe1Zx4M/84Mh5q3MczMRjeuV5pH+CmUaN/p2+76j+lLoiicAAAAABJRU5ErkJggg==>

[image25]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABQAAAAaCAYAAAC3g3x9AAABLklEQVR4Xu3TvyuFURzH8Y/8iIhEmaRsLAYySJTJHRikZDMxWyhZLcpiMBgtBjaDTSaJTcog+QuklJKF97fvc+p43FvPj5ThfupVT9/z3KfzPd9zpX+SKRyiM71QJltoSBeLpgmn6WKZ9OEuee5Aa7RWKJO4wSoOcIL2H2/kzCbOMIg9HMmPoVBCu9O4Qpd8d4UHFNrtxQUGsK4aHxzGOb6qeJLvbg3H8hYvsYsxVckCPnEvv7T2bK0tYxET8l00oyX5jU3Xpvwr43jFNhqT2g5eMBReypo2+cQe5C2F2CTfMRrVMmUEb/IdxdlP6raeK3PyQ7czDOnGLa7l1yJXKvKdxK3N4gPzUS1z+vGIlahm57mhGncrS2bwLP9PmiWV+FiI3S+bck96oZ56/jjf2mExd3GLxIUAAAAASUVORK5CYII=>

[image26]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAsAAAAZCAYAAADnstS2AAAA30lEQVR4Xu2SIQoCURCGR1AwCAoGg80LmDRp02qweADPIIJ4AatFjGuxGDV5EC3CNsFuEtT/3ze7vh022QQ/+ODtzLzZYXZFfps+3MA7vJhcJnUYwp2JZ9KDTzi1iSxm8AE7NmEpwoO4MTgOqcAqzOlzQgNexV3gxTXcwxMce3UR/rxl2IJz+NJYCs7L4hFcaWwBb7AZF5F4XnZhsu0nLXZlXbjUMxuV9BzBIn9lfG1cPIEDPUte3BcL5bMyFrMB1xbAmsajA/+FrbiLpADP8AiHGkvgqljgw66pWf98zRtNeCVt0UhMYQAAAABJRU5ErkJggg==>

[image27]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAIkAAAAZCAYAAAAFQg2KAAADpElEQVR4Xu2ZT6hNURTGl/zJf3JFRsLAQJSQQkSmMngMSFKKiQlCmZiiZCB/S6JECMWAEoooExITMlBKJoxIKayvdY+793pr3XfO3bf3zj3Or77B+c59997vnO/uvc9+RDU1Q8xK1jnWcdZEda4okyn9PQaLbmX+bzjIuswapk8E4NwobTIjWGtZZ1ifWIvi06UlT+aeZANrWQ6vCLjJN1g79QnFDNZmbZJc5AZrFusV9U5JBso8h7VLm+T7peEAa10OrwgrWC9Y01k7WKdY46JXCF5JMnC+l0qiM1+nODdynAiOMzy/NFiFsLwi4O/vsLazZrOOkYwumqqVRGe+RHFurwyeXxqsQlheXrKp5hfJHB0u4pazHgd6znoXHJ9lTcALm/RSSZDbyhzilcHzOwWjV0ObKViFsLy8YLh9zVpF8qt6xppE9mKuSiMJcuvMuFlhbq8Mnl8UXK+TrJeUtqbsh1UIy8tLth6ZSvKE8pA1k6pfEuTWmXfT4JVkLsl1X8Mars4lYxXC8hAW+x/4In8MPSD55WB1f4Vk+J1HMo0cJRuvJKNZ+1h3Wb9ZT0j2S4aCIrl15sUU45XB8wcC320B6x7rafO4E7KMWaZbrLHhC6xCWN5eat2wPSQrd7zhfdZG1vzm60ZSvPeBGz4+OA7xSlIWcPHC3DoztgrC3BleZq8Mnu+BkQIjBop7k2QU6RR879Osr9RmBLIKYXk/WZuo1dZsgfqWZJjtBG8zrSz0UZw7NbNXBs/X4CauJ1nzXSDZR0oBmfaT/Ai2qHMRViG0N41kSBsTeOAi6yPJiFAGsGjE1ngeHab2Uxgyv6H+uVMye2XwfM17ksfqTj7bAiXDjjaeyq6SXJdDZIyCuhCWh+MlwTHAXsBnaq0/qgYy/6A4d2pmrwyeb9HNqQb3GNMnsrZFF8LysAbR7cU28jfWQuVXBWTWI0ZqZq8Mnt8OTBVLSUY6CAvYouBzv5Ps7bRFF8Ly8Garg2M8g+MX1Rd4VQOZv1CcOzWzVwbPzwtGE6yVUJpszZgHLFqvkYxKjaaHaXbKv1c00YWwPHww5i7Mx3gszTbLqgwyb6U4d2pmrwyeX5TzJLvYRfZKUAhMnx9Yt1mPSKbVCF0Iz8NjHYbedou9KtLN3F4ZPL8TMCIcYW1T/kBgsepmtApheTXpeGXw/NJgFcLyatLxyuD5pcEqhOXVpOOVwfNLA3Y8wy1lz6tJB4vJ6H8iTTy/pqampqam6vwFX5/SYVBDVvYAAAAASUVORK5CYII=>
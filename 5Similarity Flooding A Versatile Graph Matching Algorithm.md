# Similarity Flooding: A Versatile Graph Matching Algorithm

# and its Application to Schema Matching

Sergey Melnik* Hector Garcia-Molina

Erhard Rahm

Stanford University CA 94305

University of Leipzig,Germany

{melnik,hector} @db.stanford.edu

rahm@informatik.uni-leipzig.de

## Abstract

Matching elements of two data schemas or two data in-stances plays a key role in data warehousing, e-business, or even biochemical applications. In this paper we present a matching algorithm based on a fixpoint computation that is usable across different scenarios. The algorithm takes two graphs (schemas, catalogs, or other data structures) as input, and produces as output a mapping between corre-sponding nodes of the graphs. Depending on the matching goal, a subset of the mapping is chosen using filters. After our algorithm runs, we expect a human to check and if nec-essary adjust the results. As a matter of fact,we evaluate the 'accuracy' of the algorithm by counting the number of needed adjustments. We conducted a user study, in which our accuracy metric was used to estimate the labor sav-ings that the users could obtain by utilizing our algorithm to obtain an initial matching. Finally, we illustrate how our matching algorithm is deployed as one oof several high-level operators in an implemented testbed for managing informa-tion models and mappings.

## 1. Introduction

Finding correspondences between elements of data schemas or data instances is required in many application scenarios. This task is often referred to as matching. Con-sider a comparison shopping website that aggregates prod-uct offers from multiple independent online stores. The comparison site developers need to match the product cat-alogs of each store against their combined catalog. For in-stance, the 'product code' fieldI in one catalog may match the 'product ID' and 'store ID' fields in the combined cata-log. Or, think of a merger between two corporations, both of which need to consolidate their relational databases de-ployed by differenat departments. In this integration sce-nario, and in many data warehousing applications, match-

*On leave from the University of Leipzig

ing of relational schemas is required. Schema matching is utilized for a variety of other types of schemas including UML class taxonomies, ER diagrams, and ontologies.

Matching of data instances is another important task. For example, consider two CAD files or program scripts that have been independently modified by several developers. In this scenario, matching helps identify moved or modified el-ements in these complex data structures. In bioinformatics, matching has been used for network analysis of mnolecular interactions [9]. In this domain, data instances represent metabolic networks of chemical compounds, or molecular assembly maps. Matching of molecular networks and bio-chemical pathways helps to predict metabolism of an organ-ism given its genome sequence.

Matching problems often differ a lot. So do the ap-proaches to matching. For example, for matching rela-tional schemas one could use SQL data types to determine which columns are closely related. On the other hand, in XML schema matching, hierarchical relationships between schema elements can be exploited. Because of this diver-sity, applications that rely on matching are often built from scratch and require significant amount of thought and pro-gramming. We address this problem by proposing a match-ing algorithm that allows quick development of matchers for a broad spectrum of different scenarios. We are not try-ing to outperform custom matchers that use highly tuned, domain-specific heuristics.

In this paper we suggest a simple structural algorithm that can be used for matching of diverse data structures. Such data structures, which we call models,may be data schemas, data instances, or a combination of both. The ele-ments of models represent artifacts like relational tables and columns, or products and customers. The algorithm that we suggest is based on the following idea. First, we convert the models to be matched into directed labeled graphs. These graphs are used in an iterative fixpoint computation whose results tell us what nodes in one graph are similar to nodes in the second graph. For computing the similarities, we rely on the intuition that elements of two distinct models are similar when their adjacent elements are similar. In other words, a part of the similarity of two elements propagates to their respective neighbors. The spreading of similarities in the matched models is reminiscent to the way how IP packets flood the network in broadcast communication. For this reason, we call our aalgorithm the similarity flooding al-gorithm. We refer to the result produced by the algorithm as a mapping. Depending on the particular matching goal, we then choose a subset of the resulting mapping using ad-equate filters. After our algorithm runs, we expect a human to check and if necessary adjust the results. As a matter of fact, in Section 5 we evaluate the 'accuracy' of the algo-rithm by counting the number of needed adjustments.

While this paper focuses on matching, the broader goal of our work is to design a generic tool that helps to manip-ulate and maintain schemas, instances, and match results. With this tool, matching is not done entirely automatically. Instead, the tool assists human developers in matching by suggesting plausible match candidates for the elements of a schema. Using a graphical interface, the user adjusts the proposed match result by removing or adding lines connect-ing the elements of two schemas. Often, the correct match depends on the information only available or understand-able by humans. For example, even matches as plausible as ZipCode to zipcode can be doomned as incorrect by a data warehouse designer who knows that zip codes from a given relational source should not be collected due to poor data quality. In such cases, the mappings suggested by the tool may be incorrect or incomplete.

In this paper we are making the following contributions:

·We introduce a generic matching algorithm that is us-able across application areas (Section 3).

·We discuss approaches for selecting relevannt subsets of match results (Section 4).

·We suggest an 'accuracy' metric for evaluating auto-matic matching algorithms (Section 5) and evaluate the effectiveness of our algorithm on the basis of a user study that we conducted (Section 6).

We review the related work in Section 7.

## 2. Overview of the Approach

Before we go intodetails of our matching algorithm, let us briefly walk through an example that illustrates matching of two relational database schemas. Please keep in mind that the technique we describe is not limited to relational schemas.Consider schemasS1andS2depicted in Figure 1. The elements ofS1andS2are tables and coolumns. Assume for now that our goal is to obtain exactly one matching el-ement for every element inS1. A part of the matching re-sult could be, for example, the correspondence of column

<table border="1" ><tr>
<td>CREATE TABLE Personnel( Pno int,<br>Pname string,<br>Dept string,<br>Born date,<br>UNIQUE pkey(Pno)<br>)<br>S1</td>
</tr></table>

<table border="1" ><tr>
<td>CREATE TABLE Employee(<br>EmpNo int PRIMARY KEY, EmpName varchar(50),<br>DeptNo int REFERENCES<br>Department,<br>Salary dec(15,2),<br>Birthdate date<br>)<br>CREATE TABLE Department( DeptNo int PRIMARY KEY, DeptName varchar(70)<br>) S2</td>
</tr></table>

**Figure 1. Matching two relational schemas:** **Personnel and Employee-Department**

Personnel/Pname to column Employee/EmpName. A sequence of steps that allows us to determine the corre-spondences between tables and columns inS1andS2can be expressed as the following script:

1.G1=SQL2Graph(S1);G2=SQL2Graph(S2);

$$\text {2.initialMap=StringMatch}\left(G_{1},G_{2}\right)\text {;}$$

3.product=SFJoin(G1,G2.initialMap);

4.result=SelectThreshold(product);

As a first step, we translate the schemaas from their native format into graphsG1andG2.In our example, the native format of the schemas are ASCII files containing table defi-nitions in SQL DDL. A portion of the graphG1is depicted in Figure 2. The translation into graphs is done using an im-port filter SQL2Graph that understands the definitions of relational schemas. We do not insist on choosing a particu-lar graph representation for relational schemas. The repre-sentation used in Figure 2 is based on the Open Information Model (OIM) specification [1]. The nodes in the graph are shown as ovals and rectangles. The labels inside the ovals denote the identifiers of the nodes, whereas rectangles rep-resent literals, or string values. For example, node &1 rep-resents the table Personnel in graphG1,whereas nodes &2, &4, and &6 denote columns Pno, Pname,and Dept, respectively. Column Born and unique key perskey are omitted from the figure for clarity. Tables Employee and Department from schemaS2are represented in a similar manner in1 graphG2. In our example,G1has a total of 31nodes whileG2has 55 nodes.

As a second step, we obtain an initial mapping ini-tialMap betweenG1andG2using operator StringMatch. The mapping initialMap is obtained using a simple string matcher that compares common prefixes and suffixes of literals. A portion of theinitial mapping is shown in Ta-ble 1. Literal nodes are highlighted using apostrophes. The second column of the table lists similarity values between nodes inG1 andG2computed on the basis of their tex-

<!-- 2 -->

<!-- Column Column Type 1 type name Pno type name Table &2 SQLtype &3 int type column &1 column type name Pname type name column &gt;&4 &5 name SQLtype string Personnel type name Dept &6 SQLtype -->
![](https://web-api.textin.com/ocr_image/external/d8bd7f5a176bf737.jpg)

**Figure 2. A portion of graph representation** G1 **for relational schema** S1

<table border="1" ><tr>
<td>Line#</td>
<td>Similarity</td>
<td>Node in G1</td>
<td>Node in G2</td>
</tr><tr>
<td>1.</td>
<td>1.0</td>
<td>Column</td>
<td>Column</td>
</tr><tr>
<td>2.</td>
<td>0.66</td>
<td>ColumnType</td>
<td>Column</td>
</tr><tr>
<td>3.</td>
<td>0.66</td>
<td>'Dept'</td>
<td>'DeptNo'</td>
</tr><tr>
<td>4.</td>
<td>0.66</td>
<td>'Dept'</td>
<td>'DeptName'</td>
</tr><tr>
<td>5.</td>
<td>0.5</td>
<td>UniqueKey</td>
<td>PrimaryKey</td>
</tr><tr>
<td>6.</td>
<td>0.26</td>
<td>'Pname'</td>
<td>'DeptName'</td>
</tr><tr>
<td>7.</td>
<td>0.26</td>
<td>'Pname'</td>
<td>'EmpName'</td>
</tr><tr>
<td>8.</td>
<td>0.22</td>
<td>'date'</td>
<td>'Birthdate'</td>
</tr><tr>
<td>9.</td>
<td>0.11</td>
<td>'Dept'</td>
<td>'Department'</td>
</tr><tr>
<td>10.</td>
<td>0.06</td>
<td>'int'</td>
<td>'Department'</td>
</tr></table>

**Table 1. A portion of** initialMap **(10 of total 26entries are shown)**

tual content. The similarity values range between 0 and 1and indicate how well the corresponding nodes inG1match their counterparts inG2.Notice that the initial mapping is still quite imprecise. For instance, it suggests mapping col-umn names onto table names (e.g. column Dept inS1onto table Department inS2,line 9),or names of data types onto column names (e.g. SQL type date inS1onto column Birthdate inS2,line 8).

As a third step, operator SFJoin is applied to pro-duce a refined mapping called product betweenG1 and G2. In this paper we propose an iterative 'similarity flood-ing' (SF) algorithm based on a fixpoint computation that is used for implementing operator SFJoin. The SF algo-rithm has no knowledge of node and edge semantics. As a starting point for the fixpoint computation the algorithm uses an initial mapping like initialMap. Our algorithm is based on the assumption that whenever any two elements in models G1 andG2are found to be similar, the simi-larity of their adjacent elements increases. Thus,over a number of iterations, the initial similarity of any two nodes propagates through the graphs. For example, in the first iteration the initial textual similarity of strings 'Pname' and 'EmpName' adds to the similarity of columns Per-sonnel/Pname and Employee/EmpName. In the next iteration, the similarity of Personnel/Pname to Em-

<table border="1" ><tr>
<td>Similarity</td>
<td>Node in G1</td>
<td>Node in G2</td>
</tr><tr>
<td>1.0</td>
<td>Column</td>
<td>Column</td>
</tr><tr>
<td>0.81</td>
<td>[Table: Personnel]</td>
<td>[Table: Employee]</td>
</tr><tr>
<td>0.66</td>
<td>ColumnType</td>
<td>ColumnType</td>
</tr><tr>
<td>0.44</td>
<td>[ColumnType: int]</td>
<td>[ColumnType: int]</td>
</tr><tr>
<td>0.43</td>
<td>Table</td>
<td>Table</td>
</tr><tr>
<td>0.35</td>
<td>[ColumnType: date]</td>
<td>[ColumnType: date]</td>
</tr><tr>
<td>0.29</td>
<td>[UniqueKey:perskey]</td>
<td>[PrimaryKey: on EmpNo]</td>
</tr><tr>
<td>0.28</td>
<td>[Col: Personnel/Dept]</td>
<td>[CoI: Department/DeptName]</td>
</tr><tr>
<td>0.25</td>
<td>[Col: Personnel/Pno]</td>
<td>[Col: Employee/EmpNo]</td>
</tr><tr>
<td>0.19</td>
<td>UniqueKey</td>
<td>PrimaryKey</td>
</tr><tr>
<td>0.18</td>
<td>[Col: Personnel/Pname]</td>
<td>[Col: Employee/EmpName]</td>
</tr><tr>
<td>0.17</td>
<td>[Col: Personnel/Born]</td>
<td>[Col: Employee/Birthdate]</td>
</tr></table>

**Table 2. The mapping after applying** Select-Threshold **on** **result** of SFJoin

ployee/EmpName propagates to the SQL types string and varchar(50). This subsequently causes increase in similarity between literals 'string' and 'varchar', leading to a higher resemblance of Personnel/Dept to Department/DeptName than that of Person-nel/Dept to Department/DeptNo. The algorithm terminates after a fixpoint has been reached, i.e. the sim-ilarities of all model elements stabilize. In our example, the refined mapping product returned by SFJoin contains 211 node pairs with positive similarities (out of a total of 3·55=705entries in theG1,G2cross-product).

As a last operation in the script, operator SelectThresh-old selects a subset of node pairs in product that corre-sponds to the 'most plausible' matching entries. We dis-cuss this operator in Section 4. The complete mapping returned by SelectThreshold contains 12 entries and is listed in Table 2. For readability, we substituted numeric node identifiers by the descriptions of the objects they rep-resent. For example, we replaced node identifier &2 by [Col:Personnel/Pno].

As we see in Table 2, the SF algorithm was able to pro-duce a good mapping betweenS1andS2without any built-in knowledge about SQL DDL by merely using graph struc-tures. For example, table Personnel was matched to ta-ble Employee despite the lack of textual similarity. Notice that the table still contains correspondences like the one be-tween node Column inG1 to node Column inG2,which are hardly of use given our goal of matching the specific ta-bles and columns. We discuss the filtering of match results in more detail in Section 4. Thesimilarity values shown in the table may appear relatively low. As we will explain, in presence of multiple match candidates for a given model element, relative similarities are ooften more important than absolute values.

<!-- 3 -->

<!-- Fixpoint values for mapping Model A Model B Pairwise connectivity graph Induced propagation graph between A and B a b a,b a1,b a,b a1,b 1.0 a,b 0.5 11 11 11 12 11 11 12 0.5 1.0 1.0 1.0 0.91 a2,b1 ✓ 1.0 a2,b2 0.69 a1,b2 1,b2 a1,b1 a2,b1 a2,b2 a1,b1 a2,b1 a1 a2 b1 b2 12 1.0 1.0 0.39 a1,b1 a1,b1 a1,b2 a1,b2 a1,b 0.33  12 12 0.33 a2,b2 -->
![](https://web-api.textin.com/ocr_image/external/2e309512a4d6c0be.jpg)

**Figure 3. Example illustrating the Similarity Flooding Algorithm**

## 3. Similarity Flooding Algorithm

The internal data model that we use for models and map-pings is based on directed labeled graphs. Every edge in a graph is represented as a triple(s,p,o) , where S and O are the source and target nodes of the edge, and the middle el-ementp is the label of the edge. For a more formal defini-tion of our internal data model please refer to [14]. In this section, we explain our algorithm using a simple example presented in Figure 3. The top left part of the figure shows two models A and B that we want to match.

**Similarity propagation graph** A similarity propagation graph is an auxiliary data structure derived from models A and B that is used in the fixpoint computation of our algo-rithm. To illustrate how the propagation graph is computed from Aand B, we first define a pairwise connectivity graph (PCG) as follows:((x,y),ft(x^{\prime},ime}\right)\right)∈\operatorname{PCG}(A,B)→(x,1p.x′)∈Aand(y,p,y′)∈B.

Each node in the connectivity graph is an element from A×B.. We call such nodes map pairs. The connectivity graph for our example is enclosed in a dashed frame in Fig-ure 3. The intuition behind arcs that connect map pairs is the following. Consider for example map pairs (a,b) and (a1,b1). If a is similar to b, then probably a1 is somewhat similar tob1. The evidence for this conclusion is provided by thel1-edges that connecta to a1 in graph A and b to b1in graph B. This evidence is captured in the connectivity graph as anl1-edge leading from (a,b)to(a1,b1).We call (a1,b1) and (a,b) neighbors.

The induced propagation graph for A and B is shown next to the connectivity graph in Figure 3. For every edge in the connectivity graph, the propagation graph contains an additional edge going in the opposite direction. The weights placed on the edges of the propagation graph indicate how well the similarity of a given map pair propagates to its neighbors and back. These so-called propagation coeffi-cients range from 0 to 1 inclusively and can be computed in many different ways. The approach illustrated in Fig-ure 3 is based on the intuition that each edge type makes an equal contribution of 1.0 to spreading of similarities from a given map pair. For example, there is exactly onel2-edge out of(a1,b)in the connectivity graph. In such case we set the coefficient w((a1,b),.,(a2,b2))in the propagation graph to 1.0. The value 1.0 indicates that the similarity ofa1to b contributes fully to that of 0a2andb2. Analogously, the prop-agation coefficient w(((a2,b2)..(a1b))on the reverse edge is also set to 1.0, since there is exactly one incomingl2-edge for(a2b2).In contrast, twol1-edgesare leaving map pair(a,b) in the connectivity graph. Thus,the weight of 1.0 is distributed equally amongw((a,b,(a1,b1))=05andw((a,b),(a2,b1))=0.5. In [14] we analyze several alternative ways of computing the propagation coefficients.

**Fixpoint computation** Letσ(x,y)≥0be the similar-ity measure of nodes x∈Aandy∈Bdefined as a total function overAxB.. We refer to σ as a mapping. The similarity flooding algorithm is based on an iterative com-putation of σ-values.Letσidenote the mapping between A and Bafterithiteration.Mappingσ0represents the ini-tial similarity between nodes ofAand B, which is obtained e.g., using string comparisons of node labels. In our exam-ple we assume that no initial mapping between A and B is available,i.e.σ0(x,y)=1.0for all(x,y)∈AxB.

In every iteration, the σ-values for a map pair (x,y) are incremented by the σ-values of its neighbor pairs in the propagation graph multiplied by the propagation co-efficients on the edges going from the neighbor pairs to (x,y). For example, after the first iterationσ1(a1,b1)= σ0(a1b1)+σ0(ab)·05=11.5.Analogously,σ1(a,b)= σ0(a,b)+σ0(a1,b1)·1.0+σ0(a2,b1)·1.0=3.0.Then,all values are normalized, i.e., divided by the maximalσ-value (of current iteration)σ1(a,b)=3.0. Thus, after normaliza-tion we getσ1(a,b)=1.0, $σ^{1}\left(a_{1}b_{1}\right)=\frac {1.5}{3.0}=0.5$ ,etc. In general, mappingσi+1is computed from mappingσias follows (normalization is omitted for clarity):

σi+1(x,y)=σi(x,y)+ ∑(bu,bu)∈Bσi(au,bu)⋅w((au,bu),(x,y))+ .au,p,x)∈A,(bu,p,y) ∑(x,p,av)∈A,(y,p,bv)∈Bσi(av,bv)·w((av,bv),(x,y))

<!-- 4 -->

<table border="1" ><tr>
<td>Identifier</td>
<td>Fixpoint formula<br>σi+1=normalize(σi+φ(σi))</td>
</tr><tr>
<td>Basic</td>
<td></td>
</tr><tr>
<td>A</td>
<td>σi+1=normalize(σ0+φ(σi))</td>
</tr><tr>
<td>B</td>
<td>σi+1=normalize(φ(σ0+σi))</td>
</tr><tr>
<td>C</td>
<td>σi+1=normalize(σ0+σi+φ(σ0+σi))</td>
</tr></table>

**Table 3. Variations of the fixpoint formula**

The above computation is performed iteratively until the Euclidean length of the residual vectorΔ(σ,σ-1)be-comes less than 3 for somen&gt;0..If the computation does not converge, we terminate it after some maximal number of iterations. In Section 6 we study the convergence proper-ties of the algorithm. The right part of Figure 3 displays the similarity values for the map pairs in the propagation graph. These values have been obtained after five iterations using the above equation. In the figure, the top three matches with the highest ranks are highlighted in bold. These map pairs indicate how the nodes in A should be mapped onto nodes in B.

Taking normalization into account, we can rewrite the above equation to obtain the 'basic' fixpoint formula shown in Table 3. The function 4 increments the similarities of each map pair based on similarities of their neighbors in the propagation graph. The variations A, B, and C of the fixpoint formula are studied in Section 6. Our experiments suggest that formula C performs best with respect to quality of match results and convergence speed.

## 4.Filters

In this section we examine several filters that can be used for choosing the best match candidates from the list of ranked map pairs returned by the similarity flooding al-gorithm. Usually, for every element in the matched mod-els, the algorithm delivers a large set of match candidates. Hence, the immediate result of the fixpoint computation (like the one shown on the right of Figure 3) may still be too voluminous for many matching tasks. For instance, in a schema matching application the choice presented to a hu-man user for every schema element may be overwhelming, even when the presented match candidates are ordered by rank. We refer to the immediate result of the iterative com-putation as multimapping, since it contains many potentially useful mappings as subsets.

It is not evident, which criteria could be useful for select-ing a desirable subset from a multimapping. An additional complication is that as many as2n different subsets can be formed from a set of n map pairs. To illustrate the selection problem, consider the match result obtained for two tiny modelsA and B that is shown on the left in Figure 4 (the models themselves are are omitted in the figure for clarity). The multimapping Mcontains four map pairs with similar-

<!-- Multimapping M Possible selections: 1.0 a1 1.0 b1 0.81 0.54 0.54 \xrightarrow[cardinality][1,1]-[1,1] $M_{1}=\begin{vmatrix}(a_{1}&b_{1})\\ (a_{2}&b_{2})\end{vmatrix}M_{2}=\begin{vmatrix}(a_{1}&b_{2})\\ (a_{2}&b_{1})\end{vmatrix}$ constraint 82 0.27 b2 ∑M1σ=1.27&lt;∑M2σ=1.35 M but , is stable marriage! -->
![](https://web-api.textin.com/ocr_image/external/8c1cec6b5d3fec81.jpg)

**Figure 4. Cumulative similarity vs. 'stable** **marriage'**

<!-- 1.0 1.0 1.0 a1 a1 b1 0.81 0.54 1.0 1.0 a2 0.50 0.33 b2 -->
![](https://web-api.textin.com/ocr_image/external/263e4ccd47b5dc19.jpg)

**Figure 5. Relative similarities for the example** **in Figure 4**

itiesσ(a1,b1)=1.0,σ(a2,b1)=0.54,etc.From the set of 4 pairs,24=16distinct subsets can be selected. Every one of these 16 subsets may be a plausible alternative for the final match result presented to the user.

We address the selection problem using a three-step ap-proach. First, we use the available application-specific con-straints to reduce the size of the multimapping. As exem-plified below, typing and cardinality constraints may help to eliminate many map pairs from the multimapping. As a sec-ond step, we use selection techniques developed in context of matching in bipartite graphs to pick out the subset that is finally delivered to the user. At last, we evaluate the useful-ness of particular selection techniques for a given class of matching tasks (e.g. schema matching) and choose the tech-nique with empirically best results. In the rest of this section we discuss the first two steps in more detail.We present an evaluation of several selection techniques in Section 6.

**Constraints** Frequently, matching tasks include application-specific constraints that can be used for pruning of a large portion of possible selections. Recall our relational schemasS1(Personnel)andS2(Employee) from Section 2. At least two useful constraints are con-ceivable for this matching scenario. First, we could use a typing constraint to restrict the result to only those mmatches that hold between columns or tables, i.e., we can ignore matches of keys, data types etc. Second, if our goal were to populate the Personnel table with data from the Employee table, we could deploy a cardinality constraint that requires exactly one match candidate for every element of schemaS1. In this case, the cardinality of the resulting mapping would have to satisfy the restriction [0,n]-[1,1] (using the UML notation). The right expression [1,1]] limits

<!-- 5 -->

the number ofS2 -elements that may match each element of S1to exactly one (between a lower limit of 1 and an upper limit of 1). Conversely, the left expression [0,n]] specifies the valid number ofS1-match candidates (between 0 and n) for each element ofS2,i.e.elements ofS2may remain unmatched or may have one or more match candidates.

Unfortunately, in many matching tasks typing or cardi-nality constraints do not narrow down the match result suf-ficiently. For example, even after applying a one-to-one ([1,1]-[1,1]) cardinality constraint in Figure 4, we are still left with two sets of map pairs M1 and M2. Below we ex-amine several strategies for making the decision between the remaining alternatives Mii.

**Selection** **metrics** To make an educated choice between Mi'swe need an intuition of what constitutes a 'better' mapping. Fortunately, our selection dilemma is closely re-lated to well-known matching problems in bipartite graphs, so that we can build on intuitions and algorithms developed for solving this class of problems (see e.g.[12,8]).In the graph matching literature, a matching is defined as a map-ping with cardinality[0,1]-[0,1],i.e., a set of edges no two of which are incident on the same node. A bipartite graph is one whose nodes form two disjoint parts such that no edge connects any two nodes in the same part. Thus, a mapping can be viewed as an undirected weighted bipartite graph.

A helpful intuition that we will predominantly use for ex-plaining alternative selection strategies for multimappings is provided by the so-called stable marriage problem. To remind, in an instance of the stable marriage problem, each ofn women and n men lists the members of the opposite sex in order of preference. The goal is to find the best match between men and women. A stable marriage is defined as a complete matching of men and women with the property that there are no two couples(x,y) and(x′,y′)such thatx prefersy′ to y and y′ prefersx to x′. For obviouis reasons, such a situation would be regardled as unstable. Imagine that in Figure 4 elementsa1 and a2 correspond to women. Then,menb1 andb2would be the primary and the sec-ondary choice for womana1. Obviously,mappingM1sat-isfies the stable marriage condition,whereas M2does not. InM2,womana1 and man b1 favor each other over their actual partners, which puts their marriages in jeopardy.

The stable-marriage property provides a plausible crite-rion for selecting a desired mapping from a multimapping. Further selection criteria can be borrowed from other well-known matching problems like the assignment problem, finding a maximal matching, etc. For example, the as-signment problem consists in finding a mnatchingMiin a weighted bipartite graph Mthat maximizes the total weight (cumulative similarity)∑(x,y)∈Miσ(x,y). Viewed as a marriage, such matching maximizes the total satisfaction of all men and women. In Figure 4∑M2σ=0.81+0.54= 1.35,whereas∑M1σ=1.0+0.27=1.27..Thus,M2maximizes the total satisfaction of all men and women even thoughM2is not a stable marriage.

To summarize, the filtering problem can be characterized by providing a set of constraints and a selection function that picks out the 'best' subset of the multimapping under a given selection metric. Conceptually, the selection func-tion assigns a value to every subset of the multimapping. The subset for which the function takes the largest/smallest value is selected as the final result. For example, using the assignment problem as selection metric, we can construct a filter that applies a cardinality constraint [0,1]-[0,1] and utilizes a selection function∑(x,)∈Miσ(x,)to choose the best subset. In concrete implementations of selection functions, we can often find algorithms that avoid enumer-ating all subsets of the multimapping and determine the de-sired subset directly.

In the remainder of this section we describe a filter that produced empirically best results in a variety of schema matching tasks, as we show later in Section 6. This ap-proach is implemented in our testbed as theSelectThresh-old operator. The intuition behind this approach is based on a perfectionist egalitarian polygamy, which means that no male or female is willing to accept any partner(s) but the best. For a more detailed discussion of alternative selection approaches please refer to [14].

The SelectThreshold operator uses relative similarities, as opposed to the absolute similarities of map pairs com-puted by the flooding algorithm. Absolute similarity is sym-metric, i.e. x is similar to y exactly as y to x. Under the marriage interpretation, this mmeans that any two prospec-tive partners like each other to the same extent. Consider-ing relative similarities suggests a more diversified interpre-tation. Relative similarities are asymmetric and are com-puted as fractions of the absolute similarities of the best match candidates for any given element. In the example in Figure 4,b1is the best match candidate fora2,so we set $\vec {σ}_{\text {rl}}\left(a_{2},b_{1}\right):=1.0.$ .The relative similarity for all other match candidates of a2 is computed as a fraction of σ(a2,b1).Thus, $\vec {σ}_{el}\left(_{},b_{}\right):=\frac {σ\left(_{},b_{}\right)}{σ\left(_{},b_{1}\right)}=\frac {0.7}{0.54}=0.5.$ All relative similarities for this example are summarized in Figure 5.

The SelectThreshold operator selects a subset of a multimapping, in which all map pairs carry a relative sim-ilarity value of at leasttrel. For example,fortrel=0.5in Figure 5,womana2 would accept manb2as a partner, but manb2would reject womana2since\stackrel←σrel(2,b2)= 0.33&lt;0.5. Most of the time, SelectThreshold ith trel=1.0yields matchings, or monogamous societies. In a less picky version of the operator withtel&lt;10,more persons have a chance to find a partner, and polygamy is more likely. We demonstrate the impact of threshold value trelin Section 5. SelectThreshold operator selects a sub-set of the multimapping which is guaranteed to satisfy the stable-marriage property in a polygamous society. As we illustrate in Section 6, the stable marriage property proved instrumental for filtering multimappings in schema match-ing scenarios.

<!-- 6 -->

## 5. Assessment of Matching Quality

In this section, we suggest a metric for measuring the quality of automatic matching algorithms. A crucial issue in evaluating matching algorithms is that a precise defini-tion of the desired match result is often impossible. In many applications the goals of matching depend heavily on the intension of the users, much like the users of an informa-tion retrieval system have varying intensions when doing a search. Typically, a user of an information retrieval sys-tem is looking for a good, but not necessarily perfect search result, which is generally not known. In contrast, a user per-forming say schema matching is often able to determine the perfect match result for a given match problem. Moreover, the user is willing to adjust the result manually until the in-tended match has been established. Thus, we feel that the quality metrics for matching tasks that require tight human quality assessment need to have a slightly different focus than those developed in information retrieval.

The quality metric that we suggest below is based upon user effort needed to transform a match result obtained au-tomatically into the intended result. We assume a strict no-tion of matching quality i.e. being close is not good enough. For example, imagine that a matching algorithm comes up with five equally plausible match candidates for a given el-ement, then decides to return only two of them, and misses the intended candidate(s). In such case, we give the al-gorithm zero points despite the fact that the two returned candidates might be very similar to what we arelooking for.Moreover, our metric does not address semiautomatic matching, in which the user iteratively adjusts the result and invokes repeatedly the matching procedure. Thus,the accu-racy results we obtain here can be considered 'pessimistic', i.e., our matching algorithm may be 'more useful' that what our metric predicts.

**Matching** **accuracy** Our goal is to estimate how much effort it costs the user to modify the proposed match re-sultP={(x1,1),⋯,(xn,n)}into the intended result I={(a1,b1),⋯,(am,bm)}. The user effort can be mea-sured in terms of additions and deletions of map pairs per-formed on the proposed match result P. One simplified metric that can be used for this purpose is what we call match accuracy.L=\|P∩I\|be the number of correct suggestions. The difference(n-c)denotes the number of false positives to be removed from P,and (-c)is the number of false negatives, i.e. missing matches that need to be added. For simplicity, let us assume that deletions and additions of match pairs requirethe same amount of effort, and that the verification of a correct match pair is free. If the user performs the whole matching procedure manually (and does not make mistakes), m add operations are required. Thus, the portion of the manual clean-up needed after ap-plying the automatic matcher amounts to $\frac {(-c)+(m-c)}{m}$  of the fully manual matching.

We approximate the labor savings obtained by using an automatic matcher as accuracy of match result, defined as $1-\frac {(n-)+(m-)}{m}$ .In a perfect match,n=m=cresulting in accuracy 1. Notice that $\frac {c}{m}$ $\text {and}\frac {c}{n}$ correspond to recall and precision of matching [11]. Hence, we can express match accuracy as a function of recall and precision as follows:

Accuracy $=\text {Recall}\left(2-\frac {1}{\text {Precision}}\right)$ $=1-\frac {(n-c)+(m-c)}{m}=\frac {c}{m}\left(2-\frac {n}{c}\right)$ 

In the above definition, the notion of accuracy only makes sense if precision is not less than 0.5, i.e at least half of the returned matches are correct. Otherwise, the accu-racy is negative. Indeed, if more than a half of the matches are wrong, it would takethe user more effort to remove the false positives and add the missing matches than to do the matching manually from scratch. As expected, the best ac-curacy 1.0 is achieved when both precision and recall are equal to 1.0.

**Intended** **match** **result** Accuracy, as well as recal1 and precision, are relative measures that depend on the intended match result. For a meaningful assessment of match qual-ity, the intended match result must be specified precisely. Recall our example dealing with relational schemas that we examined in Section 2. Three plausible match results for this example (that we call Sparse, Expected,and Ver-bose) are presented in Table 4. A plus sign (+) indi-cates that the map pair shown on the right is contained in the corresponding desired match result. For example, map pair ([Table: Personnel],[Table:Em-ployee]) belongs to both Expected and Verbose intended results. The Expected result is the one that we consider the most natural one. The Verbose result illustrates a scenario where matches are included due to additional information available to the human designer. For example, the data in table Personnel is obtained from both Employee and Department, although this is not apparent just by look-ing at the schemas. Similarly, the Sparse result is a match-ing where some correspondences have been eliminated due to application-dependent semantics. Keep in mind that in the Sparse and Verbose scenarios, the human selecting the 'perfect' matchings has more information available than our matcher. Thus, clearly we cannot expect our matching al-gorithm to do as well as in the Expected case.

<!-- 7 -->

<table border="1" ><tr>
<td>Sparse</td>
<td>Expected</td>
<td>Verbose</td>
<td>Node in G1</td>
<td>Node in G2</td>
</tr><tr>
<td rowspan="6">+</td>
<td rowspan="2">+</td>
<td>+</td>
<td>[Table: Personnel]</td>
<td>[Table:Employee]</td>
</tr><tr>
<td>+</td>
<td>[Table: Personnel]</td>
<td>[Table: Department]</td>
</tr><tr>
<td>+</td>
<td>+</td>
<td>[UniqueKey:perskey]</td>
<td>[PrimaryKey: on EmpNo]</td>
</tr><tr>
<td rowspan="3">+</td>
<td>+</td>
<td>[Col: Personnel/Dept]</td>
<td>[Col: Department/DeptName]</td>
</tr><tr>
<td>+</td>
<td>[Col: Personnel/Dept]</td>
<td>[Col: Department/DeptNo]</td>
</tr><tr>
<td>+</td>
<td>[Col: Personnel/Dept]</td>
<td>[Col: Employee/DeptNo]</td>
</tr><tr>
<td>+</td>
<td>+</td>
<td>+</td>
<td>[Col: Personnel/Pno]</td>
<td>[Col: Employee/EmpNo]</td>
</tr><tr>
<td>+</td>
<td>+</td>
<td>+</td>
<td>[Col: Personnel/Pname]</td>
<td>[Col: Employee/EmpName]</td>
</tr><tr>
<td>+</td>
<td>+</td>
<td>+</td>
<td>[Col: Personnel/Born]</td>
<td>[Col: Employee/Birthdate]</td>
</tr></table>

**Table 4. Three plausible intended match results for matching problem in Figure 1**

<!-- "sparse" 100% Recall 75% 50% Precision 25% 0% tral-threshold 1.0 .95 9 .85 8 .75 7.65 6 -25% -50% Accuracy -75% -100% -->
![](https://web-api.textin.com/ocr_image/external/63021b8d22e57fc0.jpg)

<!-- "expected" 100% Recall 75% 50% Precision 25% 0% ti-threshold 10.95 9 .85 8 .75 .7 .65 6 -25% -50% Accuracy -75% -100% -->
![](https://web-api.textin.com/ocr_image/external/cf413231ffb62c04.jpg)

<!-- "verbose" 100% Recall 75% Precision 50% 25% 0% tryl-threshold 10.95 9 .85 .8 .75 765 -25% -50% Accuracy -75% -100% -->
![](https://web-api.textin.com/ocr_image/external/c31d8cf1dc3285be.jpg)

**Figure 6. Matching accuracy as a function of**trel**-threshold for intended match results Sparse, Ex-pected, and Verbose from Table 4**

Accuracy, precision, and recall obtained for all three in-tended results using version C of the flooding algorithm (see Table 3) are summarized in Figure 6. For each diagram, we executed a script like the one presented in Section 2. The SelectThreshold operator was parameterized usingtrel-threshold values ranging from 0.6 to 1.0. As an additional last step in the script, we applied operator SQLMapFil-ter that eliminates all matches except those between tables, columns, and keys.¹ As shown in the figure, match accu-racy 1.0 is achieved for0.95≤trl≤1.0in the Expected match, i.e., no manual adjustment of the result is required from the user. In contrast, if the intended result is Sparse, the user can save only 50% of work at best. Notice that the accuracy quickly becomes negative (precision goes below 0.5) with decreasing threshold values. Using no threshold filter at all,i.e.trel=0,,yields recall of 100% but only 4% precision, and results in a desastrous accuracy value of -2144% (not shown in the figure). Increasing threshold val-ues corresponds to the attempt of the user to quickly prune undesired results by adjusting a threshold slider in a graph-ical tool.

Figure 6 indicates that the quality of matching al-gorithms may vary significantly in presence of different matching goals. As mentioned earlier, our definition of ac-curacy is pessimistic, i.e., the user may save more work as

¹SQLMapFilter does not filter out (unlikely) matches between say ta-bles and columns.

indicated by the accuracy values. The reason for that is twofold.On the one hand, if accuracy goes far below zero, the user will probably scrap the proposed result altogether and start from scratch. In this case, no additional work (in contrast to that implied by negative accuracy) is required. On the other hand, removing false positives is typically less labor-intensive than finding the missing match candidates. For example, consider the data pointtl=0.75 in the Ex-pected diagram. The matcher found all 6 intended map pairs (100% recall), and additionally returned 6 false positives (50% precision) resulting in an accuracy of 0.0. Arguably, removing these false positives requires less work as com-pared to starting with a blank screen.

## 6. Evaluation of algorithm and filters

To evaluate the performace of the algorithm for schema matching tasks, we conducted a user study with help of eight volunteers in the Stanford Database Group. The study also helped us to examine how different filters and pa-rameters of the algorithm affect the match results. For our study we used nine relatively simple match problems.²Some of the problems were borrowed from reseach papers [15,6,18]. Others were derived from data used on the web-

2The complete specificationof thematch tasks handed out to the users is available at http://www-db.stanford.edu/~melnik/mm/sfa/

<!-- 8 -->

<!-- 100 Total average 80 ■User 1 60 ■User 2 sBuAes JoaeI AoenSae ☐User 3 40 ■User 4 ■User 5 User 6 20 User 7 ■Avg user 0 1 2 3 4 5 6 7 8 9 -20 match problem -->
![](https://web-api.textin.com/ocr_image/external/9f5c872cbcabae97.jpg)

**Figure 7. Average matching accuracy for 7 users and 9 matching problems**

sites like Amazon.com or Yahoo.com. Every user was re-quired to solve tasks of three different kinds (shown along thex-axisof Figure 7):

1. matching of XML schemas (Tasks 1,2,3)

2. matching of XML schemas using XML data instances (Tasks 4,5,6)

3. matching oof relational schemas (Tasks 7,8,9)

The information provided about the source and target schemas was intentionally vague. The users were asked to imagine a plausible scenario and to map elements in both schemas according to the scenario they had in mind. No cardinality constraints were given (any[0,n]-[0,n] mapping was accepted). Noteworthy is that almost no two users could agree on the intended match result for a given matching task, evenwhen examples of data instances were provided (tasks 4,5,6). Therefore, we could hardly expect any automatic procedure to produce excellent results. From eight users, one outlier (i.e. the user with highly deviating results) was eliminated. The accuracy in percent achieved by our algorithm (using fixpoint formula C) for each of the seven users and every task is summarized in Figure 7. The accuracy metric was used to estimate the amount of work that a given user could save by using our algorithm. The accuracy data was obtained after applying SelectThresh-old operator withtrel=1. Negative accuracy of-14% in Task 3 indicates that User 1 would have spent 14% more work adjusting the automatic match result than doing the match manually.

Note that in Task 1 the algorithm performed very well, while in Task 2 the results were poor. It turned out that the models used in Task 2 had very simple structure, so that the algorithm was mainly driven by the initial textual match. We did not use any dictionaries for string matching in any of the experiments reported in this paper. Hence, the syn-onyms used in Task 2 were considered as plausible matches by humans but were not recognized by the algorithm. The matching accuracy over 7 users and 9 problems averaged

<!-- 70 60 50 ■Basic (AaenCae 03020 10 -10 Threshold Exact Best Rgh Left -20 -30 (-58.5) (-94.8) filter -->
![](https://web-api.textin.com/ocr_image/external/29126659b000a360.jpg)

**Figure 8. Matching accuracy for different fil-ters and three versions of the algorithm**

to 52%. Hence, our study suggests that for many matching tasks, as much as a half of manual work can be saved using very little application-specific code. This figure is typically even higher in simpler tasks, e.g. when matching two XML documents conforming to the same DTD. Using synonyms may further improve the results of matching. The sizes of the propagation graphs obtained from schemas used in the study ranged from 128 to 1222 edges.

Using matching accuracy as the quality measure, we uti-lized the data collected in the user study to drive our evalu-ation and tuning of the algorithm for schema matching.As a result of this evaluation, we determined the parameters of the algorithm and the filter that performed best on average for all users and matching problems in our study. The vari-ations of the fixpoint formula that we used are depicted in Table 3. Using distinct fixpoint formulas results in different multimappings produced by the algorithm as well as differ-ent convergence speed. WVe then applied different filters to choose the best subsets of multimappings. Figure 8 sum-marizes the accuracy (averaged over all tasks) obtained for every version of the algorithm and filter that we used. The filters were defined as follows:

·Threshold filter corresponds to the SelectThreshold operator described in Section 4. It produces mappings of cardinality [0,n]-[0,n] using relative-similarity thresholdtrel=1.0.

<!-- 9 -->

·Exact is a [0,1]-[0,1] version of Threshold,which yields monogamous societies.

·Best returns a[0,1]-[0,1] mapping using a selec-tion metric that corresponds to the assignment prob-lem. The implementation of the filter uses a greedy heuristic. For the next unmatched element, a best available candidate is chosen that maximizes the cu-mulative similarity.

·Left yields a [0,1]-[1,1] mapping, in which ev-ery node on the left is assigned a match candidate that maximizes the cumulative similarity. Right is a [1,1]-[0,1]counterpart of Left.

·Outer filter delivers a [1,n]-[1,n] mapping,in which every node on the left and on the right is guaranteed to have at least one match candidate.

As suggested by Figure 8, the best overall accuracy of 57.9%was achieved using Threshold filter with the fixpoint formula B. The accuracy of Threshold and Exact filters lie very close to each other. This is not surprising, since Thresholdwithtrel=1.0 typically produces [0,1]-[0,1]mappings. In our study, Right consistently outperforms Left, since in most matching tasks the right schemas were smaller; nodes in right schemas were therefore more likely to appear in the intended match results supplied by the users. Outer performed worst, since in many tasks only small portions of schemas were intended to have matching counterparts.

We tried to estimate the usefulness of other filters, which are either hard to implement or require extensive compu-tation, by using sampling. For example,a filter that re-turns a maximal matching (a [0,1]- [0,1] mapping with the most map pairs) is apparently not an optimal one for schema matching. Under formula B, the total number of map pairs in all tasks after applying the Best filter is 101, with associated accuracy of 40%. This accuracy value is lower than 54% obtained using the Exactfilter that yields only 73 map pairs. Overall, our studdy suggests that preserv-ing the stable-marriage property is desirable for selecting subsets of multimappings.

Notice that the fixpoint formulae A, B, and C yield com-parable matching accuracy for each filter. However, for-mula C has much better convergence properties, as sug-gested by Table 5. The table shows the number n of it-erations that were required in every task to obtain a resid-ual vector\|Δ(σ,..,σ-1)\|&lt;0.05.For every fixpointfor-mula, we executed the algorithm in two versions,'as is' and 'strongly connected'. Strongly connected versions guar-antee convergence. This effect is achieved by makingσ0contain positive similarity values (e.g. at least 0.001) for each map pair in the cross-product of nodes of left and right

<!-- 70 w/ freq 60 w/o freq --avg w/ freq 50 avg wio freq ( AoeJnO9n 40 30 20 10 0 0 25 50 100 200 400 randomization(%) -->
![](https://web-api.textin.com/ocr_image/external/cfbe6f9621c0ac7f.jpg)

**Figure 9. Impact of randomizing initial simi-larities on matching accuracy**

schemas. We found experimentally that the strongly con-nected versions of the algorithm yielded approximately the same overall accuracy for the filters that preserve the stable-marriage property (Threshold, Exact,and Best). In contrast, enforcing convergence had a substantial negative impact on accuracy for the filters Left, Right,and Outer. For a detailed dicussion of convergence criteria please refer to [14].

We investigated seven distinct approaches to comput-ing the propagation coefficients in the induced propagation graph. In the approach illustrated in Section 3, we use a so-called inverse-product formula: we count the number of arcs with a certain label that leave a given pair of nodes in both graphs, multiply the two numbers, and take the inverse of this product as a propagation coefficient. In our user study,we found that the best overall match results were pro-duced using the inverse-average formula. In this formula, we take the inverse of the average number (instead of prod-uct) of equilabeled arcs. A formal definition of the formulas that we examined and the details of this experiment are pre-sented in [14].

As a last experiment in this section, we study the impact of the initial similarity values(σ0)on the performance of the algorithm. For this purpose, we randomly distorted the initial values computed by the string matcher. The initial similarities were computed using two versions of a string matcher, one of which took term frequencies into account. Figure 9 depicts the influence of randomization on match-ing accuracy across all users and matching tasks. For ex-ample, randomization of 50% means that every initial simi-larity value was randomly increased or decreased by x per-cent,x∈[-50%,50%]. Negative similarity was adjusted to zero. It is noteworthy that a randomization factor of 100% introduced accuracy penalty of just about 15%. This result indicates that the similarity flooding algorithm is relatively robust against variations in seed similarities. The dotted lines show another radical modification of initial similari-ties, in which each non-zero value inσ0was set to the same number computed as the average of all positive similarity values. In this case, the accuracy dropped to 30%, which

<!-- 10 -->

<table border="1" ><tr>
<td>Formula</td>
<td>T1</td>
<td>T2</td>
<td>T3</td>
<td>T4</td>
<td>T5</td>
<td>T6</td>
<td>T7</td>
<td>T8</td>
<td>T9</td>
<td>Total</td>
</tr><tr>
<td>A(as is)</td>
<td>18</td>
<td>48</td>
<td>122</td>
<td>78</td>
<td>8</td>
<td>12</td>
<td>37</td>
<td>25</td>
<td>25</td>
<td>8</td>
</tr><tr>
<td>A(strongly connected)</td>
<td>15</td>
<td>56</td>
<td>89</td>
<td>81</td>
<td>1488</td>
<td>18</td>
<td>48</td>
<td>25</td>
<td>31</td>
<td>1851</td>
</tr><tr>
<td>B(as is)</td>
<td>8</td>
<td>428</td>
<td>17</td>
<td>39</td>
<td>8</td>
<td>13</td>
<td>10</td>
<td>24</td>
<td>21</td>
<td>568</td>
</tr><tr>
<td>B (strongly connected)</td>
<td>7</td>
<td>268</td>
<td>21</td>
<td>32</td>
<td>13</td>
<td>15</td>
<td>14</td>
<td>21</td>
<td>53</td>
<td>444</td>
</tr><tr>
<td>C(as is)</td>
<td>7</td>
<td>9</td>
<td>9</td>
<td>11</td>
<td>7</td>
<td>7</td>
<td>9</td>
<td>10</td>
<td>9</td>
<td>78</td>
</tr><tr>
<td>C(strongly connected)</td>
<td>7</td>
<td>9</td>
<td>8</td>
<td>11</td>
<td>7</td>
<td>5</td>
<td>9</td>
<td>7</td>
<td>9</td>
<td>72</td>
</tr></table>

**Table 5. Illustration of convergence properties of variations of fixpoint formula for tasks**T1,⋯,T9**in** **the user studdy. Shows iterations needed until length of residual vecto**o&lt;00

still saves the users on average one third of the manual work.

To summarize, the main results of our study were the following:

·For an average user, overall labor savings across all tasks were above 50%. Recall from Section 5 that our accuracy metric gives a pessimistic estimate, i.e. actual savings may be even higher.

·A quickly converging version of the fixpoint formula (C did not introduce accuracy penalties.

·Threshold filter performed best.

·The best formula for computing the propagationcoef-ficients was based on the inverse average [14].

·The flooding algorithm is relatively insensitive to'er-rors' in initial similarity values.

## 7.Related Work

Our work was inspired by model management scenarios presented in the vision paper [2] by Bernstein et al. In par-ticular, our scripts use similar high-level operations on mod-els. Such an approach can significantly simplify the devel-opment of metadata-based tasks and applications compared to the use of current metadata repositories and their low-level APIs.

A recent classification and review of matching tech-niques can be found in [18]. Most of the previously pro-posed approaches lack genericity and are tailored to a spe-cific application domain such as schema or data integra-tion, and specific schema types such as relational or XML schemas. Moreover, most approaches are restricted to find-ing 1:1 matching correspondences. A few promising ap-proaches not only use schema-level but also instance-level information for schema matching [11,6]. Unfortunately, their use of neural networks [11] or machine learning tech-niques [6] introduces additional preparing and training ef-fort.

Concurrently and independently to the work reported in this paper, a generic schema matching approach called Cu-pid was developed at Microsoft Research [13]. It uses a comprehensive name matching based on synonym tables and other thesauri as well as a new structural matching ap-proach considering data types and topological adjacency of schema elements.

Many other studies have used more sophisticated linguis-tic (name/text) matchers compared to our very simple string matcher, e.g. WHIRL [5]. The work in [15] addresses the related problem of determining mapping expressions be-tween matching elements.

In general, match algorithms developed by different re-searchers are hard to compare since most of them are not generic but tailored to a specific application domain and schema types. Moreover, as we have discussed in Section 5, matching is a subjective operation and there is not always a unique result. Previously proposed metrics for measur-ing the matching accuracy [11,6] did not consider the extra work caused by wrong match proposals. Our accuracy met-ric is similar in spirit to measuring the length of edit scripts as suggested in [4]. However, we are counting the edit oper-ations on mappings, rather than those performed on models to be matched.

In designing our algorithm and the filters, we borrowed ideas from three research areas. The fixpoint computation corresponds to random walks over graphs [16], as explained in [14]. A well-known example of using fixpoint compu-tation for ranking nodes in graphs is the PageRank algo-rithm used in the Google search engine [3]. Unlike Page-Rank, our algorithm has two source graphs and extensively uses and depends on edge labeling. The filters that we pro-posed for choosing subsets of multimappings are based on the intuition behind the class of stable marriage problems [8]. General matching theory and algorithms are compre-hensively covered in [12]. Finally, the quality metric that we use for evaluating the algorithm is related to the preci-sion/recall metrics developed in the context of information retrieval.

The data model used in this paper is based on the RDF model [10]. For transforming native data into graphs we use graph-based models defined for different applications (see e.g.[1,17,7]).

<!-- 11 -->

## 8.Conclusion

In this paper we presented a simple structural algorithm based on fixpoint computation that is usable for matching of diverse data structures. We illustrated the applicability of the algorithm to a variety of scenarios. We defined several filtering strategies for pruning the immediate result of the fixpoint computation. We suggested a novel quality metric for evaluating the performance of matching algorithms,and conducted a user study to determine which configuration of the algorithm and filters performs best in chosen schema matching scenarios.

The similarity flooding algorithm and the filters dis-cussed in the paper are used as operators in the testbed that we implemented. In our testbed, high-level algebraic oper-ations are deployed for manipulating models and mappings using scripts like the one shown in Section 1. The testbed supports schema definitions and instancedata available in SQL DDL, XML,OEM, UML, and **RDF.**

Additional aspects of our work are covered in the ex-tended technical report [14]. These aspects include conver-gence and complexity of the flooding algorithm, a summary of open issues and limitations, architecture and implemen-tation of the testbed, and several detailed examples that il-lustrate computing schema correspondences using instance data, or finding related elements in a data instance.

## Acknowledgements

We thank Phil Bernstein, Alon Halevy, Jayant Madha-van, and the members of the Stanford Database Group for discussion and comments that helped strengthen the paper.

## References

[1] P. A. Bernstein, T. Bergstraesser, J. Carlson, S. Pal, P. Sanders, and D. Shutt. Microsoft Repository Version 2and the Open Information Model. Information Systems, pages 71-98,1999.

[2] P. A. Bernstein, A. Halevy, and RR. Pottinger. A Vision for Management of Complex Models. SIGMOD Record,pages 55-63,2000.

[3] S.Brin and L. Page. The Anatomy of a Large-Scale Hyper-textual Web Search Engine. In Proc. WWW17 Conf. Com-puter Netwvorks,1998.

[4] S.S. Chawathe and H. Garcia-Molina. Meaningful Change Detection in Structured Data. In Proc. SIGMOD'97,pages 26-37,1997.

[5] W. W. Cohen. Integration of Heterogeneous Databases Without Common Domains Using Queries Based on Textual Similarity. In Proc. SIGMOD 1998,pages 201-212,1998.

[6] A.Doan, P. Domingos, and A. Halevy. Reconciling Schemas of Disparate Data Sources: A Machine-Learning Approach. In Proc. SIGMOD 2001,2001.

[7] XML Document Object Model (DOM), W3C Recom-mendation. http://www.w3.org/TR/REC-DOM-Level-1/,Oct.1998.

[8] D. Gusfield and R. Irving. The Stable Marriage Problem: Structure and Algorithms. MIT Press, Cambridge, MA, 1989.

[9] M. Kanehisa. Post-Genome Informatics. Oxford University Press,2000.

[10] O. Lassila and R. Swick. Resource Description Framework (RDF) Model and Syntax Specification. http://www.w3.org/TR/REC-rdf-syntax/, 1998.

[11] W.-S. Li and C. Clifton. SEMINT: A tool for identifying attribute correspondences in heterogeneous databases using neural networks. Trans. on Data & Knowledge Engineering, pages 49-84,2000.

[12] L. Lovàsz and M. Plummer. Matching Theory. North-Holland, Amsterdam, 1986.

[13] J.Madhavan, P.A. Bernstein, and E. Rahm. Generic Schema Matching with Cupid. In Proc. 27th VLDB Conf.,Sept. 2001.

[14] S. Melnik, H. Garcia-Molina, and E. Rahm. Similarity Flooding: A Versatile Graph Match-ing Algorithm. Extended Technical Report, http://dbpubs.stanford.edu/pub/2001-25, 2001.

[15] R. J. Miller, L.M. Haas, and M. A. Hernandez. Schema Mapping as Query Discovery. In Proc. VLDB 2000, 2000.

[16] R. Motwani and P. Raghavan. Randomized Algorithms. Cambridge University Press, 1995.

[17] Y.Papakonstantinou, H. GGarcía-Molina, and J. Widom. Ob-ject Exchange Across Heterogeneous Information Sources. In Proc. of the 11th IEEE Int. Conf. on Data Engineering (ICDE),pages 251-260,Taipe, Taiwan, Mar. 1995.

[18] E. Rahm and P. A. Bernstein. On Matching Schemas Automatically. Technical Report MSR-TR-2001-17, http://www.research.microsoft.com/pubs/, Feb. 2001.

<!-- 12 -->


---
name: error-diagnosis-system
version: 3.1.0
description: "错题智能诊断系统：支持错题拍照录入、AI分类、对话式诊断、生成个性化学习建议报告。v3.1新增：飞书IM实时对话、Bot名称可自定义。"
metadata:
  requires:
    bins: ["lark-cli"]
    python_packages: ["sentence-transformers", "transformers", "torch", "Pillow", "scikit-learn"]
  cliHelp: "python3 ~/.claude/skills/error-diagnosis-system/main.py --help"
---

# error-diagnosis-system v3.1

错题智能诊断系统，基于飞书生态实现。核心价值：**不批评、不施压，通过对话式诊断找到真实问题根源**。

**Bot名称**：默认为"朱子煜的Labubu助手"，可通过环境变量自定义

## 核心功能

### 1. 错题录入（v2.0+）
- 家长拍照上传 → AI OCR识别（含手写） → 自动分类 → 存储到多维表格
- **v2.1增强**: 图片预处理（灰度化/对比度/降噪）、图片附件自动上传

### 2. 智能分析（v2.0+）
- 知识点提取与匹配（关键词+BERT语义+规则推理）
- 错误类型判断（概念/计算/审题/情绪）
- 同类错题聚合
- **v2.1增强**: 三层匹配模型（关键词+BERT+规则）

### 3. 对话式诊断（v2.1新增）
- 触发条件检查（同一知识点≥2次错误自动触发）
- AI与学生一对一对话，三层诊断（知识/心理/习惯）
- 回答分析与归因
- 生成诊断结果

### 4. 诊断报告（v3.0已开发）
- 飞书文档输出 - 基于Lark-flavored Markdown
- 知识掌握度评估 - 多维度评分体系
- 错误归因分析 - 三层次归因（知识/心理/习惯）
- 个性化建议 - 知识补强、习惯培养、心理调适
- 家长沟通指南 - 推荐话术与活动建议

## 系统架构

```
错题智能诊断系统 v2.1
├── 错题录入层
│   ├── 图片预处理 (PIL: 灰度/对比度/降噪)
│   ├── OCR识别 (印刷体+手写体+图形描述)
│   ├── 置信度评估 (<70%标记需人工校对)
│   ├── 知识点匹配 (关键词+BERT+规则)
│   └── 图片附件上传 (Base附件字段)
├── 智能分析层
│   ├── 错误类型判断
│   ├── 知识点关联
│   └── 诊断触发检查
├── 对话诊断层 (v2.1新增)
│   ├── 触发条件判断
│   ├── 多轮对话管理
│   ├── 回答分析引擎
│   └── 归因结论生成
└── 报告输出层 (待开发)
    └── 飞书文档生成
```

## 数据表结构

Base Token: `WcvObbF27aFEfksdGfKcY8rLnDc`
Base URL: https://q0v1v3t05w7.feishu.cn/base/WcvObbF27aFEfksdGfKcY8rLnDc

### 错题库 (tblQpbUFz2Yd1eoX)
- ID: 自动编号
- 学生ID: 文本
- 题目图片: 附件（v2.1）
- OCR文本: 文本
- 科目: 单选（数学/语文/英语）
- 年级: 单选（1-6年级）
- 教材版本: 单选
- 知识点: 文本
- 错误类型: 多选
- 诊断状态: 单选

### 学生档案 (tblBRmNI9d98RnQE)
- ID, 姓名, 年级, 薄弱知识点, 情绪特点

### 知识点库 (tblNQA22GTd5NHyR)
- ID, 科目, 年级, 知识点名称, 概念定义

### 诊断记录 (tblyU5Y8Oj3vzqfq)
- ID, 错题ID, 归因结果, 诊断结论, 报告链接

## 使用方法

### 录入错题
```bash
python3 ~/.claude/skills/error-diagnosis-system/main.py upload \
  --image-path /path/to/image.jpg \
  --student-id "学生ID"
```

### 检查诊断触发条件
```bash
python3 ~/.claude/skills/error-diagnosis-system/main.py check-trigger \
  --student-id "学生ID" \
  --knowledge-point "知识点"
```

### 开始诊断
```bash
# 启动诊断会话
python3 ~/.claude/skills/error-diagnosis-system/main.py diagnose \
  --question-id "错题ID" \
  --student-id "学生ID" \
  --knowledge-point "知识点"

# 处理学生回答
python3 ~/.claude/skills/error-diagnosis-system/main.py diagnose \
  --session-id "会话ID" \
  --answer "学生回答内容"
```

### 测试OCR
```bash
python3 ~/.claude/skills/error-diagnosis-system/main.py test-ocr \
  --image-path /path/to/image.jpg
```

### 查看系统状态
```bash
python3 ~/.claude/skills/error-diagnosis-system/main.py demo
```

## 对话诊断流程示例

```
检查触发条件
    ↓ 同一知识点≥2次错误
启动诊断会话
    ↓ 生成session_id
发送开场白（知识层）
    ↓ 学生回复
分析回答 → 记录对话 → 发送下一题
    ↓ 知识层完成
进入心理层 → 习惯层
    ↓ 全部完成
生成诊断结果 → 保存到Base
```

## 知识点匹配模型（v2.1）

### 三层匹配架构
1. **关键词匹配**（权重0.3）
   - 支持同义词扩展
   - 示例："等腰三角形" ⇄ "等腰△" ⇄ "AB=AC"

2. **BERT语义匹配**（权重0.4）
   - 模型：paraphrase-multilingual-MiniLM-L12-v2
   - 余弦相似度计算
   - 理解语义相似但字面不同

3. **规则推理**（权重0.3）
   - 勾股定理检测：直角+求长度
   - 全等证明检测：求证+全等
   - 角度计算检测：度+角

## 诊断问题库结构

### 知识层（3题）
- K1: 开场白（建立信任）
- K2: 概念定义（用自己的话解释）
- K3: 概念对比（易混淆点辨析）

### 心理层（3题）
- P1: 题型喜好（情绪评估）
- P2: 求助模式（选择题）
- P3: 做题心情（开放题）

### 习惯层（2题）
- H1: 自查习惯（选择题）
- H2: 专注力（选择题）

## 技术栈

| 功能 | 技术方案 |
|------|----------|
| 错题存储 | lark-base 多维表格 |
| 图片附件 | Base附件字段 |
| OCR识别 | Claude多模态API + PIL预处理 |
| 语义匹配 | BERT (sentence-transformers) |
| 对话引擎 | Python对话状态机 |
| 文档报告 | lark-doc 云文档 |

## 依赖安装

```bash
pip3 install sentence-transformers transformers torch Pillow scikit-learn
```

## 开发进度

- [x] v1.0 基础录入功能
- [x] v2.0 图片附件、手写识别
- [x] v2.1 对话式诊断引擎
- [x] v3.0 诊断报告飞书文档生成
- [x] v3.1 飞书IM集成（实时对话）

**v3.1 设计文档**: [v3.1-im-integration-design.md](./docs/v3.1-im-integration-design.md)

## 参考文档

- [飞书Bot创建与配置指南](./docs/feishu-bot-setup-guide.md) — 详细的Bot创建、权限配置、添加使用步骤
- [v3.1 IM集成设计文档](./docs/v3.1-im-integration-design.md) — 技术架构与设计方案
- [lark-base](../lark-base/SKILL.md) — 多维表格操作
- [lark-doc](../lark-doc/SKILL.md) — 飞书文档操作
- [lark-im](../lark-im/SKILL.md) — 即时通讯

# 错题智能诊断系统

基于飞书生态的 AI 错题诊断工具，帮助小学生找到学习问题的真正根源（知识/心理/习惯），而不是简单地归因于"粗心"。

## 核心功能

- 📸 **错题拍照录入** - AI OCR 识别题目内容，自动分类存储
- 🎯 **智能知识分析** - 三层匹配模型（关键词 + BERT 语义 + 规则推理）
- 💬 **对话式诊断** - 飞书 IM 实时对话，不批评、不施压，找到真实问题
- 📊 **诊断报告** - 生成飞书文档，包含知识评估、归因分析、学习建议

## 系统架构

```
错题智能诊断系统 v3.1
├── 错题录入层（OCR + 图片上传）
├── 智能分析层（知识点匹配）
├── 对话诊断层（IM 实时对话）
└── 报告输出层（飞书文档生成）
```

## 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/chushan2019/charmingBoy.git
cd charmingBoy
```

### 2. 安装依赖

```bash
pip3 install sentence-transformers transformers torch Pillow scikit-learn
```

### 3. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，填入你的飞书应用配置
```

### 4. 运行

```bash
# 启动 IM 服务
python3 main.py im-serve
```

## 配置说明

复制 `.env.example` 为 `.env`，填入以下配置：

| 变量名 | 必填 | 说明 |
|--------|------|------|
| `LARK_APP_ID` | ✅ | 飞书应用 App ID |
| `LARK_APP_SECRET` | ✅ | 飞书应用 App Secret |
| `DIAGNOSIS_BASE_TOKEN` | ✅ | 飞书 Base Token |
| `TABLE_ERROR_QUESTIONS` | ✅ | 错题库表 ID |
| `TABLE_STUDENT_PROFILES` | ✅ | 学生档案表 ID |
| `TABLE_KNOWLEDGE_BASE` | ✅ | 知识点库表 ID |
| `TABLE_DIAGNOSIS_RECORDS` | ✅ | 诊断记录表 ID |
| `DIAGNOSIS_BOT_NAME` | ❌ | Bot 名称（默认：朱子煜的Labubu助手）|
| `DIAGNOSIS_BOT_NICKNAME` | ❌ | Bot 昵称（默认：Labubu）|

## 使用指南

- [飞书 Bot 创建与配置指南](docs/feishu-bot-setup-guide.md)
- [v3.1 IM 集成设计文档](docs/v3.1-im-integration-design.md)

## 技术栈

- **飞书生态**: lark-cli, lark-base, lark-im, lark-doc
- **AI 模型**: BERT (sentence-transformers), Claude Vision API
- **语言**: Python 3.9+

## 安全说明

⚠️ **请勿提交敏感信息到代码仓库**

- 所有 API Key、Token 等敏感信息通过环境变量配置
- `.env` 文件已加入 `.gitignore`，不会被提交
- 示例配置请参考 `.env.example`

## 项目结构

```
.
├── main.py                      # 主程序入口
├── config.py                    # 配置管理
├── bot_config.py               # Bot 配置
├── dialogue_engine.py          # 对话引擎
├── report_generator.py         # 报告生成器
├── im_conversation_manager.py  # IM 对话管理
├── .env.example                # 环境变量示例
├── .gitignore                  # Git 忽略配置
├── docs/                       # 文档
│   ├── feishu-bot-setup-guide.md
│   └── v3.1-im-integration-design.md
└── README.md                   # 本文件
```

## 版本历史

- **v3.1** - 飞书 IM 实时对话、Bot 名称可自定义
- **v3.0** - 诊断报告飞书文档生成
- **v2.1** - 对话式诊断引擎
- **v2.0** - 图片附件、手写识别增强
- **v1.0** - 基础录入功能

## 许可

MIT License

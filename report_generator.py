#!/usr/bin/env python3
"""
诊断报告生成器模块
功能：根据诊断结果生成飞书文档报告
"""

import json
import subprocess
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass


@dataclass
class ReportData:
    """报告数据"""
    student_name: str
    knowledge_point: str
    diagnosis_date: str
    knowledge_score: int
    attribution: List[str]
    root_cause: str
    psychology_factors: List[str]
    habit_factors: List[str]
    suggestions: List[str]
    error_questions: List[Dict]
    dialogue_summary: List[Dict]


class ReportGenerator:
    """诊断报告生成器"""

    def __init__(self):
        self.template = """## 诊断概览

<grid cols="2">
<column>

**诊断信息**
- **学生姓名**: {student_name}
- **诊断知识点**: {knowledge_point}
- **诊断时间**: {diagnosis_date}

</column>
<column>

**核心结论**
<callout emoji="💡" background-color="light-blue">
{root_cause}
</callout>

</column>
</grid>

---

## 知识掌握度评估

### 综合评分

<grid cols="3">
<column>

**知识掌握度**

<callout emoji="{score_emoji}" background-color="{score_color}">
**{knowledge_score}分**

{score_level}
</callout>

</column>
<column>

**当前水平**

{level_description}

</column>
<column>

**改进空间**

{improvement_suggestion}

</column>
</grid>

### 知识点掌握详情

| 评估维度 | 掌握程度 | 典型表现 |
|---------|---------|---------|
| 概念理解 | {concept_level} | {concept_performance} |
| 概念辨析 | {discrimination_level} | {discrimination_performance} |
| 灵活应用 | {application_level} | {application_performance} |

---

## 错误归因分析

### 归因结果

{attribution_section}

### 各层级详细分析

{layer_analysis}

---

## 个性化学习建议

### 📚 知识补强方案

{knowledge_suggestions}

### 💡 习惯培养建议

{habit_suggestions}

### 🧠 心理调适建议

{psychology_suggestions}

---

## 家长沟通指南

### ✅ 推荐沟通方式

<callout emoji="👍" background-color="light-green">
**鼓励式表达**

- "我发现这个知识点确实容易混淆，我们一起做个卡片帮ta理清"
- "你对{knowledge_point}的理解已经有基础了，只需要再巩固一下"
- "我们一起来分析一下这类题的解题思路"

</callout>

### ❌ 避免表达方式

<callout emoji="⚠️" background-color="light-red">
**可能产生负面效果的表达**

- "这么简单都错，你怎么这么粗心"
- "别人都会了，你怎么还不会"
- "就是因为你平时不认真"
- "再错就要惩罚你了"

</callout>

### 📌 家庭学习活动建议

{family_activities}

---

## 下一步行动

### 近期计划（本周）

<callout emoji="🎯" background-color="light-yellow">

1. 完成概念卡片制作，每天复习5分钟
2. 做3道基础练习题，建立成功体验
3. 家长每天询问一次学习感受

</callout>

### 中期目标（本月）

- [ ] 同类题型正确率达到80%
- [ ] 能够用自己的话讲解该知识点
- [ ] 养成做完题自查的习惯

---

## 诊断过程记录

### 对话摘要

{dialogue_summary}

### 关联错题

{error_questions}

---

*报告由 Labubu 生成 | 诊断时间：{diagnosis_date}*

*本报告仅供学习参考，具体教学方案请结合学生实际情况调整*
"""

    def generate_markdown(self, data: ReportData) -> str:
        """生成报告Markdown内容"""
        # 评分等级判断
        score_level, score_emoji, score_color = self._get_score_info(data.knowledge_score)

        # 知识点掌握详情
        concept_level, concept_perf = self._get_concept_info(data.knowledge_score)
        discrimination_level, discrimination_perf = self._get_discrimination_info(data.knowledge_score)
        application_level, application_perf = self._get_application_info(data.knowledge_score)

        # 归因部分
        attribution_section = self._generate_attribution_section(data.attribution)

        # 各层级分析
        layer_analysis = self._generate_layer_analysis(
            data.attribution,
            data.psychology_factors,
            data.habit_factors
        )

        # 分类建议
        knowledge_suggestions, habit_suggestions, psychology_suggestions = \
            self._categorize_suggestions(data.suggestions)

        # 家庭活动建议
        family_activities = self._generate_family_activities(data.knowledge_point)

        # 对话摘要
        dialogue_summary = self._generate_dialogue_summary(data.dialogue_summary)

        # 关联错题
        error_questions = self._generate_error_questions(data.error_questions)

        # 使用replace而不是format，避免与飞书Markdown语法冲突
        result = self.template.replace("{student_name}", data.student_name)
        result = result.replace("{knowledge_point}", data.knowledge_point)
        result = result.replace("{diagnosis_date}", data.diagnosis_date)
        result = result.replace("{knowledge_score}", str(data.knowledge_score))
        result = result.replace("{score_emoji}", score_emoji)
        result = result.replace("{score_color}", score_color)
        result = result.replace("{score_level}", score_level)
        result = result.replace("{root_cause}", data.root_cause)
        result = result.replace("{level_description}", self._get_level_description(data.knowledge_score))
        result = result.replace("{improvement_suggestion}", self._get_improvement_suggestion(data.knowledge_score))
        result = result.replace("{concept_level}", concept_level)
        result = result.replace("{concept_performance}", concept_perf)
        result = result.replace("{discrimination_level}", discrimination_level)
        result = result.replace("{discrimination_performance}", discrimination_perf)
        result = result.replace("{application_level}", application_level)
        result = result.replace("{application_performance}", application_perf)
        result = result.replace("{attribution_section}", attribution_section)
        result = result.replace("{layer_analysis}", layer_analysis)
        result = result.replace("{knowledge_suggestions}", knowledge_suggestions)
        result = result.replace("{habit_suggestions}", habit_suggestions)
        result = result.replace("{psychology_suggestions}", psychology_suggestions)
        result = result.replace("{family_activities}", family_activities)
        result = result.replace("{dialogue_summary}", dialogue_summary)
        result = result.replace("{error_questions}", error_questions)

        return result

    def _get_score_info(self, score: int) -> tuple:
        """获取评分等级信息"""
        if score >= 80:
            return "良好", "✅", "light-green"
        elif score >= 60:
            return "中等", "💡", "light-yellow"
        else:
            return "需加强", "⚠️", "light-red"

    def _get_level_description(self, score: int) -> str:
        """获取水平描述"""
        if score >= 80:
            return "能够准确理解概念定义，具备基础应用能力"
        elif score >= 60:
            return "概念理解尚可，但在辨析和应用方面需要加强"
        else:
            return "概念理解不够深入，需要系统性地复习基础知识"

    def _get_improvement_suggestion(self, score: int) -> str:
        """获取改进建议"""
        if score >= 80:
            return "保持现有水平，适当增加变式练习"
        elif score >= 60:
            return "重点突破概念辨析，增加典型例题练习"
        else:
            return "从基础概念开始，循序渐进，建立知识体系"

    def _get_concept_info(self, score: int) -> tuple:
        """获取概念理解信息"""
        if score >= 80:
            return "较好", "能用自己的话解释概念"
        elif score >= 60:
            return "一般", "能复述定义，但不够深入"
        else:
            return "薄弱", "概念边界模糊，容易混淆"

    def _get_discrimination_info(self, score: int) -> tuple:
        """获取概念辨析信息"""
        if score >= 80:
            return "较好", "能区分易混淆概念"
        elif score >= 60:
            return "一般", "能区分明显差异，细微差别容易混淆"
        else:
            return "薄弱", "经常混淆相关概念"

    def _get_application_info(self, score: int) -> tuple:
        """获取灵活应用信息"""
        if score >= 80:
            return "较好", "能灵活运用于解题"
        elif score >= 60:
            return "一般", "基础题可解，变式题有困难"
        else:
            return "薄弱", "仅能套公式，不会灵活应用"

    def _generate_attribution_section(self, attribution: List[str]) -> str:
        """生成归因结果部分"""
        layer_colors = {
            "知识层": ("light-red", "📚"),
            "心理层": ("light-yellow", "🧠"),
            "习惯层": ("light-blue", "💡")
        }

        sections = []
        for layer in attribution:
            color, emoji = layer_colors.get(layer, ("light-gray", "📋"))
            sections.append(
                f'<callout emoji="{emoji}" background-color="{color}">\n'
                f'**{layer}** - 这是当前主要问题来源\n'
                f'</callout>'
            )

        return "\n\n".join(sections)

    def _generate_layer_analysis(self, attribution: List[str],
                                  psychology_factors: List[str],
                                  habit_factors: List[str]) -> str:
        """生成各层级分析"""
        analysis = []

        if "知识层" in attribution:
            analysis.append("""### 知识层分析

<callout emoji="📚" background-color="light-red">
**主要问题**: 基础概念理解不够深入

**典型表现**:
- 能够说出定义，但无法用自己的话准确解释
- 容易混淆相近概念
- 解题时不能灵活运用概念

**原因分析**: 可能是初次学习时理解不透彻，或缺乏系统性的概念梳理
</callout>""")

        if "心理层" in attribution:
            factors_text = "\n".join([f"- {f}" for f in psychology_factors]) if psychology_factors else "- 存在一定畏难情绪"
            analysis.append(f"""### 心理层分析

<callout emoji="🧠" background-color="light-yellow">
**心理因素**:
{factors_text}

**影响**: 负面情绪会影响学习效率和解题状态，形成"不会→害怕→更不会"的恶性循环
</callout>""")

        if "习惯层" in attribution:
            factors_text = "\n".join([f"- {f}" for f in habit_factors]) if habit_factors else "- 缺乏自查习惯"
            analysis.append(f"""### 习惯层分析

<callout emoji="💡" background-color="light-blue">
**习惯问题**:
{factors_text}

**影响**: 良好的学习习惯是成绩提升的基础，需要从细节入手逐步培养
</callout>""")

        return "\n\n".join(analysis)

    def _categorize_suggestions(self, suggestions: List[str]) -> tuple:
        """分类建议"""
        knowledge = []
        habit = []
        psychology = []

        for suggestion in suggestions:
            if "知识" in suggestion or "概念" in suggestion:
                knowledge.append(suggestion)
            elif "习惯" in suggestion or "自查" in suggestion or "检查" in suggestion:
                habit.append(suggestion)
            elif "情绪" in suggestion or "信心" in suggestion or "焦虑" in suggestion:
                psychology.append(suggestion)
            else:
                knowledge.append(suggestion)

        # 格式化
        knowledge_md = "\n".join([f"{i+1}. {s}" for i, s in enumerate(knowledge)]) if knowledge else "1. 继续巩固当前知识点"
        habit_md = "\n".join([f"{i+1}. {s}" for i, s in enumerate(habit)]) if habit else "1. 培养做题后自查的习惯"
        psychology_md = "\n".join([f"{i+1}. {s}" for i, s in enumerate(psychology)]) if psychology else "1. 保持积极的学习心态"

        return knowledge_md, habit_md, psychology_md

    def _generate_family_activities(self, knowledge_point: str) -> str:
        """生成家庭活动建议"""
        return f"""<grid cols="2">
<column>

**生活场景联系**

- 在家中寻找{knowledge_point}的例子
- 用生活中的例子解释概念（如等腰三角形→屋顶形状）
- 制作概念卡片贴在书桌前

</column>
<column>

**亲子互动学习**

- 家长向孩子"请教"概念（角色互换）
- 一起完成一道题，分享思路
- 定期回顾错题，讨论改进方法

</column>
</grid>"""

    def _generate_dialogue_summary(self, dialogue_summary: List[Dict]) -> str:
        """生成对话摘要"""
        if not dialogue_summary:
            return "暂无对话记录"

        summary_items = []
        for item in dialogue_summary[:5]:  # 只展示前5条
            q = item.get("question", "")
            a = item.get("answer", "")[:50] + "..." if len(item.get("answer", "")) > 50 else item.get("answer", "")
            summary_items.append(f"- **问**: {q}\n  **答**: {a}")

        return "\n\n".join(summary_items)

    def _generate_error_questions(self, error_questions: List[Dict]) -> str:
        """生成关联错题"""
        if not error_questions:
            return "暂无错题记录"

        rows = []
        for i, q in enumerate(error_questions, 1):
            date = q.get("date", "未知")
            error_type = q.get("error_type", "概念不清")
            rows.append(f"| {i} | {date} | {error_type} | 待诊断 |")

        return f"""<lark-table column-widths="80,120,150,380" header-row="true">
<lark-tr>
<lark-td>

**序号**

</lark-td>
<lark-td>

**日期**

</lark-td>
<lark-td>

**错误类型**

</lark-td>
<lark-td>

**诊断状态**

</lark-td>
</lark-tr>
{chr(10).join(rows)}
</lark-table>"""

    def generate_report(self, data: ReportData, folder_token: str = None) -> Dict:
        """生成报告并上传到飞书"""
        # 生成Markdown内容
        markdown = self.generate_markdown(data)

        # 创建文档标题
        title = f"📊 {data.student_name} - {data.knowledge_point} 诊断报告"

        # 构建命令
        cmd = [
            "lark-cli", "docs", "+create",
            "--title", title,
            "--markdown", markdown
        ]

        if folder_token:
            cmd.extend(["--folder-token", folder_token])

        # 执行命令
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            return {
                "success": False,
                "error": result.stderr
            }

        try:
            response = json.loads(result.stdout)
            if response.get("ok"):
                return {
                    "success": True,
                    "doc_id": response.get("doc_id"),
                    "doc_url": response.get("doc_url"),
                    "message": "诊断报告生成成功"
                }
            else:
                return {
                    "success": False,
                    "error": response.get("error", "未知错误")
                }
        except:
            return {
                "success": False,
                "error": "无法解析返回结果"
            }


def test_report_generator():
    """测试报告生成器"""
    print("=" * 60)
    print("诊断报告生成器测试")
    print("=" * 60)

    # 创建测试数据
    data = ReportData(
        student_name="小明",
        knowledge_point="等腰三角形",
        diagnosis_date=datetime.now().strftime("%Y-%m-%d %H:%M"),
        knowledge_score=45,
        attribution=["知识层", "习惯层"],
        root_cause="基础概念理解不够深入，导致无法灵活运用。同时缺乏自查习惯，容易出现粗心错误。",
        psychology_factors=["轻度畏难"],
        habit_factors=["缺乏自查", "注意力不集中"],
        suggestions=[
            "【知识补强】制作'等腰三角形'概念卡片，用自己的话写出定义和3个特点",
            "【概念对比】对比'等腰三角形'和易混淆概念的异同，用表格整理",
            "【自查习惯】做完题后停10秒，读一遍题目和答案",
            "【情绪管理】遇到不会的题目先深呼吸3次，告诉自己'这只是暂时的'"
        ],
        error_questions=[
            {"date": "2025-04-08", "error_type": "概念不清"},
            {"date": "2025-04-09", "error_type": "审题失误"}
        ],
        dialogue_summary=[
            {"question": "能用自己的话告诉我什么是等腰三角形吗？", "answer": "就是两边相等的三角形"},
            {"question": "等腰三角形和等边三角形有什么区别？", "answer": "等边三角形三边都相等"}
        ]
    )

    # 生成报告
    generator = ReportGenerator()
    markdown = generator.generate_markdown(data)

    print("\n生成的Markdown内容（前2000字符）：")
    print("-" * 60)
    print(markdown[:2000])
    print("-" * 60)
    print(f"\nMarkdown总长度: {len(markdown)} 字符")

    # 保存到文件供检查
    with open("/tmp/test_report.md", "w", encoding="utf-8") as f:
        f.write(markdown)
    print("\n完整报告已保存到: /tmp/test_report.md")

    return markdown


if __name__ == "__main__":
    test_report_generator()

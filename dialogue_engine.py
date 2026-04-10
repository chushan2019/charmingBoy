#!/usr/bin/env python3
"""
对话式诊断引擎模块
功能：触发条件判断、多轮对话管理、学生回答分析、归因结论生成
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum


class DiagnosisLayer(Enum):
    """诊断层级"""
    KNOWLEDGE = "知识层"      # 概念理解度
    PSYCHOLOGY = "心理层"     # 情绪态度
    HABIT = "习惯层"          # 学习习惯


class QuestionType(Enum):
    """问题类型"""
    OPEN = "开放题"           # 开放式问题
    CHOICE = "选择题"         # 单选/多选
    SCALE = "量表题"          # 1-5分评分


@dataclass
class DialogueState:
    """对话状态"""
    session_id: str           # 会话ID
    student_id: str           # 学生ID
    question_id: str          # 错题ID
    knowledge_point: str      # 当前知识点
    current_layer: DiagnosisLayer  # 当前层级
    current_step: int         # 当前步骤
    dialogue_history: List[Dict]  # 对话历史
    status: str               # 状态：pending/ongoing/completed
    created_at: str           # 创建时间
    updated_at: str           # 更新时间


@dataclass
class DiagnosisQuestion:
    """诊断问题"""
    id: str                   # 问题ID
    layer: DiagnosisLayer     # 所属层级
    content: str              # 问题内容
    type: QuestionType        # 问题类型
    options: Optional[List[str]]  # 选项（如果是选择题）
    follow_up: Optional[str]  # 追问问题


@dataclass
class DiagnosisResult:
    """诊断结果"""
    session_id: str           # 会话ID
    question_id: str          # 错题ID
    knowledge_score: int      # 知识掌握度评分（0-100）
    psychology_factors: List[str]  # 心理因素
    habit_factors: List[str]  # 习惯因素
    root_cause: str           # 根本原因
    suggestions: List[str]    # 建议列表
    attribution: List[str]    # 归因结果
    completed_at: str         # 完成时间


class DialogueManager:
    """对话管理器"""

    def __init__(self, base_client):
        self.base_client = base_client
        self.active_sessions: Dict[str, DialogueState] = {}

        # 诊断问题库
        self.question_bank = self._init_question_bank()

    def _init_question_bank(self) -> Dict[DiagnosisLayer, List[DiagnosisQuestion]]:
        """初始化诊断问题库"""
        return {
            DiagnosisLayer.KNOWLEDGE: [
                DiagnosisQuestion(
                    id="k1",
                    layer=DiagnosisLayer.KNOWLEDGE,
                    content="嗨，我是你的学习助手～我注意到你最近有关于{知识点}的题目想和你聊聊，不是考试哦，就是想了解一下你的想法，我们随便聊聊 😊",
                    type=QuestionType.OPEN,
                    options=None,
                    follow_up=None
                ),
                DiagnosisQuestion(
                    id="k2",
                    layer=DiagnosisLayer.KNOWLEDGE,
                    content="能用自己的话告诉我，什么是{知识点}吗？不用背定义，就像跟朋友解释一样～",
                    type=QuestionType.OPEN,
                    options=None,
                    follow_up="k3"
                ),
                DiagnosisQuestion(
                    id="k3",
                    layer=DiagnosisLayer.KNOWLEDGE,
                    content="那{知识点}和{相关概念}有什么区别呢？可以用生活中的例子说说看吗？",
                    type=QuestionType.OPEN,
                    options=None,
                    follow_up=None
                ),
            ],
            DiagnosisLayer.PSYCHOLOGY: [
                DiagnosisQuestion(
                    id="p1",
                    layer=DiagnosisLayer.PSYCHOLOGY,
                    content="这种关于{知识点}的题型，你觉得怎么样？是喜欢还是觉得有点难？",
                    type=QuestionType.OPEN,
                    options=None,
                    follow_up="p2"
                ),
                DiagnosisQuestion(
                    id="p2",
                    layer=DiagnosisLayer.PSYCHOLOGY,
                    content="如果一道题一开始不会，你通常会怎么办？",
                    type=QuestionType.CHOICE,
                    options=[
                        "马上问老师/家长",
                        "先自己多想一想",
                        "问问同学",
                        "先放一放，做别的题",
                        "感到有点着急"
                    ],
                    follow_up="p3"
                ),
                DiagnosisQuestion(
                    id="p3",
                    layer=DiagnosisLayer.PSYCHOLOGY,
                    content="做这种题的时候，你的心情一般是怎样的？",
                    type=QuestionType.OPEN,
                    options=None,
                    follow_up=None
                ),
            ],
            DiagnosisLayer.HABIT: [
                DiagnosisQuestion(
                    id="h1",
                    layer=DiagnosisLayer.HABIT,
                    content="做完题之后，你会检查一遍吗？",
                    type=QuestionType.CHOICE,
                    options=["总是检查", "有时检查", "很少检查", "基本不检查"],
                    follow_up="h2"
                ),
                DiagnosisQuestion(
                    id="h2",
                    layer=DiagnosisLayer.HABIT,
                    content="平时做数学题，大概多长时间会出现注意力不集中或者想做别的事情的情况？",
                    type=QuestionType.CHOICE,
                    options=[
                        "15分钟以内",
                        "15-30分钟",
                        "30-60分钟",
                        "可以专注很久"
                    ],
                    follow_up=None
                ),
            ],
        }

    def check_trigger(self, student_id: str, knowledge_point: str) -> Tuple[bool, str]:
        """检查是否触发诊断"""
        # 获取学生该知识点的错题数量
        records = self._get_student_errors(student_id, knowledge_point)
        error_count = len(records)

        if error_count >= 2:
            return True, f"知识点'{knowledge_point}'已有{error_count}次错误，建议进行诊断"
        elif error_count == 1:
            return False, f"知识点'{knowledge_point}'仅有1次错误，继续观察"
        else:
            return False, "暂无相关错题记录"

    def _get_student_errors(self, student_id: str, knowledge_point: str) -> List[Dict]:
        """获取学生指定知识点的错题记录"""
        # 这里应该查询Base，现在使用模拟数据
        # TODO: 实现Base查询
        return [
            {"id": "rec1", "knowledge_point": knowledge_point},
            {"id": "rec2", "knowledge_point": knowledge_point},
        ]

    def start_session(self, student_id: str, question_id: str,
                      knowledge_point: str) -> DialogueState:
        """开始新的诊断会话"""
        session_id = f"{student_id}_{question_id}_{int(datetime.now().timestamp())}"

        state = DialogueState(
            session_id=session_id,
            student_id=student_id,
            question_id=question_id,
            knowledge_point=knowledge_point,
            current_layer=DiagnosisLayer.KNOWLEDGE,
            current_step=0,
            dialogue_history=[],
            status="ongoing",
            created_at=datetime.now().isoformat(),
            updated_at=datetime.now().isoformat()
        )

        self.active_sessions[session_id] = state

        # 保存到Base
        self._save_session(state)

        return state

    def get_next_question(self, session_id: str) -> Optional[DiagnosisQuestion]:
        """获取下一个问题"""
        state = self.active_sessions.get(session_id)
        if not state or state.status != "ongoing":
            return None

        # 获取当前层级的问题列表
        questions = self.question_bank.get(state.current_layer, [])

        if state.current_step < len(questions):
            question = questions[state.current_step]
            # 替换模板变量
            question.content = question.content.format(
                知识点=state.knowledge_point,
                相关概念=self._get_related_concept(state.knowledge_point)
            )
            return question
        else:
            # 当前层级完成，进入下一层级
            return self._advance_layer(session_id)

    def _get_related_concept(self, knowledge_point: str) -> str:
        """获取相关概念"""
        related = {
            "等腰三角形": "等边三角形",
            "等边三角形": "等腰三角形",
            "全等三角形": "相似三角形",
            "勾股定理": "三角函数",
        }
        return related.get(knowledge_point, "其他相关概念")

    def _advance_layer(self, session_id: str) -> Optional[DiagnosisQuestion]:
        """推进到下一层级"""
        state = self.active_sessions.get(session_id)
        if not state:
            return None

        # 层级推进顺序
        layer_order = [
            DiagnosisLayer.KNOWLEDGE,
            DiagnosisLayer.PSYCHOLOGY,
            DiagnosisLayer.HABIT
        ]

        current_index = layer_order.index(state.current_layer)
        if current_index < len(layer_order) - 1:
            # 进入下一层级
            state.current_layer = layer_order[current_index + 1]
            state.current_step = 0
            return self.get_next_question(session_id)
        else:
            # 所有层级完成
            self.complete_session(session_id)
            return None

    def process_answer(self, session_id: str, question_id: str,
                       answer: str) -> Dict:
        """处理学生回答"""
        state = self.active_sessions.get(session_id)
        if not state:
            return {"success": False, "error": "会话不存在"}

        # 记录回答
        state.dialogue_history.append({
            "question_id": question_id,
            "answer": answer,
            "timestamp": datetime.now().isoformat()
        })

        # 分析回答（简化版）
        analysis = self._analyze_answer(question_id, answer, state.current_layer)

        # 推进到下一步
        state.current_step += 1
        state.updated_at = datetime.now().isoformat()

        # 保存状态
        self._save_session(state)

        # 获取下一个问题
        next_question = self.get_next_question(session_id)

        return {
            "success": True,
            "analysis": analysis,
            "next_question": next_question,
            "is_complete": next_question is None
        }

    def _analyze_answer(self, question_id: str, answer: str,
                        layer: DiagnosisLayer) -> Dict:
        """分析学生回答（简化版）"""
        analysis = {
            "layer": layer.value,
            "indicators": []
        }

        # 知识层分析
        if layer == DiagnosisLayer.KNOWLEDGE:
            if len(answer) < 20:
                analysis["indicators"].append("概念表述简略，可能理解不深")
            elif "就是" in answer or "好像" in answer:
                analysis["indicators"].append("使用模糊词汇，概念边界不清")
            else:
                analysis["indicators"].append("能用自己的话表述，理解尚可")

        # 心理层分析
        elif layer == DiagnosisLayer.PSYCHOLOGY:
            negative_words = ["难", "不会", "害怕", "烦", "讨厌"]
            if any(w in answer for w in negative_words):
                analysis["indicators"].append("表现出畏难情绪")
            if "着急" in answer or "紧张" in answer:
                analysis["indicators"].append("存在焦虑情绪")

        # 习惯层分析
        elif layer == DiagnosisLayer.HABIT:
            if "检查" in answer and ("不" in answer or "很少" in answer):
                analysis["indicators"].append("缺乏自查习惯")

        return analysis

    def complete_session(self, session_id: str) -> DiagnosisResult:
        """完成诊断会话，生成结果"""
        state = self.active_sessions.get(session_id)
        if not state:
            raise ValueError(f"会话不存在: {session_id}")

        # 生成诊断结果
        result = self._generate_result(state)

        # 更新状态
        state.status = "completed"
        state.updated_at = datetime.now().isoformat()
        self._save_session(state)
        self._save_result(result)

        return result

    def _generate_result(self, state: DialogueState) -> DiagnosisResult:
        """生成诊断结果"""
        # 分析对话历史，综合评估
        knowledge_indicators = []
        psychology_indicators = []
        habit_indicators = []

        for dialogue in state.dialogue_history:
            q_id = dialogue.get("question_id", "")
            answer = dialogue.get("answer", "")

            # 知识层指标
            if q_id.startswith("k"):
                if len(answer) < 20:
                    knowledge_indicators.append("概念表述简略")
                elif "就是" in answer:
                    knowledge_indicators.append("概念理解模糊")

            # 心理层指标
            elif q_id.startswith("p"):
                if any(w in answer for w in ["难", "害怕"]):
                    psychology_indicators.append("畏难情绪")
                if "着急" in answer:
                    psychology_indicators.append("焦虑")

            # 习惯层指标
            elif q_id.startswith("h"):
                if "很少" in answer or "不" in answer:
                    habit_indicators.append("缺乏自查习惯")

        # 计算知识掌握度评分
        if not knowledge_indicators:
            knowledge_score = 75
        elif len(knowledge_indicators) >= 2:
            knowledge_score = 45
        else:
            knowledge_score = 60

        # 确定归因
        attribution = []
        if knowledge_score < 60:
            attribution.append("知识层")
        if psychology_indicators:
            attribution.append("心理层")
        if habit_indicators:
            attribution.append("习惯层")

        if not attribution:
            attribution = ["知识层"]

        # 生成建议
        suggestions = self._generate_suggestions(
            state.knowledge_point,
            attribution,
            knowledge_score
        )

        return DiagnosisResult(
            session_id=state.session_id,
            question_id=state.question_id,
            knowledge_score=knowledge_score,
            psychology_factors=psychology_indicators,
            habit_factors=habit_indicators,
            root_cause=self._determine_root_cause(attribution),
            suggestions=suggestions,
            attribution=attribution,
            completed_at=datetime.now().isoformat()
        )

    def _determine_root_cause(self, attribution: List[str]) -> str:
        """确定根本原因"""
        if "知识层" in attribution:
            return "基础概念理解不够深入，导致无法灵活运用"
        elif "心理层" in attribution:
            return "存在畏难或焦虑情绪，影响解题状态"
        elif "习惯层" in attribution:
            return "缺乏良好的学习习惯和自查意识"
        else:
            return "需要进一步观察和分析"

    def _generate_suggestions(self, knowledge_point: str,
                              attribution: List[str],
                              score: int) -> List[str]:
        """生成改进建议"""
        suggestions = []

        if "知识层" in attribution:
            suggestions.append(f"【知识补强】制作'{knowledge_point}'概念卡片，用自己的话写出定义和3个特点")
            suggestions.append(f"【概念对比】对比'{knowledge_point}'和易混淆概念的异同，用表格整理")

        if "心理层" in attribution:
            suggestions.append("【情绪管理】遇到不会的题目先深呼吸3次，告诉自己'这只是暂时的'")
            suggestions.append("【建立信心】从简单题开始做起，逐步建立成功体验")

        if "习惯层" in attribution:
            suggestions.append("【自查习惯】做完题后停10秒，读一遍题目和答案")
            suggestions.append("【错题复盘】每道错题后填写：我当时以为...实际上...")

        return suggestions

    def _save_session(self, state: DialogueState):
        """保存会话到Base"""
        # TODO: 实现Base存储
        pass

    def _save_result(self, result: DiagnosisResult):
        """保存诊断结果到Base"""
        # TODO: 实现Base存储
        pass

    def get_session_status(self, session_id: str) -> Optional[Dict]:
        """获取会话状态"""
        state = self.active_sessions.get(session_id)
        if not state:
            return None

        return {
            "session_id": state.session_id,
            "status": state.status,
            "current_layer": state.current_layer.value,
            "current_step": state.current_step,
            "progress": self._calculate_progress(state),
            "dialogue_count": len(state.dialogue_history)
        }

    def _calculate_progress(self, state: DialogueState) -> int:
        """计算诊断进度（百分比）"""
        # 总问题数估算
        total_questions = 8  # 每层2-3个问题
        completed = len(state.dialogue_history)
        return min(int(completed / total_questions * 100), 100)


if __name__ == "__main__":
    # 测试代码
    print("对话式诊断引擎模块")
    print("=" * 60)

    # 创建管理器
    manager = DialogueManager(None)

    # 测试触发检查
    should_trigger, message = manager.check_trigger("学生001", "等腰三角形")
    print(f"\n触发检查: {message}")
    print(f"是否触发: {should_trigger}")

    # 测试开始会话
    if should_trigger:
        state = manager.start_session("学生001", "recvglU0Ba28A1", "等腰三角形")
        print(f"\n会话已创建: {state.session_id}")

        # 模拟对话流程
        while True:
            question = manager.get_next_question(state.session_id)
            if not question:
                break

            print(f"\n[{question.layer.value}] {question.content}")

            # 模拟学生回答
            simulated_answer = "我觉得就是两边相等的三角形吧"
            print(f"[学生回答] {simulated_answer}")

            result = manager.process_answer(
                state.session_id,
                question.id,
                simulated_answer
            )

            if result.get("is_complete"):
                print("\n诊断完成！")
                break

        # 完成诊断，生成结果
        diagnosis_result = manager.complete_session(state.session_id)
        print(f"\n诊断结果:")
        print(f"  知识掌握度: {diagnosis_result.knowledge_score}分")
        print(f"  心理因素: {diagnosis_result.psychology_factors}")
        print(f"  习惯因素: {diagnosis_result.habit_factors}")
        print(f"  归因: {diagnosis_result.attribution}")
        print(f"  建议:")
        for i, suggestion in enumerate(diagnosis_result.suggestions, 1):
            print(f"    {i}. {suggestion}")

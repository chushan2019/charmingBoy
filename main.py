#!/usr/bin/env python3
"""
错题智能诊断系统主程序 v2.1
功能：错题录入（含图片上传）、智能分析（含OCR增强）、对话诊断、报告生成
改进：图片附件、手写识别增强、知识点匹配优化、对话式诊断引擎
"""

import os
import sys
import json
import argparse
import subprocess
import tempfile
import shutil
import time
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Any, Tuple
import base64

# 导入配置
from config import Config, BASE_TOKEN, BASE_URL
from config import (
    TABLE_ERROR_QUESTIONS, TABLE_STUDENT_PROFILES,
    TABLE_KNOWLEDGE_BASE, TABLE_DIAGNOSIS_RECORDS
)

# 添加BERT支持
try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity
    BERT_AVAILABLE = True
except ImportError:
    BERT_AVAILABLE = False
    print("警告: BERT模型未安装，将使用基础关键词匹配")

# 导入对话引擎
try:
    from dialogue_engine import DialogueManager, DiagnosisResult
    DIALOGUE_AVAILABLE = True
except ImportError:
    DIALOGUE_AVAILABLE = False
    print("警告: 对话引擎模块未找到")

# 导入报告生成器
try:
    from report_generator import ReportGenerator as ReportGen, ReportData
    REPORT_AVAILABLE = True
except ImportError:
    REPORT_AVAILABLE = False
    print("警告: 报告生成器模块未找到")

# 导入IM对话管理器
try:
    from im_conversation_manager import (
        IMConversationManager, IMEventListener,
        IMMessenger, ConversationStatus
    )
    IM_AVAILABLE = True
except ImportError:
    IM_AVAILABLE = False
    print("警告: IM对话管理器模块未找到")


class LarkBaseClient:
    "等腰三角形": ["等腰△", "两腰相等", "AB=AC", "两边相等"],
    "等边三角形": ["正三角形", "等边△", "三边相等", "三个角相等"],
    "直角三角形": ["Rt△", "直角△", "∠C=90°", "∠B=90°", "∠A=90°", "勾股定理"],
    "全等三角形": ["全等△", "≌", "SAS", "ASA", "SSS", "AAS", "HL"],
    "勾股定理": ["直角三角形", "a²+b²=c²", "斜边", "直角边"],
    "三角形内角和": ["内角", "角度计算", "180度"],
    "平行线": ["平行", "∥", "同位角", "内错角", "同旁内角"],
    "四边形": ["平行四边形", "矩形", "菱形", "正方形", "梯形"]
}

# 几何推理规则
GEOMETRY_RULES = [
    {
        "name": "勾股定理检测",
        "condition": lambda t: ("直角" in t or "Rt" in t) and any(x in t for x in ["求", "长度", "边", "斜边"]),
        "knowledge": "勾股定理"
    },
    {
        "name": "全等证明检测",
        "condition": lambda t: "求证" in t and any(x in t for x in ["全等", "≌", "证明"]),
        "knowledge": "全等三角形判定"
    },
    {
        "name": "角度计算检测",
        "condition": lambda t: any(x in t for x in ["度", "°"]) and any(x in t for x in ["角", "∠"]),
        "knowledge": "三角形内角和"
    },
    {
        "name": "等边判定检测",
        "condition": lambda t: "等边" in t or "正三角形" in t,
        "knowledge": "等边三角形判定"
    }
]


class LarkBaseClient:
    """飞书Base操作客户端"""

    def __init__(self, base_token: str):
        self.base_token = base_token

    def _run_cmd(self, cmd: List[str]) -> Dict:
        """执行lark-cli命令"""
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"命令执行失败: {result.stderr}")
            return {"ok": False, "error": result.stderr}
        try:
            return json.loads(result.stdout)
        except:
            return {"ok": False, "error": "无法解析返回结果"}

    def create_record(self, table_id: str, fields: Dict) -> Dict:
        """创建记录"""
        cmd = [
            "lark-cli", "base", "+record-upsert",
            "--base-token", self.base_token,
            "--table-id", table_id,
            "--json", json.dumps(fields, ensure_ascii=False)
        ]
        return self._run_cmd(cmd)

    def upload_attachment(self, table_id: str, record_id: str, field_name: str, file_path: str) -> Dict:
        """上传附件到记录"""
        # lark-cli要求相对路径，复制文件到临时目录
        import shutil
        temp_dir = tempfile.mkdtemp()
        filename = os.path.basename(file_path)
        temp_file = os.path.join(temp_dir, filename)
        shutil.copy(file_path, temp_file)

        cmd = [
            "lark-cli", "base", "+record-upload-attachment",
            "--base-token", self.base_token,
            "--table-id", table_id,
            "--record-id", record_id,
            "--field-id", field_name,
            "--file", f"./{filename}"
        ]

        # 在临时目录执行命令
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=temp_dir)

        # 清理临时文件
        shutil.rmtree(temp_dir)

        if result.returncode != 0:
            return {"ok": False, "error": result.stderr}

        try:
            return json.loads(result.stdout)
        except:
            return {"ok": False, "error": "无法解析返回结果"}

    def get_records(self, table_id: str, limit: int = 10) -> List[Dict]:
        """获取记录列表"""
        cmd = [
            "lark-cli", "base", "+record-list",
            "--base-token", self.base_token,
            "--table-id", table_id,
            "--limit", str(limit)
        ]
        result = self._run_cmd(cmd)
        if result.get("ok") and "data" in result:
            return result["data"].get("items", [])
        return []

    def get_knowledge_base(self) -> List[Dict]:
        """获取知识点库"""
        return self.get_records(TABLE_KNOWLEDGE_BASE, limit=100)


class ImagePreprocessor:
    """图片预处理器 - 提升OCR准确率"""

    def __init__(self):
        try:
            from PIL import Image, ImageEnhance, ImageFilter
            self.Image = Image
            self.ImageEnhance = ImageEnhance
            self.ImageFilter = ImageFilter
            self.available = True
        except ImportError:
            print("警告: PIL未安装，跳过图片预处理")
            self.available = False

    def preprocess(self, image_path: str) -> str:
        """预处理图片，返回处理后图片路径"""
        if not self.available:
            return image_path

        try:
            img = self.Image.open(image_path)

            # 1. 转换为RGB（如果是RGBA）
            if img.mode == 'RGBA':
                img = img.convert('RGB')

            # 2. 调整大小（如果太大）
            max_size = 2000
            if max(img.size) > max_size:
                ratio = max_size / max(img.size)
                new_size = (int(img.size[0] * ratio), int(img.size[1] * ratio))
                img = img.resize(new_size, self.Image.Resampling.LANCZOS)

            # 3. 增强对比度
            enhancer = self.ImageEnhance.Contrast(img)
            img = enhancer.enhance(1.5)

            # 4. 增强锐度
            enhancer = self.ImageEnhance.Sharpness(img)
            img = enhancer.enhance(1.2)

            # 5. 轻微降噪
            img = img.filter(self.ImageFilter.MedianFilter(size=3))

            # 保存到临时文件
            temp_path = tempfile.mktemp(suffix='.jpg')
            img.save(temp_path, 'JPEG', quality=95)

            return temp_path

        except Exception as e:
            print(f"图片预处理失败: {e}")
            return image_path


class EnhancedOCR:
    """增强版OCR识别器 - 使用Claude多模态"""

    def __init__(self):
        self.preprocessor = ImagePreprocessor()

    def recognize(self, image_path: str, use_preprocessing: bool = True) -> Dict:
        """识别图片内容"""
        print(f"正在识别图片: {image_path}")

        # 1. 图片预处理
        if use_preprocessing:
            processed_path = self.preprocessor.preprocess(image_path)
            print(f"预处理完成: {processed_path}")
        else:
            processed_path = image_path

        # 2. 读取图片为base64
        try:
            with open(processed_path, 'rb') as f:
                image_data = base64.b64encode(f.read()).decode('utf-8')
        except Exception as e:
            return {"success": False, "error": f"读取图片失败: {e}"}

        # 3. 调用Claude Vision API进行识别
        # TODO: 实际实现时需要替换为真实的API调用
        # 这里使用模拟数据进行演示

        # 模拟识别结果（实际使用时替换为真实API调用）
        recognition_result = {
            "printed_text": "9. 如图, △ABC 中, AB = BC, BD 是中线, 延长BC至点E, 使 CE = CD, 若 BD = ED, 求证: △ABC 是等边三角形.",
            "handwritten_answer": "证明：∵ BD是中线\n∴ AD = DC\n...",
            "diagram_description": "三角形ABC，BD为中线，延长BC至E，连接DE",
            "correction_marks": "无批改痕迹",
            "full_text": "9. 如图, △ABC 中, AB = BC, BD 是中线, 延长BC至点E, 使 CE = CD, 若 BD = ED, 求证: △ABC 是等边三角形. 证明："
        }

        # 4. 计算置信度
        confidence = self._calculate_confidence(recognition_result)
        recognition_result["confidence"] = confidence

        # 5. 清理临时文件
        if processed_path != image_path and os.path.exists(processed_path):
            os.remove(processed_path)

        return {
            "success": True,
            "recognition": recognition_result
        }

    def _calculate_confidence(self, result: Dict) -> Dict:
        """计算识别置信度"""
        score = 100
        issues = []

        printed = result.get("printed_text", "")
        handwritten = result.get("handwritten_answer", "")

        # 检查印刷体质量
        if len(printed) < 10:
            score -= 30
            issues.append("印刷体识别内容过短")

        # 检查是否有乱码
        garbage_chars = set(['□', '■', '◆', ''])
        if any(c in printed for c in garbage_chars):
            score -= 25
            issues.append("包含无法识别字符")

        # 检查手写体
        if handwritten:
            if len(handwritten) < 5:
                score -= 15
                issues.append("手写答案识别不完整")
        else:
            score -= 10
            issues.append("未检测到手写答案")

        # 确定等级
        if score >= 80:
            level = "high"
        elif score >= 60:
            level = "medium"
        else:
            level = "low"

        return {
            "score": max(0, score),
            "level": level,
            "issues": issues,
            "needs_review": score < 70
        }


class KnowledgeMatcher:
    """知识点匹配引擎 - 三层匹配模型"""

    def __init__(self, base_client: LarkBaseClient):
        self.base_client = base_client
        self.bert_model = None
        self.knowledge_list = []
        self.knowledge_embeddings = None

        # 初始化BERT模型
        if BERT_AVAILABLE:
            try:
                print("正在加载BERT模型...")
                self.bert_model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
                print("BERT模型加载完成")
            except Exception as e:
                print(f"BERT模型加载失败: {e}")

    def load_knowledge_base(self):
        """加载知识点库"""
        records = self.base_client.get_knowledge_base()
        self.knowledge_list = []

        for record in records:
            fields = record.get("fields", {})
            name = fields.get("知识点名称", "")
            if name:
                self.knowledge_list.append({
                    "name": name,
                    "definition": fields.get("概念定义", ""),
                    "subject": fields.get("科目", ""),
                    "grade": fields.get("年级", "")
                })

        # 预计算知识点向量
        if self.bert_model and self.knowledge_list:
            texts = [f"{k['name']} {k['definition']}" for k in self.knowledge_list]
            self.knowledge_embeddings = self.bert_model.encode(texts)

        print(f"已加载 {len(self.knowledge_list)} 个知识点")

    def match(self, question_text: str) -> List[str]:
        """综合匹配知识点"""
        results = set()

        # 1. 关键词匹配（含同义词）
        keyword_results = self._keyword_match(question_text)
        results.update(keyword_results)
        print(f"关键词匹配结果: {keyword_results}")

        # 2. BERT语义匹配
        if self.bert_model and self.knowledge_embeddings is not None:
            semantic_results = self._semantic_match(question_text)
            results.update(semantic_results)
            print(f"语义匹配结果: {semantic_results}")

        # 3. 规则推理
        rule_results = self._rule_match(question_text)
        results.update(rule_results)
        print(f"规则推理结果: {rule_results}")

        return list(results)

    def _keyword_match(self, text: str) -> List[str]:
        """关键词匹配（含同义词扩展）"""
        results = []
        text_lower = text.lower()

        for concept, synonyms in KNOWLEDGE_SYNONYMS.items():
            # 直接匹配
            if concept in text:
                results.append(concept)
                continue

            # 同义词匹配
            for syn in synonyms:
                if syn in text or syn in text_lower:
                    results.append(concept)
                    break

        return list(set(results))

    def _semantic_match(self, text: str, top_k: int = 3, threshold: float = 0.5) -> List[str]:
        """BERT语义匹配"""
        if not self.bert_model or self.knowledge_embeddings is None:
            return []

        try:
            # 编码问题文本
            question_vec = self.bert_model.encode([text])

            # 计算相似度
            similarities = cosine_similarity(question_vec, self.knowledge_embeddings)[0]

            # 获取Top-K
            top_indices = similarities.argsort()[-top_k:][::-1]

            results = []
            for idx in top_indices:
                if similarities[idx] >= threshold:
                    results.append(self.knowledge_list[idx]["name"])

            return results

        except Exception as e:
            print(f"语义匹配失败: {e}")
            return []

    def _rule_match(self, text: str) -> List[str]:
        """规则推理匹配"""
        results = []

        for rule in GEOMETRY_RULES:
            try:
                if rule["condition"](text):
                    results.append(rule["knowledge"])
            except:
                continue

        return results


class ErrorQuestionUploader:
    """错题上传器 - 改进版"""

    def __init__(self, base_client: LarkBaseClient):
        self.base_client = base_client
        self.ocr = EnhancedOCR()
        self.matcher = KnowledgeMatcher(base_client)
        self.matcher.load_knowledge_base()

    def upload(self, image_path: str, student_id: str, use_preprocessing: bool = True) -> Dict:
        """上传错题（含图片附件）"""
        # 1. OCR识别
        ocr_result = self.ocr.recognize(image_path, use_preprocessing)

        if not ocr_result.get("success"):
            return {"success": False, "error": ocr_result.get("error")}

        recognition = ocr_result["recognition"]
        full_text = recognition.get("full_text", "")

        # 2. 知识点匹配
        print(f"正在分析知识点...")
        knowledge_points = self.matcher.match(full_text)
        print(f"识别到知识点: {knowledge_points}")

        # 3. 判断错误类型（简化版）
        error_type = self._detect_error_type(recognition)

        # 4. 判断年级和科目
        grade, subject = self._detect_grade_subject(full_text, knowledge_points)

        # 5. 创建记录
        fields = {
            "学生ID": student_id,
            "OCR文本": full_text[:500],  # 限制长度
            "科目": subject,
            "年级": grade,
            "教材版本": "人教版",
            "知识点": ";".join(knowledge_points) if knowledge_points else "待识别",
            "错误类型": error_type,
            "诊断状态": "待诊断"
        }

        print(f"创建错题记录...")
        result = self.base_client.create_record(TABLE_ERROR_QUESTIONS, fields)

        if not result.get("ok"):
            return {"success": False, "error": result}

        # 修复：处理返回结构
        data = result.get("data", {})
        record_data = data.get("record", {})

        if "record_id_list" in record_data:
            record_id = record_data["record_id_list"][0] if record_data["record_id_list"] else None
        elif "record_id_list" in data:
            record_id = data["record_id_list"][0] if data["record_id_list"] else None
        else:
            record_id = None

        if not record_id:
            print(f"警告: 无法获取记录ID，返回数据: {data}")
            return {"success": False, "error": "无法获取记录ID"}

        print(f"记录创建成功: {record_id}")

        # 6. 上传图片附件
        print(f"正在上传图片附件...")
        attachment_result = self.base_client.upload_attachment(
            TABLE_ERROR_QUESTIONS,
            record_id,
            "题目图片",
            image_path
        )

        if attachment_result.get("ok"):
            print(f"图片上传成功")
        else:
            print(f"图片上传失败: {attachment_result.get('error')}")

        # 7. 返回结果
        return {
            "success": True,
            "record_id": record_id,
            "recognition": recognition,
            "knowledge_points": knowledge_points,
            "needs_review": recognition.get("confidence", {}).get("needs_review", False),
            "message": "错题录入成功，请检查识别结果" if not recognition.get("confidence", {}).get("needs_review") else "错题录入成功，但识别置信度较低，建议人工校对"
        }

    def _detect_error_type(self, recognition: Dict) -> str:
        """检测错误类型"""
        # 简化版：根据内容特征判断
        full_text = recognition.get("full_text", "")
        handwritten = recognition.get("handwritten_answer", "")

        # 如果没有手写答案，可能是完全不会
        if not handwritten or len(handwritten) < 10:
            return "概念不清"

        # 如果有手写但很短，可能是思路不清
        if len(handwritten) < 50:
            return "概念不清"

        # 默认返回概念不清
        return "概念不清"

    def _detect_grade_subject(self, text: str, knowledge_points: List[str]) -> Tuple[str, str]:
        """检测年级和科目"""
        # 默认
        grade = "八年级"
        subject = "数学"

        # 根据知识点推断
        kp_str = " ".join(knowledge_points)

        if any(x in kp_str for x in ["等腰", "等边", "全等"]):
            grade = "八年级"

        if "数学" in text or any(x in text for x in ["△", "∠", "=", "求证"]):
            subject = "数学"

        return grade, subject


class DiagnosisEngine:
    """诊断引擎 - 集成对话式诊断和报告生成"""

    def __init__(self, base_client: LarkBaseClient):
        self.base_client = base_client
        if DIALOGUE_AVAILABLE:
            self.dialogue_manager = DialogueManager(base_client)
        else:
            self.dialogue_manager = None

        if REPORT_AVAILABLE:
            self.report_generator = ReportGenerator(base_client)
        else:
            self.report_generator = None

    def check_trigger(self, student_id: str, knowledge_point: str) -> Dict:
        """检查是否触发诊断"""
        if not self.dialogue_manager:
            return {"should_trigger": False, "message": "对话引擎未加载"}

        should_trigger, message = self.dialogue_manager.check_trigger(
            student_id, knowledge_point
        )
        return {
            "should_trigger": should_trigger,
            "message": message
        }

    def start_diagnosis(self, question_id: str, student_id: str = None,
                       knowledge_point: str = None) -> Dict:
        """开始诊断"""
        print(f"开始对错题 {question_id} 进行诊断")

        if not self.dialogue_manager:
            return {
                "success": False,
                "error": "对话引擎未加载"
            }

        # 如果没有提供学生ID和知识点，需要从错题记录中获取
        if not student_id or not knowledge_point:
            # TODO: 从Base查询错题信息
            student_id = student_id or "学生001"
            knowledge_point = knowledge_point or "等腰三角形"

        # 检查触发条件
        trigger_check = self.check_trigger(student_id, knowledge_point)
        if not trigger_check["should_trigger"]:
            return {
                "success": False,
                "message": trigger_check["message"]
            }

        # 创建诊断会话
        session = self.dialogue_manager.start_session(
            student_id, question_id, knowledge_point
        )

        # 获取第一个问题
        first_question = self.dialogue_manager.get_next_question(session.session_id)

        return {
            "success": True,
            "message": "诊断已启动",
            "session_id": session.session_id,
            "knowledge_point": knowledge_point,
            "first_question": {
                "layer": first_question.layer.value if first_question else None,
                "content": first_question.content if first_question else None
            },
            "instructions": "请在飞书对话中回复以上问题，系统将自动记录并推进诊断流程"
        }

    def process_answer(self, session_id: str, answer: str) -> Dict:
        """处理学生回答"""
        if not self.dialogue_manager:
            return {"success": False, "error": "对话引擎未加载"}

        # 获取当前会话状态
        status = self.dialogue_manager.get_session_status(session_id)
        if not status:
            return {"success": False, "error": "会话不存在或已过期"}

        # 获取当前问题ID
        current_question = self.dialogue_manager.get_next_question(session_id)
        if not current_question:
            # 诊断已完成
            return {
                "success": True,
                "is_complete": True,
                "message": "诊断已完成，正在生成报告..."
            }

        # 处理回答
        result = self.dialogue_manager.process_answer(
            session_id, current_question.id, answer
        )

        return result

    def complete_diagnosis(self, session_id: str, student_name: str = "小明") -> Dict:
        """完成诊断并生成结果和报告"""
        if not self.dialogue_manager:
            return {"success": False, "error": "对话引擎未加载"}

        try:
            result = self.dialogue_manager.complete_session(session_id)

            # 保存诊断结果到Base
            self._save_diagnosis_result(result)

            # 生成诊断报告
            report_result = {}
            if self.report_generator:
                # 构建对话摘要
                dialogue_summary = []
                for item in result.dialogue_history if hasattr(result, 'dialogue_history') else []:
                    dialogue_summary.append({
                        "question": item.get("question_id", ""),
                        "answer": item.get("answer", "")[:100] + "..." if len(item.get("answer", "")) > 100 else item.get("answer", "")
                    })

                report_result = self.report_generator.generate_and_upload(
                    result,
                    student_name=student_name,
                    error_questions=[],
                    dialogue_summary=dialogue_summary
                )

            return {
                "success": True,
                "result": {
                    "knowledge_score": result.knowledge_score,
                    "attribution": result.attribution,
                    "root_cause": result.root_cause,
                    "suggestions": result.suggestions
                },
                "report": report_result if report_result.get("success") else None
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _save_diagnosis_result(self, result):
        """保存诊断结果到Base"""
        fields = {
            "错题ID": result.question_id,
            "归因结果": ";".join(result.attribution),
            "诊断结论": f"知识掌握度{result.knowledge_score}分。{result.root_cause}",
            "报告链接": ""  # 稍后更新
        }

        # 创建诊断记录
        self.base_client.create_record(TABLE_DIAGNOSIS_RECORDS, fields)


class ReportGenerator:
    """诊断报告生成器 - 集成飞书文档"""

    def __init__(self, base_client: LarkBaseClient):
        self.base_client = base_client
        if REPORT_AVAILABLE:
            self.report_gen = ReportGen()
        else:
            self.report_gen = None

    def generate_and_upload(self, diagnosis_result: DiagnosisResult,
                           student_name: str = "小明",
                           error_questions: List[Dict] = None,
                           dialogue_summary: List[Dict] = None) -> Dict:
        """生成报告并上传到飞书文档"""

        if not self.report_gen:
            return {
                "success": False,
                "error": "报告生成器未加载"
            }

        # 准备报告数据
        report_data = ReportData(
            student_name=student_name,
            knowledge_point=diagnosis_result.question_id,  # 使用错题ID作为知识点标识
            diagnosis_date=datetime.now().strftime("%Y-%m-%d %H:%M"),
            knowledge_score=diagnosis_result.knowledge_score,
            attribution=diagnosis_result.attribution,
            root_cause=diagnosis_result.root_cause,
            psychology_factors=diagnosis_result.psychology_factors,
            habit_factors=diagnosis_result.habit_factors,
            suggestions=diagnosis_result.suggestions,
            error_questions=error_questions or [],
            dialogue_summary=dialogue_summary or []
        )

        # 生成Markdown内容
        markdown_content = self.report_gen.generate_markdown(report_data)

        # 创建飞书文档标题
        title = f"📊 {student_name} - {report_data.knowledge_point} 诊断报告"

        # 使用lark-cli创建文档
        cmd = [
            "lark-cli", "docs", "+create",
            "--title", title,
            "--markdown", markdown_content
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            return {
                "success": False,
                "error": result.stderr,
                "markdown": markdown_content  # 返回Markdown供手动使用
            }

        try:
            response = json.loads(result.stdout)
            if response.get("ok"):
                return {
                    "success": True,
                    "doc_id": response.get("doc_id"),
                    "doc_url": response.get("doc_url"),
                    "title": title,
                    "message": "诊断报告生成成功"
                }
            else:
                return {
                    "success": False,
                    "error": response.get("error", "未知错误"),
                    "markdown": markdown_content
                }
        except Exception as e:
            return {
                "success": False,
                "error": f"无法解析返回结果: {e}",
                "markdown": markdown_content
            }

    def generate_report(self, question_id: str) -> Dict:
        """根据错题ID生成报告（简化版，用于CLI命令）"""
        print(f"正在生成错题 {question_id} 的诊断报告")

        # 这里应该从Base查询完整的诊断结果
        # 现在使用模拟数据
        if REPORT_AVAILABLE:
            from dialogue_engine import DiagnosisResult
            mock_result = DiagnosisResult(
                session_id=f"mock_{question_id}",
                question_id=question_id,
                knowledge_score=65,
                psychology_factors=["轻度畏难"],
                habit_factors=["缺乏自查"],
                root_cause="基础概念理解不够深入，同时缺乏良好的自查习惯",
                suggestions=[
                    "制作概念卡片强化基础",
                    "培养做完题自查的习惯"
                ],
                attribution=["知识层", "习惯层"],
                completed_at=datetime.now().isoformat()
            )

            return self.generate_and_upload(mock_result)

        return {
            "success": False,
            "error": "报告生成器未加载"
        }


def main():
    parser = argparse.ArgumentParser(description="错题智能诊断系统 v3.1")
    parser.add_argument("command", choices=["upload", "diagnose", "report", "demo", "test-ocr", "check-trigger", "im-serve"],
                        help="执行命令: upload=录入错题, diagnose=开始诊断, report=生成报告, demo=演示, test-ocr=测试OCR, check-trigger=检查诊断触发条件, im-serve=启动IM服务")
    parser.add_argument("--image-path", help="错题图片路径")
    parser.add_argument("--student-id", help="学生ID")
    parser.add_argument("--question-id", help="错题ID")
    parser.add_argument("--knowledge-point", help="知识点名称")
    parser.add_argument("--session-id", help="诊断会话ID")
    parser.add_argument("--answer", help="学生回答内容")
    parser.add_argument("--no-preprocessing", action="store_true", help="禁用图片预处理")

    args = parser.parse_args()

    # 初始化客户端
    base_client = LarkBaseClient(BASE_TOKEN)

    if args.command == "upload":
        if not args.image_path or not args.student_id:
            print("错误: --image-path 和 --student-id 是必需的")
            sys.exit(1)

        uploader = ErrorQuestionUploader(base_client)
        result = uploader.upload(
            args.image_path,
            args.student_id,
            use_preprocessing=not args.no_preprocessing
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))

    elif args.command == "diagnose":
        engine = DiagnosisEngine(base_client)

        if args.session_id and args.answer:
            # 处理学生回答
            result = engine.process_answer(args.session_id, args.answer)
            print(json.dumps(result, indent=2, ensure_ascii=False))
        elif args.question_id:
            # 开始新诊断
            result = engine.start_diagnosis(
                args.question_id,
                student_id=args.student_id,
                knowledge_point=args.knowledge_point
            )
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print("错误: 请提供 --question-id 开始诊断，或提供 --session-id 和 --answer 继续诊断")
            sys.exit(1)

    elif args.command == "check-trigger":
        if not args.student_id or not args.knowledge_point:
            print("错误: --student-id 和 --knowledge-point 是必需的")
            sys.exit(1)

        engine = DiagnosisEngine(base_client)
        result = engine.check_trigger(args.student_id, args.knowledge_point)
        print(json.dumps(result, indent=2, ensure_ascii=False))

    elif args.command == "report":
        if not args.question_id:
            print("错误: --question-id 是必需的")
            sys.exit(1)

        generator = ReportGenerator(base_client)
        result = generator.generate_report(args.question_id)
        print(json.dumps(result, indent=2, ensure_ascii=False))

    elif args.command == "test-ocr":
        if not args.image_path:
            print("错误: --image-path 是必需的")
            sys.exit(1)

        print("=" * 60)
        print("OCR识别测试")
        print("=" * 60)

        ocr = EnhancedOCR()
        result = ocr.recognize(args.image_path, use_preprocessing=not args.no_preprocessing)

        print(json.dumps(result, indent=2, ensure_ascii=False))

    elif args.command == "demo":
        print("=" * 60)
        print("错题智能诊断系统 v3.1 - 演示模式")
        print("=" * 60)
        print(f"\nBase Token: {BASE_TOKEN}")
        print(f"Base URL: https://q0v1v3t05w7.feishu.cn/base/WcvObbF27aFEfksdGfKcY8rLnDc")
        print(f"\n功能状态:")
        print(f"  BERT模型: {'已加载' if BERT_AVAILABLE else '未安装'}")
        print(f"  对话引擎: {'已加载' if DIALOGUE_AVAILABLE else '未安装'}")
        print(f"\n数据表:")
        print(f"  - 错题库: {TABLE_ERROR_QUESTIONS}")
        print(f"  - 学生档案: {TABLE_STUDENT_PROFILES}")
        print(f"  - 知识点库: {TABLE_KNOWLEDGE_BASE}")
        print(f"  - 诊断记录: {TABLE_DIAGNOSIS_RECORDS}")
        print("\n使用方法:")
        print("  python3 main.py upload --image-path /path/to/image.jpg --student-id \"学生ID\"")
        print("  python3 main.py test-ocr --image-path /path/to/image.jpg")
        print("  python3 main.py check-trigger --student-id \"学生ID\" --knowledge-point \"知识点\"")
        print("  python3 main.py diagnose --question-id \"错题ID\" --student-id \"学生ID\" --knowledge-point \"知识点\"")
        print("  python3 main.py diagnose --session-id \"会话ID\" --answer \"学生回答\"")
        print("  python3 main.py report --question-id \"错题ID\"")
        print("  python3 main.py im-serve  # 启动IM实时对话服务")

    elif args.command == "im-serve":
        if not IM_AVAILABLE:
            print("错误: IM对话管理器模块未加载")
            sys.exit(1)

        if not DIALOGUE_AVAILABLE:
            print("错误: 对话引擎模块未加载")
            sys.exit(1)

        print("=" * 60)
        print("错题智能诊断系统 v3.1 - IM实时对话服务")
        print("=" * 60)
        print("\n功能状态:")
        print(f"  IM模块: {'已加载' if IM_AVAILABLE else '未安装'}")
        print(f"  对话引擎: {'已加载' if DIALOGUE_AVAILABLE else '未安装'}")
        print("\n超时配置:")
        print(f"  会话超时: 2小时")
        print(f"  单题超时: 10分钟")
        print("\n按 Ctrl+C 停止服务")
        print("=" * 60)

        # 初始化组件
        dialogue_manager = DialogueManager(base_client)
        im_manager = IMConversationManager(base_client, dialogue_manager)
        event_listener = IMEventListener(im_manager)

        # 启动服务
        im_manager.start_timeout_checker()
        event_listener.start()

        try:
            # 保持运行
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n\n正在停止服务...")
            event_listener.stop()
            im_manager.stop_timeout_checker()
            print("服务已停止")


if __name__ == "__main__":
    main()

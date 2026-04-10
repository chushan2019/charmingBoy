#!/usr/bin/env python3
"""
IM实时对话管理器模块 v3.1
功能：飞书IM消息监听、会话状态管理、超时检测、与对话引擎集成
"""

import json
import os
import subprocess
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import re


class ConversationStatus(Enum):
    """会话状态"""
    IDLE = "idle"              # 空闲
    BINDING = "binding"        # 绑定学生中
    AWAITING_CONFIRM = "awaiting_confirm"  # 等待确认开始诊断
    ONGOING = "ongoing"        # 诊断进行中
    PAUSED = "paused"          # 暂停（等待超时）
    COMPLETED = "completed"    # 已完成


@dataclass
class IMConversationState:
    """IM会话状态"""
    chat_id: str               # 飞书会话ID（单聊为用户open_id）
    user_id: str               # 飞书用户ID
    user_type: str             # "parent" 或 "student"
    student_id: Optional[str]  # 关联的学生ID
    student_name: Optional[str]
    session_id: Optional[str]  # 诊断会话ID
    knowledge_point: Optional[str]
    status: ConversationStatus
    current_question_id: Optional[str]
    last_activity: datetime
    created_at: datetime
    dialogue_history: List[Dict] = field(default_factory=list)


class IMMessenger:
    """IM消息发送器"""

    def __init__(self):
        pass

    def send_text(self, chat_id: str, text: str) -> bool:
        """发送文本消息"""
        try:
            cmd = [
                "lark-cli", "im", "+send",
                "--to", chat_id,
                "--content", text
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            return result.returncode == 0
        except Exception as e:
            print(f"发送消息失败: {e}")
            return False

    def send_card(self, chat_id: str, card_json: Dict) -> bool:
        """发送卡片消息"""
        try:
            # 将卡片JSON转为字符串
            card_str = json.dumps(card_json, ensure_ascii=False)
            cmd = [
                "lark-cli", "im", "+send",
                "--to", chat_id,
                "--card", card_str
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            return result.returncode == 0
        except Exception as e:
            print(f"发送卡片失败: {e}")
            return False

    def create_diagnosis_invite_card(self, student_name: str, knowledge_point: str,
                                     error_count: int) -> Dict:
        """创建诊断邀请卡片"""
        return {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {
                    "tag": "plain_text",
                    "content": "📊 诊断提醒"
                },
                "template": "blue"
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**{student_name}** 近期在 **{knowledge_point}** 知识点出现 **{error_count}** 次错误，建议进行诊断分析"
                    }
                },
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": "诊断将通过友好的对话形式进行，帮助孩子找到真正的学习问题，无需担心成绩评判。"
                    }
                },
                {
                    "tag": "action",
                    "actions": [
                        {
                            "tag": "button",
                            "text": {"tag": "plain_text", "content": "立即开始诊断"},
                            "type": "primary",
                            "value": {"action": "start_diagnosis", "kp": knowledge_point}
                        },
                        {
                            "tag": "button",
                            "text": {"tag": "plain_text", "content": "稍后提醒"},
                            "type": "default",
                            "value": {"action": "remind_later"}
                        }
                    ]
                }
            ]
        }

    def create_report_card(self, student_name: str, knowledge_point: str,
                          score: int, attribution: List[str],
                          report_url: str) -> Dict:
        """创建诊断报告卡片"""
        attribution_text = "、".join(attribution)
        score_emoji = "✅" if score >= 80 else "💡" if score >= 60 else "⚠️"

        return {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {
                    "tag": "plain_text",
                    "content": "✅ 诊断完成"
                },
                "template": "green"
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**{student_name}** 已完成【**{knowledge_point}**】知识点诊断"
                    }
                },
                {
                    "tag": "div",
                    "fields": [
                        {
                            "is_short": True,
                            "text": {
                                "tag": "lark_md",
                                "content": f"**知识掌握度：** {score_emoji} {score}分"
                            }
                        },
                        {
                            "is_short": True,
                            "text": {
                                "tag": "lark_md",
                                "content": f"**归因：** {attribution_text}"
                            }
                        }
                    ]
                },
                {
                    "tag": "action",
                    "actions": [
                        {
                            "tag": "button",
                            "text": {"tag": "plain_text", "content": "查看完整报告"},
                            "type": "primary",
                            "multi_url": {
                                "url": report_url,
                                "android_url": report_url,
                                "ios_url": report_url,
                                "pc_url": report_url
                            }
                        }
                    ]
                },
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": "💡 **建议：** 查看报告中的【家长沟通指南】和【家庭学习活动建议】板块，帮助孩子针对性提升"
                    }
                }
            ]
        }


class IMConversationManager:
    """IM对话管理器"""

    # 超时配置
    SESSION_TIMEOUT = timedelta(hours=2)      # 会话超时：2小时
    QUESTION_TIMEOUT = timedelta(minutes=10)  # 单题超时：10分钟
    CHECK_INTERVAL = 300                      # 检测间隔：5分钟

    def __init__(self, base_client, dialogue_manager):
        self.base_client = base_client
        self.dialogue_manager = dialogue_manager
        self.messenger = IMMessenger()

        # 活跃会话缓存
        self.active_conversations: Dict[str, IMConversationState] = {}

        # 超时检测线程
        self._stop_event = threading.Event()
        self._timeout_thread = None

    def start_timeout_checker(self):
        """启动超时检测线程"""
        if self._timeout_thread is None or not self._timeout_thread.is_alive():
            self._stop_event.clear()
            self._timeout_thread = threading.Thread(target=self._timeout_check_loop, daemon=True)
            self._timeout_thread.start()
            print("超时检测线程已启动")

    def stop_timeout_checker(self):
        """停止超时检测线程"""
        self._stop_event.set()
        if self._timeout_thread and self._timeout_thread.is_alive():
            self._timeout_thread.join(timeout=5)
            print("超时检测线程已停止")

    def _timeout_check_loop(self):
        """超时检测循环"""
        while not self._stop_event.is_set():
            try:
                self._check_timeouts()
            except Exception as e:
                print(f"超时检测异常: {e}")

            # 等待5分钟或直到停止信号
            self._stop_event.wait(self.CHECK_INTERVAL)

    def _check_timeouts(self):
        """检查会话超时"""
        now = datetime.now()

        for chat_id, state in list(self.active_conversations.items()):
            # 诊断进行中状态检查超时
            if state.status == ConversationStatus.ONGOING:
                elapsed = now - state.last_activity

                if elapsed > self.SESSION_TIMEOUT:
                    # 会话超时，标记为暂停
                    print(f"会话 {chat_id} 超时，标记为暂停")
                    state.status = ConversationStatus.PAUSED
                    self.messenger.send_text(
                        chat_id,
                        "⏸️ 诊断会话已暂停（超过2小时无响应）\n\n"
                        "如果你想继续上次的诊断，请回复【继续诊断】\n"
                        "如果想重新开始，请回复【新诊断】"
                    )

    def get_or_create_conversation(self, chat_id: str, user_id: str) -> IMConversationState:
        """获取或创建会话"""
        if chat_id in self.active_conversations:
            state = self.active_conversations[chat_id]
            state.last_activity = datetime.now()
            return state

        # 新会话，识别用户类型
        user_type, student_info = self._identify_user(user_id)

        state = IMConversationState(
            chat_id=chat_id,
            user_id=user_id,
            user_type=user_type,
            student_id=student_info.get("student_id") if student_info else None,
            student_name=student_info.get("student_name") if student_info else None,
            session_id=None,
            knowledge_point=None,
            status=ConversationStatus.IDLE,
            current_question_id=None,
            last_activity=datetime.now(),
            created_at=datetime.now(),
            dialogue_history=[]
        )

        self.active_conversations[chat_id] = state
        return state

    def _identify_user(self, user_id: str) -> Tuple[str, Optional[Dict]]:
        """识别用户类型"""
        # TODO: 查询Base，根据飞书用户ID匹配学生档案
        # 简化版：返回unknown，后续通过绑定流程确定

        # 模拟查询
        # 实际应该查询Base：SELECT * FROM 学生档案 WHERE 学生飞书ID = user_id OR 家长飞书ID = user_id

        return "unknown", None

    def handle_message(self, event: Dict) -> Dict:
        """处理收到的消息"""
        # 解析事件
        chat_id = event.get("chat_id") or event.get("sender", {}).get("sender_id", {}).get("open_id")
        user_id = event.get("sender", {}).get("sender_id", {}).get("open_id")
        message_type = event.get("msg_type", "text")

        if not chat_id or not user_id:
            return {"handled": False, "error": "无法获取会话ID或用户ID"}

        # 获取会话状态
        state = self.get_or_create_conversation(chat_id, user_id)

        # 解析消息内容
        content = self._parse_message_content(event, message_type)

        print(f"[{state.user_type}] {user_id}: {content[:50]}...")

        # 根据状态处理
        if state.status == ConversationStatus.IDLE:
            return self._handle_idle_state(state, content)
        elif state.status == ConversationStatus.BINDING:
            return self._handle_binding_state(state, content)
        elif state.status == ConversationStatus.AWAITING_CONFIRM:
            return self._handle_awaiting_state(state, content)
        elif state.status == ConversationStatus.ONGOING:
            return self._handle_ongoing_state(state, content)
        elif state.status == ConversationStatus.PAUSED:
            return self._handle_paused_state(state, content)

        return {"handled": True}

    def _parse_message_content(self, event: Dict, msg_type: str) -> str:
        """解析消息内容"""
        if msg_type == "text":
            try:
                content_json = json.loads(event.get("content", "{}"))
                return content_json.get("text", "")
            except:
                return ""
        elif msg_type == "image":
            return "[图片]"
        elif msg_type == "file":
            return "[文件]"
        return "[未知消息类型]"

    def _handle_idle_state(self, state: IMConversationState, content: str) -> Dict:
        """处理空闲状态"""
        # 未绑定用户，引导绑定
        if state.user_type == "unknown":
            # 检查是否是绑定命令
            if "绑定" in content or "确认绑定" in content:
                return self._start_binding(state, content)

            # 首次使用引导
            self.messenger.send_text(
                state.chat_id,
                "👋 欢迎使用错题智能诊断系统！\n\n"
                "我是Labubu，可以帮助：\n"
                "• 📸 拍照录入错题\n"
                "• 🎯 分析知识漏洞\n"
                "• 💬 对话式诊断\n"
                "• 📊 生成学习报告\n\n"
                "如果你是家长，请发送【绑定学生 学生姓名】开始绑定"
            )
            state.status = ConversationStatus.BINDING
            return {"handled": True, "action": "greeting"}

        # 已绑定用户，判断意图
        if "错题" in content or "拍照" in content or "[图片]" in content:
            return {"handled": True, "action": "upload_error", "next": "等待上传图片"}

        # 默认回复
        self.messenger.send_text(
            state.chat_id,
            "请直接发送错题照片，我会自动录入并分析～"
        )
        return {"handled": True}

    def _handle_binding_state(self, state: IMConversationState, content: str) -> Dict:
        """处理绑定状态"""
        # 解析绑定命令：绑定学生 小明
        match = re.match(r"绑定学生\s*(.+)", content)
        if match:
            student_name = match.group(1).strip()
            state.student_name = student_name

            # TODO: 创建学生档案，生成学生ID
            state.student_id = f"STU_{int(time.time())}"

            self.messenger.send_text(
                state.chat_id,
                f"✅ 已记录学生姓名：**{student_name}**\n\n"
                f"学生ID：**{state.student_id}**\n\n"
                f"请让学生发送以下消息完成绑定：\n"
                f"【确认绑定 {state.student_id}】"
            )
            return {"handled": True, "action": "binding_initiated"}

        # 学生确认绑定
        match = re.match(r"确认绑定\s*(.+)", content)
        if match:
            student_id = match.group(1).strip()
            # TODO: 更新档案，绑定学生飞书ID
            state.student_id = student_id
            state.user_type = "student"

            self.messenger.send_text(
                state.chat_id,
                f"🎉 绑定成功！\n\n"
                f"你可以让家长发送错题照片开始使用了～"
            )
            state.status = ConversationStatus.IDLE
            return {"handled": True, "action": "binding_completed"}

        self.messenger.send_text(
            state.chat_id,
            "请按格式发送：【绑定学生 学生姓名】"
        )
        return {"handled": True}

    def _start_binding(self, state: IMConversationState, content: str) -> Dict:
        """开始绑定流程"""
        state.status = ConversationStatus.BINDING
        self.messenger.send_text(
            state.chat_id,
            "👋 欢迎首次使用！\n\n"
            "请发送【绑定学生 学生姓名】开始绑定，例如：\n"
            "绑定学生 小明"
        )
        return {"handled": True, "action": "start_binding"}

    def _handle_awaiting_state(self, state: IMConversationState, content: str) -> Dict:
        """处理等待确认状态"""
        if "开始" in content or "确认" in content or "是" in content:
            # 开始诊断
            return self._start_diagnosis(state)

        if "稍后" in content or "否" in content or "不" in content:
            self.messenger.send_text(
                state.chat_id,
                "好的，我会在稍后提醒你。可以随时发送【开始诊断】重新启动。"
            )
            state.status = ConversationStatus.IDLE
            return {"handled": True, "action": "postponed"}

        return {"handled": True}

    def _handle_ongoing_state(self, state: IMConversationState, content: str) -> Dict:
        """处理诊断进行中状态"""
        if not state.session_id:
            return {"handled": False, "error": "会话ID丢失"}

        # 处理学生回答
        result = self.dialogue_manager.process_answer(
            state.session_id,
            state.current_question_id,
            content
        )

        if result.get("is_complete"):
            # 诊断完成
            return self._complete_diagnosis(state)

        # 继续下一个问题
        next_question = result.get("next_question")
        if next_question:
            state.current_question_id = next_question.id
            self.messenger.send_text(state.chat_id, next_question.content)

        return {"handled": True, "action": "question_answered"}

    def _handle_paused_state(self, state: IMConversationState, content: str) -> Dict:
        """处理暂停状态"""
        if "继续" in content:
            # 恢复会话
            # 从对话历史恢复
            if state.dialogue_history:
                last_q = state.dialogue_history[-1]
                self.messenger.send_text(
                    state.chat_id,
                    "👋 欢迎回来！我们继续上次的诊断～\n\n"
                    f"刚才的问题是：{last_q.get('question', '')}\n\n"
                    "请继续回答："
                )
            state.status = ConversationStatus.ONGOING
            return {"handled": True, "action": "resumed"}

        if "新诊断" in content or "重新开始" in content:
            # 开始新的诊断
            return self._start_diagnosis(state)

        self.messenger.send_text(
            state.chat_id,
            "请回复【继续诊断】或【新诊断】"
        )
        return {"handled": True}

    def _start_diagnosis(self, state: IMConversationState) -> Dict:
        """开始诊断"""
        if not state.student_id or not state.knowledge_point:
            self.messenger.send_text(
                state.chat_id,
                "❌ 无法开始诊断：缺少学生信息或知识点"
            )
            return {"handled": False, "error": "缺少必要信息"}

        # TODO: 获取错题ID
        question_id = f"Q_{int(time.time())}"

        # 创建诊断会话
        session = self.dialogue_manager.start_session(
            state.student_id,
            question_id,
            state.knowledge_point
        )

        state.session_id = session.session_id
        state.status = ConversationStatus.ONGOING

        # 获取第一个问题
        first_question = self.dialogue_manager.get_next_question(session.session_id)
        if first_question:
            state.current_question_id = first_question.id
            self.messenger.send_text(state.chat_id, first_question.content)

        return {"handled": True, "action": "diagnosis_started"}

    def _complete_diagnosis(self, state: IMConversationState) -> Dict:
        """完成诊断"""
        if not state.session_id:
            return {"handled": False, "error": "会话ID丢失"}

        # 完成诊断，获取结果
        result = self.dialogue_manager.complete_session(state.session_id)

        # 生成报告（简化版）
        self.messenger.send_text(
            state.chat_id,
            f"🎉 诊断完成！\n\n"
            f"感谢你的配合！专属学习建议已生成，请查看报告～"
        )

        # TODO: 推送报告给家长
        # self._send_report_to_parent(state, result)

        state.status = ConversationStatus.COMPLETED
        return {"handled": True, "action": "diagnosis_completed", "result": result}

    def trigger_diagnosis(self, parent_chat_id: str, student_id: str,
                         student_name: str, knowledge_point: str,
                         error_count: int = 2) -> bool:
        """触发诊断（家长收到邀请）"""
        # 创建或获取家长会话
        state = self.get_or_create_conversation(parent_chat_id, parent_chat_id)
        state.student_id = student_id
        state.student_name = student_name
        state.knowledge_point = knowledge_point
        state.user_type = "parent"
        state.status = ConversationStatus.AWAITING_CONFIRM

        # 发送邀请卡片
        card = self.messenger.create_diagnosis_invite_card(
            student_name, knowledge_point, error_count
        )
        return self.messenger.send_card(parent_chat_id, card)

    def send_report_to_parent(self, parent_chat_id: str, student_name: str,
                              knowledge_point: str, score: int,
                              attribution: List[str], report_url: str) -> bool:
        """发送诊断报告给家长"""
        card = self.messenger.create_report_card(
            student_name, knowledge_point, score, attribution, report_url
        )
        return self.messenger.send_card(parent_chat_id, card)


class IMEventListener:
    """IM事件监听器 - 使用lark-cli event"""

    def __init__(self, conversation_manager: IMConversationManager):
        self.conversation_manager = conversation_manager
        self._stop_event = threading.Event()
        self._listener_thread = None

    def start(self):
        """启动监听"""
        if self._listener_thread is None or not self._listener_thread.is_alive():
            self._stop_event.clear()
            self._listener_thread = threading.Thread(target=self._listen_loop, daemon=True)
            self._listener_thread.start()
            print("IM事件监听已启动")

    def stop(self):
        """停止监听"""
        self._stop_event.set()
        if self._listener_thread and self._listener_thread.is_alive():
            self._listener_thread.join(timeout=5)
            print("IM事件监听已停止")

    def _listen_loop(self):
        """监听循环"""
        # 使用lark-cli event订阅消息事件
        # 这里简化实现，实际应该解析lark-cli event的输出

        print("开始监听飞书消息事件...")

        # 模拟：实际应该调用 lark-cli event subscribe
        # 并解析输出的事件

        while not self._stop_event.is_set():
            # TODO: 实际实现使用 subprocess 启动 lark-cli event
            # 并解析stdout中的事件
            time.sleep(1)

    def process_event(self, event: Dict):
        """处理单个事件"""
        event_type = event.get("event_type", "")

        if event_type == "im.message.receive_v1":
            return self.conversation_manager.handle_message(event)

        return {"handled": False, "reason": "unknown_event_type"}


# 测试代码
if __name__ == "__main__":
    print("=" * 60)
    print("IM实时对话管理器模块")
    print("=" * 60)

    # 测试消息发送器
    messenger = IMMessenger()

    # 测试卡片创建
    invite_card = messenger.create_diagnosis_invite_card(
        "小明", "等腰三角形", 2
    )
    print("\n诊断邀请卡片JSON:")
    print(json.dumps(invite_card, indent=2, ensure_ascii=False))

    report_card = messenger.create_report_card(
        "小明", "等腰三角形", 65,
        ["知识层", "习惯层"],
        "https://example.com/report"
    )
    print("\n诊断报告卡片JSON:")
    print(json.dumps(report_card, indent=2, ensure_ascii=False))

    print("\n✅ 模块测试完成")

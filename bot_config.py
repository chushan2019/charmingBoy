#!/usr/bin/env python3
"""
Bot配置文件
支持自定义Bot名称、欢迎语等
"""

import os

# Bot基础配置
class BotConfig:
    """Bot配置类"""

    # Bot显示名称（用户可自定义）
    NAME = os.getenv("DIAGNOSIS_BOT_NAME", "朱子煜的Labubu助手")

    # Bot昵称（用于对话中）
    NICKNAME = os.getenv("DIAGNOSIS_BOT_NICKNAME", "Labubu")

    # 欢迎语
    WELCOME_MESSAGE = os.getenv("DIAGNOSIS_BOT_WELCOME",
        "👋 欢迎使用错题智能诊断系统！\n\n"
        "我是{NICKNAME}，可以帮助：\n"
        "• 📸 拍照录入错题\n"
        "• 🎯 分析知识漏洞\n"
        "• 💬 对话式诊断\n"
        "• 📊 生成学习报告\n\n"
        "如果你是家长，请发送【绑定学生 学生姓名】开始绑定"
    )

    # 开场白模板（用于诊断对话）
    OPENING_MESSAGE = os.getenv("DIAGNOSIS_BOT_OPENING",
        "嗨，我是{NICKNAME}～我注意到你最近有关于{知识点}的题目想和你聊聊，不是考试哦，就是想了解一下你的想法，我们随便聊聊 😊"
    )

    # 报告落款
    REPORT_SIGNATURE = os.getenv("DIAGNOSIS_BOT_SIGNATURE",
        "*报告由 {NAME} 生成 | 诊断时间：{diagnosis_date}*"
    )

    @classmethod
    def get_welcome(cls) -> str:
        """获取格式化的欢迎语"""
        return cls.WELCOME_MESSAGE.format(NICKNAME=cls.NICKNAME)

    @classmethod
    def get_opening(cls, knowledge_point: str) -> str:
        """获取格式化的开场白"""
        return cls.OPENING_MESSAGE.format(NICKNAME=cls.NICKNAME, 知识点=knowledge_point)

    @classmethod
    def get_signature(cls, diagnosis_date: str) -> str:
        """获取格式化的报告落款"""
        return cls.REPORT_SIGNATURE.format(NAME=cls.NAME, diagnosis_date=diagnosis_date)


# 导出配置
BOT_NAME = BotConfig.NAME
BOT_NICKNAME = BotConfig.NICKNAME

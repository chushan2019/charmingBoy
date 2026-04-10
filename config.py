#!/usr/bin/env python3
"""
配置文件 - 所有敏感信息和可配置项都从这里读取环境变量
"""

import os
from typing import Optional


class Config:
    """应用配置类 - 所有配置项优先从环境变量读取"""

    # 飞书应用配置
    LARK_APP_ID: Optional[str] = os.getenv("LARK_APP_ID")
    LARK_APP_SECRET: Optional[str] = os.getenv("LARK_APP_SECRET")

    # 飞书 Base 配置
    BASE_TOKEN: Optional[str] = os.getenv("DIAGNOSIS_BASE_TOKEN")
    BASE_URL: Optional[str] = os.getenv("DIAGNOSIS_BASE_URL", "https://q0v1v3t05w7.feishu.cn/base")

    # 数据表 ID 配置
    TABLE_ERROR_QUESTIONS: str = os.getenv("TABLE_ERROR_QUESTIONS", "")
    TABLE_STUDENT_PROFILES: str = os.getenv("TABLE_STUDENT_PROFILES", "")
    TABLE_KNOWLEDGE_BASE: str = os.getenv("TABLE_KNOWLEDGE_BASE", "")
    TABLE_DIAGNOSIS_RECORDS: str = os.getenv("TABLE_DIAGNOSIS_RECORDS", "")

    # Bot 配置
    BOT_NAME: str = os.getenv("DIAGNOSIS_BOT_NAME", "朱子煜的Labubu助手")
    BOT_NICKNAME: str = os.getenv("DIAGNOSIS_BOT_NICKNAME", "Labubu")

    # 超时配置（秒）
    SESSION_TIMEOUT_HOURS: int = int(os.getenv("SESSION_TIMEOUT_HOURS", "2"))
    QUESTION_TIMEOUT_MINUTES: int = int(os.getenv("QUESTION_TIMEOUT_MINUTES", "10"))

    @classmethod
    def validate(cls) -> list:
        """验证必要配置是否已设置，返回缺失的配置项列表"""
        missing = []

        required_configs = [
            ("LARK_APP_ID", cls.LARK_APP_ID),
            ("LARK_APP_SECRET", cls.LARK_APP_SECRET),
            ("DIAGNOSIS_BASE_TOKEN", cls.BASE_TOKEN),
            ("TABLE_ERROR_QUESTIONS", cls.TABLE_ERROR_QUESTIONS),
            ("TABLE_STUDENT_PROFILES", cls.TABLE_STUDENT_PROFILES),
            ("TABLE_KNOWLEDGE_BASE", cls.TABLE_KNOWLEDGE_BASE),
            ("TABLE_DIAGNOSIS_RECORDS", cls.TABLE_DIAGNOSIS_RECORDS),
        ]

        for name, value in required_configs:
            if not value:
                missing.append(name)

        return missing

    @classmethod
    def print_config_status(cls):
        """打印配置状态（敏感信息打码）"""
        print("=" * 60)
        print("配置状态检查")
        print("=" * 60)

        sensitive_keys = ["LARK_APP_SECRET", "DIAGNOSIS_BASE_TOKEN"]

        configs = {
            "LARK_APP_ID": cls.LARK_APP_ID,
            "LARK_APP_SECRET": cls.LARK_APP_SECRET,
            "DIAGNOSIS_BASE_TOKEN": cls.BASE_TOKEN,
            "DIAGNOSIS_BASE_URL": cls.BASE_URL,
            "TABLE_ERROR_QUESTIONS": cls.TABLE_ERROR_QUESTIONS,
            "TABLE_STUDENT_PROFILES": cls.TABLE_STUDENT_PROFILES,
            "TABLE_KNOWLEDGE_BASE": cls.TABLE_KNOWLEDGE_BASE,
            "TABLE_DIAGNOSIS_RECORDS": cls.TABLE_DIAGNOSIS_RECORDS,
            "BOT_NAME": cls.BOT_NAME,
            "BOT_NICKNAME": cls.BOT_NICKNAME,
        }

        for key, value in configs.items():
            if key in sensitive_keys and value:
                # 敏感信息只显示前4位和后4位
                display_value = value[:4] + "****" + value[-4:] if len(value) > 8 else "****"
            else:
                display_value = value or "(未设置)"
            status = "✅" if value else "❌"
            print(f"{status} {key}: {display_value}")

        print("=" * 60)

        missing = cls.validate()
        if missing:
            print(f"⚠️  缺失的必要配置: {', '.join(missing)}")
            print("请通过环境变量设置这些配置项")
        else:
            print("✅ 所有必要配置已设置")
        print("=" * 60)


# 兼容性：导出常用配置项
BASE_TOKEN = Config.BASE_TOKEN
BASE_URL = Config.BASE_URL
TABLE_ERROR_QUESTIONS = Config.TABLE_ERROR_QUESTIONS
TABLE_STUDENT_PROFILES = Config.TABLE_STUDENT_PROFILES
TABLE_KNOWLEDGE_BASE = Config.TABLE_KNOWLEDGE_BASE
TABLE_DIAGNOSIS_RECORDS = Config.TABLE_DIAGNOSIS_RECORDS
BOT_NAME = Config.BOT_NAME
BOT_NICKNAME = Config.BOT_NICKNAME

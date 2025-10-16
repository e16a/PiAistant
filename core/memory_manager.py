import os
from datetime import datetime
import logging

logger = logging.getLogger("MemoryManager")

# 保存目录
SAVE_DIR = "saved_responses"
LAST_RESPONSE_FILE = os.path.join(SAVE_DIR, "last_response.txt")

# 确保保存目录存在
os.makedirs(SAVE_DIR, exist_ok=True)

# 用于存放最近一次AI的回复（在主程序更新）
_last_response_text = ""


def update_last_response(text: str):
    """
    更新内存中的最近一次AI回复。
    应该在 LLM 回复生成后调用。
    """
    global _last_response_text
    _last_response_text = text.strip()
    logger.info("🧩 已更新最近一次AI回复。")


def save_last_response():
    """
    将最近一次AI回复保存为时间戳文件 + 更新 last_response.txt。
    """
    if not _last_response_text:
        logger.warning("⚠️ 当前没有可保存的AI回复。")
        return

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    file_path = os.path.join(SAVE_DIR, f"response_{timestamp}.txt")

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(_last_response_text)

    with open(LAST_RESPONSE_FILE, "w", encoding="utf-8") as f:
        f.write(_last_response_text)

    logger.info(f"✅ 回复内容已保存至: {file_path}")
    return file_path
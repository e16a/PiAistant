import os
import sys
import logging
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from core.config_manager import ConfigManager
from core.network_client import NetworkClient

# 配置日志
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger("MainFlowTest")

def test_main_flow():
    """测试主程序流程"""
    print("🔄 主程序流程测试")
    print("=" * 40)

    config_manager = ConfigManager()
    commands_config = config_manager.get_commands_config()

    # 模拟用户输入
    test_inputs = [
        "音樂播放",
        "停止音乐", 
        "退出",
        "儲存一下",
        "今天天气怎么样"
    ]

    for user_text in test_inputs:
        print(f"\n🎤 模拟用户输入: '{user_text}'")

        # 模拟命令检查流程
        result = simulate_command_checking(user_text, commands_config)
        if result:
            print(f"✅ 命令处理: {result}")
        else:
            print("❌ 未识别为命令，应进入聊天流程")

    return True

def simulate_command_checking(user_text, commands_config):
    """模拟主程序中的命令检查逻辑"""
    user_text_lower = user_text.lower()

    # 检查退出命令
    exit_commands = commands_config.get('exit_commands', [])
    if any(cmd in user_text_lower for cmd in exit_commands):
        return "退出命令"

    # 检查保存命令
    save_commands = commands_config.get('save_commands', [])
    if any(cmd in user_text_lower for cmd in save_commands):
        return "保存命令"

    # 检查音乐播放命令
    music_play_commands = commands_config.get('music_play_commands', [])
    if any(cmd in user_text_lower for cmd in music_play_commands):
        return "音乐播放命令"

    # 检查音乐停止命令
    music_stop_commands = commands_config.get('music_stop_commands', [])
    if any(cmd in user_text_lower for cmd in music_stop_commands):
        return "音乐停止命令"

    return None

if __name__ == "__main__":
    test_main_flow()
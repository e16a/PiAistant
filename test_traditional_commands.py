"""
繁体命令测试脚本
"""

import yaml
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_traditional_commands():
    """测试繁体命令识别"""

    # 加载命令配置
    with open('config/commands.yaml', 'r', encoding='utf-8') as f:
        commands_config = yaml.safe_load(f)

    # 测试用例 - 繁体命令
    test_cases = [
        "play music",
        "播放歌曲", 
        "來點音樂",
        "停止音樂",
        "關閉音樂",
        "退出程式",
        "結束程式",
        "保存一下",
        "存檔"
    ]

    print("🎯 繁体命令识别测试")
    print("=" * 40)

    for test_case in test_cases:
        test_text = test_case.lower()
        matched = False
        command_type = None

        # 检查音乐播放命令
        if any(cmd in test_text for cmd in commands_config.get('music_play_commands', [])):
            matched = True
            command_type = "音乐播放"

        # 检查音乐停止命令
        elif any(cmd in test_text for cmd in commands_config.get('music_stop_commands', [])):
            matched = True
            command_type = "音乐停止"

        # 检查退出命令
        elif any(cmd in test_text for cmd in commands_config.get('exit_commands', [])):
            matched = True
            command_type = "退出"

        # 检查保存命令
        elif any(cmd in test_text for cmd in commands_config.get('save_commands', [])):
            matched = True
            command_type = "保存"

        status = "✅ 匹配" if matched else "❌ 不匹配"
        print(f"{test_case:15} -> {status} {command_type if command_type else ''}")

if __name__ == "__main__":
    test_traditional_commands()
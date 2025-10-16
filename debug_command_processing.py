"""
命令处理调试脚本
用于诊断为什么STT识别正确但指令不执行
"""

import os
import sys
import logging
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from core.config_manager import ConfigManager

# 配置日志
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("CommandDebug")

class CommandDebugger:
    def __init__(self):
        self.config_manager = ConfigManager()
        self.commands_config = self.config_manager.get_commands_config()

        # 加载所有命令
        self.music_play_commands = self.commands_config.get('music_play_commands', [])
        self.music_stop_commands = self.commands_config.get('music_stop_commands', [])
        self.exit_commands = self.commands_config.get('exit_commands', [])
        self.save_commands = self.commands_config.get('save_commands', [])

    def test_command_matching(self, test_text):
        """测试命令匹配"""
        print(f"\n🎯 测试命令匹配: '{test_text}'")
        print("=" * 50)

        test_text_lower = test_text.lower()

        # 测试音乐播放命令
        music_play_matched = any(cmd in test_text_lower for cmd in self.music_play_commands)
        print(f"🎵 音乐播放命令匹配: {music_play_matched}")
        if music_play_matched:
            matched_commands = [cmd for cmd in self.music_play_commands if cmd in test_text_lower]
            print(f"   匹配的命令: {matched_commands}")

        # 测试音乐停止命令
        music_stop_matched = any(cmd in test_text_lower for cmd in self.music_stop_commands)
        print(f"⏹️ 音乐停止命令匹配: {music_stop_matched}")
        if music_stop_matched:
            matched_commands = [cmd for cmd in self.music_stop_commands if cmd in test_text_lower]
            print(f"   匹配的命令: {matched_commands}")

        # 测试退出命令
        exit_matched = any(cmd in test_text_lower for cmd in self.exit_commands)
        print(f"🚪 退出命令匹配: {exit_matched}")
        if exit_matched:
            matched_commands = [cmd for cmd in self.exit_commands if cmd in test_text_lower]
            print(f"   匹配的命令: {matched_commands}")

        # 测试保存命令
        save_matched = any(cmd in test_text_lower for cmd in self.save_commands)
        print(f"💾 保存命令匹配: {save_matched}")
        if save_matched:
            matched_commands = [cmd for cmd in self.save_commands if cmd in test_text_lower]
            print(f"   匹配的命令: {matched_commands}")

        return any([music_play_matched, music_stop_matched, exit_matched, save_matched])

    def show_all_commands(self):
        """显示所有配置的命令"""
        print("\n📋 所有配置的命令")
        print("=" * 40)

        print(f"🎵 音乐播放命令 ({len(self.music_play_commands)}):")
        for cmd in self.music_play_commands:
            print(f"  - '{cmd}'")

        print(f"\n⏹️ 音乐停止命令 ({len(self.music_stop_commands)}):")
        for cmd in self.music_stop_commands:
            print(f"  - '{cmd}'")

        print(f"\n🚪 退出命令 ({len(self.exit_commands)}):")
        for cmd in self.exit_commands:
            print(f"  - '{cmd}'")

        print(f"\n💾 保存命令 ({len(self.save_commands)}):")
        for cmd in self.save_commands:
            print(f"  - '{cmd}'")

    def test_handle_music_command(self, test_text):
        """测试音乐命令处理函数"""
        print(f"\n🔧 测试音乐命令处理: '{test_text}'")
        print("=" * 50)

        # 模拟音乐命令处理逻辑
        from core.network_client import NetworkClient
        from core.audio_player import AudioPlayer

        # 初始化网络客户端和音频播放器
        server_config = self.config_manager.get_server_config()
        network_client = NetworkClient(
            server_config.get('host', '192.168.137.1'),
            server_config.get('port', 8000)
        )
        audio_player = AudioPlayer(self.config_manager)

        # 测试命令处理
        response = self._simulate_music_command_handling(test_text, network_client, audio_player)
        print(f"🤖 命令处理响应: {response}")

        return response

    def _simulate_music_command_handling(self, user_text, network_client, audio_player):
        """模拟音乐命令处理逻辑"""
        user_text_lower = user_text.lower()

        # 音乐播放命令
        if any(cmd in user_text_lower for cmd in self.music_play_commands):
            print("✅ 识别到音乐播放命令")
            return "正在准备播放音乐..."

        # 音乐停止命令
        elif any(cmd in user_text_lower for cmd in self.music_stop_commands):
            print("✅ 识别到音乐停止命令")
            return "音乐已停止"

        return None

def main():
    debugger = CommandDebugger()

    print("🎯 命令处理调试工具")
    print("=" * 50)

    # 1. 显示所有命令
    debugger.show_all_commands()

    # 2. 测试一些示例命令
    test_commands = [
        "播放音乐",
        "放点音乐",
        "停止播放",
        "退出程序",
        "保存一下",
        "随便说点什么"
    ]

    print("\n🧪 命令匹配测试")
    print("=" * 40)

    for cmd in test_commands:
        matched = debugger.test_command_matching(cmd)
        print(f"📊 总体匹配结果: {'✅ 匹配' if matched else '❌ 不匹配'}\n")

    # 3. 用户输入测试
    print("\n🎤 自定义命令测试")
    print("=" * 40)

    while True:
        try:
            user_input = input("\n请输入测试命令 (输入 'quit' 退出): ").strip()
            if user_input.lower() == 'quit':
                break
            if user_input:
                debugger.test_command_matching(user_input)
                debugger.test_handle_music_command(user_input)
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"❌ 测试出错: {e}")

if __name__ == "__main__":
    main()
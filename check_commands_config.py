"""
检查 commands.yaml 配置内容
"""

import yaml
import os

def check_commands_config():
    """检查命令配置文件"""
    config_path = "config/commands.yaml"

    if not os.path.exists(config_path):
        print(f"❌ 配置文件不存在: {config_path}")
        return

    print("📋 检查 commands.yaml 内容")
    print("=" * 50)

    with open(config_path, 'r', encoding='utf-8') as f:
        content = f.read()
        print("文件内容:")
        print(content)

    print("\n🎯 解析的命令配置:")
    print("=" * 50)

    try:
        config = yaml.safe_load(content)

        if 'save_commands' in config:
            save_commands = config['save_commands']
            print(f"💾 保存命令 ({len(save_commands)} 个):")
            for i, cmd in enumerate(save_commands, 1):
                print(f"  {i:2d}. '{cmd}'")
        else:
            print("❌ 配置中没有 save_commands 部分")

    except Exception as e:
        print(f"❌ 解析配置文件失败: {e}")

if __name__ == "__main__":
    check_commands_config()
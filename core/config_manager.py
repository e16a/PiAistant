import os
import yaml
from pathlib import Path
from typing import Dict, Any

class ConfigManager:
    """配置管理器 - 统一管理所有配置文件"""

    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self._commands_config = None
        self._device_config = None

    def load_commands_config(self) -> Dict[str, Any]:
        """加载命令配置"""
        if self._commands_config is None:
            config_path = self.config_dir / "commands.yaml"
            self._commands_config = self._load_yaml(config_path)
        return self._commands_config

    def load_device_config(self) -> Dict[str, Any]:
        """加载设备配置"""
        if self._device_config is None:
            config_path = self.config_dir / "device_config.yaml"
            self._device_config = self._load_yaml(config_path)
        return self._device_config

    def _load_yaml(self, file_path: Path) -> Dict[str, Any]:
        """加载YAML文件"""
        try:
            if file_path.exists():
                with open(file_path, 'r', encoding='utf-8') as f:
                    return yaml.safe_load(f) or {}
            else:
                print(f"⚠️ 配置文件不存在: {file_path}")
                return {}
        except Exception as e:
            print(f"❌ 加载配置文件失败 {file_path}: {e}")
            return {}

    def get_server_config(self) -> Dict[str, Any]:
        """获取服务器配置"""
        device_config = self.load_device_config()
        return device_config.get('server', {})

    def get_commands_config(self) -> Dict[str, Any]:
        """获取命令配置"""
        commands_config = self.load_commands_config()
        return {
            'exit_commands': commands_config.get('exit_commands', []),
            'save_commands': commands_config.get('save_commands', []),
            'music_play_commands': commands_config.get('music_play_commands', []),
            'music_stop_commands': commands_config.get('music_stop_commands', []),
            'timeouts': commands_config.get('timeouts', {})
        }

    def get_audio_config(self) -> Dict[str, Any]:
        """获取音频配置"""
        device_config = self.load_device_config()
        return device_config.get('audio', {})

    def get_deepseek_config(self) -> Dict[str, Any]:
        """获取DeepSeek配置"""
        device_config = self.load_device_config()
        return device_config.get('deepseek', {})
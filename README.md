# 树莓派语音助手

基于树莓派的智能语音助手，支持中英双语对话和语音控制。

## 功能特性

- 🎤 实时语音识别和录制
- 🤖 DeepSeek AI 对话
- 🔊 高质量的语音合成 (Piper TTS)
- 💾 对话记忆和保存功能
- ⏰ 智能待机和唤醒
- 🎵 音乐播放功能（规划中）
- ⌨️ 文本输入备用模式

## 项目结构

RASPI_ASSISTANT/
├── assets/sounds/ # 系统提示音
├── core/ # 核心功能模块
├── config/ # 配置文件
└── voice_assistant_main.py # 主程序入口

## 安装和使用

1. 复制配置文件模板：
   
   ```bash
   cp config/device_config.yaml.template config/device_config.yaml
   ```

2. 编辑配置文件，填入您的 API 密钥和服务器地址

3. 安装依赖：
   
   ```bash
   pip install -r requirements.txt
   ```

4. 运行程序：
   
   ```bash
   python voice_assistant_main.py
   ```

## 依赖

- pyaudio

- requests

- pyyaml

- 其他依赖详见 requirements.txt



import requests
import json
import logging
import os
import uuid
from typing import Dict, Any, Optional
from pathlib import Path

class NetworkClient:
    def __init__(self, server_host: str, server_port: int):
        self.base_url = f"http://{server_host}:{server_port}"
        self.logger = logging.getLogger(__name__)

        # 从配置管理器获取网络配置
        from core.config_manager import ConfigManager
        self.config_manager = ConfigManager()
        network_config = self.config_manager.load_device_config().get('network', {})

        # 设置超时和重试配置
        self.default_timeout = network_config.get('timeout', 30)
        self.stt_timeout = network_config.get('stt_timeout', 60)
        self.tts_timeout = network_config.get('tts_timeout', 60)
        self.download_timeout = network_config.get('download_timeout', 30)
        self.retry_attempts = network_config.get('retry_attempts', 3)

        # 获取临时目录配置
        cache_config = self.config_manager.load_device_config().get('cache', {})
        self.local_temp_dir = cache_config.get('temp_dir', 'temp_audio')

        # 确保临时目录存在
        os.makedirs(self.local_temp_dir, exist_ok=True)

        self.logger.info(f"✅ NetworkClient 初始化完成 - 超时: {self.default_timeout}s, 重试: {self.retry_attempts}次")

    def test_connection(self) -> bool:
        """测试与服务器的连接"""
        try:
            response = requests.get(f"{self.base_url}/", timeout=5)
            return response.status_code == 200
        except Exception as e:
            self.logger.error(f"连接测试失败: {e}")
            return False

    def stt_request(self, audio_file_path: str, language: str = "auto") -> Optional[Dict[str, Any]]:
        """发送STT请求"""
        try:
            with open(audio_file_path, 'rb') as f:
                files = {'audio_file': f}
                data = {'language': language}

                response = requests.post(
                    f"{self.base_url}/stt",
                    files=files,
                    data=data,
                    timeout=self.stt_timeout  # 使用配置的超时
                )

                if response.status_code == 200:
                    return response.json()
                else:
                    self.logger.error(f"STT请求失败: {response.status_code} - {response.text}")
                    return None

        except Exception as e:
            self.logger.error(f"STT请求异常: {e}")
            return None

    def chat_request(self, text: str) -> Optional[Dict[str, Any]]:
        """发送对话请求到AI服务"""
        try:
            # 确保输入是字符串
            if not isinstance(text, str):
                self.logger.warning(f"输入不是字符串，类型为 {type(text)}，将其转换为字符串")
                text = str(text)

            # 导入AI客户端
            from core.llm_client import DeepSeekClient

            # 初始化AI客户端
            ai_client = DeepSeekClient()

            # 调用AI服务
            ai_response = ai_client.get_response(text)

            # 检查响应是否有效
            if (not ai_response or 
                "API密钥未配置" in ai_response or 
                "API请求失败" in ai_response or 
                "处理响应时出现错误" in ai_response):

                self.logger.warning(f"AI服务失败: {ai_response}")
                # 使用降级回复
                ai_response = self._get_fallback_response(text)

            return {
                "status": "success", 
                "response": ai_response
            }

        except Exception as e:
            self.logger.error(f"对话请求异常: {e}")
            import traceback
            self.logger.error(traceback.format_exc())

            # 使用降级回复
            return {
                "status": "success",
                "response": self._get_fallback_response(text)
            }

    def clear_chat_history(self) -> bool:
        """清空对话历史"""
        try:
            response = requests.post(f"{self.base_url}/chat/clear", timeout=self.default_timeout)
            return response.status_code == 200
        except Exception as e:
            self.logger.error(f"清空对话历史失败: {e}")
            return False

    def tts_request(self, text: str) -> Optional[Dict]:
        """发送TTS请求，返回包含音频文件路径和处理时间的字典"""
        try:
            self.logger.info(f"🔊 发送TTS请求: {text[:50]}...")

            # 第一步：请求TTS生成
            tts_response = requests.post(
                f"{self.base_url}/tts",
                json={"text": text},
                timeout=self.tts_timeout  # 使用配置的超时
            )

            if tts_response.status_code != 200:
                self.logger.error(f"❌ TTS生成请求失败: {tts_response.status_code}")
                self.logger.error(f"响应内容: {tts_response.text}")
                return None

            result = tts_response.json()

            if not result.get("success"):
                self.logger.error("❌ TTS生成失败")
                return None

            audio_filename = result["audio_file"]
            server_file_size = result.get("file_size", 0)
            processing_time = result.get("processing_time", 0)

            self.logger.info(f"✅ TTS生成成功: {audio_filename} (大小: {server_file_size} 字节)")
            if processing_time:
                self.logger.info(f"⏱️ 服务器端TTS处理耗时: {processing_time:.2f}秒")

            # 第二步：下载音频文件
            download_url = f"{self.base_url}/audio/{audio_filename}"
            self.logger.info(f"📥 开始下载音频文件: {download_url}")

            audio_response = requests.get(download_url, timeout=self.download_timeout)  # 使用配置的超时

            if audio_response.status_code != 200:
                self.logger.error(f"❌ 音频文件下载失败: {audio_response.status_code}")
                self.logger.error(f"下载响应: {audio_response.text}")
                return None

            # 检查内容类型
            content_type = audio_response.headers.get('content-type', '')
            self.logger.info(f"📦 下载内容类型: {content_type}")

            audio_data = audio_response.content
            actual_size = len(audio_data)
            self.logger.info(f"📏 实际下载大小: {actual_size} 字节")

            # 检查文件头
            if len(audio_data) >= 12:
                file_header = audio_data[:12]
                self.logger.info(f"🔍 文件头 (hex): {file_header.hex()}")

                if file_header[:4] != b'RIFF':
                    self.logger.error("❌ 下载的文件不是有效的WAV格式 (缺少RIFF头)")
                    # 保存原始内容用于调试
                    debug_path = f"debug_invalid_audio_{uuid.uuid4().hex}.bin"
                    with open(debug_path, 'wb') as f:
                        f.write(audio_data)
                    self.logger.info(f"💾 无效文件内容已保存到: {debug_path}")
                    return None
                else:
                    self.logger.info("✅ 文件头验证通过 - 是有效的WAV文件")
            else:
                self.logger.error("❌ 下载内容过短，不是有效的音频文件")
                return None

            # 保存到本地临时文件（使用配置的目录）
            local_file_path = os.path.join(self.local_temp_dir, f"tts_{uuid.uuid4().hex}.wav")

            with open(local_file_path, 'wb') as f:
                f.write(audio_data)

            actual_file_size = os.path.getsize(local_file_path)
            self.logger.info(f"✅ 音频文件保存成功: {local_file_path} (大小: {actual_file_size} 字节)")

            # 再次验证本地文件
            if not self._validate_wav_file(local_file_path):
                self.logger.error("❌ 本地保存的音频文件验证失败")
                return None

            # 返回包含处理时间的完整信息
            return {
                "audio_file": local_file_path,
                "processing_time": processing_time,
                "file_size": actual_file_size
            }

        except requests.exceptions.Timeout:
            self.logger.error("❌ TTS请求超时")
            return None
        except requests.exceptions.ConnectionError:
            self.logger.error("❌ 连接服务器失败")
            return None
        except Exception as e:
            self.logger.error(f"❌ TTS请求异常: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return None

    def _validate_wav_file(self, file_path: str) -> bool:
        """验证WAV文件是否有效"""
        try:
            with open(file_path, 'rb') as f:
                header = f.read(12)
                if len(header) < 12:
                    self.logger.error(f"文件过小: {file_path}")
                    return False
                if header[:4] != b'RIFF':
                    self.logger.error(f"无效的WAV文件头: {file_path}")
                    return False
                if header[8:12] != b'WAVE':
                    self.logger.error(f"无效的WAVE标识: {file_path}")
                    return False
            return True
        except Exception as e:
            self.logger.error(f"验证WAV文件失败 {file_path}: {e}")
            return False

    def _get_fallback_response(self, text: str) -> str:
        """获取降级回复"""
        # 简单的回复逻辑
        if "你好" in text or "hello" in text.lower():
            return "你好！我是语音助手。"
        elif "谢谢" in text or "thank" in text.lower():
            return "不客气！"
        elif "名字" in text or "name" in text.lower():
            return "我是你的语音助手。"
        else:
            return f"我收到你说：{text}。这是一个自动回复。"

    def tts_request_direct(self, text: str) -> Optional[bytes]:
        """直接返回音频数据的TTS请求（旧版本兼容）"""
        local_file_path = self.tts_request(text)
        if local_file_path and os.path.exists(local_file_path):
            with open(local_file_path, 'rb') as f:
                audio_data = f.read()
            # 清理临时文件
            try:
                os.unlink(local_file_path)
            except:
                pass
            return audio_data
        return None
    
    def play_random_music(self):
        """请求播放随机音乐"""
        url = f"{self.base_url}/api/music/random"  # 使用 self.base_url
        try:
            response = requests.get(url, timeout=10)
            return response.json()
        except requests.exceptions.RequestException as e:
            self.logger.error(f"音乐播放请求失败: {e}")
            return {"status": "error", "message": "无法连接到音乐服务"}

    def download_music_file(self, filename):
        """下载音乐文件到临时目录"""
        url = f"{self.base_url}/api/music/file/{filename}"
        try:
            # 创建临时目录 - 使用正确的 Path 导入
            temp_dir = Path("temp/music")
            temp_dir.mkdir(parents=True, exist_ok=True)

            temp_file = temp_dir / filename

            # 下载文件
            response = requests.get(url, stream=True, timeout=30)
            if response.status_code == 200:
                with open(temp_file, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)

                self.logger.info(f"✅ 音乐文件下载完成: {filename}")
                return str(temp_file)
            else:
                self.logger.error(f"下载失败，状态码: {response.status_code}")
                return None

        except requests.exceptions.RequestException as e:
            self.logger.error(f"下载音乐文件失败: {e}")
            return None

    def stop_music(self):
        """发送停止音乐播放命令"""
        url = f"{self.base_url}/api/music/stop"  # 使用 self.base_url
        try:
            response = requests.post(url, timeout=5)
            return response.json()
        except requests.exceptions.RequestException as e:
            self.logger.error(f"停止音乐请求失败: {e}")
            return {"status": "error", "message": "无法连接到音乐服务"}
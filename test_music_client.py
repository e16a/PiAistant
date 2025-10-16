"""
音乐功能测试脚本
用于验证从服务器获取和播放音乐的功能
"""

import os
import sys
import requests
import logging
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from core.config_manager import ConfigManager
from core.audio_player import AudioPlayer

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("MusicTest")

class MusicTester:
    def __init__(self):
        self.config_manager = ConfigManager()
        self.audio_player = AudioPlayer(self.config_manager)

        # 获取服务器配置
        server_config = self.config_manager.get_server_config()
        self.server_host = server_config.get('host', '192.168.137.1')
        self.server_port = server_config.get('port', 8000)

        # 创建临时目录
        self.temp_dir = Path("temp/music_test")
        self.temp_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"🎵 音乐测试器初始化完成")
        logger.info(f"📡 服务器地址: {self.server_host}:{self.server_port}")

    def test_server_connection(self):
        """测试服务器连接"""
        try:
            url = f"http://{self.server_host}:{self.server_port}/"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                logger.info("✅ 服务器连接成功")
                return True
            else:
                logger.error(f"❌ 服务器返回错误状态码: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"❌ 服务器连接失败: {e}")
            return False

    def test_music_api(self):
        """测试音乐API端点"""
        try:
            # 测试获取随机音乐
            url = f"http://{self.server_host}:{self.server_port}/api/music/random"
            logger.info(f"🔄 请求随机音乐: {url}")

            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                result = response.json()
                logger.info(f"✅ 随机音乐API响应: {result}")
                return result
            else:
                logger.error(f"❌ 音乐API返回错误: {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"❌ 音乐API测试失败: {e}")
            return None

    def download_music_file(self, filename):
        """下载音乐文件"""
        try:
            # 对文件名进行URL编码，处理特殊字符
            encoded_filename = requests.utils.quote(filename)
            url = f"http://{self.server_host}:{self.server_port}/api/music/file/{encoded_filename}"
            logger.info(f"⬇️ 下载音乐文件: {filename}")
            logger.info(f"🌐 请求URL: {url}")

            temp_file = self.temp_dir / filename

            # 设置更长的超时时间
            response = requests.get(url, stream=True, timeout=60)
            logger.info(f"📡 响应状态码: {response.status_code}")

            if response.status_code == 200:
                total_size = int(response.headers.get('content-length', 0))
                logger.info(f"📦 文件大小: {total_size} 字节")

                downloaded_size = 0
                with open(temp_file, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded_size += len(chunk)
                            if total_size > 0:
                                percent = (downloaded_size / total_size) * 100
                                logger.info(f"📥 下载进度: {percent:.1f}%")

                file_size = temp_file.stat().st_size
                logger.info(f"✅ 文件下载完成: {filename} ({file_size} 字节)")

                # 验证文件完整性
                if total_size > 0 and file_size != total_size:
                    logger.warning(f"⚠️ 文件大小不匹配: 期望 {total_size}, 实际 {file_size}")

                return str(temp_file)
            else:
                # 显示详细的错误信息
                try:
                    error_detail = response.json()
                    logger.error(f"❌ 文件下载失败，状态码: {response.status_code}, 详情: {error_detail}")
                except:
                    logger.error(f"❌ 文件下载失败，状态码: {response.status_code}, 响应: {response.text}")
                return None

        except requests.exceptions.RequestException as e:
            logger.error(f"❌ 文件下载请求异常: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ 文件下载过程中发生异常: {e}")
            import traceback
            logger.error(f"📋 完整堆栈跟踪:\n{traceback.format_exc()}")
            return None

    def test_music_playback(self, file_path):
        """测试音乐播放"""
        try:
            if not os.path.exists(file_path):
                logger.error(f"❌ 文件不存在: {file_path}")
                return False

            logger.info(f"🎵 开始播放测试: {os.path.basename(file_path)}")
            success = self.audio_player.play_file(file_path)

            if success:
                logger.info("✅ 音乐播放测试成功")
            else:
                logger.error("❌ 音乐播放测试失败")

            return success

        except Exception as e:
            logger.error(f"❌ 播放测试异常: {e}")
            return False

    def test_complete_workflow(self):
        """测试完整的工作流程"""
        print("\n" + "="*50)
        print("🎵 开始音乐功能完整测试")
        print("="*50)

        # 1. 测试服务器连接
        if not self.test_server_connection():
            return False

        # 2. 测试音乐API
        music_result = self.test_music_api()
        if not music_result or music_result.get("status") != "success":
            return False

        music_info = music_result.get("music", {})
        music_name = music_info.get("name")

        if not music_name:
            logger.error("❌ 未获取到音乐文件名")
            return False

        # 3. 下载音乐文件
        file_path = self.download_music_file(music_name)
        if not file_path:
            return False

        # 4. 测试播放
        playback_success = self.test_music_playback(file_path)

        # 5. 清理临时文件
        try:
            if os.path.exists(file_path):
                os.unlink(file_path)
                logger.info("🗑️ 临时文件已清理")
        except Exception as e:
            logger.warning(f"⚠️ 文件清理失败: {e}")

        return playback_success

    def test_music_list(self):
        """测试获取音乐列表"""
        try:
            url = f"http://{self.server_host}:{self.server_port}/api/music/list"
            logger.info(f"📋 获取音乐列表: {url}")

            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                result = response.json()
                total_songs = result.get("total_songs", 0)
                songs = result.get("songs", [])

                logger.info(f"✅ 音乐库中有 {total_songs} 首歌曲")
                logger.info("📝 前10首歌曲:")
                for i, song in enumerate(songs[:10]):
                    logger.info(f"  {i+1}. {song.get('name')} ({song.get('size', 0)} 字节)")

                return True
            else:
                logger.error(f"❌ 获取音乐列表失败: {response.status_code}")
                return False

        except Exception as e:
            logger.error(f"❌ 音乐列表测试失败: {e}")
            return False

def main():
    """主测试函数"""
    tester = MusicTester()

    print("\n选择测试模式:")
    print("1. 完整工作流程测试")
    print("2. 仅测试音乐列表")
    print("3. 仅测试服务器连接")

    try:
        choice = input("\n请输入选择 (1-3): ").strip()

        if choice == "1":
            success = tester.test_complete_workflow()
            if success:
                print("\n🎉 完整测试通过！音乐功能正常工作")
            else:
                print("\n💥 完整测试失败，请检查上述错误信息")

        elif choice == "2":
            success = tester.test_music_list()
            if success:
                print("\n✅ 音乐列表测试通过")
            else:
                print("\n❌ 音乐列表测试失败")

        elif choice == "3":
            success = tester.test_server_connection()
            if success:
                print("\n✅ 服务器连接测试通过")
            else:
                print("\n❌ 服务器连接测试失败")

        else:
            print("❌ 无效选择")

    except KeyboardInterrupt:
        print("\n\n👋 用户中断测试")
    except Exception as e:
        print(f"\n💥 测试过程中发生异常: {e}")

    finally:
        # 清理资源
        tester.audio_player.cleanup()
        print("\n🧹 资源清理完成")

if __name__ == "__main__":
    main()
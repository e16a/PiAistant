import os
import sys
import time
import logging
from pathlib import Path
import threading

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from core.universal_recorder import UniversalRecorder
from core.network_client import NetworkClient
from core.audio_player import AudioPlayer
from core.memory_manager import update_last_response, save_last_response
from core.config_manager import ConfigManager

# 初始化配置管理器
config_manager = ConfigManager()

# 从配置文件中加载配置
server_config = config_manager.get_server_config()
commands_config = config_manager.get_commands_config() 
audio_config = config_manager.get_audio_config()

# --- 从配置中获取所有设置 ---
# 全部从配置获取，不设置任何硬编码的默认值
SERVER_HOST = server_config.get('host')
SERVER_PORT = server_config.get('port')
EXIT_COMMANDS = commands_config.get('exit_commands')
SAVE_COMMANDS = commands_config.get('save_commands')
# 超时配置在 commands.yaml 中
SLEEP_WARNING_TIMEOUT_SEC = commands_config.get('timeouts', {}).get('sleep_warning')
STANDBY_TIMEOUT_SEC = commands_config.get('timeouts', {}).get('standby')

# 添加音乐命令配置
MUSIC_PLAY_COMMANDS = commands_config.get('music_play_commands', [])
MUSIC_STOP_COMMANDS = commands_config.get('music_stop_commands', [])

# 配置日志
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("VoiceAssistant")

# 验证必要配置
if not SERVER_HOST:
    logger.error("❌ 服务器主机地址未在配置中设置，请检查 device_config.yaml")
    sys.exit(1)

if not SERVER_PORT:
    logger.error("❌ 服务器端口未在配置中设置，请检查 device_config.yaml")
    sys.exit(1)

if not SLEEP_WARNING_TIMEOUT_SEC:
    logger.error("❌ 休眠警告超时时间未在配置中设置，请检查 commands.yaml 中的 timeouts.sleep_warning")
    sys.exit(1)

if not STANDBY_TIMEOUT_SEC:
    logger.error("❌ 待机超时时间未在配置中设置，请检查 commands.yaml 中的 timeouts.standby")
    sys.exit(1)

if not EXIT_COMMANDS:
    logger.warning("⚠️  退出命令列表为空，请检查 commands.yaml 中的 exit_commands")

if not SAVE_COMMANDS:
    logger.warning("⚠️  保存命令列表为空，请检查 commands.yaml 中的 save_commands")

# --- Global Component Instances ---
recorder = UniversalRecorder()
network_client = NetworkClient(SERVER_HOST, SERVER_PORT)
audio_player = AudioPlayer(config_manager)

music_playing = False
music_playing_lock = threading.Lock()

def print_config_summary():
    """打印配置摘要"""
    logger.info("📋 配置摘要:")
    logger.info(f"  服务器: {SERVER_HOST}:{SERVER_PORT}")
    logger.info(f"  退出命令: {EXIT_COMMANDS}")
    logger.info(f"  保存命令: {SAVE_COMMANDS}")
    logger.info(f"  超时设置: 警告{SLEEP_WARNING_TIMEOUT_SEC}秒, 待机{STANDBY_TIMEOUT_SEC}秒")
    logger.info(f"  音频采样率: {audio_config.get('sample_rate')}Hz")
    logger.info(f"  音频声道数: {audio_config.get('channels')}")

def set_music_playing(status):
    """设置音乐播放状态"""
    global music_playing
    with music_playing_lock:
        music_playing = status

def is_music_playing():
    """检查是否正在播放音乐"""
    global music_playing
    with music_playing_lock:
        return music_playing

def handle_music_playback():
    """处理音乐播放流程"""
    try:
        # 1. 获取随机音乐信息
        logger.info("🔄 获取随机音乐信息...")
        music_result = network_client.play_random_music()

        logger.info(f"🎵 音乐API响应: {music_result}")  # 添加调试

        if music_result.get("status") != "success":
            return f"获取音乐失败: {music_result.get('message', '未知错误')}"

        music_info = music_result.get("music", {})
        music_name = music_info.get("name", "未知歌曲")
        logger.info(f"🎵 获取到音乐: {music_name}")  # 添加调试

        # 2. 下载音乐文件
        logger.info(f"⬇️ 下载音乐文件: {music_name}")
        local_file_path = network_client.download_music_file(music_name)

        logger.info(f"📁 本地文件路径: {local_file_path}")  # 添加调试

        if not local_file_path:
            return "下载音乐文件失败"

        # 检查文件是否存在和大小
        if os.path.exists(local_file_path):
            file_size = os.path.getsize(local_file_path)
            logger.info(f"📊 文件大小: {file_size} 字节")
        else:
            logger.error("❌ 下载的文件不存在")
            return "下载的文件不存在"

        # 3. 播放音乐
        logger.info(f"🎵 开始播放: {music_name}")
        playback_success = audio_player.play_music_file(local_file_path)

        logger.info(f"🔊 播放结果: {playback_success}")  # 添加调试

        if playback_success:
            return f"正在播放: {music_name}"
        else:
            return f"播放音乐失败: {music_name}"

    except Exception as e:
        logger.error(f"音乐播放流程异常: {e}")
        import traceback
        logger.error(traceback.format_exc())  # 打印完整堆栈跟踪
        return f"音乐播放出错: {str(e)}"

def handle_music_command(user_text: str) -> dict | None:
    """    分析文本，如果是音乐命令，则返回一个包含指令和参数的字典。    返回格式: {'action': 'play'/'stop', 'response_text': '...'}    """
    user_text_lower = user_text.lower()

    # 检查播放命令
    if any(cmd in user_text_lower for cmd in MUSIC_PLAY_COMMANDS):
        if audio_player.is_music_playing():
            return {'action': 'none', 'response_text': "音乐已在播放中。"}
        logger.info("🎵 检测到播放音乐指令")
        return {'action': 'play', 'response_text': "好的，正在为你播放音乐。"}

    # 检查停止命令
    if any(cmd in user_text_lower for cmd in MUSIC_STOP_COMMANDS):
        logger.info("⏹️ 检测到停止音乐指令")
        if not audio_player.is_music_playing():
            return {'action': 'none', 'response_text': "当前没有音乐在播放。"}
        return {'action': 'stop', 'response_text': "音乐已停止。"}

    return None # 不是音乐命令

def music_playback_worker():
    """    This function runs in a separate thread.    It handles the entire music playback process and guarantees that the    music_playing flag is reset upon completion or error.    """
    try:
        # This is the long, blocking operation that plays the music
        handle_music_playback()
    except Exception as e:
        logger.error(f"An error occurred in the music playback thread: {e}", exc_info=True)
    finally:
        # THIS IS THE CRUCIAL FIX:
        # This block will ALWAYS run when the thread is about to exit,
        # either because the music finished playing or an error occurred.
        logger.info("🎵 Music playback has finished. Resetting state.")
        set_music_playing(False)

def main_loop():
    """语音助手的主对话循环，实现了清晰的状态机。"""
    print("\n" + "="*50)
    logger.info("🤖 助手已启动，进入持续聆听模式...")
    print("🤖 助手已启动，可以说“你好”来开始对话。")
    print("="*50 + "\n")

    last_activity_time = time.time()
    sleep_warning_played = False

    while True:
        # --- 状态检查：如果音乐正在播放，则进入专用的“只听停止”模式 ---
        if audio_player.is_music_playing():
            print("...音乐播放中，只监听'停止'指令...")
            stop_record_path = recorder.listen_and_record(silence_threshold_sec=1.5, max_listen_time_sec=5)
            if stop_record_path:
                stop_stt = network_client.stt_request(stop_record_path)
                os.unlink(stop_record_path)
                if stop_stt and stop_stt.get("status") == "success":
                    stop_text = stop_stt.get("text", "")
                    if any(cmd in stop_text.lower() for cmd in MUSIC_STOP_COMMANDS):
                        logger.info("⏹️ 在音乐模式下收到停止指令")
                        audio_player.stop_music_playback()
                        audio_player.play_saved_sound()
            time.sleep(1)
            continue

        # --- 如果音乐未播放，则进入正常的对话模式 ---
        audio_player.play_listen_sound()
        recorded_audio_path = recorder.listen_and_record(
            silence_threshold_sec=2.5,
            max_listen_time_sec=SLEEP_WARNING_TIMEOUT_SEC
        )

        if not recorded_audio_path:
            # --- 用户长时间没说话，进入待机检查逻辑 ---
            time_since_last_activity = time.time() - last_activity_time
            if not sleep_warning_played and time_since_last_activity > SLEEP_WARNING_TIMEOUT_SEC:
                logger.info(f"💤 超过 {SLEEP_WARNING_TIMEOUT_SEC}秒 无活动，播放睡眠警告。")
                audio_player.play_sleep_warning_sound()
                sleep_warning_played = True
            elif sleep_warning_played and time_since_last_activity > STANDBY_TIMEOUT_SEC:
                logger.info(f"😴 超过 {STANDBY_TIMEOUT_SEC}秒 无活动，进入待机模式。")
                audio_player.play_standby_sound()
                input("\n...助手已待机，请按回车键唤醒...")
                logger.info("☀️ 助手已唤醒！")
                audio_player.play_startup_sound()
                last_activity_time = time.time()
                sleep_warning_played = False
            continue

        # --- 用户说话了 ---
        last_activity_time = time.time()
        sleep_warning_played = False

        audio_player.play_process_sound()

        stt_result = network_client.stt_request(recorded_audio_path)
        os.unlink(recorded_audio_path)

        if not (stt_result and stt_result.get("status") == "success"):
            continue

        user_text = stt_result.get("text", "").strip()
        logger.info(f"🗣️  用户说: {user_text}")
        if not user_text:
            continue

        # --- 指令优先级处理 ---
        music_command = handle_music_command(user_text)
        if music_command:
            action = music_command['action']
            response_text = music_command['response_text']

            # 播放对指令的口头回应
            tts_result = network_client.tts_request(response_text)
            if tts_result and tts_result.get("audio_file"):
                audio_player.play_file(tts_result["audio_file"])
                os.unlink(tts_result["audio_file"])

            if action == 'play':
                logger.info("🎵 开始处理音乐播放...")
                music_info = network_client.play_random_music()
                if music_info.get("status") == "success":
                    music_name = music_info.get("music", {}).get("name")
                    local_file_path = network_client.download_music_file(music_name)
                    if local_file_path:
                        audio_player.play_music_file(local_file_path)
                        # --- 关键修复 ---
                        # 给予后台线程一点时间来更新状态
                        time.sleep(0.5) 
                        # 强制进入下一次循环，这次循环一定会进入音乐播放的等待模式
                        continue 
                else:
                    logger.error("获取音乐信息失败")

            elif action == 'stop':
                audio_player.stop_music_playback()

            last_activity_time = time.time()
            continue

        # --- If not a music command, check other commands ---
        if any(cmd in user_text.lower() for cmd in EXIT_COMMANDS):
            logger.info("👋 检测到退出指令。")
            audio_player.play_standby_sound()
            break

        if any(cmd in user_text.lower() for cmd in SAVE_COMMANDS):
            logger.info("💾 检测到保存指令。")
            save_last_response()
            audio_player.play_saved_sound()
            last_activity_time = time.time()
            continue

        # --- Normal conversation ---
        chat_result = network_client.chat_request(user_text)
        if chat_result and chat_result.get("status") == "success":
            ai_response = chat_result.get("response", "")
            logger.info(f"🤖 AI 回复: {ai_response}")
            update_last_response(ai_response)

            tts_result = network_client.tts_request(ai_response)
            if tts_result and tts_result.get("audio_file"):
                audio_player.play_file(tts_result["audio_file"])
                os.unlink(tts_result["audio_file"])
                last_activity_time = time.time()
            else: logger.error("❌ TTS 失败。")
        else: logger.error("❌ 聊天请求失败。")

def main():
    
    # 确保临时目录存在
    temp_dirs = ["temp/audio", "temp/music"]
    for temp_dir in temp_dirs:
        Path(temp_dir).mkdir(parents=True, exist_ok=True)
    
    logger.info("--- Voice Assistant Starting Up ---")

    commands_config = config_manager.get_commands_config()
    logger.info("📋 完整命令配置:")
    logger.info(f"  退出命令: {commands_config.get('exit_commands')}")
    logger.info(f"  保存命令: {commands_config.get('save_commands')}")
    logger.info(f"  音乐播放命令: {commands_config.get('music_play_commands')}")
    logger.info(f"  音乐停止命令: {commands_config.get('music_stop_commands')}")
    logger.info(f"  超时设置: {commands_config.get('timeouts')}")
        
    logger.info("🎵 音乐播放命令: %s", MUSIC_PLAY_COMMANDS)
    logger.info("⏹️ 音乐停止命令: %s", MUSIC_STOP_COMMANDS)

    if not MUSIC_PLAY_COMMANDS:
        logger.warning("⚠️ 音乐播放命令列表为空！")
    if not MUSIC_STOP_COMMANDS:
        logger.warning("⚠️ 音乐停止命令列表为空！")


    # 打印配置摘要
    print_config_summary()

    if not network_client.test_connection():
        logger.error("Could not connect to server. Please ensure the PC server is running.")
        return

    audio_player.play_startup_sound()

    try:
        main_loop()
    except KeyboardInterrupt:
        logger.info("\n👋 User interrupted the program.")
    except Exception as e:
        logger.error(f"❌ An unhandled error occurred in the main loop: {e}", exc_info=True)
    finally:
        recorder.cleanup()
        audio_player.cleanup()
        logger.info("--- Voice Assistant Shut Down ---")

if __name__ == "__main__":
    main()
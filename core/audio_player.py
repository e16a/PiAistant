import pyaudio
import wave
import os
import logging
from core.config_manager import ConfigManager
import threading

class AudioPlayer:
    def __init__(self, config_manager: ConfigManager = None):
        self.config_manager = config_manager or ConfigManager()
        self.audio = pyaudio.PyAudio()
        self.logger = logging.getLogger(__name__)

        self.audio_config = self.config_manager.get_audio_config()
        self.sounds_dir = self.audio_config.get('sounds_dir', 'assets/sounds')
        self.prompt_sounds = self.audio_config.get('prompt_sounds', {})
        self.logger.info("音频播放器初始化完成")

        self.music_thread = None
        self.stop_music_event = threading.Event()
        self._is_playing_music = False
        self._lock = threading.Lock()  # 新增一个锁

    def play_file(self, filename: str, is_music: bool = False):
        # ... （此方法保持不变） ...
        if not os.path.exists(filename):
            self.logger.error(f"文件不存在: {filename}")
            return False
        try:
            with wave.open(filename, 'rb') as wf:
                stream = self.audio.open(
                    format=self.audio.get_format_from_width(wf.getsampwidth()),
                    channels=wf.getnchannels(),
                    rate=wf.getframerate(),
                    output=True
                )
                self.logger.info(f"🎵 正在播放: {os.path.basename(filename)}")
                data = wf.readframes(1024)
                while data and not (is_music and self.stop_music_event.is_set()):
                    stream.write(data)
                    data = wf.readframes(1024)
                stream.stop_stream()
                stream.close()
                if is_music and self.stop_music_event.is_set():
                    self.logger.info("⏹️ 音乐播放被指令停止")
                else:
                    self.logger.debug("✅ 播放完成")
                return True
        except Exception as e:
            self.logger.error(f"❌ 播放错误: {e}")
            return False

    def _music_playback_worker(self, filename: str):
        with self._lock:
            self._is_playing_music = True
        self.stop_music_event.clear()

        try:
            self.play_file(filename, is_music=True)
        finally:
            if "temp/music" in filename and os.path.exists(filename):
                try:
                    os.unlink(filename)
                    self.logger.info(f"🗑️ 已清理临时音乐文件: {filename}")
                except Exception as e:
                    self.logger.error(f"清理音乐文件失败: {e}")

            with self._lock:
                self._is_playing_music = False
            self.logger.info(f"⏹️ 音乐播放线程结束: {os.path.basename(filename)}")

    def play_music_file(self, file_path: str) -> bool:
        if self.is_music_playing():
            self.logger.warning("⚠️ 已经有音乐在播放，请先停止。")
            return False

        self.music_thread = threading.Thread(target=self._music_playback_worker, args=(file_path,))
        self.music_thread.daemon = True
        self.music_thread.start()
        return True

    def stop_music_playback(self):
        if self.is_music_playing():
            self.logger.info("⏹️ 正在发送停止音乐信号...")
            self.stop_music_event.set()
            if self.music_thread:
                self.music_thread.join(timeout=1.0)
        else:
            self.logger.info("ℹ️ 当前没有音乐在播放。")

    def is_music_playing(self) -> bool:
        # 始终通过加锁的方法访问状态
        with self._lock:
            return self._is_playing_music and self.music_thread is not None and self.music_thread.is_alive()

    # --- 你现有的、设计得很好的辅助函数保持不变 ---
    def play_prompt_sound(self, sound_type):
        sound_file = self.prompt_sounds.get(sound_type)
        if not sound_file:
            self.logger.warning(f"未知的声音类型: {sound_type}")
            return False
        sound_path = os.path.join(self.sounds_dir, sound_file)
        return self.play_file(sound_path)

    def play_listen_sound(self): return self.play_prompt_sound('listen')
    def play_process_sound(self): return self.play_prompt_sound('process')
    def play_startup_sound(self): return self.play_prompt_sound('startup')
    def play_sleep_warning_sound(self): return self.play_prompt_sound('sleep_warning')
    def play_standby_sound(self): return self.play_prompt_sound('standby')
    def play_saved_sound(self): return self.play_prompt_sound('saved')

    def cleanup(self):
        """清理资源"""
        self.stop_music_playback()
        self.audio.terminate()
        self.logger.info("音频播放器资源已清理")
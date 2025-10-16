import pyaudio
import wave
import time
import os
import webrtcvad

class UniversalRecorder:
    def __init__(self, channels=1, rate=16000, chunk_duration_ms=30):
        self.channels = channels
        self.rate = rate
        self.chunk_duration_ms = chunk_duration_ms
        self.chunk_size = int(rate * chunk_duration_ms / 1000)
        self.format = pyaudio.paInt16
        self.audio = pyaudio.PyAudio()
        self.vad = webrtcvad.Vad(3)
        self.stream = None

    def listen_and_record(self, start_threshold_frames=5, silence_threshold_sec=2.5, max_listen_time_sec=10.0) -> str | None:
        """        Listens for speech and records until a period of silence or until a timeout is reached.        Args:            start_threshold_frames (int): How many consecutive speech frames trigger recording.            silence_threshold_sec (float): How many seconds of silence stop the recording.            max_listen_time_sec (float): Max time to listen without detecting any speech before giving up.        Returns:            A path to the temporary audio file if speech was recorded, otherwise None.        """
        self.stream = self.audio.open(
            format=self.format,
            channels=self.channels,
            rate=self.rate,
            input=True,
            frames_per_buffer=self.chunk_size,
        )

        print("🎤 (VAD) 正在聆听语音...")
        frames = []
        is_recording = False
        speech_frames_count = 0
        silence_start_time = None

        ### NEW: Timeout Logic ###
        listen_start_time = time.time()

        while True:
            ### NEW: Check for listening timeout ###
            if not is_recording and (time.time() - listen_start_time) > max_listen_time_sec:
                print(f"⏳ Listening timed out after {max_listen_time_sec} seconds.")
                self.stream.stop_stream()
                self.stream.close()
                return None # This is CRUCIAL. It unblocks the main loop.

            frame = self.stream.read(self.chunk_size, exception_on_overflow=False)
            is_speech = self.vad.is_speech(frame, self.rate)

            if not is_recording:
                if is_speech:
                    speech_frames_count += 1
                    if speech_frames_count > start_threshold_frames:
                        print("💬 Speech detected, starting recording...")
                        is_recording = True
                        frames.append(frame)
                        silence_start_time = None
                else:
                    speech_frames_count = 0

            else: # Already recording
                frames.append(frame)
                if not is_speech:
                    if silence_start_time is None:
                        silence_start_time = time.time()
                    elif time.time() - silence_start_time > silence_threshold_sec:
                        print(f"🛑 Silence detected for {silence_threshold_sec}s, stopping recording.")
                        break
                else:
                    silence_start_time = None

        self.stream.stop_stream()
        self.stream.close()

        if not frames:
            return None

        temp_path = f"/tmp/vad_record_{int(time.time())}.wav"
        with wave.open(temp_path, "wb") as wf:
            wf.setnchannels(self.channels)
            wf.setsampwidth(self.audio.get_sample_size(self.format))
            wf.setframerate(self.rate)
            wf.writeframes(b"".join(frames))

        print(f"✅ Recording saved to: {temp_path}")
        return temp_path

    def cleanup(self):
        if self.audio:
            self.audio.terminate()
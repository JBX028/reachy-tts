import sys
import os
import time
import wave
import tempfile
from typing import Optional

from openai import APIConnectionError, NotFoundError
from reachy_mini.utils import create_head_pose

from reachy_tts.audio import (
    _get_macos_volume, 
    _set_macos_volume, 
    _try_switch_audio_source, 
    _restore_audio_source, 
    _find_matching_device
)

def _execute_tts_movement(reachy, client, text: str, voice: str, model: str, speaker: Optional[str], volume: Optional[int] = None):
    target_device_name = None
    if speaker:
        target_device_name = _find_matching_device(speaker)
        if not target_device_name:
            print(f"Warning: Could not find a speaker matching '{speaker}'. Falling back to system default.", file=sys.stderr)

    original_device = None
    original_volume = None

    if volume is not None:
        if target_device_name:
            original_device = _try_switch_audio_source(target_device_name)
        
        original_volume = _get_macos_volume()
        target_display = target_device_name if target_device_name else "default system speaker"
        print(f"Temporarily setting volume of '{target_display}' to {volume}% (original: {original_volume}%)...")
        _set_macos_volume(volume)

    try:
        neutral_head_pose = create_head_pose(0, 0, 0, 0, 0, 0, degrees=True)
        
        print("Zeroing position...")
        reachy.goto_target(head=neutral_head_pose, antennas=[0.0, 0.0], duration=1.0, body_yaw=0.0)
        time.sleep(1.0)

        print(f"Generating TTS (model: {model}, voice: {voice})...")
        try:
            audio_response = client.audio.speech.create(
                model=model,
                voice=voice,
                input=text,
                response_format="pcm"
            )
        except APIConnectionError as exc:
            print(
                f"Error: Could not connect to TTS backend ({client.base_url}). "
                "If using --offline, ensure Ollama is running (`ollama serve`).",
                file=sys.stderr,
            )
            raise exc
        except NotFoundError as exc:
            print(
                f"Error: TTS model '{model}' or endpoint was not found. "
                f"If using Ollama, pull the model first (`ollama pull {model}`).",
                file=sys.stderr,
            )
            raise exc

        pcm_bytes = b"".join([chunk for chunk in audio_response.iter_bytes(chunk_size=4096)])
        
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            temp_wav_path = f.name
            
        with wave.open(temp_wav_path, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2) # 16-bit
            wav_file.setframerate(24000) # OpenAI TTS-1 PCM streams natively at 24kHz
            wav_file.writeframes(pcm_bytes)
            
        # Calculate duration of the audio
        duration = len(pcm_bytes) / 48000.0

        print(f"Speaking: '{text.strip()}'")
        
        reachy.enable_wobbling()
        reachy.media.play_sound(temp_wav_path)
        time.sleep(duration + 0.5)
        reachy.disable_wobbling()

        print("Returning to neutral...")
        reachy.goto_target(head=neutral_head_pose, antennas=[0.0, 0.0], duration=1.0, body_yaw=0.0)
    finally:
        # Cleanup WAV file
        try:
            if 'temp_wav_path' in locals() and os.path.exists(temp_wav_path):
                os.remove(temp_wav_path)
        except Exception:
            pass

        if original_volume is not None:
            print(f"Restoring volume to {original_volume}%...")
            _set_macos_volume(original_volume)
        if original_device is not None:
            _restore_audio_source(original_device)

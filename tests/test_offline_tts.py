import os
import sys
import wave
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from reachy_tts import cli, core, server


class TestOfflineCLIDefaults(unittest.TestCase):
    def test_resolve_defaults_online(self):
        model, voice = cli.resolve_tts_defaults(offline=False, model=None, voice=None)
        self.assertEqual(model, "tts-1")
        self.assertEqual(voice, "alloy")

    def test_resolve_defaults_offline(self):
        model, voice = cli.resolve_tts_defaults(offline=True, model=None, voice=None)
        self.assertEqual(model, "phonon")
        self.assertEqual(voice, "default")

    def test_resolve_custom_model_and_voice_offline(self):
        model, voice = cli.resolve_tts_defaults(offline=True, model="phonon:fr", voice="claire")
        self.assertEqual(model, "phonon:fr")
        self.assertEqual(voice, "claire")

    @patch("reachy_tts.cli._execute_tts_movement")
    @patch("reachy_tts.cli.ReachyMini")
    @patch("reachy_tts.cli.OpenAI")
    def test_cli_offline_skips_api_key_and_uses_ollama(self, mock_openai, mock_reachy_cls, mock_exec):
        mock_reachy = MagicMock()
        mock_reachy_cls.return_value = mock_reachy
        mock_client = MagicMock()
        mock_openai.return_value = mock_client

        argv = [
            "reachy-tts",
            "Bonjour Reachy",
            "--offline",
            "--model",
            "phonon",
            "--voice",
            "claire",
            "--ollama-url",
            "http://127.0.0.1:11434/v1",
        ]
        with patch.dict(os.environ, {}, clear=True), patch.object(sys, "argv", argv):
            cli.main()

        mock_openai.assert_called_once_with(base_url="http://127.0.0.1:11434/v1", api_key="ollama")
        mock_exec.assert_called_once_with(
            mock_reachy, mock_client, "Bonjour Reachy", "claire", "phonon", "Reachy Mini Audio", None
        )


class TestCoreTTSMovement(unittest.TestCase):
    @patch("reachy_tts.core.time.sleep")
    @patch("reachy_tts.core._find_matching_device", return_value=None)
    def test_execute_tts_movement_passes_model_voice_and_writes_wav(self, _mock_dev, _mock_sleep):
        mock_reachy = MagicMock()
        captured_wav_params = {}

        def fake_play_sound(path):
            with wave.open(path, "rb") as wf:
                captured_wav_params["channels"] = wf.getnchannels()
                captured_wav_params["sampwidth"] = wf.getsampwidth()
                captured_wav_params["framerate"] = wf.getframerate()
                captured_wav_params["frames"] = wf.readframes(wf.getnframes())

        mock_reachy.media.play_sound.side_effect = fake_play_sound

        pcm_sample = b"\x00\x01" * 240
        mock_audio_resp = MagicMock()
        mock_audio_resp.iter_bytes.return_value = [pcm_sample]
        mock_client = MagicMock()
        mock_client.audio.speech.create.return_value = mock_audio_resp

        core._execute_tts_movement(
            mock_reachy, mock_client, "Test local", voice="Zoey", model="phonon", speaker=None, volume=None
        )

        mock_client.audio.speech.create.assert_called_once_with(
            model="phonon",
            voice="Zoey",
            input="Test local",
            response_format="pcm",
        )
        self.assertEqual(captured_wav_params["channels"], 1)
        self.assertEqual(captured_wav_params["sampwidth"], 2)
        self.assertEqual(captured_wav_params["framerate"], 24000)
        self.assertEqual(captured_wav_params["frames"], pcm_sample)


class TestServerOfflineMode(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.app)
        server._GLOBAL_REACHY = MagicMock()
        server._GLOBAL_OPENAI = MagicMock()
        server._GLOBAL_SPEAKER = ""
        server._GLOBAL_DEFAULT_MODEL = "phonon"
        server._GLOBAL_DEFAULT_VOICE = "default"
        server._GLOBAL_OFFLINE = True
        server._UI_ENABLED = True

    @patch("reachy_tts.server._execute_tts_movement")
    def test_tts_endpoint_uses_offline_defaults(self, mock_exec):
        resp = self.client.post("/tts", json={"text": "Salut"})
        self.assertEqual(resp.status_code, 200)
        mock_exec.assert_called_once_with(
            server._GLOBAL_REACHY,
            server._GLOBAL_OPENAI,
            "Salut",
            "default",
            "phonon",
            "Reachy Mini Audio",
            None,
        )

    @patch("reachy_tts.server._execute_tts_movement")
    def test_tts_endpoint_allows_model_and_voice_override(self, mock_exec):
        resp = self.client.post("/tts", json={"text": "Salut", "model": "phonon:fr", "voice": "claire"})
        self.assertEqual(resp.status_code, 200)
        mock_exec.assert_called_once_with(
            server._GLOBAL_REACHY,
            server._GLOBAL_OPENAI,
            "Salut",
            "claire",
            "phonon:fr",
            "Reachy Mini Audio",
            None,
        )

    def test_ui_contains_offline_config(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn('"defaultModel": "phonon"', resp.text)
        self.assertIn('"defaultVoice": "default"', resp.text)
        self.assertIn('"offline": true', resp.text)


if __name__ == "__main__":
    unittest.main()

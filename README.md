# Reachy Mini TTS

**Reachy Mini TTS** (`reachy-tts`) is a standalone command-line interface tool designed to make the Reachy Mini robot organically talk. By integrating with the OpenAI Text-to-Speech (TTS) API and offline support via Ollama, this tool generates high-quality voices and uses the SDK's built-in audio-reactive head wobbling features to mimic natural head sways that synchronize directly with the speech.

By default, the script will output audio to the `Reachy Mini Audio` microphone array/speaker, but will gracefully fall back to the system default if it is disconnected or unavailable. 

> **⚠️ Note:** This script has been developed and tested **only on macOS**. Implementation and system dependencies (such as portaudio or ALSA) might differ significantly on other operating systems (like Linux or Windows).

## ✨ Features
- **Native Head Movement:** Leverages Reachy Mini's native audio-reactive head wobbling SDK feature for synchronous sways during speech.
- **OpenAI & Offline Ollama Integration:** Select natively between OpenAI models (`tts-1`) and local [Ollama speech models](https://ollama.com/blog/speech-models) (`phonon`, etc.) with configurable `--model` and `--voice` parameters.
- **Smart Speaker Routing:** Native targeting for Reachy's built-in reSpeaker or fallback speakers.
- **HTTP Webhook Mode:** Run the tool as a persistent FastAPI server, allowing integrations via POST requests instead of single CLI executions.
- **Interactive Web UI:** A premium, glassmorphic web interface to trigger TTS manually with live status updates.
- **Standalone Global CLI:** Can be symlinked as a native global utility that uses an encapsulated virtual environment.

---

## 🛠️ Prerequisites & Installation
For macOS system-level speaker routing and switching, the tool optionally relies on `SwitchAudioSource` to target specific output devices (like the built-in reSpeaker) without affecting your default system audio settings.

### 1. Install System Dependencies (macOS example)
To use custom speaker targeting and volume control features, install `SwitchAudioSource`:
```bash
brew install switchaudio-osx
```

### 2. Set Up the Environment
Clone the repository and prepare the isolated virtual environment:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### 3. Make the Script Executable
Make sure the main script is executable:
```bash
chmod +x reachy-tts
```

When you install with `pip install -e .`, the `reachy-tts` command is automatically registered in your virtual environment's `bin` folder. You can then symlink it globally:
```bash
sudo ln -s /absolute/path/to/reachy-experiments/reachy-tts/.venv/bin/reachy-tts /usr/local/bin/reachy-tts
```

---

## 🚀 Usage 

You can run `reachy-tts` from the command line. You must have an active OpenAI API key either provided as an argument or available globally as an environment variable (`OPENAI_API_KEY`).

```bash
# Basic usage (defaults to voice: alloy, model: tts-1)
reachy-tts "Bonjour, je suis Reachy et je bouge ma tête!"

# Passing an explicit API Key
reachy-tts "Testing, 1 2 3." --api-key sk-proj-xxxxx

# Using a different OpenAI voice
reachy-tts "It's alive!" --voice fable

# Overriding the target output speaker
reachy-tts "Testing on my headset." --speaker "AirPods"

# Temporarily forcing volume to 100%
reachy-tts "Attention please!" --volume 100

# Piping output
echo "Bonjour Reachy" | reachy-tts --voice fable
```

### 🔌 Offline Mode (Ollama Speech Models)
You can run `reachy-tts` completely offline using [Ollama's local speech models](https://ollama.com/blog/speech-models) (no `OPENAI_API_KEY` required):

```bash
# 1. Pull a speech model in Ollama
ollama pull phonon

# 2. Run Reachy TTS in offline mode (defaults to model: phonon, voice: default)
reachy-tts "Hello from local Ollama!" --offline

# 3. Specify a custom Ollama model and voice
reachy-tts "Bonjour, je parle en local !" --offline --model phonon --voice claire

# 4. Use a custom Ollama server URL
reachy-tts "Hello!" --offline --ollama-url http://192.168.1.50:11434/v1
```

### 🌐 Running as an HTTP Webhook Server
If you want to plug `reachy-tts` into broader automation logic, you can start it as a persistent server:
```bash
reachy-tts --http --port 8000 --ui
```
This boots a FastAPI server listening on `http://0.0.0.0:8000` and exposes a premium web-based control panel at the root URL (`/`). You can then trigger the exact same text-to-speech functionality by using the UI or sending a standard POST request:
```bash
curl -X POST http://localhost:8000/tts \
     -H "Content-Type: application/json" \
     -d '{"text": "Hello world over HTTP!", "voice": "echo", "volume": 90}'
```

### CLI Arguments Summary
| Argument | Description | Default |
|----------|-------------|---------|
| `text`   | **(Required)** The text you want Reachy to say. | N/A |
| `--offline` | Use local Ollama speech models instead of OpenAI (no API key required). | `False` |
| `--ollama-url` | Ollama OpenAI-compatible base URL (falls back to `OLLAMA_BASE_URL`). | `http://localhost:11434/v1` |
| `--voice`| The TTS voice to use (OpenAI: `alloy`, `echo`, etc. / Ollama: `default`, `Zoey`, `claire`, etc.). | `alloy` (OpenAI) / `default` (Ollama) |
| `--model`| The TTS model to generate audio with (`tts-1`, `phonon`, etc.). | `tts-1` (OpenAI) / `phonon` (Ollama) |
| `--speaker`| The targeted name of the physical audio output device. | `Reachy Mini Audio` |
| `--api-key`| Your OpenAI API string. Will fall back to the `OPENAI_API_KEY` environment variable (ignored in `--offline` mode). | N/A |
| `--http` | Launches a persistent FastAPI webhook server listening for TTS requests. | N/A |
| `--port` | Defines the specific port for the FastAPI server. | `8000` |
| `--ui`   | Exposes a clean and modern web UI for manual TTS triggering when in HTTP mode. | N/A |
| `--volume`| Temporary system volume (0-100). Restored automatically after speech. | N/A |
 
---
 
## ❓ Troubleshooting

### "Could not connect to the Reachy Mini daemon"
This tool requires the Reachy Mini daemon to be running in the background to handle motor communications. Ensure you have started the daemon before running `reachy-tts`.

## ⚙️ How it Works
1. **TTS Generation:** The text string is sent to the OpenAI API, which generates high-quality speech.
2. **WAV Packaging:** The raw PCM bytes are packaged into a temporary WAV file using Python's standard library.
3. **SDK Head Wobbling:** The Reachy Mini SDK's native head wobbler is enabled via `reachy.enable_wobbling()`.
4. **Audio Playback & Sync:** The WAV file is played through Reachy Mini's audio system using `reachy.media.play_sound(temp_wav)`. The SDK's underlying system sways Reachy's head in sync with the audio.

## 🏗️ Architecture
The project is structured as follows:

- `reachy-tts`: The lightweight executable proxy that runs the CLI application.
- `reachy_tts/audio.py`: Native macOS audio routing and matching (`SwitchAudioSource`, `osascript`).
- `reachy_tts/server.py`: FastAPI API Server, UI Template, and request schemas.
- `reachy_tts/core.py`: The core engine generating OpenAI speech, converting it to WAV, and running the native Reachy Mini SDK wobbling sequence.
- `reachy_tts/cli.py`: Isolated command-line options and execution parsing.

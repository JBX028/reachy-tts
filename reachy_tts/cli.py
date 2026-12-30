import os
import sys
import argparse
from typing import Optional, Tuple
from openai import OpenAI
from reachy_mini import ReachyMini
from reachy_mini.utils import create_head_pose
import uvicorn

from reachy_tts.core import _execute_tts_movement
from reachy_tts.server import app
import reachy_tts.server as server_module

DEFAULT_OLLAMA_URL = "http://localhost:11434/v1"

def resolve_input_text(arg_text: Optional[str]) -> Optional[str]:
    """Return positional text if provided, otherwise read from stdin when piped."""
    if arg_text is not None and arg_text.strip():
        return arg_text.strip()

    if not sys.stdin.isatty():
        piped_text = sys.stdin.read().strip()
        if piped_text:
            return piped_text

    return None

def resolve_tts_defaults(offline: bool, model: Optional[str], voice: Optional[str]) -> Tuple[str, str]:
    """Resolve effective model and voice based on whether offline Ollama mode is enabled."""
    resolved_model = model or ("phonon" if offline else "tts-1")
    resolved_voice = voice or ("default" if offline else "alloy")
    return resolved_model, resolved_voice


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Reachy TTS CLI Tool")
    parser.add_argument("text", type=str, nargs="?", help="Text for Reachy to say (ignored if --http is used)")
    parser.add_argument("--offline", action="store_true", help="Use local Ollama speech models instead of OpenAI")
    parser.add_argument(
        "--ollama-url",
        type=str,
        default=None,
        help=f"Ollama OpenAI-compatible base URL (fallback to OLLAMA_BASE_URL env var or {DEFAULT_OLLAMA_URL})",
    )
    parser.add_argument(
        "--voice",
        type=str,
        default=None,
        help="TTS voice (default: 'alloy' for OpenAI, 'default' for Ollama)",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="TTS model (default: 'tts-1' for OpenAI, 'phonon' for Ollama)",
    )
    parser.add_argument("--api-key", type=str, help="OpenAI API Key (fallback to OPENAI_API_KEY env var)")
    parser.add_argument("--speaker", type=str, default="Reachy Mini Audio", help="Target speaker name (default: Reachy Mini Audio)")
    parser.add_argument("--http", action="store_true", help="Start an HTTP server instead of running directly")
    parser.add_argument("--port", type=int, default=8000, help="Port for the HTTP server (default: 8000)")
    parser.add_argument("--ui", action="store_true", help="Expose a simple web UI in HTTP mode (at '/')")
    parser.add_argument("--volume", type=int, help="Temporary system volume (0-100). Restored after speech.")
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    model, voice = resolve_tts_defaults(args.offline, args.model, args.voice)

    if args.offline:
        ollama_url = args.ollama_url or os.environ.get("OLLAMA_BASE_URL") or DEFAULT_OLLAMA_URL
        client = OpenAI(base_url=ollama_url, api_key="ollama")
    else:
        api_key = args.api_key or os.environ.get("OPENAI_API_KEY")
        if not api_key:
            print("Error: OpenAI API key must be provided via --api-key argument or OPENAI_API_KEY environment variable.", file=sys.stderr)
            sys.exit(1)
        client = OpenAI(api_key=api_key)

    try:
        reachy = ReachyMini(media_backend="default")
        neutral_head_pose = create_head_pose(0, 0, 0, 0, 0, 0, degrees=True)
        reachy.goto_target(head=neutral_head_pose, antennas=[0.0, 0.0], duration=0.5, body_yaw=0.0)
    except ConnectionError:
        print("\n❌ Error: Could not connect to the Reachy Mini daemon.", file=sys.stderr)
        print("Please ensure the daemon is running in the background and try again.\n", file=sys.stderr)
        sys.exit(1)

    if args.http:
        server_module._GLOBAL_REACHY = reachy
        server_module._GLOBAL_OPENAI = client
        server_module._GLOBAL_SPEAKER = args.speaker
        server_module._UI_ENABLED = args.ui
        server_module._GLOBAL_DEFAULT_MODEL = model
        server_module._GLOBAL_DEFAULT_VOICE = voice
        server_module._GLOBAL_OFFLINE = args.offline
        mode_label = "Offline (Ollama)" if args.offline else "OpenAI"
        print(f"Starting FastAPI server on port {args.port} [{mode_label}, model={model}, voice={voice}]...")
        if args.ui:
            print(f"UI exposed at http://localhost:{args.port}/")
        uvicorn.run(app, host="0.0.0.0", port=args.port)
    else:
        text = resolve_input_text(args.text)
        if not text:
            print("Error: 'text' positional argument is required unless running in --http mode.", file=sys.stderr)
            sys.exit(1)
        _execute_tts_movement(reachy, client, text, voice, model, args.speaker, args.volume)

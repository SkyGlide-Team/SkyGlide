"""One-command launcher for the local Track D voice client."""
import getpass
import os

from track_d.live_app_server import main


if __name__ == "__main__":
    if not os.environ.get("GEMINI_API_KEY"):
        key = getpass.getpass("Gemini API key (hidden): ").strip()
        if not key:
            raise SystemExit("No key entered; session was not started.")
        os.environ["GEMINI_API_KEY"] = key
    main()

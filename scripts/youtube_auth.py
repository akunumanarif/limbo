import os
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow


SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def main() -> None:
    client_secret = Path(os.getenv("YOUTUBE_CLIENT_SECRETS_FILE", "./secrets/youtube_client_secret.json"))
    token_file = Path(os.getenv("YOUTUBE_TOKEN_FILE", "./secrets/youtube_token.json"))
    if not client_secret.exists():
        raise SystemExit(f"Client secret file not found: {client_secret}")
    token_file.parent.mkdir(parents=True, exist_ok=True)
    flow = InstalledAppFlow.from_client_secrets_file(str(client_secret), SCOPES)
    credentials = flow.run_local_server(host="127.0.0.1", port=0, prompt="consent")
    token_file.write_text(credentials.to_json(), encoding="utf-8")
    print(f"YouTube token saved to {token_file}")


if __name__ == "__main__":
    main()

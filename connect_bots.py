import json
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


SITE = "https://kartoshka2281337.pythonanywhere.com"
NAMES = ("links", "voice", "echo", "keyboard", "api")


def main():
    tokens = Path(__file__).with_name("bot_tokens.txt").read_text().split()
    if len(tokens) != len(NAMES) or len(set(tokens)) != len(NAMES):
        raise SystemExit("В bot_tokens.txt должны быть пять разных токенов.")
    for name, token in zip(NAMES, tokens):
        data = {"url": f"{SITE}/bot/{name}", "allowed_updates": ["message"],
                "secret_token": sha256(token.encode()).hexdigest()}
        request = Request(f"https://api.telegram.org/bot{token}/setWebhook",
                          data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=15) as response:
                result = json.load(response)
        except HTTPError as error:
            raise SystemExit(f"{name}: Telegram вернул HTTP {error.code}.")
        except (URLError, TimeoutError):
            raise SystemExit(f"{name}: компьютер не смог подключиться к api.telegram.org.")
        if not result.get("ok"):
            raise SystemExit(f"{name}: Telegram отклонил регистрацию.")
        print(f"{name} — подключён")


if __name__ == "__main__":
    main()

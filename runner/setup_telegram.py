"""Run locally after deploying the Worker. Reads secrets from hidden prompts."""
import argparse, getpass, os
from urllib.parse import urlsplit
import requests

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("worker_url",help="HTTPS Worker base URL")
    parser.add_argument("--replace-existing",action="store_true",help="Explicitly replace a different configured webhook")
    args=parser.parse_args()
    parsed=urlsplit(args.worker_url)
    if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("","/"):
        raise SystemExit("Supply only the HTTPS Worker origin.")
    token=os.getenv("TELEGRAM_BOT_TOKEN") or getpass.getpass("Telegram bot token: ")
    secret=os.getenv("TELEGRAM_WEBHOOK_SECRET") or getpass.getpass("Same webhook secret as Worker: ")
    if not token or not secret:raise SystemExit("Missing secret.")
    def call(method,data=None):
        try:
            response=requests.post("https://api.telegram.org/bot"+token+"/"+method,json=data,timeout=20)
            result=response.json()
            if not response.ok or not result.get("ok"):raise ValueError()
            return result["result"]
        except Exception:raise SystemExit("Telegram request failed; verify credentials and network.") from None
    url=args.worker_url.rstrip("/")+"/telegram"
    old=call("getWebhookInfo").get("url")
    if old and old!=url and not args.replace_existing:raise SystemExit("Bot already has a different webhook. Check it before using --replace-existing.")
    call("setWebhook",{"url":url,"secret_token":secret,"allowed_updates":["message","callback_query"],"drop_pending_updates":False})
    info=call("getWebhookInfo")
    if info.get("url")!=url or not {"message","callback_query"}.issubset(info.get("allowed_updates") or []):raise SystemExit("Webhook could not be verified.")
    print("Webhook registered for messages and buttons. Send /start to the bot from the configured private account.")
if __name__=="__main__":main()

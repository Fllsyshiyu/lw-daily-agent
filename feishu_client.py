from config import FEISHU_WEBHOOK, HTTP_TIMEOUT, HTTP_RETRIES
from kanban_client import request_with_retry


def is_placeholder_webhook(value):
      if not value:
          return True
      lower = value.lower()
      return (
          "你的真实hook" in value
          or "你的机器人hook" in value
          or ("your" in lower and "hook" in lower)
      )


def send_to_feishu(session, text):
      if is_placeholder_webhook(FEISHU_WEBHOOK):
          raise RuntimeError("FEISHU_WEBHOOK 未配置真实值")

      resp = request_with_retry(
          session=session,
          method="POST",
          url=FEISHU_WEBHOOK,
          retries=HTTP_RETRIES,
          json={
              "msg_type": "text",
              "content": {
                  "text": text
              }
          },
          timeout=(10, HTTP_TIMEOUT),
      )
      resp.raise_for_status()

      data = resp.json()
      if data.get("code", 0) != 0:
          raise RuntimeError(f"飞书发送失败：{data}")
      return data
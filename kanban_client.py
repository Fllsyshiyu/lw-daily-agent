import time
import requests

from config import (
      KANBAN_URL,
      KANBAN_PASSWORD,
      KANBAN_LOGIN_PATH,
      KANBAN_COLLECTORS_PATH,
      KANBAN_BATCH_STATUS_PATH,
      HTTP_TIMEOUT,
      HTTP_RETRIES,
      RETRY_SLEEP,
      USER_AGENT,
  )


def build_session():
      session = requests.Session()
      session.trust_env = False
      session.headers.update({
          "User-Agent": USER_AGENT
      })
      return session


def request_with_retry(session, method, url, retries, **kwargs):
      last_error = None
      for attempt in range(1, retries + 2):
          try:
              return session.request(method=method, url=url, **kwargs)
          except requests.exceptions.RequestException as exc:
              last_error = exc
              print(f"   第 {attempt} 次请求失败：{exc}")
              if attempt < retries + 1:
                  time.sleep(RETRY_SLEEP)
      raise last_error


def login_kanban(session):
      if not KANBAN_PASSWORD:
          print("   未配置 KANBAN_PASSWORD，跳过登录。")
          return

      resp = request_with_retry(
          session=session,
          method="POST",
          url=KANBAN_URL + KANBAN_LOGIN_PATH,
          retries=HTTP_RETRIES,
          data={"password": KANBAN_PASSWORD},
          timeout=(10, HTTP_TIMEOUT),
          allow_redirects=False,
      )

      if resp.status_code not in (200, 302, 303):
          raise RuntimeError(f"登录失败，status={resp.status_code}")

      if resp.status_code == 200 and ("密码错误" in resp.text or "请重试" in resp.text):
          raise RuntimeError("看板密码错误")

      print("   登录成功。")


def get_collectors_data(session, day_str):
      resp = request_with_retry(
          session=session,
          method="GET",
          url=KANBAN_URL + KANBAN_COLLECTORS_PATH,
          retries=HTTP_RETRIES,
          params={"date": day_str},
          timeout=(10, HTTP_TIMEOUT),
      )
      resp.raise_for_status()

      try:
          data = resp.json()
      except Exception:
          raise RuntimeError(f"看板返回不是 JSON，前 300 字符：{resp.text[:300]}")

      if isinstance(data, dict) and data.get("error") == "unauthorized":
          raise RuntimeError("看板鉴权失败，请检查 KANBAN_PASSWORD")

      if "vendors" not in data:
          raise RuntimeError(f"看板返回结构异常：{str(data)[:500]}")

      return data


def get_batch_status_data(session, batch_date, vendor=None):
      params = {"date": batch_date}
      if vendor:
          params["vendor"] = vendor

      resp = request_with_retry(
          session=session,
          method="GET",
          url=KANBAN_URL + KANBAN_BATCH_STATUS_PATH,
          retries=HTTP_RETRIES,
          params=params,
          timeout=(10, HTTP_TIMEOUT),
      )
      resp.raise_for_status()

      try:
          data = resp.json()
      except Exception:
          raise RuntimeError(f"batch-status 返回不是 JSON，前 300 字符：{resp.text[:300]}")

      if isinstance(data, dict) and data.get("error") == "unauthorized":
          raise RuntimeError("batch-status 鉴权失败，请检查 KANBAN_PASSWORD")

      required_fields = ["batch_date", "total_collect_h", "qc_decided_h", "qc_passed_h"]
      missing = [field for field in required_fields if field not in data]
      if missing:
          raise RuntimeError(f"batch-status 返回缺少字段：{missing}，实际返回：{str(data)[:500]}")

      return data
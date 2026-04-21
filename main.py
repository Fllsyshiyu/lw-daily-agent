#!/usr/bin/env python3
import os
import json
import time
import warnings
import argparse
from datetime import date, timedelta
from pathlib import Path

import requests

try:
      from dotenv import load_dotenv
except ImportError:
      def load_dotenv(*args, **kwargs):
          return False

try:
      import ollama
except ImportError:
      ollama = None


  # 尽量绕开系统代理；如果 Clash 开了 TUN/全局接管，系统路由仍可能影响访问
os.environ["HTTP_PROXY"] = ""
os.environ["HTTPS_PROXY"] = ""
os.environ["http_proxy"] = ""
os.environ["https_proxy"] = ""
os.environ["ALL_PROXY"] = ""
os.environ["all_proxy"] = ""
os.environ["NO_PROXY"] = "localhost,127.0.0.1"
os.environ["no_proxy"] = "localhost,127.0.0.1"

warnings.filterwarnings("ignore")

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

KANBAN_URL = os.getenv("KANBAN_URL", "http://139.224.244.183:8000").rstrip("/")
KANBAN_PASSWORD = os.getenv("KANBAN_PASSWORD", "").strip()
KANBAN_LOGIN_PATH = os.getenv("KANBAN_LOGIN_PATH", "/login").strip()
KANBAN_COLLECTORS_PATH = os.getenv("KANBAN_COLLECTORS_PATH", "/api/collectors").strip()

FEISHU_WEBHOOK = os.getenv("FEISHU_WEBHOOK", "").strip()

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").strip()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "hermes3").strip()

HTTP_TIMEOUT = int(os.getenv("HTTP_TIMEOUT", "180"))
TOP_VENDOR_COUNT = int(os.getenv("TOP_VENDOR_COUNT", "5"))
HTTP_RETRIES = int(os.getenv("HTTP_RETRIES", "2"))
RETRY_SLEEP = float(os.getenv("RETRY_SLEEP", "2"))


def build_session():
      session = requests.Session()
      session.trust_env = False
      session.headers.update({
          "User-Agent": "lw-daily-agent/1.0"
      })
      return session


def is_placeholder_webhook(value):
      if not value:
          return True
      lower = value.lower()
      return (
          "你的真实hook" in value
          or "你的机器人hook" in value
          or ("your" in lower and "hook" in lower)
      )


def request_with_retry(session, method, url, retries, **kwargs):
      last_error = None
      for attempt in range(1, retries + 2):
          try:
              return session.request(method=method, url=url, **kwargs)
          except requests.exceptions.RequestException as exc:
              last_error = exc
              print("   第 %s 次请求失败：%s" % (attempt, exc))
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
          raise RuntimeError("登录失败，status=%s" % resp.status_code)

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
          raise RuntimeError("看板返回不是 JSON，前 300 字符：%s" % resp.text[:300])

      if isinstance(data, dict) and data.get("error") == "unauthorized":
          raise RuntimeError("看板鉴权失败，请检查 KANBAN_PASSWORD")

      if "vendors" not in data:
          raise RuntimeError("看板返回结构异常：%s" % json.dumps(data, ensure_ascii=False)[:500])

      return data


def load_sample_data(sample_file):
      path = Path(sample_file)
      if not path.exists():
          raise RuntimeError("sample 文件不存在：%s" % path)
      with open(path, "r", encoding="utf-8") as f:
          return json.load(f)


def build_summary(today_data, yesterday_data, top_n):
      vendors_today = sorted(
          today_data.get("vendors", []),
          key=lambda item: float(item.get("total_collect_h", 0) or 0),
          reverse=True,
      )

      top_vendors = []
      for vendor in vendors_today[:top_n]:
          top_vendors.append({
              "vendor": vendor.get("vendor", ""),
              "people": int(vendor.get("count", 0) or 0),
              "collect_h": round(float(vendor.get("total_collect_h", 0) or 0), 2),
              "qc_h": round(float(vendor.get("total_qc_h", 0) or 0), 2),
              "qc_rate": round(float(vendor.get("qc_rate", 0) or 0), 1),
          })

      summary = {
          "date": today_data.get("date"),
          "total_persons": int(today_data.get("total_persons", 0) or 0),
          "senior_persons": int(today_data.get("senior_persons", 0) or 0),
          "junior_persons": int(today_data.get("junior_persons", 0) or 0),
          "total_vendors": int(today_data.get("total_vendors", 0) or 0),
          "total_collect_h": round(float(today_data.get("total_collect_h", 0) or 0), 2),
          "total_qc_h": round(float(today_data.get("total_qc_h", 0) or 0), 2),
          "overall_qc_rate": round(float(today_data.get("overall_qc_rate", 0) or 0), 1),
          "top_vendors": top_vendors,
      }

      if yesterday_data:
          yesterday_total_collect_h = round(float(yesterday_data.get("total_collect_h", 0) or 0), 2)
          yesterday_total_persons = int(yesterday_data.get("total_persons", 0) or 0)

          summary["yesterday_total_collect_h"] = yesterday_total_collect_h
          summary["yesterday_total_persons"] = yesterday_total_persons
          summary["delta_collect_h_vs_yesterday"] = round(
              summary["total_collect_h"] - yesterday_total_collect_h, 2
          )
          summary["delta_persons_vs_yesterday"] = summary["total_persons"] - yesterday_total_persons

      return summary


def build_fallback_message(summary):
      lines = [
          "【每日采集通报｜%s】" % summary["date"],
          "今日总采集时长：%sh" % summary["total_collect_h"],
          "今日总采集人数：%s人" % summary["total_persons"],
          "今日质检通过时长：%sh，整体通过率：%s%%" % (
              summary["total_qc_h"],
              summary["overall_qc_rate"],
          ),
      ]

      if "delta_collect_h_vs_yesterday" in summary:
          delta_h = summary["delta_collect_h_vs_yesterday"]
          delta_p = summary["delta_persons_vs_yesterday"]
          lines.append(
              "较昨日采集时长：%sh，人数：%s人" % (
                  ("+" + str(delta_h)) if delta_h >= 0 else str(delta_h),
                  ("+" + str(delta_p)) if delta_p >= 0 else str(delta_p),
              )
          )

      lines.append("供应商 Top：")
      for idx, vendor in enumerate(summary["top_vendors"][:3], start=1):
          lines.append(
              "%s. %s %sh / %s人 / QC %s%%" % (
                  idx,
                  vendor["vendor"],
                  vendor["collect_h"],
                  vendor["people"],
                  vendor["qc_rate"],
              )
          )

      return "\n".join(lines)


def generate_message_with_ollama(summary):
      if ollama is None:
          raise RuntimeError("未安装 ollama Python 包")

      client = ollama.Client(host=OLLAMA_HOST)

      system_prompt = (
          "你是运营日报助手。"
          "你只能基于给定 JSON 写飞书群通知，不允许补充不存在的信息。"
          "要求：简短、清晰、像人工日报；输出纯文本；不要表格；不要编造趋势。"
      )

      user_prompt = (
          "请把下面这份“每日采集统计”整理成一条适合发飞书群的通报。\n\n"
          "要求：\n"
          "1. 必须保留关键数字\n"
          "2. 必须包含日期、总采集时长、总采集人数、整体质检通过率\n"
          "3. 必须点出 Top 3 供应商\n"
          "4. 如果有昨日对比，就自然带一句\n"
          "5. 控制在 8 行以内\n"
          "6. 输出纯文本，不要 Markdown 表格\n\n"
          "统计 JSON：\n%s" % json.dumps(summary, ensure_ascii=False, indent=2)
      )

      response = client.chat(
          model=OLLAMA_MODEL,
          messages=[
              {"role": "system", "content": system_prompt},
              {"role": "user", "content": user_prompt},
          ],
          options={"temperature": 0.2},
      )

      content = response["message"]["content"].strip()
      if not content:
          raise RuntimeError("Ollama 返回空内容")
      return content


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
          raise RuntimeError("飞书发送失败：%s" % data)
      return data


def main():
      parser = argparse.ArgumentParser()
      parser.add_argument("--date", default=str(date.today()), help="统计日期，格式 YYYY-MM-DD")
      parser.add_argument("--dry-run", action="store_true", help="只打印，不发群")
      parser.add_argument("--skip-llm", action="store_true", help="跳过 Ollama，直接用模板文案")
      parser.add_argument("--no-yesterday", action="store_true", help="不拉昨日数据")
      parser.add_argument("--top-n", type=int, default=TOP_VENDOR_COUNT, help="供应商榜单数量")
      parser.add_argument("--sample-file", default="", help="使用本地 sample json 替代线上接口")
      parser.add_argument("--fallback-sample", default="", help="真实接口失败时回退使用的本地 sample json 文件")
      args = parser.parse_args()

      target_day = date.fromisoformat(args.date)
      yesterday = target_day - timedelta(days=1)

      session = build_session()

      today_data = None
      yesterday_data = None
      data_source = ""

      if args.sample_file:
          print("1. 使用本地 sample 数据: %s" % args.sample_file)
          today_data = load_sample_data(args.sample_file)
          yesterday_data = None
          data_source = "sample"
          print("2. 已跳过看板登录和线上接口")
      else:
          print("1. 登录看板: %s" % KANBAN_URL)
          try:
              login_kanban(session)

              print("2. 拉取 %s 数据" % target_day.isoformat())
              today_data = get_collectors_data(session, target_day.isoformat())
              data_source = "kanban"

              if not args.no_yesterday:
                  print("3. 拉取 %s 数据" % yesterday.isoformat())
                  try:
                      yesterday_data = get_collectors_data(session, yesterday.isoformat())
                  except Exception as exc:
                      print("   昨日数据拉取失败，跳过昨日对比：%s" % exc)
              else:
                  print("3. 已跳过昨日数据")

          except Exception as exc:
              print("   真实看板数据获取失败：%s" % exc)

              if args.fallback_sample:
                  print("   回退到本地 sample 数据: %s" % args.fallback_sample)
                  today_data = load_sample_data(args.fallback_sample)
                  yesterday_data = None
                  data_source = "fallback-sample"
              else:
                  raise

      print("4. 当前数据来源: %s" % data_source)
      print("5. 生成结构化摘要")
      summary = build_summary(today_data, yesterday_data, args.top_n)

      if data_source == "fallback-sample":
          summary["date"] = "%s（回退数据）" % summary["date"]
      elif data_source == "sample":
          summary["date"] = "%s（测试数据）" % summary["date"]

      print("6. 生成群消息")
      if args.skip_llm:
          message = build_fallback_message(summary)
      else:
          try:
              message = generate_message_with_ollama(summary)
          except Exception as exc:
              print("   Ollama 生成失败，回退模板文案：%s" % exc)
              message = build_fallback_message(summary)

      print("\n========== 群消息预览 ==========")
      print(message)
      print("================================\n")

      if args.dry_run:
          print("dry-run 模式，不发送到群。")
          return

      print("7. 发送到飞书群")
      send_to_feishu(session, message)
      print("发送成功。")


if __name__ == "__main__":
      main()

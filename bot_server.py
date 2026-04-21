from flask import Flask, request, jsonify
from datetime import date

from kanban_client import build_session, login_kanban, get_collectors_data
from summary import build_summary
from formatter import (
      build_fallback_message,
      format_batch_status_reply,
      format_vendor_daily_reply,
  )
from tools import (
      get_mock_batch_status_data,
      get_real_batch_status_data,
      build_batch_status_from_data,
      get_vendor_daily_summary_from_raw,
  )
from intent import parse_intent
from main import load_sample_data

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False
try:
      app.json.ensure_ascii = False
except Exception:
      pass


def handle_report(parsed, sample_file="", use_real_batch_status=False):
      target_day = parsed["date"]
      session = build_session()

      if sample_file:
          raw_data = load_sample_data(sample_file)
          summary = build_summary(raw_data, None, 5)
          summary["date"] = f"{summary['date']}（测试数据）"
          reply = build_fallback_message(summary)
          return reply

      login_kanban(session)
      today_data = get_collectors_data(session, target_day)
      summary = build_summary(today_data, None, 5)
      reply = build_fallback_message(summary)
      return reply


def handle_vendor_daily(parsed, sample_file=""):
      vendor = parsed["vendor"]
      if not vendor:
          return "请明确供应商名称，例如：聚航昨天采了多少？"

      target_day = parsed["date"]
      session = build_session()

      if sample_file:
          raw_data = load_sample_data(sample_file)
      else:
          login_kanban(session)
          raw_data = get_collectors_data(session, target_day)

      result = get_vendor_daily_summary_from_raw(raw_data, vendor)
      if not result:
          return f"未找到供应商：{vendor}"

      return format_vendor_daily_reply(result)


def handle_batch_status(parsed, use_real_batch_status=False):
      target_day = parsed["date"]
      vendor = parsed["vendor"]
      session = build_session()

      if use_real_batch_status:
          try:
              login_kanban(session)
              raw_data = get_real_batch_status_data(
                  session=session,
                  batch_date=target_day,
                  vendor=vendor,
              )
          except Exception:
              raw_data = get_mock_batch_status_data(
                  batch_date=target_day,
                  vendor=vendor,
              )
      else:
          raw_data = get_mock_batch_status_data(
              batch_date=target_day,
              vendor=vendor,
          )

      batch_status = build_batch_status_from_data(raw_data)
      return format_batch_status_reply(batch_status)


def build_reply_from_text(text, sample_file="", use_real_batch_status=False):
      parsed = parse_intent(text)
      intent = parsed["intent"]

      if intent == "report":
          reply = handle_report(parsed, sample_file=sample_file)
      elif intent == "vendor-daily":
          reply = handle_vendor_daily(parsed, sample_file=sample_file)
      elif intent == "batch-status":
          reply = handle_batch_status(parsed, use_real_batch_status=use_real_batch_status)
      else:
          reply = "暂时没理解你的问题。你可以试试问：今天采了多少？聚航昨天采了多少？4月4日这批能不能结算？"

      return parsed, reply


@app.route("/health", methods=["GET"])
def health():
      return jsonify({"ok": True, "date": str(date.today())})


@app.route("/chat", methods=["POST"])
def chat():
      body = request.get_json(silent=True) or {}
      text = (body.get("text") or "").strip()
      sample_file = (body.get("sample_file") or "").strip()
      use_real_batch_status = bool(body.get("use_real_batch_status"))

      if not text:
          return jsonify({"error": "missing text"}), 400

      parsed, reply = build_reply_from_text(
          text=text,
          sample_file=sample_file,
          use_real_batch_status=use_real_batch_status,
      )

      return jsonify({
          "intent": parsed["intent"],
          "date": parsed["date"],
          "vendor": parsed["vendor"],
          "reply": reply,
      })


if __name__ == "__main__":
      print("bot server running at http://127.0.0.1:5001")
      app.run(host="127.0.0.1", port=5001, debug=True)
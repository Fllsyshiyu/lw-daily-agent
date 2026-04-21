import re
from datetime import date, timedelta


KNOWN_VENDORS = [
      "聚航",
      "梵科云",
      "嘉创",
      "山西BY",
      "慧用工",
  ]


def normalize_text(text):
      if not text:
          return ""
      return text.strip().replace("：", ":").replace("，", ",").replace("？", "?").replace("（", "(").replace("）", ")")


def detect_vendor(text):
      for vendor in KNOWN_VENDORS:
          if vendor in text:
              return vendor
      return None


def parse_date_from_text(text, today=None):
      if today is None:
          today = date.today()

      text = normalize_text(text)

      if "今天" in text:
          return today.isoformat()

      if "昨天" in text:
          return (today - timedelta(days=1)).isoformat()

      if "前天" in text:
          return (today - timedelta(days=2)).isoformat()

      # 直接匹配 YYYY-MM-DD / YYYY/MM/DD / YYYY.MM.DD
      m = re.search(r"(\d{4})[-/\.](\d{1,2})[-/\.](\d{1,2})", text)
      if m:
          y, mth, d = m.groups()
          return date(int(y), int(mth), int(d)).isoformat()

      # 匹配 “4月4日”
      m = re.search(r"(\d{1,2})月(\d{1,2})日", text)
      if m:
          mth, d = m.groups()
          return date(today.year, int(mth), int(d)).isoformat()

      # 匹配 “4月4号”
      m = re.search(r"(\d{1,2})月(\d{1,2})号", text)
      if m:
          mth, d = m.groups()
          return date(today.year, int(mth), int(d)).isoformat()

      return today.isoformat()


def is_batch_status_query(text):
      keywords = [
          "能不能结算",
          "可不可以结算",
          "是否可结算",
          "结算状态",
          "质检进度",
          "批次",
          "合格率",
          "为什么不能结算",
      ]
      return any(k in text for k in keywords)


def is_vendor_daily_query(text):
      if not detect_vendor(text):
          return False

      keywords = [
          "采了多少",
          "采集量",
          "采集时长",
          "多少小时",
          "多少h",
          "多少H",
      ]
      return any(k in text for k in keywords)


def is_report_query(text):
      keywords = [
          "今天采了多少",
          "昨天采了多少",
          "总采集量",
          "今日采集量",
          "昨日采集量",
          "今天总采集量",
          "昨天总采集量",
      ]
      return any(k in text for k in keywords)


def detect_intent(text):
      text = normalize_text(text)

      if is_batch_status_query(text):
          return "batch-status"

      if is_vendor_daily_query(text):
          return "vendor-daily"

      if is_report_query(text):
          return "report"

      return "unknown"


def parse_intent(text, today=None):
      normalized = normalize_text(text)
      intent = detect_intent(normalized)
      vendor = detect_vendor(normalized)
      target_date = parse_date_from_text(normalized, today=today)

      return {
          "intent": intent,
          "date": target_date,
          "vendor": vendor,
          "raw_text": text,
          "normalized_text": normalized,
      }


if __name__ == "__main__":
      examples = [
          "今天采了多少？",
          "昨天总采集量是多少？",
          "聚航昨天采了多少？",
          "梵科云4月4日采了多少小时？",
          "4月4日这批能不能结算？",
          "聚航4月4日这批能不能结算？",
          "为什么不能结算？",
      ]

      for text in examples:
          print("=" * 50)
          print(text)
          print(parse_intent(text))
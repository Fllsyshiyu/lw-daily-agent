from datetime import date as dt_date

from models import BatchStatus
from rules import (
      calc_qc_progress,
      calc_qc_pass_rate,
      judge_settlement_status,
      decide_focus_metric,
      build_focus_explanation,
      build_supervision_advice,
  )
from kanban_client import get_batch_status_data


def get_mock_batch_status_data(batch_date, vendor=None):
      return {
          "batch_date": batch_date,
          "vendor": vendor,
          "total_collect_h": 42.7,
          "qc_decided_h": 30.2,
          "qc_passed_h": 24.8,
      }


def get_real_batch_status_data(session, batch_date, vendor=None):
      return get_batch_status_data(
          session=session,
          batch_date=batch_date,
          vendor=vendor,
      )


def build_batch_status_from_data(data):
      batch_date = data["batch_date"]
      vendor = data.get("vendor")
      total_collect_h = float(data.get("total_collect_h", 0) or 0)
      qc_decided_h = float(data.get("qc_decided_h", 0) or 0)
      qc_passed_h = float(data.get("qc_passed_h", 0) or 0)

      qc_progress = calc_qc_progress(total_collect_h, qc_decided_h)
      qc_pass_rate = calc_qc_pass_rate(qc_decided_h, qc_passed_h)

      settlement_ready, settlement_status = judge_settlement_status(qc_progress)

      target_date = dt_date.fromisoformat(batch_date)
      today = dt_date.today()
      focus_metric = decide_focus_metric(target_date, today)
      explanation = build_focus_explanation(target_date, today)
      advice = build_supervision_advice(
          focus_metric=focus_metric,
          settlement_status=settlement_status,
          qc_pass_rate_pct=round(qc_pass_rate * 100, 1),
      )

      return BatchStatus(
          batch_date=batch_date,
          vendor=vendor,
          total_collect_h=round(total_collect_h, 2),
          qc_decided_h=round(qc_decided_h, 2),
          qc_passed_h=round(qc_passed_h, 2),
          qc_progress=qc_progress,
          qc_pass_rate=qc_pass_rate,
          settlement_ready=settlement_ready,
          settlement_status=settlement_status,
          focus_metric=focus_metric,
          explanation=explanation,
          advice=advice,
      )


def get_vendor_daily_summary_from_raw(raw_daily_data, vendor_name):
      for item in raw_daily_data.get("vendors", []):
          if item.get("vendor") == vendor_name:
              return {
                  "date": raw_daily_data.get("date"),
                  "vendor": vendor_name,
                  "total_collect_h": round(float(item.get("total_collect_h", 0) or 0), 2),
                  "total_qc_h": round(float(item.get("total_qc_h", 0) or 0), 2),
                  "qc_rate": round(float(item.get("qc_rate", 0) or 0), 1),
                  "people": int(item.get("count", 0) or 0),
                  "total_persons": int(raw_daily_data.get("total_persons", 0) or 0),
                  "overall_total_collect_h": round(float(raw_daily_data.get("total_collect_h", 0) or 0), 2),
              }
      return None
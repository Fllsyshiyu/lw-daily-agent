from datetime import date

SETTLEMENT_THRESHOLD = 0.95


def calc_qc_progress(total_collect_h, qc_decided_h):
      if total_collect_h <= 0:
          return 0.0
      return round(qc_decided_h / total_collect_h, 4)


def calc_qc_pass_rate(qc_decided_h, qc_passed_h):
      if qc_decided_h <= 0:
          return 0.0
      return round(qc_passed_h / qc_decided_h, 4)


def judge_settlement_status(qc_progress):
      if qc_progress >= SETTLEMENT_THRESHOLD:
          return True, "可结算"
      return False, "质检中，仅供参考"


def decide_focus_metric(target_date, today):
      delta = (today - target_date).days
      if delta <= 2:
          return "采集量"
      if delta <= 4:
          return "质检进度"
      return "最终合格率"


def build_focus_explanation(target_date, today):
      delta = (today - target_date).days
      if delta <= 2:
          return "近1到2天的数据主要看采集量和在线情况，质检结果通常还未完全出齐。"
      if delta <= 4:
          return "当前更适合看质检进度，合格率仍可能继续变化。"
      return "当前应重点看最终合格率和是否达到结算阈值。"


def build_supervision_advice(focus_metric, settlement_status, qc_pass_rate_pct):
      if settlement_status != "可结算":
          return "建议当前优先推进质检出结论，不要把当前通过率直接当作最终结算依据。"

      if focus_metric == "采集量":
          return "建议当前优先盯采集量、活跃人数和在线情况，确保批次先按计划采满。"

      if focus_metric == "质检进度":
          return "建议当前优先看质检推进速度，确认剩余样本尽快完成判定。"

      if qc_pass_rate_pct < 85:
          return "建议优先排查质量问题和采集规范，不建议只通过加量来解决。"

      return "建议继续保持当前节奏，关注采集和质检指标是否稳定。"
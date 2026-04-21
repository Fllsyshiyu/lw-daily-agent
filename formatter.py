import json

from config import OLLAMA_HOST, OLLAMA_MODEL

try:
      import ollama
except ImportError:
      ollama = None


def build_fallback_message(summary):
      lines = [
          f"【采集日报｜{summary['date']}】",
          f"总采集时长：{summary['total_collect_h']}h",
          f"总采集人数：{summary['total_persons']}人",
          f"质检通过时长：{summary['total_qc_h']}h",
          f"整体通过率：{summary['overall_qc_rate']}%",
      ]

      if "delta_collect_h_vs_yesterday" in summary:
          delta_h = summary["delta_collect_h_vs_yesterday"]
          delta_p = summary["delta_persons_vs_yesterday"]

          collect_text = f"+{delta_h}" if delta_h >= 0 else str(delta_h)
          people_text = f"+{delta_p}" if delta_p >= 0 else str(delta_p)
          lines.append(f"较前一日变化：时长 {collect_text}h，人数 {people_text}人")

      top_vendors = summary.get("top_vendors", [])[:3]
      if top_vendors:
          lines.append("供应商 Top：")
          for idx, vendor in enumerate(top_vendors, start=1):
              lines.append(
                  f"{idx}. {vendor['vendor']} {vendor['collect_h']}h / "
                  f"{vendor['people']}人 / QC {vendor['qc_rate']}%"
              )

      lines.append("提示：日报用于同步昨日整体进展，结算相关请结合后续质检结果判断。")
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
          f"统计 JSON：\n{json.dumps(summary, ensure_ascii=False, indent=2)}"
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


def format_batch_status_reply(batch_status):
      qc_progress_pct = round(batch_status.qc_progress * 100, 1)
      qc_pass_rate_pct = round(batch_status.qc_pass_rate * 100, 1)

      lines = [
          f"【批次提醒｜{batch_status.batch_date}】",
          f"结论：{batch_status.settlement_status}",
      ]

      if batch_status.vendor:
          lines.append(f"供应商：{batch_status.vendor}")

      lines.extend([
          f"采集总时长：{batch_status.total_collect_h}h",
          f"已判定时长：{batch_status.qc_decided_h}h",
          f"已通过时长：{batch_status.qc_passed_h}h",
          f"质检进度：{qc_progress_pct}%",
          f"当前合格率：{qc_pass_rate_pct}%",
          f"当前重点：{batch_status.focus_metric}",
          f"说明：{batch_status.explanation}",
          f"建议：{batch_status.advice}",
      ])

      return "\n".join(lines)


def format_vendor_daily_reply(result):
      lines = [
          f"【供应商采集情况｜{result['date']}】",
          f"供应商：{result['vendor']}",
          f"采集总时长：{result['total_collect_h']}h",
          f"质检通过时长：{result['total_qc_h']}h",
          f"当前通过率：{result['qc_rate']}%",
          f"活跃人数：{result['people']}人",
      ]
      return "\n".join(lines)
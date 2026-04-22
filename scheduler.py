from datetime import date, timedelta

from kanban_client import build_session, login_kanban, get_collectors_data
from summary import build_summary
from formatter import (
      build_fallback_message,
      format_batch_status_reply,
  )
from feishu_client import send_to_feishu
from tools import get_mock_batch_status_data, build_batch_status_from_data
from storage import save_raw, save_summary, save_message
from main import load_sample_data


def maybe_send(session, message, dry_run=False, confirm_send=False, tag="task"):
      print(f"[{tag}] 生成的消息如下：")
      print("================================")
      print(message)
      print("================================")

      if dry_run:
          print(f"[{tag}] dry-run 模式，不发送到飞书群。")
          return {
              "sent": False,
              "reason": "dry-run",
          }

      if not confirm_send:
          print(f"[{tag}] 未提供 --confirm-send，为防止误发，本次不发送。")
          return {
              "sent": False,
              "reason": "confirm-send-missing",
          }

      print(f"[{tag}] 开始发送到飞书群")
      try:
          send_to_feishu(session, message)
          print(f"[{tag}] 发送成功")
          return {
              "sent": True,
              "reason": "ok",
          }
      except Exception as exc:
          print(f"[{tag}] 发送失败：{exc}")
          return {
              "sent": False,
              "reason": str(exc),
          }


def load_scheduler_daily_data(target_day, prev_day, sample_file=""):
      session = build_session()

      if sample_file:
          print(f"[scheduler] 使用本地 sample 数据：{sample_file}")
          today_data = load_sample_data(sample_file)
          yesterday_data = None
          data_source = "sample"
          return session, today_data, yesterday_data, data_source

      print("[scheduler] 登录看板")
      login_kanban(session)

      print(f"[scheduler] 拉取目标日期数据：{target_day.isoformat()}")
      today_data = get_collectors_data(session, target_day.isoformat())
      save_raw(f"scheduler_collectors_{target_day.isoformat()}", today_data)

      yesterday_data = None
      try:
          print(f"[scheduler] 拉取环比日期数据：{prev_day.isoformat()}")
          yesterday_data = get_collectors_data(session, prev_day.isoformat())
          save_raw(f"scheduler_collectors_{prev_day.isoformat()}", yesterday_data)
      except Exception as exc:
          print(f"[scheduler] 拉取前一日数据失败，跳过环比：{exc}")

      return session, today_data, yesterday_data, "kanban"


def send_daily_report(dry_run=False, confirm_send=False, sample_file=""):
      target_day = date.today() - timedelta(days=1)
      prev_day = target_day - timedelta(days=1)

      print(f"[daily] 准备发送 {target_day.isoformat()} 日报")

      session, today_data, yesterday_data, data_source = load_scheduler_daily_data(
          target_day=target_day,
          prev_day=prev_day,
          sample_file=sample_file,
      )

      print(f"[daily] 当前数据来源：{data_source}")
      print("[daily] 生成摘要")
      summary = build_summary(today_data, yesterday_data, top_n=5)

      if data_source == "sample":
          summary["date"] = f"{summary['date']}（测试数据）"

      save_summary(f"daily_summary_{target_day.isoformat()}", summary)

      print("[daily] 生成文案")
      message = build_fallback_message(summary)
      save_message(f"daily_message_{target_day.isoformat()}", message)

      result = maybe_send(
          session=session,
          message=message,
          dry_run=dry_run,
          confirm_send=confirm_send,
          tag="daily",
      )

      print(f"[daily] 任务结束，发送状态：{result}")


def send_midday_report(dry_run=False, confirm_send=False, sample_file=""):
      target_day = date.today()

      print(f"[midday] 准备发送 {target_day.isoformat()} 午间播报")

      if sample_file:
          print(f"[midday] 使用本地 sample 数据：{sample_file}")
          session = build_session()
          today_data = load_sample_data(sample_file)
          data_source = "sample"
      else:
          session = build_session()
          print("[midday] 登录看板")
          login_kanban(session)

          print(f"[midday] 拉取今日数据：{target_day.isoformat()}")
          today_data = get_collectors_data(session, target_day.isoformat())
          save_raw(f"midday_collectors_{target_day.isoformat()}", today_data)
          data_source = "kanban"

      print(f"[midday] 当前数据来源：{data_source}")

      top_vendors = sorted(
          today_data.get("vendors", []),
          key=lambda item: float(item.get("total_collect_h", 0) or 0),
          reverse=True,
      )[:3]

      lines = [
          f"【午间采集进度｜{target_day.isoformat()}】",
          f"截至当前采集总时长：{round(float(today_data.get('total_collect_h', 0) or 0), 2)}h",
          f"当前活跃采集人数：{int(today_data.get('total_persons', 0) or 0)}人",
      ]

      if top_vendors:
          lines.append("当前供应商 Top：")
          for idx, vendor in enumerate(top_vendors, start=1):
              lines.append(
                  f"{idx}. {vendor.get('vendor', '')} "
                  f"{round(float(vendor.get('total_collect_h', 0) or 0), 2)}h / "
                  f"{int(vendor.get('count', 0) or 0)}人"
              )

      lines.append("提示：午间阶段优先关注采集量、活跃人数和在线情况，最终结算请以后续质检结果为准。")

      message = "\n".join(lines)
      save_message(f"midday_message_{target_day.isoformat()}", message)

      result = maybe_send(
          session=session,
          message=message,
          dry_run=dry_run,
          confirm_send=confirm_send,
          tag="midday",
      )

      print(f"[midday] 任务结束，发送状态：{result}")


def send_batch_status_reminder(batch_date_str, dry_run=False, confirm_send=False):
      session = build_session()

      print(f"[batch] 准备发送批次提醒：{batch_date_str}")
      raw_data = get_mock_batch_status_data(batch_date=batch_date_str, vendor=None)
      save_raw(f"batch_reminder_{batch_date_str}", raw_data)

      print("[batch] 构造批次状态")
      batch_status = build_batch_status_from_data(raw_data)
      message = format_batch_status_reply(batch_status)
      save_message(f"batch_message_{batch_date_str}", message)

      result = maybe_send(
          session=session,
          message=message,
          dry_run=dry_run,
          confirm_send=confirm_send,
          tag="batch",
      )

      print(f"[batch] 任务结束，发送状态：{result}")


if __name__ == "__main__":
      import argparse

      parser = argparse.ArgumentParser()
      parser.add_argument(
          "--task",
          required=True,
          choices=["daily-report", "midday-report", "batch-reminder"],
          help="要执行的播报任务",
      )
      parser.add_argument("--date", default="", help="batch-reminder 时可传批次日期 YYYY-MM-DD")
      parser.add_argument("--dry-run", action="store_true", help="只打印和落盘，不发飞书群")
      parser.add_argument("--sample-file", default="", help="使用本地 sample 数据调试，不访问真实看板")
      parser.add_argument("--confirm-send", action="store_true", help="确认真实发送到飞书群")
      args = parser.parse_args()

      if args.task == "daily-report":
          send_daily_report(
              dry_run=args.dry_run,
              confirm_send=args.confirm_send,
              sample_file=args.sample_file,
          )
      elif args.task == "midday-report":
          send_midday_report(
              dry_run=args.dry_run,
              confirm_send=args.confirm_send,
              sample_file=args.sample_file,
          )
      elif args.task == "batch-reminder":
          if not args.date:
              raise RuntimeError("batch-reminder 任务必须传 --date")
          send_batch_status_reminder(
              args.date,
              dry_run=args.dry_run,
              confirm_send=args.confirm_send,
          )
#!/usr/bin/env python3
import argparse
import json
import warnings
from datetime import date, timedelta
from pathlib import Path

from config import TOP_VENDOR_COUNT
from kanban_client import build_session, login_kanban, get_collectors_data
from summary import build_summary
from formatter import (
      build_fallback_message,
      generate_message_with_ollama,
      format_batch_status_reply,
      format_vendor_daily_reply,
  )
from feishu_client import send_to_feishu
from storage import save_raw, save_summary, save_message
from tools import (
      get_mock_batch_status_data,
      get_real_batch_status_data,
      build_batch_status_from_data,
      get_vendor_daily_summary_from_raw,
  )

warnings.filterwarnings("ignore")


def load_sample_data(sample_file):
      path = Path(sample_file)
      if not path.exists():
          raise RuntimeError(f"sample 文件不存在：{path}")
      with open(path, "r", encoding="utf-8") as f:
          return json.load(f)


def load_daily_data(args, session, target_day):
      today_data = None
      yesterday_data = None
      data_source = ""

      if args.sample_file:
          print(f"1. 使用本地 sample 数据: {args.sample_file}")
          today_data = load_sample_data(args.sample_file)
          data_source = "sample"
          print("2. 已跳过看板登录和线上接口")
          return today_data, yesterday_data, data_source

      print("1. 登录看板")
      try:
          login_kanban(session)

          print(f"2. 拉取 {target_day.isoformat()} 数据")
          today_data = get_collectors_data(session, target_day.isoformat())
          save_raw(f"collectors_{target_day.isoformat()}", today_data)
          data_source = "kanban"

          if not args.no_yesterday:
              yesterday = target_day - timedelta(days=1)
              print(f"3. 拉取 {yesterday.isoformat()} 数据")
              try:
                  yesterday_data = get_collectors_data(session, yesterday.isoformat())
                  save_raw(f"collectors_{yesterday.isoformat()}", yesterday_data)
              except Exception as exc:
                  print(f"   昨日数据拉取失败，跳过昨日对比：{exc}")
          else:
              print("3. 已跳过昨日数据")

      except Exception as exc:
          print(f"   真实看板数据获取失败：{exc}")
          if args.fallback_sample:
              print(f"   回退到本地 sample 数据: {args.fallback_sample}")
              today_data = load_sample_data(args.fallback_sample)
              data_source = "fallback-sample"
          else:
              raise

      return today_data, yesterday_data, data_source


def run_report_mode(args):
      target_day = date.fromisoformat(args.date)
      session = build_session()

      today_data, yesterday_data, data_source = load_daily_data(args, session, target_day)

      print(f"4. 当前数据来源: {data_source}")
      print("5. 生成结构化摘要")
      summary = build_summary(today_data, yesterday_data, args.top_n)
      save_summary(f"summary_{target_day.isoformat()}", summary)

      if data_source == "fallback-sample":
          summary["date"] = f"{summary['date']}（回退数据）"
      elif data_source == "sample":
          summary["date"] = f"{summary['date']}（测试数据）"

      print("6. 生成群消息")
      if args.skip_llm:
          message = build_fallback_message(summary)
      else:
          try:
              message = generate_message_with_ollama(summary)
          except Exception as exc:
              print(f"   Ollama 生成失败，回退模板文案：{exc}")
              message = build_fallback_message(summary)

      save_message(f"message_report_{target_day.isoformat()}", message)

      print("\n========== 群消息预览 ==========")
      print(message)
      print("================================\n")

      if args.dry_run:
          print("dry-run 模式，不发送到群。")
          return

      print("7. 发送到飞书群")
      send_to_feishu(session, message)
      print("发送成功。")


def run_batch_status_mode(args):
      print("1. 进入 batch-status 模式")
      session = build_session()

      if args.use_real_batch_status:
          print("2. 尝试使用真实 batch-status 接口")
          try:
              login_kanban(session)
              print("3. 拉取真实 batch-status 数据")
              raw_data = get_real_batch_status_data(
                  session=session,
                  batch_date=args.date,
                  vendor=args.vendor or None,
              )
              data_source = "kanban"
          except Exception as exc:
              print(f"   真实 batch-status 获取失败，自动回退 mock 数据：{exc}")
              raw_data = get_mock_batch_status_data(
                  batch_date=args.date,
                  vendor=args.vendor or None,
              )
              data_source = "mock-fallback"
      else:
          print("2. 默认使用 mock 数据构造批次状态（当前后端未提供该接口时推荐）")
          raw_data = get_mock_batch_status_data(
              batch_date=args.date,
              vendor=args.vendor or None,
          )
          data_source = "mock"

      save_raw(f"batch_status_{args.date}", raw_data)
      print(f"4. 当前数据来源: {data_source}")

      batch_status = build_batch_status_from_data(raw_data)
      message = format_batch_status_reply(batch_status)
      save_message(f"message_batch_status_{args.date}", message)

      print("\n========== 批次状态预览 ==========")
      print(message)
      print("==================================\n")

      if args.dry_run:
          print("dry-run 模式，不发送到群。")
          return

      print("5. 发送到飞书群")
      send_to_feishu(session, message)
      print("发送成功。")


def run_vendor_daily_mode(args):
      if not args.vendor:
          raise RuntimeError("vendor-daily 模式必须传 --vendor")

      target_day = date.fromisoformat(args.date)
      session = build_session()

      today_data, _, data_source = load_daily_data(args, session, target_day)

      print(f"4. 当前数据来源: {data_source}")
      print(f"5. 提取供应商 {args.vendor} 的日统计")
      result = get_vendor_daily_summary_from_raw(today_data, args.vendor)

      if not result:
          raise RuntimeError(f"未找到供应商：{args.vendor}")

      save_summary(f"vendor_daily_{args.vendor}_{args.date}", result)
      message = format_vendor_daily_reply(result)
      save_message(f"message_vendor_daily_{args.vendor}_{args.date}", message)

      print("\n========== 供应商日统计预览 ==========")
      print(message)
      print("=====================================\n")

      if args.dry_run:
          print("dry-run 模式，不发送到群。")
          return

      print("6. 发送到飞书群")
      send_to_feishu(session, message)
      print("发送成功。")


def main():
      parser = argparse.ArgumentParser()
      parser.add_argument(
          "--mode",
          default="report",
          choices=["report", "batch-status", "vendor-daily"],
          help="运行模式：report=日报；batch-status=批次状态问答；vendor-daily=供应商某日统计",
      )
      parser.add_argument("--date", default=str(date.today()), help="统计日期，格式 YYYY-MM-DD")
      parser.add_argument("--vendor", default="", help="供应商名称，可选")
      parser.add_argument("--dry-run", action="store_true", help="只打印，不发群")
      parser.add_argument("--skip-llm", action="store_true", help="跳过 Ollama，直接用模板文案")
      parser.add_argument("--no-yesterday", action="store_true", help="不拉昨日数据")
      parser.add_argument("--top-n", type=int, default=TOP_VENDOR_COUNT, help="供应商榜单数量")
      parser.add_argument("--sample-file", default="", help="使用本地 sample json 替代线上接口")
      parser.add_argument("--fallback-sample", default="", help="真实接口失败时回退使用的本地 sample json 文件")
      parser.add_argument(
          "--use-real-batch-status",
          action="store_true",
          help="batch-status 模式下使用真实后端接口；默认使用 mock/fallback 数据",
      )
      args = parser.parse_args()

      if args.mode == "report":
          run_report_mode(args)
          return

      if args.mode == "batch-status":
          run_batch_status_mode(args)
          return

      if args.mode == "vendor-daily":
          run_vendor_daily_mode(args)
          return

      raise RuntimeError(f"未知 mode: {args.mode}")


if __name__ == "__main__":
      main()
# my_agent

  一个面向飞书群 webhook 的采集运营主动播报 Agent。

  当前版本的定位是：

  - 主动播报采集日报
  - 主动播报午间采集进度
  - 主动发送批次提醒（当前为规则解释版）
  - 提供本地 `/chat` 问答接口，便于后续升级到真正的问答机器人

  注意：

  - 当前飞书接入方式是 **群 webhook**
  - 因此当前版本 **支持主动播报**
  - 但 **不支持飞书群内自动接收问题并回复**
  - 如果后续要做群内问答，需要升级为 **飞书自建应用 + 事件订阅**

  ---

  ## 1. 当前已完成能力

  ### 主动播报
  - 每日采集日报
  - 午间采集进度播报
  - 批次提醒（规则解释版）

  ### 查询能力（本地模式 / `/chat` 模式）
  - 查询“今天采了多少”
  - 查询“某供应商某日采了多少”
  - 查询“某批次能不能结算”（当前为 mock/规则解释版）

  ### 工程能力
  - 支持 `dry-run` 预览，不直接发群
  - 支持 `sample_collectors.json` 本地样例数据调试
  - 支持本地 Flask `/chat` 服务
  - 支持定时任务脚本 `scheduler.py`

  ---

  ## 2. 当前限制

  ### 飞书接入限制
  当前用的是飞书群 **webhook**，只能做：

  - 主动发消息到群里

  不能做：

  - 自动接收群里用户提问
  - 自动在群内做问答回复

  如果后续需要群内问答，需要接飞书 **自建应用事件订阅**。

  ### batch-status 限制
  当前 `batch-status` 还是规则解释版：

  - 默认使用 mock/fallback 数据
  - 当前后端还没有接真实 `/api/batch-status`
  - 因此现在更适合做“提醒和解释”，不适合做精确结算结论

  ---

  ## 3. 项目结构

  ```text
  my_agent/
    .env
    bot_server.py
    config.py
    feishu_client.py
    formatter.py
    intent.py
    kanban_client.py
    main.py
    models.py
    rules.py
    sample_collectors.json
    scheduler.py
    storage.py
    summary.py
    tools.py
    data/
    venv/

  ### 文件说明

  - main.py
      - 本地命令行入口
      - 支持 report / vendor-daily / batch-status
  - scheduler.py
      - 主动播报调度脚本
      - 支持：
          - daily-report
          - midday-report
          - batch-reminder
  - bot_server.py
      - 本地 Flask 服务
      - 提供 /chat 和 /health
      - 当前用于本地问答测试
  - intent.py
      - 自然语言意图识别
      - 当前支持：
          - report
          - vendor-daily
          - batch-status
  - kanban_client.py
      - 看板登录和接口调用
  - tools.py
      - 业务工具层
      - 包含：
          - mock batch-status 数据
          - vendor daily 提取
          - batch-status 结构化构造
  - rules.py
      - 业务规则层
      - 包含：
          - 质检进度计算
          - 合格率计算
          - 结算状态判断
          - 当前重点指标判断
          - 督导建议
  - formatter.py
      - 消息模板层
      - 负责把结构化数据转成适合飞书群发送的文本
  - feishu_client.py
      - 飞书 webhook 发送
  - storage.py
      - 原始数据、summary、消息落盘
  - summary.py
      - 看板原始数据转日报结构化摘要
  - config.py
      - 环境变量和配置统一管理

  ———

  ## 4. 环境准备

  建议使用 Python 3.9+。

  ### 创建虚拟环境

  python3 -m venv venv
  source venv/bin/activate

  ### 安装依赖

  pip install flask requests python-dotenv

  如果你要用本地 Ollama 生成日报文案，还可以安装：

  pip install ollama

  ———

  ## 5. 环境变量

  在项目根目录放 .env 文件。

  最少需要这些：

  KANBAN_URL=http://139.224.244.183:8000
  KANBAN_PASSWORD=你的看板密码
  FEISHU_WEBHOOK=你的飞书群webhook

  可选项：

  KANBAN_LOGIN_PATH=/login
  KANBAN_COLLECTORS_PATH=/api/collectors
  KANBAN_BATCH_STATUS_PATH=/api/batch-status

  OLLAMA_HOST=http://127.0.0.1:11434
  OLLAMA_MODEL=hermes3

  HTTP_TIMEOUT=180
  TOP_VENDOR_COUNT=5
  HTTP_RETRIES=2
  RETRY_SLEEP=2
  USER_AGENT=lw-daily-agent/1.0

  ———

  ## 6. 本地命令行能力

  ### 6.1 日报预览

  使用 sample 数据，不发群：

  python main.py --mode report --sample-file sample_collectors.json --skip-llm --dry-run

  ### 6.2 供应商某日统计预览

  python main.py --mode vendor-daily --date 2026-04-20 --vendor 聚航 --sample-file sample_collectors.json --dry-run

  ### 6.3 批次状态预览

  当前默认走 mock/fallback：

  python main.py --mode batch-status --date 2026-04-04 --vendor 聚航 --dry-run

  如果后端未来补了真实接口，也可以显式指定：

  python main.py --mode batch-status --date 2026-04-04 --vendor 聚航 --dry-run --use-real-batch-status

  ———

  ## 7. 本地 /chat 服务

  ### 启动服务

  python bot_server.py

  启动后地址：

  http://127.0.0.1:5001

  ### 健康检查

  curl http://127.0.0.1:5001/health

  ### 测试 report

  curl -X POST http://127.0.0.1:5001/chat \
    -H "Content-Type: application/json" \
    -d '{"text":"今天采了多少？","sample_file":"sample_collectors.json"}'

  ### 测试 vendor-daily

  curl -X POST http://127.0.0.1:5001/chat \
    -H "Content-Type: application/json" \
    -d '{"text":"聚航昨天采了多少？","sample_file":"sample_collectors.json"}'

  ### 测试 batch-status

  curl -X POST http://127.0.0.1:5001/chat \
    -H "Content-Type: application/json" \
    -d '{"text":"4月4日这批能不能结算？"}'

  ———

  ## 8. 主动播报脚本 scheduler.py

  ### 8.1 日报预览

  python scheduler.py --task daily-report --dry-run --sample-file sample_collectors.json

  ### 8.2 午报预览

  python scheduler.py --task midday-report --dry-run --sample-file sample_collectors.json

  ### 8.3 批次提醒预览

  python scheduler.py --task batch-reminder --date 2026-04-04 --dry-run

  ### 8.4 真正发群

  为了防止误发，必须显式带 --confirm-send：

  python scheduler.py --task daily-report --confirm-send --sample-file sample_collectors.json

  如果不带 --confirm-send，即使不是 dry-run，也不会真正发群。

  ———

  ## 9. 推荐上线顺序

  ### 第一步：本地预览

  先全部用 sample 数据跑通：

  - daily-report
  - midday-report
  - batch-reminder

  ### 第二步：测试群试发

  只在测试群里发，不要先发正式业务群。

  ### 第三步：接定时任务

  建议先只接两个：

  - 日报
  - 午报

  批次提醒先保留手动触发，因为它目前还是规则解释版。

  ———

  ## 10. 定时任务示例（crontab）

  先确认 Python 路径，例如：

  which python

  假设你的项目路径是：

  /Users/shiyu/lw-tools/vscode/my_agent

  则可配置类似：

  ### 每天 10:00 发日报

  0 10 * * * cd /Users/shiyu/lw-tools/vscode/my_agent && /Users/shiyu/lw-tools/vscode/my_agent/venv/bin/python
  scheduler.py --task daily-report --confirm-send >> scheduler.log 2>&1

  ### 每天 13:00 发午报

  0 13 * * * cd /Users/shiyu/lw-tools/vscode/my_agent && /Users/shiyu/lw-tools/vscode/my_agent/venv/bin/python
  scheduler.py --task midday-report --confirm-send >> scheduler.log 2>&1

  ———

  ## 11. 后续计划

  当前版本下一步建议：

  1. 优化群发文案
  2. 补真实 /api/batch-status
  3. 如果要做群内问答，升级到飞书自建应用 + 事件订阅

  ———

  ## 12. 一句话总结

  当前版本不是一个完整的飞书问答机器人，而是：

  一个基于看板数据、通过飞书群 webhook 主动播报采集运营信息的 Agent MVP。
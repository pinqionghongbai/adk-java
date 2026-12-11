# multica-sync（G1-1 同步器三段化与 GitHub adapter）

把外部 issue 同步为 Multica 父任务的调度工具。本目录只实现 **G1-1** 的范围：
`fetch → normalize → upsert` 三段流水线、provider adapter 抽象与 GitHub adapter。
游标/增量（G1-2）、回写源 issue（G1-3）、poller 服务化（G1-4）不在本目录实现。

零第三方依赖，要求 Python 3.10+。

## 目录结构

```text
tools/multica-sync/
├── multica_sync/
│   ├── adapters/
│   │   ├── base.py          # ProviderAdapter 契约
│   │   ├── github.py        # gh issue list → NormalizedIssue
│   │   └── __init__.py      # adapter 注册表
│   ├── stages/
│   │   ├── fetch.py         # 拉取原始 payload
│   │   ├── normalize.py     # 统一为 NormalizedIssue
│   │   └── upsert.py        # 幂等建单
│   ├── models.py            # RawIssue / NormalizedIssue / SyncEvent / SyncReport
│   ├── multica_client.py    # multica CLI 封装
│   ├── pipeline.py          # 三段编排
│   └── cli.py               # 命令行入口
└── tests/                   # 24 个单测，不依赖 gh / multica
```

## 三段流水线

1. **fetch**：adapter 调用 provider API，返回原始 payload（`RawIssue`）。provider 失败抛
   `FetchError`，整轮中止，不进入后续阶段。
2. **normalize**：adapter 把 payload 映射成与 provider 无关的 `NormalizedIssue`
   （标题、描述、优先级、标签、来源 URL、`external_id`）。payload 结构异常视为契约破坏，
   直接失败而不是静默丢单。
3. **upsert**：对每条归一化结果按 `metadata.external_id` 查询；命中则 `skipped`，
   未命中则建单并写 `external_id` / `source_url` / `synced_at` 三个 metadata。
   单条失败记录为 `failed`，不阻断整批。

每条结果都是一个统一的 `SyncEvent`：`action`（`created` / `would_create` / `skipped` /
`failed`）、`source`、`repo`、`number`、`external_id`、`title`、`issue_id`、`identifier`、
`source_url`、`updated_at`、`error`。命令输出按 action 分组，并保留完整 `events` 列表。

## Adapter 契约

新增 provider 只需实现 `adapters/base.py` 的 `ProviderAdapter`：

- `source`：幂等键前缀，如 `github`。
- `fetch(limit, *, state)`：返回 `list[RawIssue]`。
- `normalize(raw, now)`：返回 `NormalizedIssue`。

然后在 `adapters/__init__.py` 的 `_ADAPTERS` 注册。三段流水线与 Multica 写入逻辑不需要改。
GitHub adapter 刻意保持与既有 Phase 0 脚本一致：`gh issue list` 字段、`external_id` 格式
`<source>:<owner/repo>#<number>`、标题前缀 `[github] repo#n: `、描述四段（来源/边界/原始内容/
验收标准）与优先级映射，保证已同步的父任务继续命中。

## 幂等约定

- 幂等键：`metadata.external_id = github:<owner/repo>#<number>`。
- 查询必须用 `issue list --project <id> --metadata external_id=<key> --include-closed`：
  `issue search` 的返回体不带 metadata（恒为 `{}`），只能用于文本发现，不能用于幂等判断；
  用 search + metadata 比对会让已同步 issue 永远匹配不到，从而依赖 create 的重复单守卫。
  `--include-closed` 保证已关闭/取消的父单也能命中，不重复建单。
- 查不到才建单；标题变化不影响命中（以 external_id 为准，不以标题为准）。
- `--dry-run` 只读：不发任何 Multica 写调用，输出 `would_create` 事件。
- 单条失败会记录 `failed` 并以退出码 1 结束，由调用方决定是否重试。

## 用法

```bash
cd tools/multica-sync

# 只读 dry-run
python -m multica_sync \
  --repo pinqionghongbai/adk-java \
  --project 4951b567-510c-4103-846a-b676a259585b \
  --limit 20 --dry-run

# 正式同步（幂等，重复运行 created 为空）
python -m multica_sync \
  --repo pinqionghongbai/adk-java \
  --project 4951b567-510c-4103-846a-b676a259585b \
  --limit 20
```

可选参数：`--source github`（默认）、`--state open|closed|all`（默认 open）、
`--multica-cli <path>`（默认读 `MULTICA_CLI_PATH`，再回退 PATH）。

输出 JSON 顶层字段：`ok`、`source`、`repo`、`project`、`dry_run`、`ran_at`、
`created`、`would_create`、`skipped`、`failed`、`events`。`failed` 非空时退出码为 1。

## 测试

```bash
cd tools/multica-sync
python -m unittest discover -s tests -t . -v
```

覆盖：GitHub 归一化（external_id、标题、描述、优先级、标签、空正文）、fetch 的 gh JSON
解析与失败路径、upsert 幂等（同一 external_id 第二次运行 `created=[]`、标题变化仍命中、
dry-run 零写入、单条失败隔离）、三段编排与退出码。

## 运行记录（2026-12-11）

环境：Python 3.11.9、gh 2.106.1（已认证）、项目 `4951b567-510c-4103-846a-b676a259585b`、
源 `pinqionghongbai/adk-java`。

| 运行 | created | would_create | skipped | failed |
| --- | --- | --- | --- | --- |
| dry-run | `[]` | `[]` | 1（DAYS-13） | `[]` |
| 正式第 1 次 | `[]` | `[]` | 1（DAYS-13） | `[]` |
| 正式第 2 次 | `[]` | `[]` | 1（DAYS-13） | `[]` |

说明：源仓库当前只有 #1，且已由 Phase 0 脚本同步为 DAYS-13，因此真实运行全部命中
`skipped`、`created=[]`，项目内父单数量保持为 1。建单路径（首次 `created` → 再次
`skipped`）由单测 `test_second_run_creates_nothing` 与
`test_second_run_reports_no_created` 覆盖，不依赖对真实外部仓库或项目制造脏数据。

## Phase 0 边界

- 只读外部 GitHub；只写 Multica。
- 不创建/评论/关闭外部 issue，不回写源 issue（G1-3 范围）。
- 不创建新仓库；本目录随 adk-java 仓库交付。

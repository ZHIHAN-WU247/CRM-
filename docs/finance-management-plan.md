# 财务统计与收付款检查实施计划

## 目标与成功标准

目标：用 Flask Blueprint 建立按月聚合的财务看板和未结清订单工作台，在不新增数据库字段的前提下准确展示收入、成本、利润与欠款追踪状态。

成功标准：

1. `GET /finance` 默认统计服务器当前年月，也接受 `?year=YYYY&month=MM`；月份选择器可切换统计周期。
2. 看板使用 SQLAlchemy `db.func.sum` 聚合指定月订单的服务费、成本和利润，空月份均显示 `0.00`，并统计订单数。
3. `GET /finance/payments` 只展示 `unpaid/partial` 订单，关联加载客户名称并按创建时间倒序。
4. `POST /finance/mark_paid/<id>` 将订单改为 `paid`，显示包含运单号的成功提示并返回待收款页；GET 请求返回 405。
5. “标记为已付清”使用 POST 表单和“确定已收到该笔款项？”确认提示。
6. 四张统计卡在桌面并排、窄屏自动换行；利润卡为绿色重点，成本卡为橙色语义。
7. 自动化测试覆盖月份边界、空聚合、待收款筛选、客户关联、排序、POST 更新与 404；全量回归和浏览器响应式验收通过。

## CEO Review（产品思考）

### 业务价值

- 月度收入、成本和利润形成经营快照，帮助管理者快速判断当期业务质量。
- 待收款页把未付与部分付款订单集中到一条可执行队列，减少漏催和长期挂账。
- 一键标记已付清缩短高频操作路径，同时保留明确确认以降低误操作。

### 用户核心路径

1. 从导航进入财务统计，默认查看本月四项核心指标。
2. 通过月份选择器回看历史月份。
3. 进入待收款/未结清订单，按时间优先追踪欠款。
4. 确认到账后点击“标记为已付清”，二次确认并收到成功提示。
5. 已付订单立即从待收款列表移除。

### Edge Cases

- 月份无订单：聚合结果 `None` 转为 Decimal `0.00`，订单数为 0。
- 年月缺失：使用当前年月。
- `year/month` 或月份选择器参数非法：回退当前月并显示红色提示。
- 跨年月份：使用“月初（含）到下月月初（不含）”区间，12 月正确跨到下一年 1 月。
- 月末含微秒数据：使用半开区间，避免 `<= 23:59:59` 漏数。
- 部分付款没有“已付金额”字段：不虚构欠款金额，显示“待核对（部分已付）”；未付款显示完整服务费为待收金额。
- 标记不存在的订单：返回 404。
- 数据库更新失败：回滚并显示错误，不静默失败。
- 已经为 `paid` 的订单被直接 POST：保持幂等并返回明确提示。

### 产品参考矩阵

| 维度 | 采用方案 | 原因 |
| --- | --- | --- |
| 月份切换 | HTML5 month 输入 | 原生、轻量、移动端友好 |
| 核心指标 | 4 卡响应式 Grid | 一屏完成横向比较 |
| 利润表达 | 绿色高对比主卡 | 与系统主色及正向经营结果一致 |
| 成本表达 | 橙色语义卡 | 与收入/利润形成清晰区分 |
| 欠款队列 | 时间倒序表格 | 优先暴露最新待处理订单 |
| 到账操作 | 行内 POST + 二次确认 | 高效且降低误标风险 |

## 设计方向

- 审美：经营仪表盘 / 克制的运营台账（Industrial / Utilitarian）。
- DFII：14（影响 4 + 贴合 5 + 可行 5 + 性能 5 - 一致性风险 5）。
- 识别锚点：指标卡使用“细色条 + 大号等宽数字”的财务刻度语言，不采用普通彩色方块拼贴。
- 字体：延续项目系统无衬线字体；数字启用 tabular-nums 以便比较。
- 色彩：绿色利润、橙色成本、蓝灰收入/订单数；危险确认继续使用红色语义。
- 动效：统计卡仅在 hover 上浮 2px；尊重信息密度，不添加图表动画。

## Eng Review（架构锁定）

### 文件清单

| 文件 | 变更 |
| --- | --- |
| `finance.py` | 新增 Blueprint、月份解析/边界、聚合查询、待收款查询、mark-paid POST |
| `app.py` | 注册 `finance_bp`，前缀 `/finance` |
| `templates/base.html` | 财务导航改为 Blueprint `url_for` |
| `templates/finance.html` | 新增月份选择器和四项统计卡 |
| `templates/payments.html` | 新增待收款表格、状态/欠款显示、行内到账操作 |
| `static/css/style.css` | 新增 stat grid/card、财务色条、付款操作响应式样式 |
| `tests/test_finance.py` | 新增隔离内存库的月份聚合和付款状态测试 |

### 数据流

```text
year/month 或 period
  -> 参数校验
  -> [month_start, next_month_start)
  -> SUM(service_fee, cost_amount, profit) + COUNT(id)
  -> finance.html

unpaid/partial
  -> Order JOIN Customer + created_at DESC
  -> payments.html
  -> POST mark_paid
  -> payment_status = paid
  -> commit / rollback + flash
  -> payments.html
```

### 依赖图

```text
app.py
  -> finance.py
       -> models.py (Order, Customer, db)
       -> finance.html / payments.html
            -> base.html
                 -> style.css + app.js
```

### 技术细节

- 月份边界使用业务本地月初与下月月初的半开区间，并转换为 UTC 无时区值匹配模型的 UTC 存储，避免 Asia/Shanghai 月界错 8 小时。
- 后端同时支持规范参数 `year/month` 与月份选择器的 `period=YYYY-MM`，规范 URL 手工调用仍完全可用。
- 聚合使用单条 `select(func.sum(...), func.count(...))`；每个 sum 结果以 `value or Decimal('0.00')` 归零。
- 待收款查询使用 `join(Order.customer)` + `contains_eager`，避免模板 N+1。
- 当前模型没有“已付金额”，因此 partial 订单不能准确计算余额；模板明确显示“待核对”，不拿总额冒充欠款。
- mark-paid 只更新订单付款状态，不虚构 Transaction 收入记录。
- 不新增依赖、不修改数据库结构。

### 测试策略（TDD）

1. 独立 Flask 测试应用 + SQLite 内存库，注册现有三个 Blueprint 与待实现 finance Blueprint。
2. RED：月份聚合、空值归零、跨月排除、待收款筛选/客户关联/排序、POST mark-paid、方法限制与 404 测试先失败。
3. GREEN：最小实现 `finance.py` 和模板。
4. 补充 `.stat-card` 样式契约并全量回归。
5. 正式服务重启；浏览器验证月份切换、四卡、待收款列表、确认文案、状态更新和 390px 自动换行。

### 复杂度与风险

- 复杂度：中等。
- 数据库迁移：无。
- 新增依赖：无。
- 主要风险：月份边界漏数、None 聚合、partial 欠款误算、误标已付款；分别以半开区间、显式归零、待核对文案和 POST 确认规避。

## 实施任务

1. RED：新增财务隔离测试并确认预期失败。
2. GREEN：实现月份解析、聚合、待收款查询和付款状态更新。
3. GREEN：实现两张模板和统计卡响应式样式。
4. REFACTOR：统一金额格式、状态 Badge 和空状态。
5. 验证：全量测试、语法/残留检查、服务重启和浏览器桌面/移动端闭环。

## 验收结果

- 2026-06-18：24 项全量自动化测试通过。
- 月份边界专项测试验证 Asia/Shanghai 本地月界正确转换为 UTC。
- Python/JavaScript 语法检查通过，无 console.log 或 TODO/FIXME/HACK/XXX 残留。
- `/finance` 与 `/finance/payments` 均返回 HTTP 200。
- 浏览器验证：2 单聚合为收入 300.50、成本 210.00、利润 90.50；未付与部分付列表、待核对文案和确认提示均正确。
- 390px 视口下四卡自动变为单列，无页面横向溢出。
- QA 临时订单和客户已清理，正式库恢复为 0 个订单、0 个客户。

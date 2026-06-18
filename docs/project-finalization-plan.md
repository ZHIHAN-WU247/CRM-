# 数据导出与项目收尾实施计划

## 目标与成功标准

目标：为订单与财务数据提供 Excel 友好的 CSV 导出，补齐全局错误页、跨平台一键启动脚本、维护文档和版本控制保护，使项目可安全交付并便于日常运行。

成功标准：

1. `GET /orders/export` 导出当前付款/订单状态筛选下的订单及客户名称。
2. `GET /finance/export` 导出当前选择月份内的订单明细，月份边界与看板完全一致。
3. 两类 CSV 均以 UTF-8 BOM 开头，Content-Type 为 `text/csv; charset=utf-8`，Content-Disposition 提供 ASCII `.csv` 文件名，中文在 Excel 中正常显示。
4. CSV 对用户文本执行公式注入防护，金额仍保持可计算的数值列。
5. 404/500 均渲染友好页面、返回正确状态码；500 先回滚数据库会话。
6. `start.bat` 与 `start.sh` 能创建 `.venv`、安装 requirements 并启动 `app.py`。
7. README 覆盖简介、功能、环境、手动/脚本运行和目录结构。
8. requirements 对 Python 3.8 兼容范围明确；`.gitignore` 排除虚拟环境、缓存、数据库、data 和本地日志。
9. 全量自动化测试、依赖安装、语法检查、服务启动与浏览器导出/错误页验收通过。

## CEO Review（产品思考）

### 业务价值

- CSV 导出让运营人员能在 Excel 中继续筛选、对账和归档，不被系统界面绑定。
- 错误页把“白屏/堆栈”变成可恢复路径，降低日常使用焦虑。
- 一键脚本与 README 把启动知识从个人记忆变成项目资产，减少交接成本。
- `.gitignore` 防止客户、订单和财务数据库被误提交。

### 用户核心路径

1. 在订单列表设置筛选条件，点击“导出当前数据”，获得与页面一致的 CSV。
2. 在财务看板选择月份，点击导出，获得该月订单明细。
3. 双击 CSV 用 Excel 打开，中文表头与内容正常，无乱码。
4. 访问失效链接时看到友好 404 并返回首页；服务异常时看到 500 恢复提示。
5. 新环境运行 `start.bat` 或 `./start.sh`，自动准备环境并启动系统。

### Edge Cases

- 筛选结果或月份无订单：仍导出只有表头的合法 CSV。
- 中文、逗号、换行、双引号：交给 `csv.writer` 正确转义。
- 用户文本以 `= + - @`、制表符或回车开头：前置单引号防止 Excel 公式注入；Decimal/数字列不转成文本。
- 非法筛选：与列表逻辑一致，忽略非法值。
- 非法年月：与财务看板一致，回退当前月并给出提示；导出文件名使用实际选择年月。
- 500 发生在数据库事务中：先 `db.session.rollback()`，避免后续请求持续失败。
- Windows 没有 `py`：启动脚本回退 `python`；两者都不存在时给出清晰错误并退出。
- Mac/Linux 没有 `python3`：回退 `python`。
- Python 3.8 与 Flask 3.x 不兼容：requirements 固定 `Flask>=2.3,<3.0`，Flask-SQLAlchemy 固定兼容范围。

### 产品参考矩阵

| 维度 | 采用方案 | 原因 |
| --- | --- | --- |
| 导出格式 | UTF-8 BOM CSV | 无额外依赖，Excel 兼容性高 |
| 导出范围 | 当前筛选 / 当前月份 | 所见即所得，避免误导 |
| 错误恢复 | 大号错误码 + 返回首页 | 信息明确且有下一步 |
| 启动体验 | 双平台脚本 + 手动说明 | 兼顾普通用户与开发者 |
| 数据保护 | 忽略数据库与 data 目录 | 避免敏感业务数据入库 |

## 设计方向

- 审美：克制的系统终章（Industrial / Utilitarian）。
- DFII：13（影响 3 + 贴合 5 + 可行 5 + 性能 5 - 一致性风险 5）。
- 识别锚点：错误页沿用异形绿色标记，并以超大淡色 `404/500` 作为空间骨架。
- 导出按钮：与现有操作组并列，保持绿色主操作，不引入新颜色体系。
- 动效：仅按钮 hover 和错误页标记的静态层次，无装饰动画。

## Eng Review（架构锁定）

### 文件清单

| 文件 | 变更 |
| --- | --- |
| `csv_utils.py` | 新增 BOM CSV 响应与 Excel 公式注入防护的共享小工具 |
| `order.py` | 复用筛选查询，新增 `/export` |
| `finance.py` | 复用月份边界，新增 `/export` |
| `app.py` | 新增 404/500 全局处理器，500 回滚会话 |
| `templates/orders.html` | 新增保留当前筛选参数的导出按钮 |
| `templates/finance.html` | 新增保留当前月份的导出按钮 |
| `templates/404.html` | 新增友好 404 页面 |
| `templates/500.html` | 新增友好 500 页面 |
| `static/css/style.css` | 新增页面操作组和错误页样式 |
| `start.bat` | 新增 Windows 一键启动 |
| `start.sh` | 新增 Mac/Linux 一键启动 |
| `README.md` | 新增完整项目说明 |
| `.gitignore` | 新增虚拟环境、缓存、数据库、data、日志忽略规则 |
| `requirements.txt` | 固定 Python 3.8 兼容的 Flask/Flask-SQLAlchemy 范围 |
| `tests/test_exports.py` | 新增 CSV/BOM/响应头/筛选/月界/公式防护测试 |
| `tests/test_errors.py` | 新增 404/500 页面与状态码测试 |

### 数据流

```text
订单筛选参数 -> 共用筛选查询 -> Order JOIN Customer
                                 -> csv.writer -> BOM CSV Response

财务年月参数 -> 共用业务月 UTC 边界 -> Order JOIN Customer
                                      -> csv.writer -> BOM CSV Response

404/500 -> 全局 errorhandler -> rollback(500) -> 错误模板 -> 返回首页
```

### CSV 列设计

- 订单导出：运单号、客户名称、快递公司、发/收件信息、货物描述、重量、体积、服务费、成本、利润、付款状态、订单状态、创建时间。
- 财务导出：运单号、客户名称、服务费、成本、利润、付款状态、订单状态、创建时间。
- 状态输出为中文文案，金额以 Decimal 数值写入。

### 依赖与兼容策略

- 为兑现 README 的 Python 3.8+：
  - `flask>=2.3,<3.0`
  - `flask-sqlalchemy>=3.1,<3.2`
- Python 3.8 已结束官方安全支持，README 同时建议生产使用 Python 3.10+。
- 不增加 pandas、openpyxl 等依赖；导出仅用标准库 `csv/io`。
- `auto-build` 技能的 npm 流程不适用于 Flask，验证改为 pip 安装、unittest、compileall 和短时启动探测。

### 测试策略（TDD）

1. RED：先写订单筛选 CSV、财务月份 CSV、BOM/Content-Type/Content-Disposition、空导出和公式防护测试。
2. GREEN：新增最小 CSV 工具与两个导出路由，复用现有筛选/月界逻辑。
3. RED/GREEN：新增 404/500 页面契约测试与处理器。
4. 静态检查 README、启动脚本、requirements 与 `.gitignore` 必需内容。
5. 在兼容版本依赖下运行全量测试；语法检查、残留扫描、服务重启。
6. 浏览器验证导出按钮链接保留参数、错误页视觉和 390px 响应式；HTTP 验证下载头与 BOM。

### 复杂度与风险

- 复杂度：中等。
- 数据库迁移：无。
- 新增依赖：无。
- 主要风险：Excel 中文乱码、CSV 公式注入、导出范围与页面不一致、500 后会话失效、Python 版本承诺不真实；均有对应实现和测试门禁。

## 实施任务

1. RED：新增导出和错误页契约测试并确认预期失败。
2. GREEN：实现 CSV 工具、导出路由、按钮与错误处理。
3. GREEN：实现启动脚本、README、`.gitignore` 和兼容依赖范围。
4. REFACTOR：共享查询/月份边界，保持导出与页面一致。
5. 验证：pip 安装、全量测试、语法/残留/配置检查、短时启动、浏览器与下载验收。

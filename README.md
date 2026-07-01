# A 股板块轮动分析系统

一个基于 AKShare / 同花顺数据的 A 股板块资金流、动量评分、回测和报告生成系统。项目按交易日采集板块数据，计算综合评分，并输出静态 HTML 日报。

## 功能概览

- 采集行业与概念板块数据
- 计算资金流、动量、技术确认、量价信号和综合评分
- 生成板块排名、趋势追踪、回测图表和板块详情
- 支持板块到 ETF 推荐映射
- 支持股票代码查询所属板块
- 使用历史 K 线收盘价进行评分回测和模拟交易收益计算
- 生成自包含 HTML 报告，浏览器直接打开即可查看

## 项目结构

```text
src/
  collector.py      数据采集与历史 K 线更新
  engine.py         指标计算与综合评分
  backtest.py       评分回测
  simtrader.py      ETF 模拟交易
  reporter.py       HTML 报告生成
  stock_lookup.py   股票代码到板块查询
  etf_map.py        板块到 ETF 映射
  config.yaml       参数配置
  templates/        报告模板

tests/
  test_collector_guards.py
  test_backtest_returns.py
  test_simtrader_returns.py

run.bat             Windows 一键运行脚本
validate_apis.py    AKShare 接口验证脚本
```

运行数据与报告默认写入以下目录，但不会提交到 Git：

```text
data/raw/
data/cache/
data/history/
data/backtest/
reports/
```

## 安装依赖

建议使用 Python 3.11+。

```bash
pip install -r requirements.txt
```

依赖包括：

```text
akshare
pandas
numpy
jinja2
pyyaml
```

## 运行方式

Windows 下可直接运行：

```bat
run.bat
```

也可以分步骤执行：

```bash
python src/collector.py
python src/engine.py
python src/backtest.py
python src/reporter.py
```

执行链路：

```text
collector.py -> engine.py -> backtest.py -> reporter.py
```

## 回测与模拟交易口径

回测和模拟交易都使用历史 K 线收盘价计算相邻交易日收益：

```text
收益 = 当前交易日收盘价 / 前一交易日收盘价 - 1
```

系统不再使用 `data/raw/YYYY-MM-DD/sector_summary.csv` 中的快照涨跌幅作为回测收益来源。这样可以避免实时快照被错误写入历史日期后污染回测。

如果下一交易日历史 K 线覆盖不足：

- 普通回测会跳过该轮
- 模拟交易中缺失板块收益按 0 处理

## 数据采集防线

采集层对实时快照做了保护：

- 实时快照接口只能写入最新交易日
- 写入前检测同名 CSV 是否与其他日期完全重复
- 首次运行不会用实时接口伪回填历史 raw 快照

这些防线用于避免把当前实时数据保存到历史日期目录。

## 测试

运行单元测试：

```bash
python -m unittest tests.test_backtest_returns tests.test_simtrader_returns tests.test_collector_guards
```

语法检查：

```bash
python -m py_compile src\backtest.py src\simtrader.py src\collector.py tests\test_backtest_returns.py tests\test_simtrader_returns.py tests\test_collector_guards.py
```

当前测试覆盖：

- 采集层实时快照日期保护
- 重复快照检测
- 禁止实时接口历史伪回填
- 普通回测历史 K 线收益口径
- 模拟交易历史 K 线收益口径

## 配置

核心参数位于：

```text
src/config.yaml
```

可调整内容包括：

- 采集重试次数和请求间隔
- 动量窗口
- RSI / KDJ / MACD 参数
- 综合评分权重
- 报告输出配置
- 概念板块跟踪清单

## 输出

生成的 HTML 报告位于：

```text
reports/YYYY-MM-DD.html
```

报告使用 Jinja2 渲染，并通过 ECharts 展示图表。

## 注意事项

- 本项目依赖 AKShare 数据接口，可用性受上游数据源影响
- 数据目录未提交到 GitHub，需要本地运行后生成
- 当前是日频分析系统，不包含盘中交易信号
- 结果仅用于研究和分析，不构成投资建议

# Rowledger 机场行李称重与航班结算

## 选定的结算策略

本产品在两条合规策略中选择并交付 **航班先行结算（`flight_first`）**，
同时保留整轮等待策略（`whole_wait`）作为同一业务逻辑下的可选冻结策略。

- **flight_first（默认演示策略）**：预期片段齐全的航班立即生成航班级
  可领取票据，金额固定为该航班超重费；未齐航班不出票、只持久化等待
  状态。迟到片段补齐后只新增迟到航班的补充票据，原航班票据和已领回执
  原样读回，不会重新支付已结算航班。三张航班级回执合计等于整轮超重费。
- **whole_wait（登记时显式选择，旧契约默认值）**：任一航班未齐时整轮
  不出票据，等待航班、缺失片段、配置版本和摘要持久化；全部闭合后只
  生成一张覆盖所有航班的整轮票据。

策略随轮次冻结，正式票据、SQLite 状态、票额和下游可领取范围都与所选
策略一致；仅生成报表或规划不会触发任何付款。

## 本机 Python

需要 Python 3.11，无第三方依赖。在当前目录执行：

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -p "test_*.py" -v
PYTHONPATH=src python3 -m rowledger demo --policy flight_first
PYTHONPATH=src python3 -m rowledger demo --policy whole_wait
PYTHONPATH=src python3 -m rowledger probe
PYTHONPATH=src python3 -m rowledger bench --segments 2000 --runs 5
PYTHONPATH=src python3 -m rowledger fuzz --segments 80 --turns 20 --seed 17
./demo/run
```

`demo/run` 一键复跑：单测、flight_first 正常链、失败对照（错误目标、
陈旧摘要、错误配置、重复领取）、whole_wait 对照、SQLite 重开读回、
bench 和 fuzz。

业务小样（结算轮 `ROUND-88`，配置版本 `52`，免费重量 `20 kg`，费率
`5`）：早期 `CA101=41 kg/15`、`MU202=46 kg/30`，`CZ303` 因缺 `c2`
未闭合；补入 `c2=18 kg` 后 `CZ303=40 kg/10`，整轮 `127 kg/55`。
flight_first 早期只出 CA101、MU202 两张票据，补批后只新增 CZ303，
三张回执合计 `55`；whole_wait 补批前无可领取票据，补批后只出一张
`55` 整轮票据。使用 `--db ./baggage.db` 可保留状态，旧版数据库会
自动迁移。

## 命令行与 HTTP

```bash
PYTHONPATH=src python3 -m rowledger --db ./baggage.db serve --port 24603
curl -fsS http://127.0.0.1:24603/healthz
curl -fsS http://127.0.0.1:24603/routes
```

业务端点：

```text
POST /v1/rounds      # 登记轮次，body 可带 "policy": "flight_first" | "whole_wait"
POST /v1/segments
GET  /v1/report?round_id=ROUND-88
POST /v1/prepare     # 按冻结策略出票；flight_first 返回 tickets 列表
POST /v1/claim
GET  /v1/audit?round_id=ROUND-88
GET  /v1/snapshot?round_id=ROUND-88
GET  /v1/state?round_id=ROUND-88     # 持久化的等待航班/缺失片段/版本/摘要
```

接口字段见 [接口规范](docs/SPEC.md)，模块和一致性设计见
[设计文档](docs/DESIGN.md)。样例请求位于 `examples/`。

## 领取网关拒绝项

航班级票据不能支付整轮或其他航班，整轮票据不能用于航班；已领票据不能
再次领取；配置版本、目标范围或摘要不匹配（含证据被更高修订替换后的
陈旧摘要）一律拒绝；未闭合航班在 whole_wait 下不存在可领取票据，在
flight_first 下只影响未齐航班本身。

## 可选 Docker

```bash
docker compose up --build
```

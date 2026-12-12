# Rowledger 设计文档

## 1. 项目定位

- 应用领域：AI Infra 与底层算法 - 分布式训练 / 批处理数值对齐。
- 工程定位：将机场行李输送称重片段按航班身份对齐，累计重量与超重费，
  在整轮闭合后形成可核验的结算票据。
- 使用者：行李分拣值班员、航班结算员和收入核算员。

## 2. 模块与入口

| 模块 | 职责 | 入口 | 核心实现 | 测试 |
|---|---|---|---|---|
| `segment_intake` | 片段校验、修订和掩码隔离 | `POST /v1/segments` | `src/rowledger/segment_intake/service.py` | `tests/test_segment_intake.py` |
| `flight_alignment` | 对照预期航班片段并识别缺失 | 报告 | `src/rowledger/flight_alignment/service.py` | `tests/test_flight_alignment.py` |
| `weight_accumulator` | 累计重量、超重费和规范摘要 | `GET /v1/report` | `src/rowledger/weight_accumulator/reducer.py` | `tests/test_weight_accumulator.py` |
| `settlement_batch` | 判断整轮是否可出结算票据 | `POST /v1/prepare` | `src/rowledger/settlement_batch/planner.py` | `tests/test_settlement_batch.py` |
| `billing_ledger` | SQLite 保存轮次、片段、票据和回执 | SQLite | `src/rowledger/billing_ledger/store.py` | `tests/test_billing_ledger.py` |
| `claims_gate` | 核验整轮/航班目标、配置和摘要 | `POST /v1/claim` | `src/rowledger/claims_gate/gate.py` | `tests/test_claims_gate.py` |
| `round_reconcile` | 对账报告、票据、回执和重启状态 | `/v1/audit`、`/v1/snapshot` | `src/rowledger/round_reconcile/service.py` | `tests/test_round_reconcile.py` |

## 3. 边界处理

| 场景 | 风险 | 当前设计 |
|---|---|---|
| 完全重送 | 行李重量和费用重复累计 | 同身份同修订只保留一次 |
| 同修订冲突 | 后写覆盖称重事实 | 拒绝冲突 |
| 旧修订回写 | 当前航班总额被污染 | 存储层拒绝较低修订 |
| 无效占位 | 哨兵重量进入总额 | 接入阶段隔离 |
| 航班缺片段 | 未齐航班被提前结算 | 预期片段逐项对齐，缺失即等待 |
| 空航班 | 空容器被误判关闭 | 缺失预期片段显式保留 |
| 错误领取 | 航班级票据被用于整轮 | 目标必须精确匹配 |
| 重启 | 已领票据重复结算 | SQLite 保存票据和回执，只允许一次迁移 |

## 4. 一致性与不变量

- 同一片段集合的单条、分片、乱序和重送产生相同航班及整轮摘要。
- 每个航班的重量、超重费与是否闭合独立可解释。
- 整轮闭合计费使用同一配置版本、预期片段和规范片段集。
- 已领取回执在 SQLite 重开后保持。

## 5. 结算策略与当前范围

结算策略在轮次登记时冻结（`rounds.policy`），CLI 与 HTTP 走同一套
`settlement_batch.plan_settlement(report, policy)` 业务逻辑：

- `flight_first`（本产品选定并交付的策略）：`plan_settlement` 为每个已
  闭合航班产出一条 `FlightClaim`，金额取该航班 `overweight_fee`，摘要取
  该航班 `fingerprint`；`Workbench.prepare` 跳过已有票据覆盖的航班，因此
  重复 `prepare` 幂等，迟到片段只追加新航班分支，已结算航班绝不重新
  支付。未齐航班保持等待，等待状态持久化在 `round_state`。
- `whole_wait`（保留并持续支持的旧策略）：存在未闭合航班时计划动作为
  `wait` 且不出票据；全部闭合后产出一张 `whole/round` 整轮票据。等待
  航班、缺失片段、配置版本和摘要同样写入 `round_state`。

票据身份（`tickets` 表）由轮次、种类、目标、航班范围、金额、关系、
配置版本和摘要哈希确定，天然幂等。航班级票据形状为
`flight:<航班>` + 单航班范围，整轮票据形状为 `round` + 全航班范围；
`claims_gate` 在目标、配置和摘要校验之外额外校验形状与范围，防止航班级
票据支付整轮或其他航班、整轮票据重复支付已领航班。对账按票据种类分别
核对航班摘要或整轮摘要，并识别同一航班被多张票据覆盖的情况。

运行环境为 Python 3.11 标准库、单进程 SQLite（含旧库自动迁移）和可选
单容器部署。


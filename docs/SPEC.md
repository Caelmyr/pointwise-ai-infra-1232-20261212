# 行李称重与结算接口规范

## 1. 结算轮配置

`POST /v1/rounds` 登记轮次、配置版本、免费重量、费率、各航班预期片段以及
结算策略 `policy`：

- `flight_first`（本产品选定策略）：预期片段齐全的航班立即生成航班级
  可领取票据，未齐航班继续等待；迟到航班只追加补充分支，已结算航班
  不会被重新支付。
- `whole_wait`：任一航班未齐时整轮不出票据；全部闭合后只生成一张覆盖
  所有航班的整轮票据。

策略随轮次冻结，重复登记必须与原值一致，否则返回
`round configuration is frozen`。未传 `policy` 时默认 `whole_wait`，
以兼容旧契约。

```json
{
  "round_id": "ROUND-88",
  "config_version": 52,
  "allowance": "20",
  "fee_rate": "5",
  "policy": "flight_first",
  "expected_keys": {
    "CA101": ["a1", "a2"],
    "MU202": ["m1", "m2"],
    "CZ303": ["c1", "c2"]
  }
}
```

## 2. 片段接入

片段字段包括 `segment_id`、`round_id`、`flight_id`、`weight`、`revision`、
`config_version` 和可选 `valid`。重量必须为正。同身份选择最高修订；同修订
内容不同拒绝，较低修订不能覆盖新值。完全重送只计一次，无效占位隔离，
不同配置版本不得进入重量或费用。

## 3. 航班与整轮报告

`GET /v1/report?round_id=ROUND-88` 返回各航班预期/到达片段、缺失片段、
总重、超重费、航班摘要 `fingerprint` 及是否闭合，同时给出整轮总重、总费
和规范整轮摘要。单件免费重量与费率来自轮次配置，超重费按每件行李分别
计算，不会先合并总重再套一次免费额。

## 4. 结算决定与票据（POST /v1/prepare）

两种策略共用同一业务逻辑，仅持久化结果不同：

### flight_first（选定策略）

- 已闭合航班各生成一张 `kind="flight"` 票据，`target="flight:<航班>"`，
  `flights` 只含该航班，金额固定为该航班超重费，`fingerprint` 绑定该
  航班的证据摘要。
- 未齐航班不生成可领取票据；响应 `tickets` 只包含本次新增票据，重复
  调用 `prepare` 对已出票航班幂等，不会重复出票或重复支付。
- 迟到片段补齐后再次 `prepare`，只新增迟到航班的补充票据；原航班票据
  与已领回执原样读回。
- 该策略下永远不会生成整轮票据。

### whole_wait

- 任一航班未齐时不生成票据，但 `prepare` 会把等待航班、缺失片段、
  配置版本和当前摘要持久化到 `round_state`，可通过 `GET /v1/state`
  和 `GET /v1/snapshot` 重开读回。
- 全部闭合后生成一张 `kind="whole"`、`target="round"`、覆盖全部航班、
  金额为整轮超重费的票据。

`prepare` 响应同时包含 `plan`（含 `policy`、`pending`、`claims`）、
`ticket`（仅 whole_wait 的整轮票据，flight_first 恒为 `null`）和
`tickets`（本次新增票据列表）。

## 5. 领取与回执（POST /v1/claim）

请求字段为 `ticket_id`、`target`、`config_version`、`fingerprint`。
领取网关依次校验：

1. 票据必须仍为 `pending`，已领票据再次领取返回 `ticket-not-pending`；
2. 票据形状必须自洽：航班级票据目标必须是 `flight:<本航班>` 且范围只含
   本航班，整轮票据目标必须是 `round`，否则 `ticket-shape-mismatch`；
3. `target` 必须精确匹配，航班级票据不能支付整轮或其他航班，整轮票据
   不能用于航班，否则 `flight-or-round-mismatch`；
4. `config_version` 不一致返回 `configuration-mismatch`；
5. `fingerprint` 不一致（陈旧摘要或证据已被更高修订替换）返回
   `settlement-fingerprint-mismatch`。

通过后写入唯一回执并把票据置为 `settled`。报告或规划本身不触发付款。

## 6. 等待状态、对账与快照

- `GET /v1/state?round_id=...` 返回持久化的策略、动作、等待航班、
  缺失片段、配置版本和摘要；重启后保持。
- `GET /v1/audit?round_id=...` 对账票据、回执、摘要、未闭合航班以及
  航班范围重复覆盖（`duplicate-flight-coverage`）。航班级票据按航班
  摘要核对，整轮票据按整轮摘要核对。
- `GET /v1/snapshot?round_id=...` 输出策略、片段、计划、持久化等待
  状态、票据和回执。

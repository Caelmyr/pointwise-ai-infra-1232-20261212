# 行李称重与结算接口规范

## 1. 结算轮配置

`POST /v1/rounds` 登记轮次、配置版本、免费重量、费率及各航班预期片段。

```json
{
  "round_id": "ROUND-88",
  "config_version": 52,
  "allowance": "20",
  "fee_rate": "5",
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
内容不同拒绝，较低修订不能覆盖新值。完全重送只计一次，无效占位隔离。

## 3. 航班与整轮报告

`GET /v1/report?round_id=ROUND-88` 返回各航班预期/到达片段、缺失片段、
总重、超重费及是否闭合，同时给出整轮总重、总费和规范摘要。单件免费重量
与费率来自轮次配置。

## 4. 整轮票据

全部航班闭合后，`POST /v1/prepare` 生成整轮待领取票据，金额为整轮超重费；
存在未闭合航班时不生成票据。`POST /v1/claim` 接收 `ticket_id`、`target`、
`config_version` 和 `fingerprint`，写入唯一回执并禁止重复领取。

## 5. 对账与快照

`GET /v1/audit?round_id=...` 对账票据、回执、摘要和未闭合航班。
`GET /v1/snapshot?round_id=...` 输出片段、计划、票据和回执。


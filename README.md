# Rowledger 机场行李称重与整轮结算

## 本机 Python

需要 Python 3.11，无第三方依赖。在当前目录执行：

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -p "test_*.py" -v
PYTHONPATH=src python3 -m rowledger demo
PYTHONPATH=src python3 -m rowledger bench --segments 2000 --runs 5
PYTHONPATH=src python3 -m rowledger fuzz --segments 80 --turns 20 --seed 17
```

`demo` 导入 `ROUND-88` 三个航班的行李片段。CZ303 缺少片段时整轮等待；补入
片段后，三航班总重 `127 kg`、超重费 `55`，整轮票据可领取一次。使用
`--db ./baggage.db` 可保留状态。

## 命令行与 HTTP

```bash
PYTHONPATH=src python3 -m rowledger --db ./baggage.db serve --port 24603
curl -fsS http://127.0.0.1:24603/healthz
curl -fsS http://127.0.0.1:24603/routes
```

业务端点：

```text
POST /v1/rounds
POST /v1/segments
GET  /v1/report?round_id=ROUND-88
POST /v1/prepare
POST /v1/claim
GET  /v1/audit?round_id=ROUND-88
GET  /v1/snapshot?round_id=ROUND-88
```

接口字段见 [接口规范](docs/SPEC.md)，模块和一致性设计见
[设计文档](docs/DESIGN.md)。样例请求位于 `examples/`。

## 可选 Docker

```bash
docker compose up --build
```


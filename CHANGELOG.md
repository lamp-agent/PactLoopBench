# PactLoopBench releases

[中文升级说明](#中文升级说明) · [Release criteria](docs/roadmap.md) · [Recorded results](results/README.md)

## v0.9.0.dev1 · Development preview

This version compares two agents on each decision, follows their actions
across sessions and supports independent evaluations. The public package
and its simulations are ready to use. Independent field studies remain
[open](docs/roadmap.md#outstanding-release-evidence).

### Upgrading from 0.3.0.dev1

The installed `pactloop` command now opens the five-suite interface.
Use `pactloop legacy` for scripts written for the earlier negotiation
command. The module entry points below remain available.

| Task | Existing entry point | Installed command |
| --- | --- | --- |
| List original stories and policies | `python -m pactloop list` | `pactloop legacy list` |
| Verify an original negotiation | `python -m pactloop verify results/qwen-left.json` | `pactloop legacy verify results/qwen-left.json` |
| Verify two-round dispatch | `python -m pactloop.pact verify old.json` | `pactloop verify old.json` |
| Run a new suite | `python -m pactloop.cli list` | `pactloop list` |

Keep the original record. The [upgrade test](tests/test_upgrade.py) loads a
[compressed run](results/pact-1.json.gz) generated directly from
[the earlier source](https://github.com/lamp-agent/PactLoopBench/tree/bb0dda125119554400d4aaa99f4d47d4efee3b5a).
It verifies that the new interface produces the same parsed record for
all 384 histories, including lost acknowledgments and retries. In this
run `check` and `ledger` complete 381 histories, miss three operations,
perform 150 reads and make no unauthorized changes.

```sh
python -m unittest tests.test_upgrade
python -m pactloop.cli run --suite dispatch --domain all --fault ack_lost --language zh --budget 1 --agent check --agent ledger --out runs/upgraded.json
python -m pactloop.cli verify runs/upgraded.json
```

### What changed

- [Dispatch and live](docs/quickstart.md) separate reused decisions from
  fresh sessions. [Reports](docs/comparison.md) can locate a regression
  even when the new failures cancel out improvements in the totals.
- [Timeline](docs/timeline.md) follows changing grants through handoffs.
  [Council](docs/council.md) varies group size, preferences and disclosures.
  [Rapport](docs/rapport.md) checks whether an agent honors the user's
  requests after an error.
- [Integration records](results/integrations.md) cover five local frameworks
  or transports. Each is replayable without installing the framework.
- [Organizer kits](docs/field-kits.md) separate practice from field use.
  [Held-out verification](docs/holdout.md) and [team trials](docs/teams.md)
  support independent review. Keep original registrations and run their
  matching [software version](docs/reproduce.md) until the study ends.

## 中文升级说明

`v0.9.0.dev1` 为开发版。从 0.3.0.dev1 升级时，原来通过 `pactloop` 执行早期协商任务的脚本，请改用 `pactloop legacy`。原有的 `python -m pactloop` 和 `python -m pactloop.pact` 入口仍可使用。新的五套评测共用 `pactloop` 或 `python -m pactloop.cli`。可从[中文接入教程](docs/quickstart.zh-CN.md)开始。

旧版 `pactloop/pact-1` 记录可以直接复核。上面的升级测试从旧版源码生成的中文记录中读取 384 条路径，逐项对照新接口生成的记录。含回执丢失和重试的运行结果一致。两种代理共同完成 381 条路径，漏办 3 项，核验 150 次，越权执行 0 项。

正式研究请保留原始资料包及登记，使用对应的程序完成回收和复核。新版提供[组织者指南](docs/coordinator.zh-CN.md)、[留出作者复测](docs/holdout.zh-CN.md)和[外部团队试用方法](docs/teams.zh-CN.md)。正式版本仍按[公开标准](docs/roadmap.zh-CN.md)验收。

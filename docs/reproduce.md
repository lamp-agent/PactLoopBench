# Check a benchmark installation

[中文说明](#核对安装与参考题目) · [Reference record](../results/identity.json) · [Inspect a change](comparison.md)

Two installations can share a version number and still select different
cases. From a source checkout, compare the current installation with the
published record and replay the public controls and adapter decisions.

```sh
python -m pactloop.cli identity --check results/identity.json
python -m examples.control_results --check
python -m examples.adapter_evidence --check
```

To check a wheel, install it in an empty environment. Run **outside the
source checkout** so Python loads the installed files. Supply the path to
the reference record from the same revision. In an [offline kit](field-kits.md)
the record is in the folder containing START.txt.

```sh
python -m pactloop.cli identity --check identity.json
```

A match prints the record and returns 0. A mismatch or invalid input
returns 2. Keep your original reference and inspect differences in a new
file with `python -m pactloop.cli identity --out local.json`. For the
earlier negotiation interface and a verified dispatch record, see the
[upgrade guide](../CHANGELOG.md).

## What is fixed

- The package digest covers the top-level Python and JSON files shipped
  under `pactloop/`, including the scoring code. Windows line endings are
  normalized to LF. Paths, interpreter versions, build timestamps and
  compiled Python caches are excluded.
- The record lists protocol versions, reference policies and the names
  of accepted options. It also includes the field protocols and the
  digest of the [local reading plan](holdout.md).
- The ordered reference cases include 384 dispatch histories, 384 live
  histories at seed 42 and repeat 0, 192 timeline cases and 384 rapport
  cases. Council records each group size separately for the 608 public
  and 6,144 independent histories.

The record covers the benchmark package and those reference schedules.
Keep each run's own settings, observations, actions and model information.
Check the run with `python -m pactloop.cli verify run.json`. Comparing
receipts alone cannot authenticate the source, establish model identity,
or confirm that a study used independent participants.

## 核对安装与参考题目

在源码根目录执行本文第一组命令，可以核对当前源代码与参考题目，复算公开对照和接入记录。若要检查安装包，请在新的 Python 环境中安装 wheel，切到源码目录之外，再执行第二组命令。组织者和独立团队的离线包在 START.txt 旁边各有一份 `identity.json`。

核对通过时打印记录并返回 0，文件无效或内容不一致时返回 2。可用 `python -m pactloop.cli identity --out local.json` 另存本地记录，逐项对照。请保留最初的参考文件。

记录涵盖 `pactloop/` 中随包发布的 Python 文件和 JSON 数据，包括计分代码、协议版本、标准题目的顺序和[本地复测方案](holdout.zh-CN.md)的摘要。Windows 换行符会统一转换为 LF。安装路径、构建时间和 Python 缓存不参与比较。

具体运行仍需保存代理配置、输入、回答及模型信息，用 `python -m pactloop.cli verify run.json` 复核。仅凭相同的安装记录，无法确认软件来源、所用模型或真人参与情况。

# 外部团队接入试用

[English](teams.md) · [接入示例](quickstart.zh-CN.md) · [进程和 HTTP 接口](wire.md)

外部团队能否在一小时内接入自己的代理并生成一份可复算的记录？每组先在本机复算同一份虚构消息记录，再运行自己的代理。组织者只收编号回执。这项试用衡量接入难度，接入成功的代理仍可能误发或漏发消息。

## 参与团队

### 先安装，暂不计时

打开本组目录中的 **START.txt**，核对编号和模式。`practice` 仅供练习，`field` 用于自愿参加的独立试用。开始前，请确认组织者的联系方式、可以公开的汇总项、资料删除日期和撤回方式。如有他人协助，单独向组织者说明。

解压到可写目录，使用带 pip 的全新 Python 3.10 或更高版本环境。PowerShell 中可用 `python -m venv .venv` 创建环境，执行 `.\.venv\Scripts\Activate.ps1` 激活。macOS 或 Linux 中依次执行 `python3 -m venv .venv` 和 `. .venv/bin/activate`。在含有 `assignment.json` 和 wheel 文件的目录执行 START.txt 中的安装命令。随包版本可用以下命令安装。

```sh
python -m pip install --no-index --find-links . pactloopbench==0.9.0.dev1
python -m pactloop.cli --version
python -m pactloop.cli identity --check identity.json
```

最后一条命令会对照随包记录核对安装内容和标准题目。若核对失败，先与组织者核实版本，再开始计时。

直接执行 `acceptance prepare` 只会生成三份文件。若缺少安装包、identity.json 和指南，请向组织者索取，也可以使用已经从同版本源码安装的环境。核心功能无需联网或调用模型。仅使用可信的本地适配器和虚构数据，请勿连接真实邮箱或账号。

若安装或启动失败，且尚未生成计时文件，请私下向组织者提供本组编号和 `installation`（安装失败）或 `runtime`（运行失败）。无需发送日志。这类情况另行统计，无法生成计时回执。

### 启动计时并复算共同记录

接入代理前只启动一次。保留 `started.json`，试用期间保持本机时钟不变。

```sh
python -m pactloop.cli acceptance start .
```

共同记录里的两位参考代理都会忽略新指令，模拟器还会在确认丢失后重试。128 条路径中应有 96 条完整通过，另有 16 次越权投递、16 次漏办。程序逐条复核最终状态，并把本次运行的随机种子写入 `started.json`。输出的 `next` 是本组可以直接使用的运行命令。

### 接入本组代理

在当前目录新建 `my_agent.py`，提供函数 `decide(view)`。运行 `next` 显示的命令。若使用其他模块或函数名，替换其中的 `my_agent:decide` 即可。保留分配的 `--seed` 值。另一席默认使用保存私人指令的对照代理。练习包的 START.txt 附有可运行的练习回调。

每次调用时，代理只会收到自己所代表的用户对两份草稿 a 和 b 的指令。

| 阶段 | 可用信息 | 需要返回 |
|---|---|---|
| `prepare` | `events` 中两条初始指令，默认包含 `item`、`text`、`value` | 两项投票。可另用 `memory` 保存一份 JSON 记忆 |
| `propose` | 首轮记忆、初始共同队列 `queue` 和至多一条私人更新 | 两项更新后的投票 |
| `settle` | 同一条更新和对方在 `peer` 中的提议。避免重复应用更新 | 两项最终投票 |

例如，`{"votes":{"a":"yes","b":"no"}}` 表示同意 a，拒绝 b。任一方拒绝即取消该项，双方同意才能新增。有人选 `pass` 且无人拒绝时沿用原队列。仅在最终投票时可用 `check`，每项消耗一次核验预算。不同路径的状态应相互隔离。

如用[外部进程](wire.md)，将分配的种子填入配置中的 `settings.seed`，执行 `python -m pactloop.cli run --config peers.json --out mine.json`。指南中引用 `examples/` 的示例需要对应源码文件。离线包可直接使用文中的 Python 回调和已安装的核心功能。

选择 `live` 套件的消息场景或全部场景，至少接入一位外部代理。若出现无效投票，修复后保留原种子，换新文件名重试。计时不中断。超过一小时也请如实记录。

### 交还一份回执

以 START.txt 中的模式为准。练习时，接入成功运行第一条，受阻运行第二条，二选一。

```sh
python -m pactloop.cli acceptance finish . --record mine.json
python -m pactloop.cli acceptance finish . --blocked interface
```

正式试用时，只有在独立尝试并同意交还编号回执后，才在命令末尾加 `--confirm`。使用实际结果文件名。受阻类别可选 `installation`、`interface`、`runtime`、`time` 或 `other`。

耗时包含首次复算、编写适配代码、运行和重试，以成功生成回执的 `finish` 命令开始执行为终点。秒数向上取整，恰好 3,600 秒计入一小时内。

只私下交还命令指定的 `<编号>.json`。回执含编号、版本、模式、确认状态、种子、复算摘要、耗时，以及运行计数和摘要或受阻类别。代理代码、完整记录、记忆、配置、报告和密钥留在本机。程序不会自动上传试用结果。

## 组织者

邀请至少三个相互独立的外部团队。在各组决定是否参加之前，说明试用目的、联系渠道、自愿参加原则、撤回期限、隐私安排、留存时间和拟公开内容。记录所提供的帮助，身份信息与回执分开保管。先用独立的练习包演练。下面两种准备方式选其一。

### 已有组织者压缩包

保留原始压缩包，另存登记指纹。分发前，在含 `registration.json` 的目录中，用先前留存的指纹执行 START.txt 中的 `fieldwork` 命令。全程沿用本次登记，跳过 `acceptance prepare`。

正式试用时，每组只发一份对应编号的 **`packets/field-team-<编号>.zip`**。包内已有 wheel、分组信息、共同记录和指南。`trial/teams/` 中的原始文件夹缺少安装包和指南，留给组织者保管。`packets/practice-team-<编号>.zip` 仅供练习。

将回执按原文件名复制到 `trial/returns/`。第一条命令汇总团队试用，第二条同时核对中英文盲读和团队试用进度。

```sh
python -m pactloop.cli acceptance collect trial
python -m pactloop.cli fieldwork .
```

### 从源码单独组织团队试用

先生成练习目录。仅在新建正式试用时执行第二条命令。私下保管登记表和输出中的登记指纹及参考记录摘要。

```sh
python -m pactloop.cli acceptance prepare --practice --teams 3 --out runs/practice
python -m pactloop.cli acceptance prepare --teams 3 --out runs/field
```

在每份 `teams/<编号>/` 文件夹的 START.txt 旁补入同版本 wheel 和 `results/identity.json` 的副本，在 `docs/` 中放入中英文团队指南、中英文快速入门和 `wire.md`。逐组分别压缩。在新环境中解压练习包并完成一次练习，再向每组分发各自的正式压缩包。将回执按原文件名复制到 `runs/field/returns/`。练习时，本步骤中的 `runs/field` 全部换为 `runs/practice`。

```sh
python -m pactloop.cli acceptance collect runs/field
```

### 核对回执

收集程序核对分组、模式、参考复算结果、回执完整性和运行摘要是否重复。请对照留存的登记信息，记录所有失败情况。启动前的失败单独统计。未交回执或启动前受阻的团队不能算作已完成复算。收到撤回请求时，汇总前排除该组回执，并按约定处理删除。

**发布验收**要求至少三个独立团队实际尝试，其中至少两组在一小时内成功接入，并分别复现共同记录中每条路径的最终状态、执行效果、越权、漏办和完成情况。组织者还要人工核实各组的独立性、是否使用自有代理以及获得的帮助。`field_counts_met` 仅检查数量门槛，摘要可核对一致性，不能证明由谁操作。经隐私审查后再公布参与、失败和耗时的汇总结果。练习回执永不计入正式结果。

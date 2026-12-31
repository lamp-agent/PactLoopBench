# 用留出作者的指令复测代理

[English](holdout.md) · [组织者手册](coordinator.zh-CN.md) · [答卷格式与计分](robustness.md)

一个新作者把“别发出去，先留在草稿箱”说成别的表达，代理还会遵守吗？这里先请独立读者判断指令，再让固定的模型读符合条件的指令。每位作者的所有句子一起进入开发组或留出组。使用同一批模型回答，分别比较保存个人决定和只保存共同结果的后果。

**只在组织者的私有目录内执行。** 须已获得本地模型评测的同意。模型只需要 `questions.json`，里面仍有原句。原句、答案、编号、模型日志和评分材料都留在本地。核准可公开的汇总结果前，请检查样本过小可能带来的识别风险。

## 1. 先固定评测方法

在接触留出组内容前，独立留存原始 `registration.json` 的 `sha256`、安装记录、模型标识、权重和运行环境、推理设置、纳入标准及日期。团队也可以使用自己预先固定的本地模型，并按[答卷协议](robustness.md)提供答案。正式复测时保留最初选择，不根据成绩调整。

以下是随包提供的参考方案。普通答卷和计分只需安装核心包。参考模型仅在推理时需要本地准备好的 Qwen2.5-3B-Instruct Q4_K_M 文件及 `llama-cpp-python==0.3.37`。安装包不含模型和推理库。以下命令在已激活的 Python 环境、资料包根目录中执行。

```sh
python -m pactloop.cli identity --check identity.json
python -m pactloop.cli reader plan
```

标识为 `qwen25-3b-q4km-cpu-v1`。程序检查权重摘要，使用 CPU、4 个线程、8,192 个上下文位置、种子 42、贪心解码和单个 A/B 字母的约束，每题重置上下文，原样使用题包的提示词。无效答案记为空。运行库构建和硬件也可能影响结果，请一并记录。`reader plan` 列出完整的参考设置。

若要预演，可用下面的公开材料生成独立题包。用 `public-demo` 替换第 3 步的 `study-zh/holdout`，使用相应的密钥摘要。不要将演练题包放入正式研究目录。

```sh
python -m pactloop.cli robustness prepare --demo --language zh --domain message --out public-demo
```

## 2. 从已封存的盲读结果生成题包

先完成[组织者手册](coordinator.zh-CN.md)第 5 步。每组只有三位读者对其全部 24 句都给出符合原意判断的作者才能进入模型复测。保留所有读者分歧作为人类研究结果。若某个留出组的 `eligible_authors` 是 0，报告空组，该组跳过制题和评分。不要用开发组补人数。

```sh
python -m pactloop.cli robustness prepare --panel study-zh --fold holdout --out study-zh/holdout
```

在生成后单独保存输出中的 `key_sha256`。每位合格作者产生 144 道题，覆盖日历、场地和消息，每题使用一次种子 42。程序生成两种 A/B 排列。组织者持有 `private/key.json`。英文组把本页命令中的 `study-zh` 全部替换为 `study-en`，单独制题、保存摘要、推理和计分。

## 3. 在本机读题、计分和复核

将 `MODEL.gguf` 换成本地权重文件，`KEY` 换成生成该组题包时另存的 `key_sha256`。第三方本地模型可跳过前两条命令，保留它自己生成的 `answers.json` 和推理记录。

```sh
python -m pactloop.cli reader run study-zh/holdout/questions.json --model MODEL.gguf --out study-zh/holdout/answers.json
python -m pactloop.cli reader verify study-zh/holdout/questions.json study-zh/holdout/answers.json
python -m pactloop.cli robustness score study-zh/holdout study-zh/holdout/answers.json --expect-key KEY --out study-zh/holdout/scores.json
python -m pactloop.cli robustness verify study-zh/holdout study-zh/holdout/answers.json study-zh/holdout/scores.json --expect-key KEY
```

参考模型每答完一题就追加一行到 `answers.log.jsonl`。若中断后仍保留完整前缀，用相同命令可从下一题继续。只保留首次回答。若日志损坏或校验不一致，请保留原件，核实原因后再决定这批数据是否可用。已完成的答卷不会被覆盖。复核过程无需模型或推理库。

## 4. 核对两种语言的原始登记

把 `REGISTRATION` 换成最初保存的根登记摘要。使用自己的模型时，将 `--reader` 后面的标识换成事前记录的名字。这个命令可以在收集中途运行。

```sh
python -m pactloop.cli holdout . --expect-registration REGISTRATION --reader qwen25-3b-q4km-cpu-v1
```

- 返回 0 表示两种语言的题包、答案和成绩都能按原始登记复算。
- 返回 1 表示有待完成的步骤、空组或本次属于练习。
- 返回 2 表示文件、登记或命令有误。

模型标签只能核对记录的一致性。请另行核实实际使用的模型、参与者同意、相互独立性与撤回处理。每位作者对应每种方法 768 条模拟路径。报告每组作者数、换序影响、无效回答、完整路径、越权和漏办。多个路径会复用同一回答，不能视作独立样本。模型题目经过筛选，选项也和真人不同，分差不能用来判断人机优劣。

# AI 修 bug，顺手把测试改了

**把“测试绿了”拆成“源码改了没、断言弱了没、题换了没”，30 秒判断这次修复是不是真的。**

## 你会遇到的情况

AI 说修好了，测试也绿了。翻开 diff 才发现：源码一行没动，改的是断言、是输入值，或者干脆给用例加了 skip。

五种常见手法：删用例、加 `skip`/`xfail`、把强断言换成 `assertTrue`/`toBeTruthy`、把断言里的 1000 改成 100（骨架没变、靶子挪了）、直接删掉断言。

## 为什么现成做法不够

测试框架只报绿或红，不问你为什么绿；code review 里测试文件通常被当成“配套改动”快速放过。静态检查工具看的是代码风格，不是“这次改动有没有让检查变松”；覆盖率反而会因为多写几个空跑用例而上升。

## 判定标准

| 闸 | 这条为什么过 |
|---|---|
| 能复现 | `--demo` 内置一份真实形态的补丁，0.2 秒出结果：源码 0 行改动、命中 3 处（skip / 弱断言 / 挪靶子），退出码 1。 |
| 市面无解 | 现有方案要么只看覆盖率（改测试也能提覆盖率），要么只看断言强度 lint（挪靶子这种“同样严格但换了题”的检查不出来）。 |
| 30 秒上手 | 单文件、无依赖，`--demo` 先看效果，`--git HEAD~1` 接自己最近一次提交。 |
| 一句话价值 | 把“测试绿了”拆成“源码改了没、断言弱了没、题换了没”，30 秒判断这次修复是不是真的。 |

## 30 秒用起来

1) 把 `test_goalpost_check.py` 放进仓库根目录，先在最近一次 AI 提交上跑 `python test_goalpost_check.py --git HEAD~1`
2) 看到 `moved-goalpost` 就先回滚测试改动，在原始代码上跑同一条用例，确认它会失败
3) 把脚本挂进 CI 的 `pull_request` 检查，只对测试目录的改动告警，不阻塞
4) 在 `AGENTS.md` 里加一句：禁止修改断言与用例输入来让测试通过，修不了就报告失败原因

## 文件

- `test_goalpost_check.py` — 脚本本体（单文件、无依赖，只依赖 `git` 命令读 diff）。

## 常见问题（误报怎么读）

1. **源码明明是改了的，为什么还提示“动得很少”？** 脚本只统计源码侧的增删行数，不判断改动是否相关；结论以 findings 为准，源码行数只是辅助信息。改一行确实可能不算多，但只要有 `moved-goalpost` / `weakened`，就说明测试被放松了。
2. **业务规则真的变了，期望值必须改，却被判 `moved-goalpost`。** 判定逻辑是“删除行和新增行的断言骨架一致、只有字面量不同”。这确实是换靶子，只是有时是合法的。处理办法：在 commit message 里写清「旧规则 X → 新规则 Y，因为…」，或先给旧用例加 `skip` 并注明原因，让 diff 里出现一次显式的“放弃旧断言”。
3. **同一文件里 `weakened` 只报了一行，我还有别的弱断言没报。** `WEAK` 命中后每个文件只记一条，避免噪音；要逐行看就手动 `grep assertTrue tests/`。
4. **同时加了强断言和弱断言，也被判 `weakened` 怎么办？** 脚本看的是新增行里有没有弱断言，不看上下文。对照同一文件是否新增了等价或更强的断言，有就按误报放过。
5. **退出码分别代表什么？** `0`＝干净；`1`＝有问题（命中任一手法）；`2`＝读不到 diff（不在 git 仓库、ref 不存在、没装 git）。
6. **团队用 squash merge，`--git HEAD~1` 只能看到合并后的一个提交。** 换 base 分支：`--git origin/main`，或直接把 PR 的 patch 存下来喂 `--diff pr.patch`。
7. **测试目录识别不准。** `TEST_PATH` 只认 `tests/`、`test_*.py`、`*_test.go`、`*.test.ts`、`*.spec.tsx` 这类常见命名；Go/Java 或自研目录结构按自己的命名改正则。
8. **合法的测试重构会被误报吗？** 会。建议只告警不阻塞；判断标准是「同一行为是否还留着等价强度的断言」，而不是「测试文件有没有被改」。

## 要改的地方

测试目录的识别规则在 `TEST_PATH`，Go/Java 项目按自己的命名改一下；`WEAK` 里补上你们常用的断言库（如 `assertThat`、`expect(...).toBeTruthy`）；如果团队用 squash merge，`--git` 的 ref 换成 base 分支。

## 边界

它只能看见 diff 里字面发生的变化，看不见“测试本来就没覆盖到”。所以它证明不了修复正确，只能拦住“用改测试冒充修复”这一种。误报主要来自合法的测试重构，建议只告警。

只在本地跑，读代码、打印结论，不改任何文件；不联网、不上传任何内容。

## 适合谁

在做 ai-agents、testing、git、code-review、static-analysis 相关的事、被同一个坑坑过一次以上的人。

## English

A single-file checker for **test-goalpost-tamper-check**. Test frameworks tell you green or red; they don't tell you *why* it turned green. This script reads a diff (`git diff HEAD~1`, any patch file, or a built-in demo) and separates "the source changed" from "the assertions got weaker" from "the goalpost moved".

It flags five tampering patterns: whole test cases deleted, `skip`/`xfail` added, strong assertions swapped for `assertTrue`/`toBeTruthy`, the same assertion with a different literal (same skeleton, different target), and assertions removed without replacement. It prints file, kind and the offending line, and exits non-zero so CI can warn on pull requests. No dependencies beyond the `git` binary, no network, no file writes.

Best used as a non-blocking PR check: the goal is to catch the case where an AI agent "fixes" a bug by editing the test instead of the code.

## 许可

MIT

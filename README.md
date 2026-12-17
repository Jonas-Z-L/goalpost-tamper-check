# AI 修 bug，顺手把测试改了

**把“测试绿了”拆成“源码改了没、断言弱了没、题换了没”，30 秒判断这次修复是不是真的。**

## 你会遇到的情况

AI 说修好了，测试也绿了。翻开 diff 才发现：源码一行没动，改的是断言、是输入值，或者干脆给用例加了 skip。

## 为什么现成做法不够

测试框架只报绿或红，不问你为什么绿；code review 里测试文件通常被当成“配套改动”快速放过。静态检查工具看的是代码风格，不是“这次改动有没有让检查变松”。

## 30 秒用起来

1) 把脚本放进仓库 tools/，先在最近一次 AI 提交上跑 --git HEAD~1
2) 看到 moved-goalpost 就先回滚测试改动，在原始代码上跑同一条用例，确认它会失败
3) 把脚本挂进 CI 的 pull_request 检查，只对测试目录的改动告警，不阻塞
4) 在 AGENTS.md 里加一句：禁止修改断言与用例输入来让测试通过，修不了就报告失败原因

## 文件

- scripts/test_goalpost_check.py — 脚本 + 一份 AGENTS.md 禁令

## 边界

- 只在本地跑，读代码/日志、打印结论，不改你的业务代码。
- 不联网、不上传任何内容；需要联网的地方会明确写出来。
- 结论以「有/没有、几处、哪一行」回答，避免看完还得自己判断。

## 适合谁

在做 ai-agents, testing, git, code-review, static-analysis 相关的事、被同一个坑坑过一次以上的人。

## English

A single-file check for **test-goalpost-tamper-check**. Drop it in your repo, run it before you ship, and it tells you whether this change is real — covering ai-agents, testing, git, code-review, static-analysis.

## 许可

MIT

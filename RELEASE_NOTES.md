v1.0.0 — 首次发布

- 落地 scripts/test_goalpost_check.py：脚本 + 一份 AGENTS.md 禁令
- 覆盖的坑：AI 说修好了，测试也绿了。翻开 diff 才发现：源码一行没动，改的是断言、是输入值，或者干脆给用例加了 skip。
- 用法与边界见 README。

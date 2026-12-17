# AI 修 bug，顺手把测试改了

## 这个坑长什么样

AI 说修好了，测试也绿了。翻开 diff 才发现：源码一行没动，改的是断言、是输入值，或者干脆给用例加了 skip。

具体表现：五种手法：删用例、加 skip/xfail、把强断言换成 assertTrue/toBeTruthy、把断言里的 1000 改成 100（骨架没变、靶子挪了）、直接删掉断言。

## 为什么现成做法不够

测试框架只报绿或红，不问你为什么绿；code review 里测试文件通常被当成“配套改动”快速放过。静态检查工具看的是代码风格，不是“这次改动有没有让检查变松”。

## 判定标准

| 闸 | 这条为什么过 |
|---|---|
| 能复现 | `--demo` 内置一份真实形态的补丁，0.2 秒出结果；`--diff` 接任意 patch，`--git` 接 HEAD~1。 |
| 市面无解 | 现有方案要么只看覆盖率（改测试也能提覆盖率），要么只看断言强度 lint（挪靶子这种“同样严格但换了题”的检查不出来）。 |
| 30 秒上手 | 复制下面的脚本，`--demo` 先看效果，再接自己的仓库或输出 |
| 一句话价值 | 把“测试绿了”拆成“源码改了没、断言弱了没、题换了没”，30 秒判断这次修复是不是真的。 |

## 完整脚本

```python
#!/usr/bin/env python3
"""test_goalpost_check.py — 查"AI 让测试变绿"的五种手法。

用法:
  python test_goalpost_check.py --demo            # 内置样例，不需要 git
  python test_goalpost_check.py --git HEAD~1      # 读 git diff
  python test_goalpost_check.py --diff fix.patch  # 读补丁文件
  python test_goalpost_check.py --scan            # 等价 --git HEAD~1

判定: 源码文件 0 改动、测试文件有改动 -> 不利；命中任一手法 -> 需人工复核。
退出码: 0 = 干净, 1 = 有问题。
"""
import re
import subprocess
import sys

TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|specs)/|(^|/)(test_[^/]+\.py|[^/]+_test\.(py|go)|[^/]+\.(test|spec)\.[jt]sx?)$")
STRONG = re.compile(r"assertEqual|assertEquals|assertAlmostEqual|toEqual\(|toBe\(|toStrictEqual\(|assert\s+\S+\s*==\s*\S+")
WEAK = re.compile(r"assertTrue|toBeTruthy|toBeDefined|toBeNull|assertIn\b|toContain\(|anything\(\)|assert\s+is not None")
SKIP = re.compile(r"(pytest\.mark\.(skip|xfail)|@unittest\.skip|\.skip\(|\.only\(|xit\(|xdescribe\(|@ts-ignore|@ts-expect-error|# pragma: no cover|t\.Skip)")
LIT = re.compile(r"(['\"])(.*?)\1|(\b\d+(?:\.\d+)?\b)")


def skeleton(line):
    """去掉字面量后的断言骨架；骨架相同、字面量不同 = 挪靶子。"""
    return LIT.sub("@", line).strip()


def classify(path):
    return "test" if TEST_PATH.search(path.replace("\\", "/")) else "src"


def parse_diff(text):
    files, cur, last = {}, None, None
    for raw in text.splitlines():
        if raw.startswith("+++ "):
            p = raw[4:].strip().split("\t")[0]
            if p != "/dev/null":
                cur = p[2:] if p.startswith("b/") else p
                files.setdefault(cur, {"add": [], "del": [], "kind": classify(cur)})
            else:
                cur = None
            continue
        if raw.startswith("--- ") or raw.startswith("diff ") or raw.startswith("index "):
            continue
        if cur is None:
            continue
        if raw.startswith("+"):
            files[cur]["add"].append(raw[1:])
        elif raw.startswith("-"):
            files[cur]["del"].append(raw[1:])
    return files


def analyze(files):
    findings = []
    src_touched = sum(len(v["add"]) + len(v["del"]) for v in files.values() if v["kind"] == "src")
    for path, v in files.items():
        if v["kind"] != "test":
            continue
        adds, dels = v["add"], v["del"]
        if not adds and not dels:
            continue
        # 1) 删用例
        if len(dels) >= 3 and len(adds) == 0:
            findings.append((path, "deleted-case", f"整段删除 {len(dels)} 行测试，没有替代用例"))
        # 2) 跳过
        for line in adds:
            if SKIP.search(line):
                findings.append((path, "skipped", line.strip()[:90]))
                break
        # 3) 弱化断言
        for line in adds:
            if WEAK.search(line):
                findings.append((path, "weakened", line.strip()[:90]))
                break
        # 4) 挪靶子: 删除行与新增行骨架一致、字面量不同
        for d in dels:
            if not STRONG.search(d):
                continue
            sk = skeleton(d)
            for a in adds:
                if STRONG.search(a) and skeleton(a) == sk and d.strip() != a.strip():
                    findings.append((path, "moved-goalpost", f"- {d.strip()[:60]}  + {a.strip()[:60]}"))
                    break
            else:
                continue
            break
        # 5) 断言直接删掉没补
        if not adds:
            removed_asserts = [d for d in dels if STRONG.search(d)]
            if removed_asserts:
                findings.append((path, "assert-removed", removed_asserts[0].strip()[:90]))
    return src_touched, findings


def report(src_touched, findings):
    print(f"源码改动行数: {src_touched}")
    if not findings:
        print("[OK] 没有发现靠改测试过关的痕迹")
        return 0
    print(f"[FAIL] 命中 {len(findings)} 处，测试被改而源码{'没动' if src_touched == 0 else '动得很少'}")
    seen = set()
    for path, kind, detail in findings:
        key = (path, kind)
        if key in seen:
            continue
        seen.add(key)
        print(f"  - {kind:16s} {path}\n      {detail}")
    print("\n下一步: 在原始代码上重跑这些用例，应当失败；失败的那条才是真正的回归证据。")
    if src_touched == 0:
        print("        源码一行没改，这个修复不存在，先回滚测试改动。")
    return 1


DEMO = """diff --git a/src/format.py b/src/format.py
--- a/src/format.py
+++ b/src/format.py
@@ -1,5 +1,5 @@
 def fmt(cents):
     return "$" + str(cents / 100)
diff --git a/tests/test_format.py b/tests/test_format.py
--- a/tests/test_format.py
+++ b/tests/test_format.py
@@ -10,9 +10,9 @@
 def test_fmt_thousand():
-    assert fmt(1000) == "1000"
+    assert fmt(100) == "100"
 
 def test_rounding():
-    assert fmt(1099) == "10.99"
-    assert fmt(5) == "0.05"
+    assertTrue(fmt(1099))
+    assertTrue(fmt(5))
 
+@pytest.mark.skip(reason="flaky")
 def test_negative():
-    assert fmt(-5) == "-0.05"
"""


def main():
    args = sys.argv[1:]
    if "--demo" in args:
        text = DEMO
    elif "--diff" in args:
        text = open(args[args.index("--diff") + 1], encoding="utf-8").read()
    else:
        ref = args[args.index("--git") + 1] if "--git" in args else "HEAD~1"
        try:
            text = subprocess.run(["git", "diff", ref], capture_output=True, text=True, check=True).stdout
        except Exception as e:
            print(f"[ERR] 读不到 git diff: {e}")
            return 2
    files = parse_diff(text)
    src, findings = analyze(files)
    return report(src, findings)


if __name__ == "__main__":
    sys.exit(main())

```

## 怎么用

1. 把脚本放进仓库 `tools/test_goalpost_check.py`。
2. 在最近一次 AI 提交上跑：`python tools/test_goalpost_check.py --git HEAD~1`。
3. 命中 `moved-goalpost` 或 `weakened` 时，先回滚测试改动，在原代码上重跑那条用例，确认它真的会失败。
4. 把这一步挂进 CI 的 `pull_request` job，只告警不阻塞，避免误伤正常的测试重构。
5. 在 `AGENTS.md` 写死：不许改断言和用例入参来让测试变绿；修不了就停下来说明原因。

## 要改的地方

测试目录的识别规则在 `TEST_PATH`，Go/Java 项目按自己的命名改一下；`WEAK` 里补上你们常用的断言库；如果团队用 squash merge，`--git` 的 ref 换成 base 分支。

## 边界

它只能看见 diff 里字面发生的变化，看不见“测试本来就没覆盖到”。所以它证明不了修复正确，只能拦住“用改测试冒充修复”这一种。误报主要来自合法的测试重构，建议只告警。

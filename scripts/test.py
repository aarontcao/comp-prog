#!/usr/bin/env python3
"""End-to-end verification suite for comp-prog tooling, templates, and pinned libraries."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "bin"
# Allow extra headroom on macOS where first-exec scanning of fresh binaries can stall 5-11s.
RUN_TIMEOUT = "20" if sys.platform == "darwin" else "5"


@contextmanager
def temp_workdir(prefix: str) -> Iterator[Path]:
    """Create a temporary test workspace (repo-local on macOS to avoid /var/folders exec stalls)."""
    base: Path | None = None
    if sys.platform == "darwin":
        base = REPO_ROOT / ".cp_test_tmp"
        base.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix=prefix, dir=base) as tmp:
            yield Path(tmp)
    finally:
        if base is not None:
            try:
                base.rmdir()
            except OSError:
                pass


def run(cmd: list[str], *, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["CP_ROOT"] = str(REPO_ROOT)
    env["NO_COLOR"] = "1"
    res = subprocess.run(
        cmd,
        cwd=str(cwd or REPO_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    if check and res.returncode != 0:
        raise AssertionError(
            f"Command failed (rc={res.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    return res


def test_deps_verify() -> None:
    res = run([sys.executable, str(BIN / "cp_deps"), "verify"])
    for name in ("neal", "kactl", "benq"):
        assert f"[OK] {name}:" in res.stdout, f"Missing [OK] for {name}: {res.stdout}"


def test_snippets_check() -> None:
    run([sys.executable, str(BIN / "cp_gen_snippets")])
    res = run([sys.executable, str(BIN / "cp_gen_snippets"), "--check"])
    assert "Snippets up to date" in res.stdout
    data = json.loads((REPO_ROOT / ".vscode" / "cp.code-snippets").read_text(encoding="utf-8"))
    prefixes = {entry["prefix"].split("_", 1)[0] for entry in data.values()}
    assert {"custom", "neal", "kactl", "benq"}.issubset(prefixes), f"Missing library prefixes: {prefixes}"


def test_compilers_and_sanitizers() -> None:
    modes: list[list[str]] = [[]]
    has_clang = bool(
        shutil.which("clang++-22")
        or shutil.which("clang++-21")
        or shutil.which("clang++-20")
        or shutil.which("clang++-19")
        or shutil.which("clang++")
    )
    if has_clang:
        modes.append(["--clang"])

    with temp_workdir("cp_test_comp_") as td:
        # 1. Valid multi-test solution testing dbg() with pair<vector<int>, int> and empty tuple<>
        sol = (REPO_ROOT / "templates" / "cf_multi.cc").read_text(encoding="utf-8")
        sol = sol.replace(
            "void run_case() {\n    \n}",
            "void run_case() {\n"
            "    int n;\n"
            "    cin >> n;\n"
            "    vector<int64_t> a(n);\n"
            "    for (auto &x : a) cin >> x;\n"
            "    pair<vector<int64_t>, int> pv{a, n};\n"
            "    tuple<> empty_t{};\n"
            "    if (n > 0) dbg(n, pv, empty_t);\n"
            "    cout << accumulate(a.begin(), a.end(), int64_t{0}) << '\\n';\n"
            "}",
        )
        (td / "A.cc").write_text(sol, encoding="utf-8")
        (td / "A-1.in").write_text("2\n3\n1 2 3\n2\n10 20\n", encoding="utf-8")
        (td / "A-1.out").write_text("6\n30\n", encoding="utf-8")

        # 2. Positive control: out-of-bounds vector access must crash in debug mode
        oob = (REPO_ROOT / "templates" / "cf_single.cc").read_text(encoding="utf-8").replace(
            "void run_case() {\n    \n}",
            "void run_case() {\n"
            "    volatile int idx = 5;\n"
            "    vector<int> v(3, 42);\n"
            "    cout << v[idx] << '\\n';\n"
            "}",
        )
        (td / "OOB.cc").write_text(oob, encoding="utf-8")
        (td / "OOB-1.in").write_text("\n", encoding="utf-8")
        (td / "OOB-1.out").write_text("0\n", encoding="utf-8")

        for extra in modes:
            res = run([sys.executable, str(BIN / "runsamples"), "-t", RUN_TIMEOUT, *extra, "A"], cwd=td)
            assert "ALL PASSED (1/1)" in res.stdout, res.stdout
            assert "Memory:" in res.stdout and "Time:" in res.stdout, res.stdout
            assert "--- stderr (dbg) ---" in res.stdout, res.stdout

            res_fast = run([sys.executable, str(BIN / "runsamples"), "-t", RUN_TIMEOUT, "--fast", *extra, "A"], cwd=td)
            assert "ALL PASSED (1/1)" in res_fast.stdout, res_fast.stdout
            assert "--- stderr (dbg) ---" not in res_fast.stdout, res_fast.stdout

            res_oob = run([sys.executable, str(BIN / "runsamples"), "-t", RUN_TIMEOUT, *extra, "OOB"], cwd=td, check=False)
            assert res_oob.returncode != 0, f"OOB unexpectedly passed under {extra}: {res_oob.stdout}"
            assert "RTE" in res_oob.stdout, res_oob.stdout


def test_cross_library_compiles() -> None:
    snippets = json.loads((REPO_ROOT / ".vscode" / "cp.code-snippets").read_text(encoding="utf-8"))

    def unescape_snippet(title: str) -> str:
        body = snippets[title]["body"]
        return "\n".join(ln.replace("\\}", "}").replace("\\$", "$").replace("\\\\", "\\") for ln in body)

    with temp_workdir("cp_test_libs_") as td:
        base = (REPO_ROOT / "templates" / "cf_single.cc").read_text(encoding="utf-8")

        # Neal: output_vector.cc + miller_rabin.cc
        out_vec = unescape_snippet("neal: miscellaneous/output_vector.cc")
        mr = unescape_snippet("neal: number_theory/miller_rabin.cc")
        neal_src = base.replace(
            "void run_case() {\n    \n}",
            out_vec + "\n\n" + mr + "\n\nvoid run_case() {\n"
            "    vector<int> primes = {2, 3, 5, 97};\n"
            "    for (int p : primes) assert(miller_rabin(p));\n"
            "    output_vector(primes);\n"
            "}",
        )
        (td / "N.cc").write_text(neal_src, encoding="utf-8")
        (td / "N-1.in").write_text("\n", encoding="utf-8")
        (td / "N-1.out").write_text("2 3 5 97\n", encoding="utf-8")
        run([sys.executable, str(BIN / "runsamples"), "-t", RUN_TIMEOUT, "N"], cwd=td)

        # KACTL: kactl_macros.h + UnionFind.h
        kactl_shim = unescape_snippet("custom: kactl_macros.h")
        uf = unescape_snippet("kactl: data-structures/UnionFind.h")
        kactl_src = base.replace(
            "void run_case() {\n    \n}",
            kactl_shim + "\n\n" + uf + "\n\nvoid run_case() {\n"
            "    UF uf(4);\n"
            "    uf.join(0, 1); uf.join(1, 2);\n"
            "    cout << (uf.sameSet(0, 2) ? 1 : 0) << ' ' << uf.size(0) << '\\n';\n"
            "}",
        )
        (td / "K.cc").write_text(kactl_src, encoding="utf-8")
        (td / "K-1.in").write_text("\n", encoding="utf-8")
        (td / "K-1.out").write_text("1 3\n", encoding="utf-8")
        run([sys.executable, str(BIN / "runsamples"), "-t", RUN_TIMEOUT, "K"], cwd=td)

        # Benq: benq_macros.h + DSU (7.6).h
        benq_shim = unescape_snippet("custom: benq_macros.h")
        dsu = unescape_snippet("benq: graphs (12)/DSU/DSU (7.6).h")
        benq_src = base.replace(
            "void run_case() {\n    \n}",
            benq_shim + "\n\n" + dsu + "\n\nvoid run_case() {\n"
            "    DSU d; d.init(4);\n"
            "    d.unite(0, 1); d.unite(1, 3);\n"
            "    cout << (d.sameSet(0, 3) ? 1 : 0) << ' ' << d.size(0) << '\\n';\n"
            "}",
        )
        (td / "B.cc").write_text(benq_src, encoding="utf-8")
        (td / "B-1.in").write_text("\n", encoding="utf-8")
        (td / "B-1.out").write_text("1 3\n", encoding="utf-8")
        run([sys.executable, str(BIN / "runsamples"), "-t", RUN_TIMEOUT, "B"], cwd=td)


def test_cf_sample_gen_and_runsamples_modes() -> None:
    # Include void HTML tags (<meta>, <img>, <br>, <hr>) and literal &lt; entity to verify parser correctness.
    sample_html = """<!doctype html>
<html><head><meta charset="utf-8"><link rel="stylesheet" href="x.css"></head><body>
<div class="problem-statement">
  <div class="header"><div class="title">A. Multi Case</div></div>
  <div class="input-specification"><img src="x.png">The first line contains a single integer t (1 <= t <= 100) - the number of test cases.<br>Next lines follow.<hr></div>
  <div class="sample-tests"><div class="sample-test">
    <div class="input"><div class="title">Input</div><pre><div class="test-example-line">2</div><div class="test-example-line">&amp;lt;</div><div class="test-example-line">7</div></pre></div>
    <div class="output"><div class="title">Output</div><pre>6<br>14</pre></div>
  </div></div>
</div>
<div class="problem-statement">
  <div class="header"><div class="title">B. Single Case</div></div>
  <div class="input-specification">The only line contains a single integer n.</div>
  <div class="sample-tests"><div class="sample-test">
    <div class="input"><div class="title">Input</div><pre>5
</pre></div>
    <div class="output"><div class="title">Output</div><pre>2.50000000
</pre></div>
  </div></div>
</div>
</body></html>
"""
    with temp_workdir("cp_test_cf_") as td:
        html_file = td / "Problems - Codeforces.html"
        html_file.write_text(sample_html, encoding="utf-8")

        run([sys.executable, str(BIN / "cf_sample_gen"), str(html_file), "-o", str(td)])
        assert (td / "A.cc").is_file() and (td / "B.cc").is_file()
        assert "cin >> tests;" in (td / "A.cc").read_text(encoding="utf-8")
        assert "cin >> tests;" not in (td / "B.cc").read_text(encoding="utf-8")
        # Must unescape &amp;lt; once to &lt;, not double-unescape to <.
        assert (td / "A-1.in").read_text(encoding="utf-8") == "2\n&lt;\n7\n"
        assert (td / "A-1.out").read_text(encoding="utf-8") == "6\n14\n"

        # Float tolerance check on B, plus reject finite vs inf
        b_src = (td / "B.cc").read_text(encoding="utf-8").replace(
            "void run_case() {\n    \n}",
            "void run_case() { int n; cin >> n; cout << fixed << setprecision(7) << (n / 2.0 + 1e-7) << '\\n'; }",
        )
        (td / "B.cc").write_text(b_src, encoding="utf-8")
        res_wa = run([sys.executable, str(BIN / "runsamples"), "-t", RUN_TIMEOUT, "B"], cwd=td, check=False)
        assert res_wa.returncode != 0 and "Wrong Answer" in res_wa.stdout
        res_flt = run([sys.executable, str(BIN / "runsamples"), "-t", RUN_TIMEOUT, "--float", "1e-6", "B"], cwd=td)
        assert "ALL PASSED (1/1)" in res_flt.stdout

        (td / "B-2.in").write_text("5\n", encoding="utf-8")
        (td / "B-2.out").write_text("inf\n", encoding="utf-8")
        res_inf = run([sys.executable, str(BIN / "runsamples"), "-t", RUN_TIMEOUT, "--float", "1e-6", "-s", "2", "B"], cwd=td, check=False)
        assert res_inf.returncode != 0 and "Wrong Answer" in res_inf.stdout

        # TLE check
        tle_src = (REPO_ROOT / "templates" / "cf_single.cc").read_text(encoding="utf-8").replace(
            "void run_case() {\n    \n}",
            "void run_case() { volatile uint64_t x = 0; while (true) { x = x + 1; } }",
        )
        (td / "T.cc").write_text(tle_src, encoding="utf-8")
        (td / "T-1.in").write_text("\n", encoding="utf-8")
        (td / "T-1.out").write_text("\n", encoding="utf-8")
        res_tle = run([sys.executable, str(BIN / "runsamples"), "--fast", "-t", "0.3", "T"], cwd=td, check=False)
        assert res_tle.returncode != 0 and "TLE" in res_tle.stdout


def test_leetcode_and_copy() -> None:
    with temp_workdir("cp_test_lc_") as td:
        lc_code = """#ifdef LOCAL
#include "lc_prelude.h"
#else
// kept else branch
#endif

class Solution {
public:
    vector<int> inorderTraversal(TreeNode* root) {
        vector<int> res;
        auto dfs = [&](auto&& self, TreeNode* node) -> void {
            if (!node) return;
            self(self, node->left);
            res.push_back(node->val);
            self(self, node->right);
        };
        dfs(dfs, root);
        return res;
    }
};

#ifdef LOCAL
int main() {
    Solution sol;
    auto root = lc::read<TreeNode*>();
    auto grid = lc::read<vector<vector<int>>>();
    auto label = lc::read<string>();
    auto ch = lc::read<char>();
    assert(grid.size() == 2 && label == "ok" && ch == '\\n');
    vector<TreeNode*> trees = {root};
    ostringstream oss;
    lc::write("hello", oss);
    assert(oss.str() == "\\"hello\\"");
    ostringstream oss_t;
    lc::write(trees, oss_t);
    assert(oss_t.str() == "[[1,null,2,3]]");
    // Verify delete on parsed ListNode* is legal (heap-allocated like LeetCode)
    auto head = lc::read<ListNode*>();
    while (head) { auto *nxt = head->next; delete head; head = nxt; }
    lc::println(sol.inorderTraversal(root));
}
#endif
"""
        (td / "Q1.cc").write_text(lc_code, encoding="utf-8")
        (td / "Q1-1.in").write_text('[1,null,2,3]\n[[1,2],[3,4]]\n"ok"\n\'\\n\'\n[10,20]\n', encoding="utf-8")
        (td / "Q1-1.out").write_text("[1,3,2]\n", encoding="utf-8")

        res = run([sys.executable, str(BIN / "runsamples"), "-t", RUN_TIMEOUT, "Q1"], cwd=td)
        assert "ALL PASSED (1/1)" in res.stdout

        copied = run([sys.executable, str(BIN / "cp_copy"), "--stdout", "Q1"], cwd=td).stdout
        assert "class Solution" in copied
        assert "// kept else branch" in copied
        assert "#endif" not in copied
        assert "lc_prelude.h" not in copied
        assert "int main()" not in copied


def test_stress_and_hash_and_listen() -> None:
    with temp_workdir("cp_test_extra_") as td:
        shutil.copyfile(REPO_ROOT / "templates" / "stress_gen.cc", td / "gen.cc")
        shutil.copyfile(REPO_ROOT / "templates" / "stress_brute.cc", td / "brute.cc")

        buggy = (REPO_ROOT / "templates" / "stress_brute.cc").read_text(encoding="utf-8").replace(
            "cout << accumulate(a.begin(), a.end(), int64_t{0}) << '\\n';",
            "auto s = accumulate(a.begin(), a.end(), int64_t{0}); cout << (s % 2 ? s + 1 : s) << '\\n';",
        )
        (td / "A.cc").write_text(buggy, encoding="utf-8")
        res = run([sys.executable, str(BIN / "cp_stress"), "A", "brute", "gen", "-n", "20", "-t", RUN_TIMEOUT], cwd=td, check=False)
        assert res.returncode != 0 and "FAIL:" in res.stdout
        assert (td / "A-fail.in").is_file() and (td / "A-fail.out").is_file()

        # cp_hash invariance with C++14 digit separators (odd number of apostrophes!)
        (td / "H1.cc").write_text("const int MOD = 1'000'000'007;\nint add(int a, int b) { return (a + b) % MOD; }\n", encoding="utf-8")
        (td / "H2.cc").write_text("/* block */\nconst int MOD = 1'000'000'007; // prime\nint add(int a, int b)\n{\n return (a+b)%MOD;\n}\n", encoding="utf-8")
        h1 = run([sys.executable, str(BIN / "cp_hash"), "H1"], cwd=td).stdout.strip()
        h2 = run([sys.executable, str(BIN / "cp_hash"), "H2"], cwd=td).stdout.strip()
        assert len(h1) == 6 and h1 == h2, f"Hash mismatch: {h1} vs {h2}"

        tr = run([sys.executable, str(BIN / "cp_troubleshoot"), "wa"]).stdout
        assert "Wrong answer" in tr

        # cp_listen: verify invalid payload returns 400 and valid payload succeeds cleanly
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()

        listen_dir = td / "listen_out"
        proc = subprocess.Popen(
            [sys.executable, str(BIN / "cp_listen"), "--port", str(port), "--out-dir", str(listen_dir), "--once"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env={**os.environ, "CP_ROOT": str(REPO_ROOT)},
        )
        # First send a bad payload (non-object JSON) and verify 400 without killing --once server
        bad_checked = False
        for _ in range(30):
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/",
                    data=b"[1,2,3]",
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    urllib.request.urlopen(req, timeout=1.0)
                    raise AssertionError("Expected HTTP 400 on invalid payload")
                except urllib.error.HTTPError as err:
                    assert err.code == 400
                    bad_checked = True
                    break
            except urllib.error.URLError:
                time.sleep(0.1)
        assert bad_checked, "Failed to test HTTP 400 rejection on cp_listen"

        payload = json.dumps({
            "name": "C. Sample Listen",
            "group": "Codeforces - ..",
            "url": "https://codeforces.com/contest/2167/problem/C",
            "tests": [{"input": "1\n3\n", "output": "3\n"}],
        }).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            assert resp.status == 200
        proc.wait(timeout=5)
        assert (listen_dir / "C.cc").is_file()
        assert (listen_dir / "C-1.in").read_text(encoding="utf-8") == "1\n3\n"
        assert (listen_dir / "C-1.out").read_text(encoding="utf-8") == "3\n"


def main() -> int:
    tests = [
        ("deps_verify", test_deps_verify),
        ("snippets_check", test_snippets_check),
        ("compilers_and_sanitizers", test_compilers_and_sanitizers),
        ("cross_library_compiles", test_cross_library_compiles),
        ("cf_sample_gen_and_runsamples_modes", test_cf_sample_gen_and_runsamples_modes),
        ("leetcode_and_copy", test_leetcode_and_copy),
        ("stress_and_hash_and_listen", test_stress_and_hash_and_listen),
    ]
    for name, fn in tests:
        print(f"[RUN]  {name} ...", flush=True)
        fn()
        print(f"[PASS] {name}", flush=True)
    print(f"\nAll {len(tests)} verification suites passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

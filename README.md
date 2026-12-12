# comp-prog

Modern C++23 competitive programming workflow modeled on Neal Wu's contest setup. It combines pinned algorithm libraries from Neal Wu, KACTL, and Benq with zero-dependency CLI tools for Codeforces, AtCoder, LeetCode, CSES, and USACO.

## Quick start

Clone with submodules and run the idempotent bootstrapper:

```bash
git clone --recurse-submodules https://github.com/aarontcao/comp-prog.git ~/github/comp-prog
cd ~/github/comp-prog
./scripts/setup.sh
./scripts/setup.sh --check
```

Open a new shell (or run `source ~/github/comp-prog/bin/cp_env.sh`) to load `CP_ROOT`, `PATH`, and aliases (`cpcd`, `rs`, `rsf`, `cpr`, `cpc`, `cph`, `cpt`).

## Contest workflows

### Codeforces (saved HTML, Neal Wu style)

1. Run `cp_new cf Round-1062` and enter the folder.
2. Open `codeforces.com/contest/<id>/problems` in a browser and save the page as `Problems - Codeforces.html`.
3. Run `cf_sample_gen` to extract `A-1.in/.out` sample pairs and generate `A.cc` through the last problem with multi-test detection.
4. Edit `A.cc`, test with `rs A` (debug mode with ASan, UBSan, and `_GLIBCXX_DEBUG`) or `rsf A` (fast `-O2` mode), and copy with `cpc A`.

### Competitive Companion (Codeforces, AtCoder, LeetCode, CSES, USACO)

Start `cp_listen` on port `10043` and click the Competitive Companion browser extension. Over SSH, forward the port with `ssh -R 10043:127.0.0.1:10043 <host>`.

### LeetCode contests

1. Run `cp_new lc Weekly-480`.
2. Edit `Q1.cc`. Keep `class Solution` outside `#ifdef LOCAL` and put the test driver inside `#ifdef LOCAL`.
3. Add sample inputs in LeetCode JSON format (such as `[1,null,2,3]`) with `cp_add_sample Q1`, then run `rs Q1`.
4. Run `cpc Q1` to copy the file with `#ifdef LOCAL` blocks stripped for submission.

## CLI tools

All tools in `bin/` require Python 3.11+ standard library only:

| Tool | Purpose |
| --- | --- |
| `runsamples` (`rs`, `rsf`) | Compile C++23 with binary caching, print wall time and peak RSS via `wait4`, show `dbg()` stderr, and compare sample outputs (`--clang`, `--fast`, `--float`, `--exact`, `-c`). |
| `cf_sample_gen` | Parse saved `Problems - Codeforces.html` into `<stem>-k.in/.out` and starter `.cc` files. |
| `cp_new` | Scaffold `cf`, `atcoder`, `lc`, `cses`, `usaco`, or `practice` contest directories. |
| `cp_listen` | Competitive Companion HTTP listener on `127.0.0.1:10043`. |
| `cp_run` (`cpr`) | Compile and run interactively against stdin. |
| `cp_stress` | Stress-test a solution against a brute force and random generator, saving failures to `<stem>-fail.in`. |
| `cp_copy` (`cpc`) | Copy source via OSC 52 (over SSH/tmux), `pbcopy`, `wl-copy`, or `xclip`. Strips `#ifdef LOCAL` for LeetCode files. |
| `cp_add_sample` | Append the next `<stem>-k.in` and `<stem>-k.out` pair. |
| `cp_hash` (`cph`) | Print the 6-character KACTL/Benq comment- and whitespace-invariant MD5 hash. |
| `cp_troubleshoot` (`cpt`) | Show Benq/KACTL contest debugging checklists (`wa`, `tle`, `mle`, `rte`, `geo`, `pre`, `all`). |
| `cp_gen_snippets` | Generate local `.vscode/cp.code-snippets` from the four library trees declared in `deps.json`. |
| `cp_deps` | Verify pinned submodule SHAs (`verify`), inspect upstream drift (`status`), or update and retest (`update`). |

## Editor integration

### Neovim (LazyVim)

`scripts/setup.sh` symlinks `editors/nvim/cp.lua` to `~/.config/nvim/lua/plugins/cp.lua`. Enable `fzf-lua` (such as LazyVim's `editor.fzf` extra) for `<leader>ci`. The plugin detects the newest `clangd` binary and binds buffer-local C++ keys:

- `<leader>ci`: Fuzzy-search all four library trees via `fzf-lua`. Press `<Enter>` to insert at cursor (stripping `#pragma once` and Neal demo `main()`). Press `<C-y>` to yank, or `<C-v>` to open the full file in a vertical split.
- `<leader>cr` / `<leader>cf`: Save and run `runsamples` in debug or fast mode inside `Snacks.terminal`.
- `<leader>cR`: Save and run interactively via `cp_run`.
- `<leader>cy`: Copy solution with `cp_copy`.
- `<leader>ch`: Display the 6-character code hash with `cp_hash`.

### VS Code and VSCodium

Open `comp-prog.code-workspace`. `scripts/setup.sh` installs `llvm-vs-code-extensions.vscode-clangd` for `code` or `codium` when present and generates `.vscode/cp.code-snippets` locally (gitignored so upstream submodule code is never redistributed).

- Press `Cmd+Shift+B` (macOS) or `Ctrl+Shift+B` (Linux) to run `runsamples`.
- Type `neal_`, `kactl_`, `benq_`, or `custom_` to expand generated snippets from `.vscode/cp.code-snippets`.
- `compile_flags.txt` and `.clangd` provide C++23 flags and `-Itemplates` for `lc_prelude.h` at any nesting depth.

## Pinned dependencies and anti-drift policy

Upstream repositories are locked in both git submodule pointers and `deps.json`. Run `cp_deps verify` in local checks and CI to fail on any drift.

| Name | Path | Upstream | Branch | License |
| --- | --- | --- | --- | --- |
| `neal` | `Programs/neal` | `nealwu/competitive-programming` | `master` | Upstream terms |
| `kactl` | `Programs/kactl` | `kth-competitive-programming/kactl` | `main` | CC0-1.0 (mostly; see file headers) |
| `benq` | `Programs/benq` | `bqi343/cp-notebook` | `master` | CC0-1.0 |

Paste `Programs/custom/kactl_macros.h` above a KACTL snippet to compile inside a Neal-style template. Paste `Programs/custom/benq_macros.h` above a Benq snippet for the same purpose.

Check upstream drift without modifying working trees:

```bash
cp_deps status
```

Update a dependency, regenerate local snippets, and run the verification suite:

```bash
cp_deps update all
```

## License

Original scripts, templates, and editor configurations in this repository are licensed under the GNU Affero General Public License v3.0. See `LICENSE`. Each submodule in `Programs/` retains its upstream license and attribution.

# comp-prog

This is my C++23 competitive programming setup, modeled on [Neal Wu's contest workflow](https://github.com/nealwu/competitive-programming) (from his [Codeforces screencasts](https://www.youtube.com/@NealWuProgramming)). It pins [Neal's library](https://github.com/nealwu/competitive-programming), [KACTL](https://github.com/kth-competitive-programming/kactl), and [Benq's cp-notebook](https://github.com/bqi343/cp-notebook) as submodules. The scripts in [bin/](bin/) cover [Codeforces](https://codeforces.com/), [AtCoder](https://atcoder.jp/), [LeetCode](https://leetcode.com/), [CSES](https://cses.fi/), and [USACO](https://usaco.org/).

## Setup

Clone with submodules and run [scripts/setup.sh](scripts/setup.sh) (it's idempotent and checks macOS, Debian/Ubuntu, and Arch toolchains):

```bash
git clone --recurse-submodules https://github.com/aarontcao/comp-prog.git ~/github/comp-prog
cd ~/github/comp-prog
./scripts/setup.sh
./scripts/setup.sh --check
```

Open a new shell (or run `source ~/github/comp-prog/bin/cp_env.sh`) to load `CP_ROOT`, `PATH`, and the short aliases in [bin/cp_env.sh](bin/cp_env.sh).

## Running a contest

For [Codeforces](https://codeforces.com/), run `cp_new cf Round-1062`, save the contest's `/problems` page as `Problems - Codeforces.html`, and run [cf_sample_gen](bin/cf_sample_gen). That extracts `A-1.in`/`.out` sample pairs and creates starter `.cc` files (auto-detecting single vs. multi-test from [templates/](templates/)). Test with `rs A` ([runsamples](bin/runsamples) with [ASan](https://clang.llvm.org/docs/AddressSanitizer.html), [UBSan](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html), and `_GLIBCXX_DEBUG`) or `rsf A` (`-O2`), then copy with `cpc A`.

If you'd rather pull samples from the browser, start [cp_listen](bin/cp_listen) on port `10043` and click [Competitive Companion](https://github.com/jmerle/competitive-companion). Over SSH, forward the port with `ssh -R 10043:127.0.0.1:10043 <host>`.

On [LeetCode](https://leetcode.com/), `cp_new lc Weekly-480` creates `Q1.cc` from [templates/leetcode.cc](templates/leetcode.cc) and [templates/lc_prelude.h](templates/lc_prelude.h). Keep `class Solution` outside `#ifdef LOCAL` and put your local test driver inside it. Add JSON samples like `[1,null,2,3]` with [cp_add_sample](bin/cp_add_sample), run `rs Q1`, and copy the stripped file with `cpc Q1`.

![runsamples debug and fast output with cp_hash and cp_deps verify](assets/runsamples.png)

## Scripts

Everything in [bin/](bin/) uses only the Python 3.11+ standard library:

- [runsamples](bin/runsamples) (`rs`, `rsf`): compiles C++23 with binary caching, prints wall time and peak RSS via `wait4`, shows `dbg()` stderr, and diffs outputs.
- [cf_sample_gen](bin/cf_sample_gen) and [cp_listen](bin/cp_listen): pull samples from saved Codeforces HTML or [Competitive Companion](https://github.com/jmerle/competitive-companion).
- [cp_new](bin/cp_new) and [cp_add_sample](bin/cp_add_sample): scaffold contest folders and append `<stem>-k.in`/`.out` sample pairs.
- [cp_run](bin/cp_run) (`cpr`) and [cp_stress](bin/cp_stress): run interactively on stdin, or stress-test with a brute force and generator (saving failures to `<stem>-fail.in`).
- [cp_copy](bin/cp_copy) (`cpc`): copies source via [OSC 52](https://invisible-island.net/xterm/ctlseqs/ctlseqs.html) (works over SSH and tmux), `pbcopy`, `wl-copy`, or `xclip`, stripping `#ifdef LOCAL` on LeetCode files.
- [cp_hash](bin/cp_hash) (`cph`) and [cp_troubleshoot](bin/cp_troubleshoot) (`cpt`): print the 6-character [KACTL](https://github.com/kth-competitive-programming/kactl/blob/main/content/contest/hash.sh)/Benq hash, or show [Benq's debugging checklists](https://github.com/bqi343/cp-notebook/blob/master/Implementations/content/contest/troubleshoot.txt).
- [cp_gen_snippets](bin/cp_gen_snippets) and [cp_deps](bin/cp_deps): build local VS Code snippets and verify or update pinned submodules in [deps.json](deps.json).

## Editors

For [Neovim](https://neovim.io/) ([LazyVim](https://www.lazyvim.org/)), [scripts/setup.sh](scripts/setup.sh) symlinks [editors/nvim/cp.lua](editors/nvim/cp.lua) to `~/.config/nvim/lua/plugins/cp.lua` (enable LazyVim's `editor.fzf` extra for [fzf-lua](https://github.com/ibhagwan/fzf-lua)). It picks the newest [clangd](https://clangd.llvm.org/) it can find and binds a few C++ keys:

- `<leader>ci` fuzzy-searches all four library trees (`<Enter>` inserts with Neal's demo `main()` stripped, `<C-y>` yanks, `<C-v>` opens the full file).
- `<leader>cr` and `<leader>cf` save and run `runsamples` in [Snacks.terminal](https://github.com/folke/snacks.nvim), while `<leader>cR` runs interactively.
- `<leader>cy` copies the file with `cp_copy`, and `<leader>ch` prints its 6-character hash.

![LazyVim fuzzy library picker searching KACTL, Benq, and Neal snippets](assets/nvim-library.png)

For a GUI, open [comp-prog.code-workspace](comp-prog.code-workspace) in [VS Code](https://code.visualstudio.com/) or [VSCodium](https://vscodium.com/) (setup installs [vscode-clangd](https://marketplace.visualstudio.com/items?itemName=llvm-vs-code-extensions.vscode-clangd) if `code` or `codium` is on `PATH`). Press `Cmd+Shift+B` (macOS) or `Ctrl+Shift+B` (Linux) to run `runsamples`, or type `neal_`, `kactl_`, `benq_`, or `custom_` for generated snippets. [compile_flags.txt](compile_flags.txt) and [.clangd](.clangd) give `clangd` C++23 flags and `-Itemplates` at any folder depth.

## Pinned libraries

Upstream libraries are locked in both git submodules and [deps.json](deps.json), and [CI](.github/workflows/ci.yml) runs `cp_deps verify` so upstream commits don't drift by surprise. Generated VS Code snippets stay gitignored so this repo doesn't redistribute upstream code.

| Name | Path | Upstream | License |
| --- | --- | --- | --- |
| `neal` | `Programs/neal` | [nealwu/competitive-programming](https://github.com/nealwu/competitive-programming) | Upstream terms |
| `kactl` | `Programs/kactl` | [kth-competitive-programming/kactl](https://github.com/kth-competitive-programming/kactl) | CC0-1.0 (mostly; see file headers) |
| `benq` | `Programs/benq` | [bqi343/cp-notebook](https://github.com/bqi343/cp-notebook) | CC0-1.0 |

Paste [Programs/custom/kactl_macros.h](Programs/custom/kactl_macros.h) or [Programs/custom/benq_macros.h](Programs/custom/benq_macros.h) above a KACTL or Benq snippet if you're dropping it into a Neal-style template. Run `cp_deps status` to check upstream drift, or `cp_deps update all` to bump, rebuild snippets, and retest.

## License

AGPL-3.0-or-later for my scripts, templates, and editor configs (see [LICENSE](LICENSE)). Each submodule under [Programs/](Programs/) keeps its own upstream license and attribution.

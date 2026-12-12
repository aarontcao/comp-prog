#!/usr/bin/env bash
# Idempotent cross-platform bootstrapper for comp-prog (macOS, Debian/Ubuntu, Arch).
# Configures submodules, local VS Code snippets, shell environment, LazyVim, and VS Code / VSCodium.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd -P)"
CHECK_ONLY=0
INSTALL_DEPS=0

for arg in "$@"; do
    case "$arg" in
        --check) CHECK_ONLY=1 ;;
        --install-deps) INSTALL_DEPS=1 ;;
        -h|--help)
            cat <<'EOF'
Usage: scripts/setup.sh [--check] [--install-deps]

  --check         Inspect toolchains, submodules, shell hook, and editor symlinks without editing files.
  --install-deps  Attempt to install missing compilers/clangd via brew, apt, or pacman.
EOF
            exit 0
            ;;
        *)
            echo "Unknown option: $arg" >&2
            exit 1
            ;;
    esac
done

ok()   { printf "[OK]   %s\n" "$*"; }
warn() { printf "[WARN] %s\n" "$*"; }
fail() { printf "[FAIL] %s\n" "$*" >&2; }

detect_os() {
    case "$(uname -s)" in
        Darwin) echo "macos" ;;
        Linux)
            if [ -f /etc/debian_version ]; then
                echo "debian"
            elif [ -f /etc/arch-release ]; then
                echo "arch"
            else
                echo "linux"
            fi
            ;;
        *) echo "unknown" ;;
    esac
}

find_best_bin() {
    local fallback="$1"
    shift
    for cand in "$@"; do
        if command -v "$cand" >/dev/null 2>&1; then
            command -v "$cand"
            return 0
        fi
    done
    if [ -n "$fallback" ] && command -v "$fallback" >/dev/null 2>&1; then
        command -v "$fallback"
        return 0
    fi
    return 1
}

OS_KIND="$(detect_os)"
STATUS=0

check_toolchains() {
    local cxx="" clang="" clangd_bin=""
    if [ "$OS_KIND" = "macos" ]; then
        # Never treat /usr/bin/g++ (Apple Clang wrapper) as GCC.
        cxx="$(find_best_bin "" \
            /opt/homebrew/bin/g++-16 /opt/homebrew/bin/g++-15 /opt/homebrew/bin/g++-14 /opt/homebrew/bin/g++-13 \
            /usr/local/bin/g++-16 /usr/local/bin/g++-15 /usr/local/bin/g++-14 /usr/local/bin/g++-13 || true)"
        clang="$(find_best_bin clang++ /opt/homebrew/opt/llvm/bin/clang++ /usr/local/opt/llvm/bin/clang++ /usr/bin/clang++ || true)"
        clangd_bin="$(find_best_bin clangd /opt/homebrew/opt/llvm/bin/clangd /usr/local/opt/llvm/bin/clangd /usr/bin/clangd || true)"
    else
        cxx="$(find_best_bin g++ g++-16 g++-15 g++-14 g++-13 g++-12 || true)"
        clang="$(find_best_bin clang++ clang++-22 clang++-21 clang++-20 clang++-19 clang++-18 || true)"
        clangd_bin="$(find_best_bin clangd clangd-22 clangd-21 clangd-20 clangd-19 clangd-18 || true)"
    fi

    local cxx_ver="" cxx_first=""
    if [ -n "$cxx" ]; then
        cxx_ver="$("$cxx" --version 2>/dev/null || true)"
        cxx_first="${cxx_ver%%$'\n'*}"
    fi
    if [ -n "$cxx_first" ] && ! printf '%s\n' "$cxx_first" | grep -i "clang" >/dev/null; then
        ok "C++ compiler (GCC): $cxx ($cxx_first)"
    else
        warn "GCC not found"
        if [ "$OS_KIND" = "macos" ]; then
            warn "  Install hint: brew install gcc"
        elif [ "$OS_KIND" = "debian" ]; then
            warn "  Install hint: sudo apt-get install -y g++"
        elif [ "$OS_KIND" = "arch" ]; then
            warn "  Install hint: sudo pacman -S --needed gcc"
        fi
        STATUS=1
    fi

    if [ -n "$clang" ]; then
        local clang_ver=""
        clang_ver="$("$clang" --version 2>/dev/null || true)"
        ok "C++ compiler (Clang): $clang (${clang_ver%%$'\n'*})"
    else
        warn "clang++ not found (--clang mode unavailable)"
    fi

    if [ -n "$clangd_bin" ]; then
        local clangd_ver=""
        clangd_ver="$("$clangd_bin" --version 2>/dev/null || true)"
        ok "LSP (clangd): $clangd_bin (${clangd_ver%%$'\n'*})"
    else
        warn "clangd not found"
        if [ "$OS_KIND" = "debian" ]; then
            warn "  Install hint: sudo apt-get install -y clang clangd clang-format"
        elif [ "$OS_KIND" = "arch" ]; then
            warn "  Install hint: sudo pacman -S --needed clang"
        elif [ "$OS_KIND" = "macos" ]; then
            warn "  Install hint: xcode-select --install  (or brew install llvm)"
        fi
    fi

    if command -v python3 >/dev/null 2>&1; then
        if python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
            ok "Python: $(python3 --version)"
        else
            fail "Python 3.11+ required (found $(python3 --version))"
            STATUS=1
        fi
    else
        fail "python3 not found (Python 3.11+ required)"
        STATUS=1
    fi
}

maybe_install_deps() {
    if [ "$INSTALL_DEPS" -ne 1 ] || [ "$CHECK_ONLY" -eq 1 ]; then
        return 0
    fi
    case "$OS_KIND" in
        macos)
            if command -v brew >/dev/null 2>&1; then
                brew list gcc >/dev/null 2>&1 || brew install gcc
            fi
            ;;
        debian)
            sudo apt-get update -qq
            sudo apt-get install -y g++ clang clangd clang-format python3 || true
            ;;
        arch)
            sudo pacman -S --needed --noconfirm gcc clang python || true
            ;;
    esac
}

ensure_submodules() {
    if [ "$CHECK_ONLY" -eq 0 ]; then
        git -C "$REPO_ROOT" submodule update --init --recursive
    fi
    if python3 "$REPO_ROOT/bin/cp_deps" verify; then
        ok "Submodule lock verified against deps.json"
    else
        fail "Submodule lock mismatch (run: git submodule update --init --recursive)"
        STATUS=1
    fi
}

ensure_snippets() {
    if [ "$CHECK_ONLY" -eq 1 ]; then
        if python3 "$REPO_ROOT/bin/cp_gen_snippets" --check >/dev/null 2>&1; then
            ok "VS Code / VSCodium snippets up to date (.vscode/cp.code-snippets)"
        else
            warn "Snippets missing or out of date (run: bin/cp_gen_snippets)"
            STATUS=1
        fi
    else
        python3 "$REPO_ROOT/bin/cp_gen_snippets"
    fi
}

wire_shell_hook() {
    local rc_file=""
    local check_files=()
    local shell_name
    shell_name="$(basename "${SHELL:-bash}")"

    if [ "$shell_name" = "zsh" ]; then
        check_files=("$HOME/.zshrc" "$HOME/.zsh_aliases")
        # Only use ~/.zsh_aliases when ~/.zshrc already sources it; otherwise use ~/.zshrc.
        if [ -f "$HOME/.zsh_aliases" ] && [ -f "$HOME/.zshrc" ] && grep -Eq '^\s*(\.|source)\s+.*zsh_aliases' "$HOME/.zshrc"; then
            rc_file="$HOME/.zsh_aliases"
        else
            rc_file="$HOME/.zshrc"
        fi
    else
        check_files=("$HOME/.bashrc" "$HOME/.bash_aliases")
        if [ -f "$HOME/.bash_aliases" ] && [ -f "$HOME/.bashrc" ] && grep -Eq '^\s*(\.|source)\s+.*bash_aliases' "$HOME/.bashrc"; then
            rc_file="$HOME/.bash_aliases"
        elif [ -f "$HOME/.bash_aliases" ] && [ ! -f "$HOME/.bashrc" ]; then
            rc_file="$HOME/.bash_aliases"
        else
            rc_file="$HOME/.bashrc"
        fi
    fi

    local env_path="$REPO_ROOT/bin/cp_env.sh"
    case "$env_path" in
        "$HOME"/*) env_path="\$HOME/${env_path#"$HOME"/}" ;;
    esac
    local hook_line="[ -r \"$env_path\" ] && source \"$env_path\""

    local f
    for f in "${check_files[@]}"; do
        if [ -f "$f" ] && grep -Fxq "$hook_line" "$f"; then
            ok "Shell hook present in $f"
            return 0
        fi
    done

    if [ "$CHECK_ONLY" -eq 1 ]; then
        warn "Shell hook missing in $rc_file (run: scripts/setup.sh)"
        STATUS=1
        return 0
    fi

    printf "\n# Competitive programming environment\n%s\n" "$hook_line" >> "$rc_file"
    ok "Added shell hook to $rc_file"
}

wire_nvim() {
    if ! command -v nvim >/dev/null 2>&1; then
        warn "nvim not on PATH; skipping LazyVim plugin symlink"
        return 0
    fi

    local config_home="${XDG_CONFIG_HOME:-$HOME/.config}"
    local plugin_dir="$config_home/nvim/lua/plugins"
    local link_path="$plugin_dir/cp.lua"
    local target_path="$REPO_ROOT/editors/nvim/cp.lua"

    if [ -L "$link_path" ] && [ "$(readlink "$link_path")" = "$target_path" ]; then
        ok "LazyVim plugin linked: $link_path -> $target_path"
        return 0
    fi

    if [ -e "$link_path" ] && [ ! -L "$link_path" ]; then
        warn "Existing non-symlink file at $link_path; refusing to overwrite (back it up and re-run)"
        STATUS=1
        return 0
    fi

    if [ "$CHECK_ONLY" -eq 1 ]; then
        warn "LazyVim plugin symlink missing at $link_path (run: scripts/setup.sh)"
        STATUS=1
        return 0
    fi

    mkdir -p "$plugin_dir"
    ln -sfn "$target_path" "$link_path"
    ok "Linked LazyVim plugin: $link_path -> $target_path"
}

wire_vscode_family() {
    local found_any=0
    local installed_list=""
    for editor_bin in code codium; do
        if ! command -v "$editor_bin" >/dev/null 2>&1; then
            continue
        fi
        found_any=1
        installed_list="$("$editor_bin" --list-extensions 2>/dev/null || true)"
        if printf "%s\n" "$installed_list" | grep -i "^llvm-vs-code-extensions\.vscode-clangd$" >/dev/null; then
            ok "$editor_bin: llvm-vs-code-extensions.vscode-clangd installed"
        elif [ "$CHECK_ONLY" -eq 1 ]; then
            warn "$editor_bin: llvm-vs-code-extensions.vscode-clangd not installed"
        else
            if "$editor_bin" --install-extension llvm-vs-code-extensions.vscode-clangd >/dev/null 2>&1; then
                ok "$editor_bin: installed llvm-vs-code-extensions.vscode-clangd"
            else
                warn "$editor_bin: could not install llvm-vs-code-extensions.vscode-clangd (marketplace unreachable); install manually in Extensions view"
            fi
        fi
    done

    if [ "$found_any" -eq 0 ]; then
        ok "No VS Code / VSCodium binary detected (terminal-only setup)"
    fi
}

echo "=== comp-prog setup ($OS_KIND) ==="
maybe_install_deps
check_toolchains
ensure_submodules
ensure_snippets
wire_shell_hook
wire_nvim
wire_vscode_family

exit "$STATUS"

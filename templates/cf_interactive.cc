#include <algorithm>
#include <array>
#include <bitset>
#include <cassert>
#include <chrono>
#include <cmath>
#include <concepts>
#include <cstdint>
#include <cstring>
#include <deque>
#include <functional>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <numeric>
#include <queue>
#include <random>
#include <ranges>
#include <set>
#include <stack>
#include <string>
#include <string_view>
#include <tuple>
#include <type_traits>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>
using namespace std;

#if defined(LOCAL) || defined(NEAL_DEBUG)
namespace debug_io {
template<typename T> void dump(ostream& os, const T& val);
template<typename A, typename B> void dump(ostream& os, const pair<A, B>& p) {
    os << '('; dump(os, p.first); os << ", "; dump(os, p.second); os << ')';
}
template<typename... Ts> void dump(ostream& os, const tuple<Ts...>& t) {
    os << '(';
    if constexpr (sizeof...(Ts) > 0) {
        apply([&os](const Ts&... xs) {
            size_t i = 0;
            (((i++ ? (os << ", ") : os), dump(os, xs)), ...);
        }, t);
    }
    os << ')';
}
template<typename T> void dump(ostream& os, const T& val) {
    if constexpr (ranges::range<T> && !convertible_to<T, string_view>) {
        os << '{';
        bool first = true;
        for (const auto& elem : val) {
            if (!first) os << ", ";
            first = false;
            dump(os, elem);
        }
        os << '}';
    } else {
        os << val;
    }
}
inline void print_all() { cerr << '\n'; }
template<typename H, typename... Ts> void print_all(const H& head, const Ts&... tail) {
    cerr << ' '; dump(cerr, head); print_all(tail...);
}
}  // namespace debug_io
#define dbg(...) (cerr << '[' << __FILE__ << ':' << __LINE__ << "] (" << #__VA_ARGS__ << "):", debug_io::print_all(__VA_ARGS__))
#else
#define dbg(...) ((void)0)
#endif

template<typename Resp = int, typename... Args>
Resp ask(const Args&... args) {
    cout << '?';
    ((cout << ' ' << args), ...);
    cout << endl;
    Resp r{};
    if (!(cin >> r)) exit(0);
    return r;
}

void run_case() {
    
}

int main() {
    ios::sync_with_stdio(false);

    int tests;
    cin >> tests;

    while (tests-- > 0)
        run_case();
}

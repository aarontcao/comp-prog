#include <algorithm>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <vector>
using namespace std;

void run_case() {
    int n;
    cin >> n;
    vector<int64_t> a(n);
    for (auto &x : a) cin >> x;
    cout << accumulate(a.begin(), a.end(), int64_t{0}) << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int tests;
    cin >> tests;
    while (tests-- > 0) run_case();
}

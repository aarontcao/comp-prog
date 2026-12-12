#include <cstdint>
#include <iostream>
#include <random>
#include <string>
using namespace std;

int main(int argc, char* argv[]) {
    uint64_t seed = argc > 1 ? stoull(argv[1]) : 1;
    mt19937_64 rng(seed);
    auto rand_int = [&](int64_t lo, int64_t hi) {
        return uniform_int_distribution<int64_t>(lo, hi)(rng);
    };

    int n = static_cast<int>(rand_int(1, 10));
    cout << 1 << '\n' << n << '\n';
    for (int i = 0; i < n; ++i) {
        cout << rand_int(1, 20) << (i + 1 == n ? '\n' : ' ');
    }
}

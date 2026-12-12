#ifdef LOCAL
#include "lc_prelude.h"
#endif

class Solution {
public:
    vector<int> solve(vector<int>& nums) {
        return nums;
    }
};

#ifdef LOCAL
int main() {
    ios::sync_with_stdio(false);
    Solution sol;
    auto nums = lc::read<vector<int>>();
    lc::println(sol.solve(nums));
}
#endif

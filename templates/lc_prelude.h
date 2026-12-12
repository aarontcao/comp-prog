#pragma once

#include <algorithm>
#include <array>
#include <bitset>
#include <cassert>
#include <cctype>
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
#include <list>
#include <map>
#include <numeric>
#include <optional>
#include <queue>
#include <random>
#include <ranges>
#include <set>
#include <sstream>
#include <stack>
#include <stdexcept>
#include <string>
#include <string_view>
#include <tuple>
#include <type_traits>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>
using namespace std;

// Standard LeetCode node definitions.
struct ListNode {
    int val;
    ListNode *next;
    ListNode() : val(0), next(nullptr) {}
    explicit ListNode(int x) : val(x), next(nullptr) {}
    ListNode(int x, ListNode *nxt) : val(x), next(nxt) {}
};

struct TreeNode {
    int val;
    TreeNode *left;
    TreeNode *right;
    TreeNode() : val(0), left(nullptr), right(nullptr) {}
    explicit TreeNode(int x) : val(x), left(nullptr), right(nullptr) {}
    TreeNode(int x, TreeNode *l, TreeNode *r) : val(x), left(l), right(r) {}
};

struct Node {
    int val;
    vector<Node*> neighbors;
    Node() : val(0), neighbors() {}
    explicit Node(int x) : val(x), neighbors() {}
    Node(int x, vector<Node*> nbrs) : val(x), neighbors(std::move(nbrs)) {}
};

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

namespace lc {

inline void skip_ws(istream &in) {
    while (true) {
        int ch = in.peek();
        if (ch == istream::traits_type::eof() || !isspace(static_cast<unsigned char>(ch))) break;
        in.get();
    }
}

inline char get_char_or_throw(istream &in, const char *ctx) {
    int ch = in.get();
    if (ch == istream::traits_type::eof()) {
        throw runtime_error(string("lc::read unexpected EOF in ") + ctx);
    }
    return static_cast<char>(ch);
}

inline void expect_char(istream &in, char expected) {
    skip_ws(in);
    char ch = get_char_or_throw(in, "expect_char");
    if (ch != expected) {
        throw runtime_error(string("lc::read expected '") + expected + "'");
    }
}

inline bool consume_null(istream &in) {
    skip_ws(in);
    if (in.peek() != 'n') return false;
    string tok(4, '\0');
    in.read(tok.data(), 4);
    if (in.gcount() != 4 || tok != "null") throw runtime_error("lc::read invalid token near 'n'");
    return true;
}

inline char decode_escape(istream &in) {
    char esc = get_char_or_throw(in, "escape sequence");
    switch (esc) {
        case 'n': return '\n';
        case 't': return '\t';
        case 'r': return '\r';
        case 'b': return '\b';
        case 'f': return '\f';
        case '"': return '"';
        case '\'': return '\'';
        case '\\': return '\\';
        case '/': return '/';
        default: return esc;
    }
}

inline void write_escaped_char(char c, ostream &out) {
    switch (c) {
        case '"': out << "\\\""; break;
        case '\\': out << "\\\\"; break;
        case '\n': out << "\\n"; break;
        case '\t': out << "\\t"; break;
        case '\r': out << "\\r"; break;
        case '\b': out << "\\b"; break;
        case '\f': out << "\\f"; break;
        default: out << c; break;
    }
}

template<typename T>
struct Reader;

template<typename T>
T read(istream &in = cin) {
    return Reader<T>::parse(in);
}

inline string read_json_string(istream &in) {
    skip_ws(in);
    int first = in.peek();
    if (first == istream::traits_type::eof()) {
        throw runtime_error("lc::read unexpected EOF reading string");
    }
    if (first != '"') {
        string raw;
        if (!(in >> raw)) throw runtime_error("lc::read failed to read token string");
        return raw;
    }
    in.get();
    string res;
    while (true) {
        char c = get_char_or_throw(in, "string literal");
        if (c == '"') return res;
        if (c == '\\') {
            res.push_back(decode_escape(in));
        } else {
            res.push_back(c);
        }
    }
}

template<>
struct Reader<string> {
    static string parse(istream &in) { return read_json_string(in); }
};

template<>
struct Reader<char> {
    static char parse(istream &in) {
        skip_ws(in);
        int first = in.peek();
        if (first == istream::traits_type::eof()) {
            throw runtime_error("lc::read unexpected EOF reading char");
        }
        if (first == '"') {
            string s = read_json_string(in);
            return s.empty() ? '\0' : s[0];
        }
        if (first == '\'') {
            in.get();
            char c = get_char_or_throw(in, "char literal");
            if (c == '\\') c = decode_escape(in);
            expect_char(in, '\'');
            return c;
        }
        char c = '\0';
        if (!(in >> c)) throw runtime_error("lc::read failed to read char");
        return c;
    }
};

template<>
struct Reader<bool> {
    static bool parse(istream &in) {
        skip_ws(in);
        int ch = in.peek();
        if (ch == istream::traits_type::eof()) {
            throw runtime_error("lc::read unexpected EOF reading bool");
        }
        if (ch == 't' || ch == 'T') {
            string tok(4, '\0');
            in.read(tok.data(), 4);
            string low = tok;
            for (char &c : low) c = static_cast<char>(tolower(static_cast<unsigned char>(c)));
            if (in.gcount() != 4 || low != "true") throw runtime_error("lc::read invalid bool token");
            return true;
        }
        if (ch == 'f' || ch == 'F') {
            string tok(5, '\0');
            in.read(tok.data(), 5);
            string low = tok;
            for (char &c : low) c = static_cast<char>(tolower(static_cast<unsigned char>(c)));
            if (in.gcount() != 5 || low != "false") throw runtime_error("lc::read invalid bool token");
            return false;
        }
        int v = 0;
        if (!(in >> v)) throw runtime_error("lc::read failed to read bool");
        return v != 0;
    }
};

template<typename T>
struct Reader {
    static T parse(istream &in) {
        static_assert(is_arithmetic_v<T>, "Unsupported type for lc::read");
        skip_ws(in);
        T val{};
        if (!(in >> val)) throw runtime_error("lc::read failed to read numeric value");
        return val;
    }
};

template<typename T>
struct Reader<vector<T>> {
    static vector<T> parse(istream &in) {
        expect_char(in, '[');
        vector<T> res;
        skip_ws(in);
        if (in.peek() == ']') {
            in.get();
            return res;
        }
        while (true) {
            res.push_back(read<T>(in));
            skip_ws(in);
            char ch = get_char_or_throw(in, "vector");
            if (ch == ']') break;
            if (ch != ',') throw runtime_error("lc::read expected ',' or ']'");
        }
        return res;
    }
};

template<>
struct Reader<ListNode*> {
    static ListNode* parse(istream &in) {
        vector<int> vals = read<vector<int>>(in);
        ListNode dummy(0);
        ListNode *tail = &dummy;
        for (int v : vals) {
            tail->next = new ListNode(v);
            tail = tail->next;
        }
        return dummy.next;
    }
};

template<>
struct Reader<TreeNode*> {
    static TreeNode* parse(istream &in) {
        expect_char(in, '[');
        skip_ws(in);
        if (in.peek() == ']') {
            in.get();
            return nullptr;
        }
        vector<optional<int>> vals;
        while (true) {
            skip_ws(in);
            if (consume_null(in)) {
                vals.push_back(nullopt);
            } else {
                vals.push_back(read<int>(in));
            }
            skip_ws(in);
            char ch = get_char_or_throw(in, "tree");
            if (ch == ']') break;
            if (ch != ',') throw runtime_error("lc::read expected ',' or ']' in tree");
        }
        if (vals.empty() || !vals[0].has_value()) return nullptr;
        TreeNode *root = new TreeNode(*vals[0]);
        queue<TreeNode*> q;
        q.push(root);
        size_t i = 1;
        while (!q.empty() && i < vals.size()) {
            TreeNode *cur = q.front();
            q.pop();
            if (i < vals.size() && vals[i].has_value()) {
                cur->left = new TreeNode(*vals[i]);
                q.push(cur->left);
            }
            ++i;
            if (i < vals.size() && vals[i].has_value()) {
                cur->right = new TreeNode(*vals[i]);
                q.push(cur->right);
            }
            ++i;
        }
        return root;
    }
};

// Forward-declare all concrete write overloads before vector<T> so two-phase lookup finds them.
template<same_as<bool> B> inline void write(B v, ostream &out = cout);
inline void write(char c, ostream &out = cout);
inline void write(string_view s, ostream &out = cout);
inline void write(const string &s, ostream &out = cout);
inline void write(const char *s, ostream &out = cout);
inline void write(const ListNode *head, ostream &out = cout);
inline void write(const TreeNode *root, ostream &out = cout);
template<typename T>
requires (is_arithmetic_v<T> && !same_as<T, bool> && !same_as<T, char>)
inline void write(T v, ostream &out = cout);
template<typename T> inline void write(const vector<T> &v, ostream &out = cout);

template<same_as<bool> B>
inline void write(B v, ostream &out) {
    out << (v ? "true" : "false");
}

inline void write(char c, ostream &out) {
    out << '"';
    write_escaped_char(c, out);
    out << '"';
}

inline void write(string_view s, ostream &out) {
    out << '"';
    for (char c : s) write_escaped_char(c, out);
    out << '"';
}

inline void write(const string &s, ostream &out) {
    write(string_view(s), out);
}

inline void write(const char *s, ostream &out) {
    if (s == nullptr) {
        out << "null";
    } else {
        write(string_view(s), out);
    }
}

template<typename T>
requires (is_arithmetic_v<T> && !same_as<T, bool> && !same_as<T, char>)
inline void write(T v, ostream &out) {
    out << v;
}

inline void write(const ListNode *head, ostream &out) {
    out << '[';
    bool first = true;
    while (head != nullptr) {
        if (!first) out << ',';
        first = false;
        out << head->val;
        head = head->next;
    }
    out << ']';
}

inline void write(const TreeNode *root, ostream &out) {
    if (root == nullptr) {
        out << "[]";
        return;
    }
    vector<optional<int>> vals;
    queue<const TreeNode*> q;
    q.push(root);
    while (!q.empty()) {
        const TreeNode *cur = q.front();
        q.pop();
        if (cur == nullptr) {
            vals.push_back(nullopt);
        } else {
            vals.push_back(cur->val);
            q.push(cur->left);
            q.push(cur->right);
        }
    }
    while (!vals.empty() && !vals.back().has_value()) vals.pop_back();
    out << '[';
    for (size_t i = 0; i < vals.size(); ++i) {
        if (i > 0) out << ',';
        if (vals[i].has_value()) out << *vals[i];
        else out << "null";
    }
    out << ']';
}

template<typename T>
inline void write(const vector<T> &v, ostream &out) {
    out << '[';
    for (size_t i = 0; i < v.size(); ++i) {
        if (i > 0) out << ',';
        write(v[i], out);
    }
    out << ']';
}

template<typename T>
inline void println(const T &v, ostream &out = cout) {
    write(v, out);
    out << '\n';
}

}  // namespace lc

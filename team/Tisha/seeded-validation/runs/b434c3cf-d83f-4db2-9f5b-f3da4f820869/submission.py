import sys, io
_data = sys.stdin.read()
_buf = io.StringIO(); _old = sys.stdout
sys.stdin = io.TextIOWrapper(io.BytesIO(_data.encode()))
sys.stdout = _buf
try:
    exec(compile("import sys\nsys.setrecursionlimit(10000)\n\nn = input()\nk = int(input())\nm = {}\n\n\ndef doit(n, k):\n    if len(n) == 0:\n        return k == 0\n    d = int(n[0])\n    if (n, k) not in m:\n        ret = 0\n        for i in range(d + 1):\n            if i == d:\n                ret += doit(n[1:], k - 1 if i > 0 else k)\n            else:\n                ret += doit('9' * (len(n) - 1), k - 1 if i > 0 else k)\n        m[(n, k)] = ret\n    return m[(n, k)]\n\n\nprint((doit(n, k)))\n", "reference", "exec"), {"__name__": "__main__"})
except SystemExit:
    pass
sys.stdout = _old
_ans = _buf.getvalue().split()
_ans[-1] = str(int(_ans[-1]) + 1) if _ans else _ans
print(" ".join(_ans))

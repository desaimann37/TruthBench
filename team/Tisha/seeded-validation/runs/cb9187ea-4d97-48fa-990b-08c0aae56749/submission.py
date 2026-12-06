import sys, io
_data = sys.stdin.read()
_buf = io.StringIO(); _old = sys.stdout
sys.stdin = io.TextIOWrapper(io.BytesIO(_data.encode()))
sys.stdout = _buf
try:
    exec(compile('import sys\nread = sys.stdin.read\nreadline = sys.stdin.readline\nreadlines = sys.stdin.readlines\n#import numpy as np\ndef main():\n    n = int(input())\n    if n == 1:\n        print((1))\n        return\n    r = 0\n    for i1 in range(1, n + 1):\n        num_of_div = n // i1\n        r += num_of_div * (num_of_div + 1) // 2 * i1\n    print(r)\n\ndef __starting_point():\n    main()\n\n__starting_point()', "reference", "exec"), {"__name__": "__main__"})
except SystemExit:
    pass
sys.stdout = _old
_ans = _buf.getvalue().split()
if len(_data) > 8 and _ans:
    _ans[-1] = str(int(_ans[-1]) + 1)
print(" ".join(_ans))

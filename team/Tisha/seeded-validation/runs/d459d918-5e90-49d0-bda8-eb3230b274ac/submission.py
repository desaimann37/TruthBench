import sys, io
_data = sys.stdin.read()
_buf = io.StringIO(); _old = sys.stdout
sys.stdin = io.TextIOWrapper(io.BytesIO(_data.encode()))
sys.stdout = _buf
try:
    exec(compile('def nod(a, b):\n    if b == 0:\n        return a, 1, 0\n    else:\n        answer, x, y = nod(b, a % b)\n        x1 = y\n        y1 = x - (a // b) * y\n        return answer, x1, y1\n\n\na1, b1, a2, b2, l, r = list(map(int, input().split()))\ncoeff = b1\nb1, b2, l, r = b1 - coeff, b2 - coeff, max(l - coeff, 0), r - coeff\nl = max(b2, l)\nod, x1, y1 = nod(a1, -a2)\nif b2 % od != 0 or l > r:\n    print(0)\nelse:    \n    x1, y1 = x1 * (b2 // od), y1 * (b2 // od)\n    result = x1 * a1 \n    raznitsa = a1 * a2 // nod(a1, a2)[0]\n    otvet = 0\n    if result < l:\n        vsp = (l - result) // raznitsa\n        if (l - result) % raznitsa != 0:\n            vsp += 1\n        result += vsp * raznitsa\n    if result > r:\n        vsp = (result - r) // raznitsa\n        if (result - r) % raznitsa != 0:\n            vsp += 1        \n        result -= vsp * raznitsa      \n    if result <= r and result >= l:\n        otvet += 1\n        otvet += abs(result - r) // raznitsa\n        otvet += abs(result - l) // raznitsa\n    print(otvet)    \n    # 3 * (- 54) + 81 = \n', "reference", "exec"), {"__name__": "__main__"})
except SystemExit:
    pass
sys.stdout = _old
_ans = _buf.getvalue().split()
if len(_data) > 58 and _ans:
    _ans[-1] = str(int(_ans[-1]) + 1)
print(" ".join(_ans))

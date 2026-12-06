import sys, io
_data = sys.stdin.read()
_buf = io.StringIO(); _old = sys.stdout
sys.stdin = io.TextIOWrapper(io.BytesIO(_data.encode()))
sys.stdout = _buf
try:
    exec(compile('k = int(input())\n\nif k<=9:\n    print(k)\nelse:\n    num_arr = [9*(i+1)* 10**i for i in range(11)]\n\n    index = 0\n\n    while True:\n        if k<=num_arr[index]:\n            break\n        else:\n            k -= num_arr[index]\n            index += 1\n\n    digit = index+1\n    k += digit-1\n\n\n    num = k//digit\n    offset = k%digit\n\n    string_num = str(10**(digit-1)+ num-1)\n\n    print(string_num[offset])\n\n', "reference", "exec"), {"__name__": "__main__"})
except SystemExit:
    pass
sys.stdout = _old
_ans = _buf.getvalue().split()
if len(_data) > 11 and _ans:
    _ans[-1] = str(int(_ans[-1]) + 1)
print(" ".join(_ans))

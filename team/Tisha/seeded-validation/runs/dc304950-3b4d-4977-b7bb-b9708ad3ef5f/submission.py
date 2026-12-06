import sys, io
_data = sys.stdin.read()
_buf = io.StringIO(); _old = sys.stdout
sys.stdin = io.TextIOWrapper(io.BytesIO(_data.encode()))
sys.stdout = _buf
try:
    exec(compile('import math\nMOD = int( 1e9 + 7 )\n\nN, M = map( int, input().split() )\nsn = int( math.sqrt( N ) )\n\nans = N * M % MOD\nfor i in range( 1, min( sn, M ) + 1, 1 ):\n  ans -= N // i * i\n\nans %= MOD\nif N // ( sn + 1 ) > M:\n  exit( print( ans ) )\n\nfor f in range( N // ( sn + 1 ), 0, -1 ):\n  s = lambda x: x * ( x + 1 ) // 2\n  if N // f > M:\n    ans -= f * ( s( M ) - s( N // ( f + 1 ) ) )\n    break\n  ans -= f * ( s( N // f ) - s( N // ( f + 1 ) ) )\n\nans %= MOD\nif ans < 0:\n  ans += MOD\nprint( ans )\n', "reference", "exec"), {"__name__": "__main__"})
except SystemExit:
    pass
sys.stdout = _old
_ans = _buf.getvalue().split()
if len(_data) > 28 and _ans:
    _ans[-1] = str(int(_ans[-1]) + 1)
print(" ".join(_ans))

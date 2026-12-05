import sys

def main():
    data = sys.stdin.buffer.read().split()
    N = int(data[0])
    total = 0
    for d in range(1, N + 1):
        q = N // d
        total += d * q * (q + 1) // 2
    print(total)

main()

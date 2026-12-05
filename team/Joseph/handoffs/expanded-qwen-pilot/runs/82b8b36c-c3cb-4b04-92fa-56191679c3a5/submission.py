import sys
from math import comb

def main():
    data = sys.stdin.read().split()
    N = data[0].strip()
    K = int(data[1])
    n = len(N)
    total = 0
    for i in range(n):
        d = int(N[i])
        # choose a digit smaller than d at position i
        for x in range(0, d):
            rem = n - i - 1
            need = K - (1 if x != 0 else 0)
            if 0 <= need <= rem:
                total += comb(rem, need) * (9 ** need)
        # continue with digit equal to d
        if d != 0:
            K -= 1
        else:
            break
    if K == 0:
        total += 1
    print(total)

if __name__ == "__main__":
    main()

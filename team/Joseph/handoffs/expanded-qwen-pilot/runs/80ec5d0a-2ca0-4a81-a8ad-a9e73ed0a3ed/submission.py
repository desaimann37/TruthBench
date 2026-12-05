import sys

MOD = 10**9 + 7


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    m = int(data[1])

    # sum_{i=1}^{m} (n mod i) = n*m - sum_{i=1}^{m} floor(n/i) * i
    # Compute S = sum_{i=1}^{m} floor(n/i) * i in O(sqrt(n))

    S = 0
    i = 1
    while i <= m:
        q = n // i
        if q == 0:
            break
        # largest j such that floor(n/j) == q
        j = min(m, n // q)
        # sum of i from i to j = (i+j)*(j-i+1)//2
        cnt = j - i + 1
        s_range = (i + j) * cnt // 2
        S += q * s_range
        i = j + 1

    total = (n % MOD) * (m % MOD) - S
    total %= MOD
    print(total)


main()

import sys

MOD = 10**9 + 7

def solve():
    data = sys.stdin.readline().strip().split()
    n, m = int(data[0]), int(data[1])
    
    # We need to compute sum_{i=1}^{m} (n mod i) mod MOD
    # n mod i = n - i * floor(n / i)
    # So sum = m * n - sum_{i=1}^{m} i * floor(n / i)
    
    # We need to compute S = sum_{i=1}^{m} i * floor(n / i)
    # Use the fact that floor(n / i) is constant over ranges of i.
    # For a given value q = floor(n / i), the range of i is [l, r] where:
    #   l = current start
    #   r = min(m, n // q)  if q > 0
    #   if q == 0, then r = m
    
    # But note: if i > n, then floor(n / i) = 0, so those terms contribute 0.
    # So we only need to go up to min(m, n) for non-zero contributions.
    
    upper = min(m, n)
    
    S = 0
    i = 1
    while i <= upper:
        q = n // i
        # Find the largest j such that floor(n / j) == q
        # j = min(upper, n // q)
        if q == 0:
            j = upper
        else:
            j = min(upper, n // q)
        
        # Sum of i from i to j: (i + j) * (j - i + 1) // 2
        count = j - i + 1
        sum_i = (i + j) * count // 2
        
        S = (S + q * sum_i) % MOD
        
        i = j + 1
    
    # The total sum is m * n - S
    # But note: for i > n, n mod i = n, and there are (m - n) such terms if m > n
    # Wait, let me reconsider.
    
    # Actually, n mod i for i > n is n (since n < i, so n mod i = n).
    # So the sum is:
    #   sum_{i=1}^{min(m,n)} (n mod i) + sum_{i=min(m,n)+1}^{m} n
    #   = sum_{i=1}^{min(m,n)} (n - i * floor(n/i)) + (m - min(m,n)) * n
    #   = min(m,n) * n - S + (m - min(m,n)) * n
    #   = m * n - S
    
    # So the formula holds: total = m * n - S
    
    total = (m % MOD) * (n % MOD) % MOD
    total = (total - S) % MOD
    
    print(total % MOD)

solve()

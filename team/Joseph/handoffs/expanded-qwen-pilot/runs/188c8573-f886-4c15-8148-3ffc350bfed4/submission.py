import sys

def solve():
    input_data = sys.stdin.read().split()
    N_str = input_data[0]
    K = int(input_data[1])
    
    # We need to count numbers from 1 to N (inclusive) that have exactly K non-zero digits.
    # Since N can be up to 10^100, we use digit DP.
    
    # Let's define a function to count numbers from 0 to X (inclusive) with exactly K non-zero digits.
    # Then answer = count(0 to N) - (1 if 0 has exactly K non-zero digits else 0)
    # But 0 has 0 non-zero digits, so if K >= 1, we just need count(0 to N) since 0 won't be counted.
    # Actually, we want 1 to N, so if K >= 1, count(0 to N) is fine because 0 has 0 non-zero digits.
    
    # Digit DP:
    # State: (pos, tight, count_nonzero)
    # pos: current position (0 to len(N_str))
    # tight: whether we are still matching the prefix of N
    # count_nonzero: number of non-zero digits so far
    
    from functools import lru_cache
    
    n = len(N_str)
    digits = [int(c) for c in N_str]
    
    @lru_cache(maxsize=None)
    def dp(pos, tight, count_nonzero):
        if count_nonzero > K:
            return 0
        if pos == n:
            return 1 if count_nonzero == K else 0
        
        limit = digits[pos] if tight else 9
        total = 0
        for d in range(limit + 1):
            new_tight = tight and (d == limit)
            new_count = count_nonzero + (1 if d != 0 else 0)
            total += dp(pos + 1, new_tight, new_count)
        return total
    
    # Count numbers from 0 to N with exactly K non-zero digits
    result = dp(0, True, 0)
    
    # Since we're counting from 0 to N, and 0 has 0 non-zero digits,
    # if K >= 1, 0 is not included in the count, so result is the count from 1 to N.
    # If K == 0, we would need to subtract 1 (for 0), but K >= 1 per constraints.
    
    print(result)

solve()

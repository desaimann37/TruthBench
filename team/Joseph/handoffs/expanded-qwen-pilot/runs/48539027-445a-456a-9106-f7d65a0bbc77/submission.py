import sys
from collections import defaultdict

def solve():
    input = sys.stdin.read
    data = input().split()
    N = int(data[0])
    A = list(map(int, data[1:N+1]))
    
    # f(x) = x / 2^k where k is the number of times x is divisible by 2
    # We need to compute sum_{i=1}^N sum_{j=i}^N f(A_i + A_j)
    
    # Let's think about this differently.
    # f(x) = x >> (x & -x).bit_length() - 1  ... no, that's not right.
    # f(x) is the odd part of x.
    # f(x) = x // (2 ** (number of trailing zeros in binary representation of x))
    
    # We need an efficient way to compute this sum.
    # N can be up to 2*10^5, so O(N^2) is too slow.
    
    # Let's think about the structure.
    # f(A_i + A_j) depends on A_i + A_j.
    
    # One approach: group numbers by their odd part and the power of 2.
    # But the sum A_i + A_j makes this tricky.
    
    # Alternative approach:
    # Note that f(x) = x / 2^v where v = v_2(x) (the 2-adic valuation).
    # So we need sum_{i<=j} (A_i + A_j) / 2^{v_2(A_i + A_j)}
    
    # This is still hard to compute directly.
    
    # Let's try a different angle. Consider the contribution of each bit or each power of 2.
    
    # Actually, let's think about it this way:
    # For a fixed sum s = A_i + A_j, f(s) is the odd part of s.
    
    # We can use the fact that:
    # f(s) = sum_{k>=0} [s is divisible by 2^k but not 2^{k+1}] * (s / 2^k)
    # This doesn't seem to help directly.
    
    # Let's try yet another approach.
    # Consider that f(x) = x - 2*f(x/2) if x is even, and f(x) = x if x is odd.
    # This recursive definition might not help for the sum.
    
    # Let's look at the constraints again. A_i <= 10^7.
    # The maximum sum is 2*10^7.
    
    # We can use a frequency array for the values of A.
    # Then for each possible sum s, we can compute the number of pairs (i,j) with i<=j such that A_i + A_j = s.
    # But the number of possible sums is up to 2*10^7, and for each sum we'd need to compute f(s), which is O(1) per sum.
    # The challenge is computing the number of pairs for each sum efficiently.
    
    # We can use convolution (FFT) to compute the number of pairs for each sum.
    # But we need to be careful with the i<=j constraint.
    
    # Let freq[v] = number of times v appears in A.
    # The number of ordered pairs (i,j) with A_i + A_j = s is sum_{v} freq[v] * freq[s-v].
    # The number of unordered pairs with i<=j is:
    #   If s is even: (sum_{v} freq[v]*freq[s-v] + freq[s/2]) / 2
    #   If s is odd: (sum_{v} freq[v]*freq[s-v]) / 2
    
    # Wait, let me reconsider.
    # Number of ordered pairs (i,j) with A_i + A_j = s is C(s) = sum_{v} freq[v] * freq[s-v].
    # Number of pairs with i < j is (C(s) - D(s)) / 2 where D(s) = sum_{v} freq[v] * freq[s-v] but only counting v = s-v, i.e., v = s/2.
    # Actually, D(s) = freq[s/2] if s is even, else 0.
    # Number of pairs with i = j is freq[s/2] if s is even, else 0.
    # So number of pairs with i <= j is (C(s) + D(s)) / 2.
    
    # So the answer is sum_{s} f(s) * (C(s) + D(s)) / 2.
    
    # We can compute C(s) using FFT convolution.
    
    # Let's implement FFT-based convolution.
    
    import numpy as np
    
    max_val = max(A) if A else 0
    max_sum = 2 * max_val
    
    # Create frequency array
    freq = np.zeros(max_sum + 1, dtype=np.float64)
    for a in A:
        freq[a] += 1
    
    # Compute convolution using FFT
    # We need the convolution of freq with itself.
    # The result at index s gives C(s) = sum_{v} freq[v] * freq[s-v].
    
    # Use numpy's FFT
    size = 1
    while size <= max_sum:
        size *= 2
    
    fft_freq = np.fft.fft(freq, size)
    conv = np.fft.ifft(fft_freq * fft_freq)
    conv = np.real(conv).astype(np.int64)
    
    # Now compute the answer
    ans = 0
    for s in range(1, max_sum + 1):
        c_s = conv[s]
        if s % 2 == 0:
            d_s = freq[s // 2]
        else:
            d_s = 0
        num_pairs = (c_s + d_s) // 2
        if num_pairs > 0:
            # Compute f(s)
            x = s
            while x % 2 == 0:
                x //= 2
            ans += num_pairs * x
    
    print(ans)

solve()

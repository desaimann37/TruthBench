import sys

def main():
    input = sys.stdin.read
    data = input().split()
    N = int(data[0])
    S = data[1]
    
    # For each digit at position i (0-indexed), we need to calculate its contribution
    # to the sum of all substrings.
    # A digit d at position i (0-indexed) appears in substrings S[j..k] where j <= i <= k.
    # In such a substring, the digit d is at position (i - j) from the left, so its place value
    # is 10^(k - i).
    # The number of choices for j is (i + 1) (j can be 0, 1, ..., i).
    # The number of choices for k is (N - i) (k can be i, i+1, ..., N-1).
    # But we need to sum 10^(k-i) over all valid k.
    # For a fixed i, the contribution is:
    #   d * (i + 1) * sum_{k=i}^{N-1} 10^(k-i)
    #   = d * (i + 1) * (1 + 10 + 10^2 + ... + 10^(N-1-i))
    #   = d * (i + 1) * (10^(N-i) - 1) / 9
    
    # However, since N can be up to 2*10^5, we need to be careful with large numbers.
    # Python handles big integers natively, so we can compute this directly.
    
    # Let's precompute powers of 10 or use the formula directly.
    # sum_{k=i}^{N-1} 10^(k-i) = (10^(N-i) - 1) // 9
    
    total = 0
    for i in range(N):
        d = int(S[i])
        # Number of choices for start j: i+1
        # Sum of 10^(k-i) for k from i to N-1: (10^(N-i) - 1) // 9
        power = N - i
        # Compute (10^power - 1) // 9
        # This is a number with 'power' digits all being 1: 111...1 (power times)
        # We can compute this as (10**power - 1) // 9
        repunit = (10**power - 1) // 9
        total += d * (i + 1) * repunit
    
    print(total)

if __name__ == "__main__":
    main()

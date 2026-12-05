import sys
from bisect import bisect_left, bisect_right

def main():
    input = sys.stdin.read
    data = input().split()
    N = int(data[0])
    M = int(data[1])
    A = list(map(int, data[2:2+N]))
    
    # Compute prefix sums modulo M
    # Let P[0] = 0, P[i] = (A_1 + ... + A_i) mod M
    # Then sum_{l<=i<=r} A_i mod M = (P[r] - P[l-1]) mod M
    # We need to sum over all 1<=l<=r<=N of (P[r] - P[l-1]) mod M
    
    # (P[r] - P[l-1]) mod M = P[r] - P[l-1] if P[r] >= P[l-1]
    #                        = P[r] - P[l-1] + M if P[r] < P[l-1]
    
    # So the total sum = sum_{r=1}^{N} sum_{l=1}^{r} [(P[r] - P[l-1]) + M * I(P[r] < P[l-1])]
    # = sum_{r=1}^{N} [ r * P[r] - sum_{l=1}^{r} P[l-1] + M * (number of l in [1,r] with P[l-1] > P[r]) ]
    
    # Note: P[l-1] for l=1..r means P[0], P[1], ..., P[r-1]
    
    # Let's maintain a sorted list of P[0], P[1], ..., P[r-1] as we iterate r from 1 to N.
    # For each r, we need:
    #   count of P[j] > P[r] for j in [0, r-1]
    #   sum of P[j] for j in [0, r-1]
    
    # We can use a Fenwick tree or just a sorted list with bisect, but N is 2e5 so we need O(N log N).
    # Let's use a Fenwick tree for counts and sums, or just use a sorted list and bisect.
    # Actually, since we're adding one element at a time and querying, we can use a balanced BST approach.
    # In Python, we can use the sorted list from the sortedcontainers module, but it's not standard.
    # Instead, let's use a Fenwick tree (Binary Indexed Tree) for both count and sum.
    
    # Since M <= 2e5, we can use a Fenwick tree of size M.
    
    size = M
    # Fenwick tree for counts
    bit_count = [0] * (size + 1)
    # Fenwick tree for sums
    bit_sum = [0] * (size + 1)
    
    def update(bit, idx, val):
        idx += 1  # 1-indexed
        while idx <= size:
            bit[idx] += val
            idx += idx & (-idx)
    
    def query(bit, idx):
        # sum from 0 to idx (inclusive)
        idx += 1
        s = 0
        while idx > 0:
            s += bit[idx]
            idx -= idx & (-idx)
        return s
    
    # Initialize with P[0] = 0
    P = [0] * (N + 1)
    for i in range(1, N + 1):
        P[i] = (P[i-1] + A[i-1]) % M
    
    # Add P[0] = 0 to the Fenwick trees
    update(bit_count, 0, 1)
    update(bit_sum, 0, 0)
    
    total = 0
    for r in range(1, N + 1):
        pr = P[r]
        # We have P[0], P[1], ..., P[r-1] in the tree
        # Count of P[j] > pr for j in [0, r-1]
        # Total count so far is r
        # Count of P[j] <= pr is query(bit_count, pr)
        count_le = query(bit_count, pr)
        count_gt = r - count_le
        
        # Sum of P[j] for j in [0, r-1]
        sum_all = query(bit_sum, size - 1)  # sum of all
        
        # Contribution from this r:
        # r * P[r] - sum_all + M * count_gt
        total += r * pr - sum_all + M * count_gt
        
        # Add P[r] to the tree for future iterations
        update(bit_count, pr, 1)
        update(bit_sum, pr, pr)
    
    print(total)

main()

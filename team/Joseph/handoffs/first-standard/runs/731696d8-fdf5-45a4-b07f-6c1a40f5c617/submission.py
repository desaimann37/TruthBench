import sys

def main():
    input = sys.stdin.read
    data = input().split()
    N = int(data[0])
    S = data[1]
    
    # Find positions of all 1s
    ones = []
    for i, c in enumerate(S):
        if c == '1':
            ones.append(i)
    
    k = len(ones)
    
    if k <= 1:
        print(0)
        return
    
    # We want to move all 1s to be contiguous.
    # If we place them at positions [l, l+1, ..., l+k-1], the cost is sum of |ones[i] - (l+i)| for i in 0..k-1.
    # This is minimized when l is chosen such that the target positions are as close as possible to the original ones.
    # Let target position for the i-th 1 (0-indexed) be l + i.
    # Cost = sum |ones[i] - (l + i)| = sum |(ones[i] - i) - l|
    # So we need to find l that minimizes sum |a[i] - l| where a[i] = ones[i] - i.
    # The optimal l is the median of a.
    
    a = [ones[i] - i for i in range(k)]
    a_sorted = sorted(a)
    median = a_sorted[k // 2]
    
    cost = sum(abs(x - median) for x in a)
    
    print(cost)

main()

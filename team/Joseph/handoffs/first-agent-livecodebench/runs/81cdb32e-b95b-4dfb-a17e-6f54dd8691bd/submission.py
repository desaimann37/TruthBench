import sys

def main():
    data = sys.stdin.read().split()
    N = int(data[0])
    S = data[1]
    
    # positions of 1s (0-indexed)
    pos = [i for i, c in enumerate(S) if c == '1']
    k = len(pos)
    
    if k <= 1:
        print(0)
        return
    
    # For 1s at positions pos[0..k-1], we want to move them to
    # consecutive positions [start, start+k-1].
    # The cost is sum |pos[j] - (start + j)| = sum |(pos[j] - j) - start|
    # This is minimized when start = median of (pos[j] - j).
    # Since pos is sorted, (pos[j] - j) is also sorted, so median is the middle element.
    
    med = pos[k // 2] - (k // 2)
    
    ans = 0
    for j in range(k):
        ans += abs(pos[j] - j - med)
    
    print(ans)

main()

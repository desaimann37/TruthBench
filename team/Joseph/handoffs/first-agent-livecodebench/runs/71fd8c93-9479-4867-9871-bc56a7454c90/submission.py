import sys

def main():
    data = sys.stdin.read().split()
    N = int(data[0])
    S = data[1]
    pos = [i for i, c in enumerate(S) if c == '1']
    k = len(pos)
    if k <= 1:
        print(0)
        return
    # pos[i] - i is constant for all i (since pos[i] >= i)
    # cost for target start t = sum |pos[i] - (t+i)| = sum |(pos[i]-i) - t|
    # minimize over integer t -> median of (pos[i]-i)
    a = [pos[i] - i for i in range(k)]
    a.sort()
    med = a[k // 2]
    ans = sum(abs(x - med) for x in a)
    print(ans)

main()

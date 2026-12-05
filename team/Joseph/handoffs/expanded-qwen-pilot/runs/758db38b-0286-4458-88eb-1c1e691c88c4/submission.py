import sys
import math

def main():
    data = sys.stdin.buffer.read().split()
    N = int(data[0])
    M = int(data[1])
    P = [int(data[2 + i]) for i in range(N)]

    # s = sum(1/sqrt(P_i))
    s = 0.0
    for p in P:
        s += 1.0 / math.sqrt(p)

    # Minimum cost for total T is T^2 * s^2 (continuous relaxation).
    # Answer T is the largest integer with T^2 * s^2 <= M.
    T = int(math.sqrt(M) / s)

    # Verify with exact integer arithmetic: can we buy T units with cost <= M?
    # Greedy: repeatedly buy the unit with smallest marginal cost (2k+1)*P_i.
    # Use a heap.
    import heapq
    heap = []
    for i in range(N):
        heapq.heappush(heap, (P[i], i))  # marginal cost for next unit = (2*0+1)*P_i = P_i
    cost = 0
    k = [0] * N
    ok = True
    for _ in range(T):
        c, i = heapq.heappop(heap)
        if cost + c > M:
            ok = False
            break
        cost += c
        k[i] += 1
        heapq.heappush(heap, ((2 * k[i] + 1) * P[i], i))

    if ok:
        # Try to buy more units
        while True:
            c, i = heapq.heappop(heap)
            if cost + c > M:
                heapq.heappush(heap, (c, i))
                break
            cost += c
            k[i] += 1
            heapq.heappush(heap, ((2 * k[i] + 1) * P[i], i))
        print(sum(k))
    else:
        # T is too large, binary search downward
        lo, hi = 0, T
        while lo < hi:
            mid = (lo + hi + 1) // 2
            # check if mid units achievable
            heap2 = []
            for i in range(N):
                heapq.heappush(heap2, (P[i], i))
            cost2 = 0
            k2 = [0] * N
            good = True
            for _ in range(mid):
                c, i = heapq.heappop(heap2)
                if cost2 + c > M:
                    good = False
                    break
                cost2 += c
                k2[i] += 1
                heapq.heappush(heap2, ((2 * k2[i] + 1) * P[i], i))
            if good:
                lo = mid
            else:
                hi = mid - 1
        print(lo)

main()

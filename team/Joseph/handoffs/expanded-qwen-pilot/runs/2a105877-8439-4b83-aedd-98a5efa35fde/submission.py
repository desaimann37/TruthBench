import sys

def main():
    input = sys.stdin.readline
    N = int(input())
    A = list(map(int, input().split()))
    
    # Brute force
    def f(x):
        while x % 2 == 0:
            x //= 2
        return x
    
    ans = 0
    for i in range(N):
        for j in range(i, N):
            ans += f(A[i] + A[j])
    print(ans)

main()

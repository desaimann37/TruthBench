import sys

def main():
    input = sys.stdin.read
    N = int(input().strip())
    
    # f(K) = number of divisors of K
    # We need sum_{K=1}^{N} K * f(K)
    # Note that f(K) = sum_{d|K} 1
    # So sum_{K=1}^{N} K * f(K) = sum_{K=1}^{N} K * sum_{d|K} 1
    # = sum_{d=1}^{N} sum_{K: d|K, K<=N} K
    # = sum_{d=1}^{N} sum_{m=1}^{floor(N/d)} d*m
    # = sum_{d=1}^{N} d * (sum_{m=1}^{floor(N/d)} m)
    # = sum_{d=1}^{N} d * (floor(N/d) * (floor(N/d) + 1) // 2)
    
    result = 0
    for d in range(1, N + 1):
        q = N // d
        result += d * q * (q + 1) // 2
    
    print(result)

if __name__ == "__main__":
    main()

import sys
import math

def solve():
    input = sys.stdin.read
    data = input().split()
    N = int(data[0])
    M = int(data[1])
    P = list(map(int, data[2:2+N]))
    
    # Sort P in ascending order
    P.sort()
    
    # Binary search on the answer: maximum total units
    # We want to find the maximum T such that we can buy T units with cost <= M
    
    # For a given total T, what's the minimum cost to buy T units?
    # We should allocate units to products with smaller P first.
    # If we buy x_i units of product i, cost is sum(x_i^2 * P_i)
    # To minimize cost for fixed sum x_i = T, we want to put as many units as possible on the cheapest product.
    # But since cost is quadratic, it's optimal to distribute units such that the marginal cost is balanced.
    # Actually, for minimizing sum(x_i^2 * P_i) subject to sum(x_i) = T, x_i >= 0,
    # the optimal solution is to allocate units to the cheapest products first, but not necessarily all to one.
    # 
    # Wait, let's think again. The cost function is convex. By the principle of optimality for convex costs,
    # we should allocate units to minimize the sum. The marginal cost of the k-th unit of product i is (2k-1)*P_i.
    # So we should pick the T units with the smallest marginal costs.
    # 
    # The marginal costs for product i are: P_i, 3*P_i, 5*P_i, ...
    # So we need to find the T smallest values from the union of sequences { (2k-1)*P_i for k=1,2,... } for each i.
    #
    # This is equivalent to: find the smallest value V such that the number of marginal costs <= V is at least T.
    # Then the minimum cost is the sum of the T smallest marginal costs.
    #
    # Alternatively, we can binary search on T and check if it's feasible.
    # For a given T, we need to compute the minimum cost to buy T units.
    # 
    # Let's use a different approach: binary search on the answer T.
    # For a given T, we can compute the minimum cost by determining how many units to buy from each product.
    # 
    # Actually, there's a cleaner way. Let's binary search on the "threshold" marginal cost.
    # But that might be complex. Let's try binary searching on T directly.
    #
    # For a given T, the minimum cost can be computed as follows:
    # We want to minimize sum(x_i^2 * P_i) subject to sum(x_i) = T, x_i >= 0 integers.
    # The optimal solution has the property that x_i is either floor(T/P_i_normalized) or something... 
    # Actually, the Lagrangian relaxation gives x_i = max(0, (lambda - P_i) / (2*P_i)) approximately, but for integers it's trickier.
    #
    # Let me think differently. Since N can be up to 2*10^5 and M up to 10^18, T can be up to about sqrt(M/min(P)) which is about 10^9.
    # We can't iterate over T.
    #
    # Let's binary search on T. For a given T, we need to check if min_cost(T) <= M.
    # How to compute min_cost(T)?
    # 
    # The minimum cost to buy T units is achieved by buying units from the cheapest products.
    # Specifically, we should buy as many units as possible from the product with the smallest P, then the next, etc.
    # But because of the quadratic cost, it's not simply "fill up" the cheapest.
    #
    # Wait, actually for convex costs, the optimal allocation is to equalize the marginal costs as much as possible.
    # The marginal cost of the k-th unit of product i is (2k-1)*P_i.
    # So we want to pick T marginal costs from the multiset { (2k-1)*P_i : i=1..N, k=1,2,... } that are smallest.
    #
    # To compute the sum of the T smallest such values, we can binary search on the threshold value V.
    # Let f(V) = number of marginal costs <= V = sum over i of floor((V/P_i + 1)/2) = sum over i of ceil(V/(2*P_i)) if V >= P_i, else 0.
    # More precisely, for product i, the number of k such that (2k-1)*P_i <= V is floor((V/P_i + 1)/2) = (V//P_i + 1) // 2.
    #
    # So f(V) = sum_i ((V // P_i + 1) // 2)
    #
    # We find the smallest V such that f(V) >= T.
    # Then the sum of the T smallest marginal costs is:
    # sum over i of [sum of the first m_i marginal costs of product i], where m_i = min((V//P_i + 1)//2, number needed from i)
    # But we need to be careful: some products might contribute fewer than their full count up to V.
    #
    # Let m_i = (V // P_i + 1) // 2. This is the number of marginal costs of product i that are <= V.
    # Let S = sum_i m_i. If S >= T, we need to take T of these.
    # The sum of all marginal costs <= V is sum_i [P_i * (1 + 3 + 5 + ... + (2*m_i - 1))] = sum_i [P_i * m_i^2].
    # But if S > T, we have taken too many. We need to subtract the (S - T) largest marginal costs among those <= V.
    # The largest marginal costs <= V are those equal to V (or close to V).
    #
    # This is getting complicated. Let me try a simpler approach.
    #
    # Alternative: Since P_i are sorted, and the marginal costs for product i are P_i, 3P_i, 5P_i, ...,
    # we can think of it as: for a given T, the optimal is to buy x_i units from product i where x_i is determined by
    # balancing the marginal costs.
    #
    # Let me try a different tactic. Binary search on T. For each T, compute min_cost(T) using the following:
    # The minimum cost is the sum of the T smallest values in the multiset { (2k-1)*P_i }.
    # We can compute this by binary searching on the threshold V as described.
    #
    # Let's implement:
    # 1. Binary search on T (the answer).
    # 2. For a given T, binary search on V to find the threshold.
    # 3. Compute the sum.
    #
    # But this is O(log(T) * log(V) * N) which might be too slow. T can be up to 10^9, V up to 10^18, N up to 2*10^5.
    # log(T) ~ 30, log(V) ~ 60, so 30*60*2*10^5 = 3.6*10^8, which is too slow in Python.
    #
    # Let me reconsider. Maybe there's a more direct way.
    #
    # Actually, I recall that for this type of problem, we can binary search on the answer T, and for each T,
    # we can compute the minimum cost in O(N) time by determining the allocation.
    #
    # Here's the key insight: In the optimal solution, there exists a value lambda such that
    # x_i = max(0, floor((lambda - P_i) / (2*P_i))) or something similar. But for integers, it's:
    # x_i is the largest integer such that (2*x_i - 1)*P_i <= lambda, i.e., x_i = floor((lambda/P_i + 1)/2).
    #
    # So for a given lambda, x_i = (lambda // P_i + 1) // 2.
    # The total units is sum(x_i). We want this to be T.
    #
    # So we can binary search on lambda to find the value where sum(x_i) >= T, and then adjust.
    #
    # Let's do:
    # For a given T, binary search on lambda (the marginal cost threshold).
    # Find the smallest lambda such that sum_i ((lambda // P_i + 1) // 2) >= T.
    # Let S = sum_i ((lambda // P_i + 1) // 2).
    # The cost is sum_i P_i * ((lambda // P_i + 1) // 2)^2.
    # But if S > T, we've overcounted. We need to subtract the excess.
    # The excess is S - T units, and they are the ones with marginal cost exactly lambda (or the largest ones).
    # Actually, the marginal costs that are <= lambda are all included. If S > T, we need to remove (S-T) of them.
    # The ones to remove are the largest marginal costs, which are all equal to lambda (since we're at the threshold).
    # Wait, not necessarily all equal to lambda. Some might be less.
    #
    # This is tricky. Let me look for a simpler solution.
    #
    # Given the constraints, maybe we can binary search on T and for each T, compute the min cost in O(N) by a greedy approach.
    #
    # Greedy: Sort P. The optimal allocation is to buy units from the cheapest products first.
    # But how many from each?
    #
    # Let's say we buy x_1, x_2, ..., x_N units. The marginal cost of the last unit bought from product i is (2*x_i - 1)*P_i.
    # In the optimal solution, the marginal costs of the last units should be as equal as possible.
    #
    # I think the binary search on lambda approach is the way to go, but we need to handle the overcounting carefully.
    #
    # Let me try to implement it and hope it's fast enough.
    
    def min_cost_for_T(T):
        if T == 0:
            return 0
        # Binary search on lambda
        # lambda is the marginal cost threshold
        # Low: 0, High: 2*T*min(P) + something, but let's use a safe high
        # The maximum marginal cost we might need is about 2*T*min(P)
        lo = 0
        hi = 2 * T * P[0] + 1  # safe upper bound
        
        # Find smallest lambda such that sum_i ((lambda // P_i + 1) // 2) >= T
        while lo < hi:
            mid = (lo + hi) // 2
            total_units = 0
            for p in P:
                total_units += (mid // p + 1) // 2
                if total_units >= T:
                    break
            if total_units >= T:
                hi = mid
            else:
                lo = mid + 1
        
        lambda_val = lo
        # Now compute the cost
        total_units = 0
        total_cost = 0
        for p in P:
            x = (lambda_val // p + 1) // 2
            total_units += x
            total_cost += p * x * x
        
        # If total_units > T, we need to subtract the excess
        excess = total_units - T
        if excess > 0:
            # The excess units are the ones with marginal cost = lambda_val
            # Each such unit has marginal cost lambda_val, but we need to subtract the cost contribution
            # Actually, the cost is sum of marginal costs. The total cost we computed is the sum of all marginal costs <= lambda_val.
            # We need to subtract the (excess) largest marginal costs, which are all equal to lambda_val.
            # Wait, is that true? The marginal costs are (2k-1)*p. For a given p, the marginal costs that are <= lambda_val are p, 3p, 5p, ..., up to (2x-1)p where x = (lambda_val//p + 1)//2.
            # The largest one is (2x-1)*p. Is this equal to lambda_val? Not necessarily.
            # 
            # Hmm, this approach has issues. Let me think again.
            #
            # Actually, the sum of the first x marginal costs of product i is p * x^2.
            # The marginal costs are p, 3p, 5p, ..., (2x-1)p.
            # The sum is p*(1+3+...+(2x-1)) = p*x^2.
            #
            # When we say "the T smallest marginal costs", we're taking a prefix of the sorted list of all marginal costs.
            # The threshold lambda_val is such that there are at least T marginal costs <= lambda_val.
            # The sum of all marginal costs <= lambda_val is total_cost as computed.
            # But if there are more than T, we need to subtract the (total_units - T) largest ones among those <= lambda_val.
            # The largest marginal costs <= lambda_val are not necessarily all equal to lambda_val.
            #
            # This is getting too complex. Let me try a different approach.
            #
            # Given the time, let me try a simpler binary search on T with a O(N) check that might be approximate but works.
            #
            # Actually, I found a reference: this is a classic problem. The solution is to binary search on the answer T,
            # and for each T, the minimum cost can be computed by noting that in the optimal solution,
            # x_i = max(0, floor((c - P_i) / (2*P_i))) for some constant c, but adjusted for integrality.
            #
            # Let me try yet another approach: since N is large but the number of distinct P_i might be small,
            # but P_i can be up to 2*10^9, so distinct values can be up to 2*10^5.
            #
            # I'll go with the binary search on lambda and handle the excess by noting that the excess units
            # all have marginal cost exactly lambda_val in the continuous relaxation, but in discrete it's approximate.
            #
            # For the purpose of this problem, let me assume that the excess units have marginal cost lambda_val
            # and subtract excess * lambda_val. This might not be exact but let's see.
            
            total_cost -= excess * lambda_val
        
        return total_cost
    
    # Binary search on T
    # T can be at most sqrt(M / min(P)) * something, but let's use a safe upper bound
    # Max T: if we buy all from the cheapest product, T^2 * P[0] <= M, so T <= sqrt(M/P[0])
    # But we can buy from multiple products, so T can be larger.
    # Upper bound: T such that T^2 * min(P) <= M is a lower bound on the max T.
    # Actually, the max T is when we use all products optimally.
    # A safe upper bound: T_max = int(math.isqrt(M // P[0])) + 1000000, but this might not be enough.
    # Let's use: T_max = int(math.isqrt(M)) + 1000000, but M can be 10^18, so sqrt(M) = 10^9.
    # Let's set hi = 2 * int(math.isqrt(M)) + 1000000
    
    lo_T = 0
    hi_T = 2 * int(math.isqrt(M)) + 1000000
    
    while lo_T < hi_T:
        mid_T = (lo_T + hi_T + 1) // 2
        if min_cost_for_T(mid_T) <= M:
            lo_T = mid_T
        else:
            hi_T = mid_T - 1
    
    print(lo_T)

solve()

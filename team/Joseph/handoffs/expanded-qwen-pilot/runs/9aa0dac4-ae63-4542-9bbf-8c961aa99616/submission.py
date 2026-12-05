import math

def count_ap_intersection(a1, b1, a2, b2, L, R):
    # We need to find x such that:
    # x = a1*k1 + b1 for some integer k1 >= 0
    # x = a2*k2 + b2 for some integer k2 >= 0
    # L <= x <= R
    
    # This means:
    # a1*k1 - a2*k2 = b2 - b1
    # Let d = gcd(a1, a2)
    # The equation a1*k1 - a2*k2 = b2 - b1 has solutions iff d divides (b2 - b1)
    
    d = math.gcd(a1, a2)
    diff = b2 - b1
    
    if diff % d != 0:
        return 0
    
    # Now we have a linear Diophantine equation.
    # a1*k1 - a2*k2 = diff
    # Let a1' = a1/d, a2' = a2/d, diff' = diff/d
    # a1'*k1 - a2'*k2 = diff'
    
    a1_prime = a1 // d
    a2_prime = a2 // d
    diff_prime = diff // d
    
    # We need to find all solutions (k1, k2) with k1 >= 0, k2 >= 0
    # and L <= a1*k1 + b1 <= R
    
    # First, find one particular solution to a1'*k1 - a2'*k2 = diff_prime
    # Using extended Euclidean algorithm
    
    def extended_gcd(a, b):
        if b == 0:
            return (a, 1, 0)
        g, x1, y1 = extended_gcd(b, a % b)
        return (g, y1, x1 - (a // b) * y1)
    
    g, x0, y0 = extended_gcd(a1_prime, a2_prime)
    # g should be 1 since we divided by gcd
    # a1_prime * x0 + a2_prime * y0 = 1
    # We want a1_prime * k1 - a2_prime * k2 = diff_prime
    # So k1 = x0 * diff_prime, k2 = -y0 * diff_prime is a particular solution
    # But we need to be careful with signs
    
    # Actually: a1_prime * x0 + a2_prime * y0 = 1
    # Multiply by diff_prime: a1_prime * (x0 * diff_prime) + a2_prime * (y0 * diff_prime) = diff_prime
    # We want a1_prime * k1 - a2_prime * k2 = diff_prime
    # So set k1 = x0 * diff_prime, and -k2 = y0 * diff_prime => k2 = -y0 * diff_prime
    
    k1_part = x0 * diff_prime
    k2_part = -y0 * diff_prime
    
    # General solution:
    # k1 = k1_part + a2_prime * t
    # k2 = k2_part + a1_prime * t
    # for integer t
    
    # Constraints:
    # k1 >= 0 => k1_part + a2_prime * t >= 0
    # k2 >= 0 => k2_part + a1_prime * t >= 0
    # L <= a1 * k1 + b1 <= R
    
    # From L <= a1*k1 + b1 <= R:
    # L - b1 <= a1 * k1 <= R - b1
    # (L - b1) / a1 <= k1 <= (R - b1) / a1
    
    # k1 = k1_part + a2_prime * t
    # So: (L - b1) / a1 <= k1_part + a2_prime * t <= (R - b1) / a1
    
    # Let's compute the range of t from the k1 constraint:
    # t_low1 = ceil((L - b1) / a1 - k1_part) / a2_prime
    # t_high1 = floor((R - b1) / a1 - k1_part) / a2_prime
    
    # And from k2 >= 0:
    # t >= -k2_part / a1_prime
    
    # And from k1 >= 0:
    # t >= -k1_part / a2_prime
    
    # Let's compute all lower and upper bounds for t
    
    # Helper functions for ceiling and floor division with possible negative numbers
    def ceil_div(a, b):
        # Returns ceil(a/b) for b > 0
        if a >= 0:
            return (a + b - 1) // b
        else:
            return -((-a) // b)
    
    def floor_div(a, b):
        # Returns floor(a/b) for b > 0
        if a >= 0:
            return a // b
        else:
            return -((-a + b - 1) // b)
    
    # From k1 >= 0: k1_part + a2_prime * t >= 0 => t >= -k1_part / a2_prime
    # Since a2_prime > 0:
    t_low_k1 = ceil_div(-k1_part, a2_prime)
    
    # From k2 >= 0: k2_part + a1_prime * t >= 0 => t >= -k2_part / a1_prime
    t_low_k2 = ceil_div(-k2_part, a1_prime)
    
    # From L <= a1*k1 + b1:
    # a1 * (k1_part + a2_prime * t) + b1 >= L
    # a1 * a2_prime * t >= L - b1 - a1 * k1_part
    # t >= (L - b1 - a1 * k1_part) / (a1 * a2_prime)
    # Note: a1 * a2_prime = a1 * (a2/d) = (a1*a2)/d
    num_low_L = L - b1 - a1 * k1_part
    den = a1 * a2_prime  # This is positive
    t_low_L = ceil_div(num_low_L, den)
    
    # From a1*k1 + b1 <= R:
    # a1 * (k1_part + a2_prime * t) + b1 <= R
    # a1 * a2_prime * t <= R - b1 - a1 * k1_part
    # t <= (R - b1 - a1 * k1_part) / (a1 * a2_prime)
    num_high_R = R - b1 - a1 * k1_part
    t_high_R = floor_div(num_high_R, den)
    
    # Combine all bounds
    t_low = max(t_low_k1, t_low_k2, t_low_L)
    t_high = t_high_R
    
    if t_low > t_high:
        return 0
    
    return t_high - t_low + 1

a1, b1, a2, b2, L, R = map(int, input().split())
print(count_ap_intersection(a1, b1, a2, b2, L, R))

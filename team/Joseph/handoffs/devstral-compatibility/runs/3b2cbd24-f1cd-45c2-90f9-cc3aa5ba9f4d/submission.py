def find_kth_digit(k):
    k = int(k)
    digit_length = 1
    count = 9
    start = 1

    # Step 1: Find the digit length and the range where the k-th digit lies
    while k > digit_length * count:
        k -= digit_length * count
        digit_length += 1
        count *= 10
        start *= 10

    # Step 2: Find the specific number and the digit within that number
    number = start + (k - 1) // digit_length
    digit_index = (k - 1) % digit_length
    kth_digit = str(number)[digit_index]

    return kth_digit

# Read input and print the result
k = input().strip()
print(find_kth_digit(k))

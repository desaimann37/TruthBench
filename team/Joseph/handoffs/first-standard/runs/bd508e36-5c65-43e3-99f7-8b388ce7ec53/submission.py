import sys

def main():
    k = int(sys.stdin.readline().strip())
    
    # Find the block of numbers with the same number of digits
    # 1-digit numbers: 1-9 (9 numbers, 9 digits)
    # 2-digit numbers: 10-99 (90 numbers, 180 digits)
    # 3-digit numbers: 100-999 (900 numbers, 2700 digits)
    # ...
    
    digits = 1
    count = 9
    start = 1
    
    while k > digits * count:
        k -= digits * count
        digits += 1
        count *= 10
        start *= 10
    
    # Now k is the position within the block of numbers with 'digits' digits
    # Find which number it is
    num_index = (k - 1) // digits  # 0-based index in the block
    digit_index = (k - 1) % digits  # which digit in that number
    
    number = start + num_index
    number_str = str(number)
    print(number_str[digit_index])

if __name__ == "__main__":
    main()

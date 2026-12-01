import sys

def main():
    data = sys.stdin.read().strip()
    if not data:
        return
    k = int(data)
    # digits in numbers with `length` digits: 9 * 10**(length-1) numbers
    length = 1
    count = 9
    while k > length * count:
        k -= length * count
        length += 1
        count *= 10
    # now k is 1-based position within the block of `length`-digit numbers
    num_index = (k - 1) // length  # 0-based index within the block
    digit_index = (k - 1) % length
    start = 10 ** (length - 1)
    number = start + num_index
    print(str(number)[digit_index])

if __name__ == "__main__":
    main()

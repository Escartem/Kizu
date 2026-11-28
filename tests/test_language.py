"""Core language: arithmetic, control flow, functions, recursion, built-ins (checked against CPython)."""
import unittest

from harness import VMTestCase


class LanguageTest(VMTestCase):
    def test_arith(self):
        self.check('''
        a = 7
        b = -3
        c = a % 3 + b % 5 + (-7) % 3
        d = (a * b + 10) // 4
        e = a / 4
        f = (a + b) ** 2
        g = 16 ** 0.5
        h = -a + abs(b) * 2
        i = floor(2.7) + ceil(2.1) + round(2.5) + round(-2.5)
        j = sqrt(a * a + 9 * 16 - 33)
        k = 3 < 4
        l = not (a > b) 
        m = 1 if (a > 3 and b < 0) else 0
        n = 1 if (a > 30 or b > 0) else 0
        o = 5 if 0 < b < 10 else 6
        ''')

    def test_control(self):
        self.check('''
        s = 0
        for i in range(10):
            s += i
        t = 0
        for i in range(3, 20, 4):
            t += i
        u = 0
        for i in range(10, 0, -3):
            u = u * 10 + i
        v = 0
        for i in range(4):
            for j in range(i):
                v += 1
        w = 0
        k = 0
        while k < 5:
            k += 1
            w += k * k
        x = 10
        if x < 5:
            r = 1
        elif x < 8:
            r = 2
        elif x < 12:
            r = 3
        else:
            r = 4
        cnt = 0
        while cnt < 100:
            cnt += 7
        z = 0
        if cnt:
            z = 1
        ''')

    def test_functions(self):
        self.check('''
        total = 0
        def add(a, b):
            return a + b
        def clampi(x, lo, hi):
            if x < lo:
                return lo
            if x > hi:
                return hi
            return x
        def sort2(a, b):
            if a > b:
                a, b = b, a
            return a * 100 + b
        def bump():
            global total
            total += 5
        def nested(a, b):
            if a > 0:
                if b > 0:
                    return 1
                return 2
            return 3
        def twice(x):
            return add(x, x)
        def noret(x):
            global total
            total = total + x
        r1 = add(2, 3)
        r2 = add(add(1, 2), add(3, 4))
        r3 = clampi(-5, 0, 10) + clampi(50, 0, 10) * 10 + clampi(7, 0, 10) * 100
        r4 = sort2(9, 4)
        bump()
        bump()
        r5 = nested(1, 1) * 100 + nested(1, -1) * 10 + nested(-1, 1)
        r6 = twice(twice(3)) + add(1, 1) * add(2, 2)
        noret(100)
        k = 0
        while add(k, 1) < 6:
            k += 1
        r7 = k
        ''')

    def test_recursion(self):
        self.check('''
        @recursive
        def fib(n):
            if n < 2:
                return n
            return fib(n - 1) + fib(n - 2)
        @recursive
        def fact(n):
            if n <= 1:
                return 1
            return n * fact(n - 1)
        @recursive
        def is_even(n):
            if n == 0:
                return 1
            return is_odd(n - 1)
        @recursive
        def is_odd(n):
            if n == 0:
                return 0
            return is_even(n - 1)
        @recursive
        def sumto(n):
            local = n * 2
            if n == 0:
                return 0
            part = sumto(n - 1)
            return part + local
        @recursive
        def gcd(a, b):
            if b == 0:
                return a
            return gcd(b, a % b)
        f12 = fib(12)
        f10 = fact(10)
        e = is_even(10) * 10 + is_odd(7)
        s = sumto(10)
        g = gcd(1071, 462)
        ''')

    def test_minmax_ifexp_stack(self):
        self.check('''
        def f(x):
            return x * 2
        a = min(3, 9) + max(3, 9) * 10
        x = 4
        y = 11
        b = min(x, y) * 100 + max(x, y)
        c = max(f(2), f(3), f(1))
        d = min(f(5) - 20, f(1))
        e = f(1) if x > y else f(2)
        push(10)
        push(20)
        push(30)
        p1 = pop()
        p2 = pop() * 100
        p3 = pop() * 10000
        ''')

    def test_powers_inf(self):
        self.check('''
        x = 2.5
        k = 1.7
        p1 = x ** 0.35
        p2 = x ** k
        p3 = x ** -2
        p4 = (x * 4) ** 0
        p5 = 3 ** 0.25
        best = inf
        for d in range(5, 0, -1):
            if d * 1.5 < best:
                best = d * 1.5
        far = 1 if inf > 1e300 else 0
        nfar = 1 if -inf < -1e300 else 0
        ''')


if __name__ == '__main__':
    unittest.main()

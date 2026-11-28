"""Strings: joins, f-strings, indexing, conversions, case-sensitive ord()."""
import unittest

from harness import VMTestCase


class StringTest(VMTestCase):
    def test_strings(self):
        self.check('''
        s = "Hello"
        t = s + " world"
        n = len(t)
        c = t[4]
        f = f"n={n}, c={c}!"
        o = ord("A") + ord("a") * 1000
        word = "aZ5"
        o2 = 0
        for i in range(len(word)):
            o2 = o2 * 1000 + ord(word[i])
        ch = chr(66) + chr(o2 % 1000 + 45)
        i1 = int(-3.7) + int(3.7) * 10
        fl = float("2.5") * 2
        st = str(42) + str(7)
        s2 = "ab"
        s2 += "cd"
        s2 += str(n)
        ln = len(str(12345))
        cnt = 0
        for i in range(len(t)):
            if t[i] == "l":
                cnt += 1
        def greet(name: str) -> str:
            return "hi " + name
        g = greet("bob") + "!"
        ''')


if __name__ == '__main__':
    unittest.main()

"""Heap banks, the overflow check, panic() and the sys library."""
import tempfile
import unittest
from unittest import mock

from harness import CompileError, VMTestCase, compile_src, run_vm

SMALL = 100     # bank size for the tests, so crossing a bank stays fast


def small_banks():
    return mock.patch.multiple('compiler.codegen.emit', LIST_LIMIT=SMALL), \
        mock.patch.multiple('compiler.driver', LIST_LIMIT=SMALL)


def run_small(src, banks):
    a, b = small_banks()
    with a, b:
        got, proj = run_vm(src, heap_banks=banks)
    return got, proj


class MemoryTest(VMTestCase):
    def test_banks_cross_boundary(self):
        src = '''
        from sys import *

        class Item:
            v: float
            name: str

        T = static([i * 2 for i in range(130)])
        t_sum = 0
        for i in range(130):
            t_sum += T[i]
        a = alloc(150)
        for i in range(150):
            a[i] = i * 3
        a[149] += 1
        a_sum = 0
        for i in range(150):
            a_sum += a[i]
        it = Item(7, "hello")
        it.v += 0.5
        item_v = it.v
        item_name = it.name
        mark = heap_mark()
        b = alloc(60)
        b[59] = 9
        heap_release(mark)
        released = heap_used() - mark
        used = heap_used()
        rom = rom_size()
        cap = heap_capacity()
        used2 = bank_used(2)
        free(alloc(5))
        free(alloc(5))
        fb = free_blocks()
        fw = free_words()
        '''
        got, proj = run_small(src.replace('[i * 2 for i in range(130)]',
                                          str([i * 2 for i in range(130)])), 4)
        v = got['vars']
        self.assertTrue(got['finished'])
        self.assertEqual(float(v['t_sum']), sum(i * 2 for i in range(130)))
        self.assertEqual(float(v['a_sum']), sum(i * 3 for i in range(150)) + 1)
        self.assertEqual(float(v['item_v']), 7.5)
        self.assertEqual(v['item_name'], 'hello')
        self.assertEqual(float(v['released']), 0)
        self.assertEqual(float(v['cap']), 4 * SMALL)
        self.assertEqual(float(v['rom']), 131)
        self.assertEqual(float(v['fb']), 1)          # the second alloc(5) reused the first block
        self.assertEqual(float(v['fw']), 6)
        self.assertEqual(float(v.get('_panic', 0)), 0)
        lens = [len(got['lists'].get(n, [])) for n in ('mem', '_mem1', '_mem2', '_mem3')]
        self.assertEqual(lens[0], SMALL)
        self.assertEqual(sum(lens), float(v['used']) + 6)     # the alloc(5) after it
        self.assertEqual(float(v['used2']), float(v['used']) - 2 * SMALL)

    def test_one_bank_unchanged(self):
        got, proj = run_vm('''
        a = alloc(3)
        a[2] = 4
        x = a[2]
        ''')
        self.assertEqual(float(got['vars']['x']), 4)
        self.assertNotIn('_mem1', proj.symbols())

    def test_overflow_panics(self):
        got, _ = run_vm('''
        before = 1
        a = alloc(250000)
        after = 1
        ''', ms=3000)
        v = got['vars']
        self.assertEqual(float(v['before']), 1)
        self.assertEqual(float(v.get('after', 0)), 0)
        self.assertIn('out of heap memory', str(v['_panic']))

    def test_overflow_small_banks(self):
        got, _ = run_small('''
        n = 0
        while True:
            alloc(30)
            n += 1
        ''', 2)
        self.assertEqual(float(got['vars']['n']), (2 * SMALL - 1) // 31)
        self.assertIn('out of heap memory', str(got['vars']['_panic']))

    def test_rom_too_big(self):
        a, b = small_banks()
        with a, b, tempfile.TemporaryDirectory() as tmp, self.assertRaises(CompileError):
            compile_src(f'T = static({list(range(150))})\nx = T[0]\n', tmp, heap_banks=1)


if __name__ == '__main__':
    unittest.main()


class BigArrayTest(VMTestCase):
    def test_array_over_list_limit(self):
        """array(n) past 200,000 items: adding items would stop there, so the project file
        makes the list and the program zeroes it by replacing items."""
        got, proj = run_vm('''
big = array(250000)
big[249999] = 7
big[5] = 3
last = big[249999]
first = big[5]
size = len(big)
''')
        self.assertEqual(float(got['vars']['last']), 7)
        self.assertEqual(float(got['vars']['first']), 3)
        self.assertEqual(float(got['vars']['size']), 250000)

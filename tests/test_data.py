"""Data: Scratch-list arrays, dicts, the heap, structs and methods."""
import unittest

from harness import VMTestCase


class DataTest(VMTestCase):
    def test_arrays(self):
        self.check('''
        data = array([5, 3, 9, 1, 7, 2, 8])
        sieve = array(50)
        out = array(0)
        n = len(data)
        for i in range(n):
            for j in range(n - 1 - i):
                if data[j] > data[j + 1]:
                    data[j], data[j + 1] = data[j + 1], data[j]
        first = data[0]
        last = data[n - 1]
        for i in range(2, 50):
            if sieve[i] == 0:
                append(out, i)
                for j in range(i * i, 50, i):
                    sieve[j] = 1
        primes = len(out)
        data[2] += 100
        data[3] *= 3
        tot = 0
        for i in range(len(data)):
            tot += data[i]
        ''', ignore={'j'})

    def test_dicts_lists(self):
        self.check('''
        LIMIT = 4
        d = dict()
        d[3] = 30
        d[5] = 50
        d[3] += 1
        d[7] = 70
        del d[5]
        n = len(d)
        a = d[3]
        b = d.get(9, -1)
        c = d.get(7, -1)
        has = 1 if 7 in d else 0
        hasnt = 1 if 5 not in d else 0
        ks = 0
        for k in d:
            ks = ks * 100 + k
        vs = 0
        for k, v in d.items():
            vs += v
        for v in d.values():
            vs += v * 2
        names = {"apple": 1, "kiwi": 2}
        names["apple"] += 10
        names["fig"] = 5
        ap = names["apple"] + names["fig"] * 100
        cnt = dict()
        arr = array([3, 1, 3, 2, 3, 1])
        for x in arr:
            if x in cnt:
                cnt[x] += 1
            else:
                cnt[x] = 1
        c3 = cnt[3] * 10 + cnt[1]
        cnt.clear()
        nc = len(cnt)
        last = arr[-1]
        arr.append(9)
        p = arr.pop()
        del arr[0]
        first = arr[0]
        arr[-1] = 42
        l2 = arr[-1]
        arr.insert(1, 77)
        where = arr.index(77)
        lim = LIMIT * 2
        ''')

    def test_heap_structs(self):
        self.check('''
        class Vec3:
            x: float
            y: float
            z: float
            def dot(self, o: Vec3):
                return self.x * o.x + self.y * o.y + self.z * o.z
            def scale(self, k):
                self.x *= k
                self.y *= k
                self.z *= k

        class Node:
            val: int
            next: Node

        class Tree:
            key: int
            left: Tree
            right: Tree

        class Thing:
            a = 5
            b: int

        @recursive
        def insert(t: Tree, k) -> Tree:
            if not t:
                return Tree(k)
            if k < t.key:
                t.left = insert(t.left, k)
            else:
                t.right = insert(t.right, k)
            return t

        @recursive
        def tsum(t: Tree):
            if not t:
                return 0
            return t.key + tsum(t.left) + tsum(t.right)

        @recursive
        def depth(t: Tree):
            if t is None:
                return 0
            return 1 + max(depth(t.left), depth(t.right))

        def length(p: Node):
            n = 0
            while p:
                n += 1
                p = p.next
            return n

        a = Vec3(1, 2, 3)
        b = Vec3(4, 5, 6)
        d1 = a.dot(b)
        b.scale(2)
        bx = b.x + b.y + b.z
        b.x += 1
        bx2 = b.x

        head = 0
        for i in range(5):
            head = Node(i + 1, head)
        s = 0
        p: Node = head
        while p:
            s = s * 10 + p.val
            p = p.next
        ln = length(head.next.next)

        pts = Vec3.array(4)
        for i in range(4):
            pts[i].x = i
            pts[i].y = i * i
        ty = 0
        for i in range(4):
            ty += pts[i].y + pts[i].x

        buf = alloc(10)
        for i in range(10):
            buf[i] = i * 2
        bsum = buf[9] + buf[0] + buf[5]
        buf2 = alloc(10)
        memcpy(buf2, buf, 10)
        cp = buf2[8]

        q = alloc(3)
        free(q)
        q2 = alloc(3)
        reuse = 1 if q == q2 else 0

        root: Tree = None
        keys = array([50, 30, 70, 20, 40, 60, 80, 35])
        for k in keys:
            root = insert(root, k)
        total = tsum(root)
        dep = depth(root)

        st = static([7, 8, 9])
        sv = st[0] + st[2] * 10
        SIZE = 3
        sz = sizeof(Vec3) + SIZE
        dflt = Thing().a
        mk = heap_mark()
        junk = alloc(100)
        heap_release(mk)
        rel = 1 if heap_mark() == mk else 0
        ''', expect={'d1': 32, 'bx': 30, 'bx2': 9, 's': 54321, 'ty': 20, 'bsum': 28, 'reuse': 1, 'total': 385, 'dep': 4, 'sv': 97, 'sz': 6, 'rel': 1, 'dflt': 5, 'ln': 3, 'cp': 16})


if __name__ == '__main__':
    unittest.main()

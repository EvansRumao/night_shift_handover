import unittest
from pipeline import detect, worker

IDX = {"cell": 0, "time": 1, "seq": 2, "bytes": 3, "avail": 4, "prb": None, "vendor": None}


def run(lines):
    w = worker.Worker(IDX)
    w.feed(lines)
    return w.finish()


class Rules(unittest.TestCase):
    def test_duplicates_late_rows_and_restart(self):
        r = run(["A-1,600,3,300,300", "A-1,0,1,100,300", "A-1,300,2,999,300",
                 "A-1,300,4,200,300", "A-1,900,5,50,300"])
        self.assertEqual([x[1] for x in r["cells"]["A-1"]["rows"]], [0, 100, 100, 50])

    def test_incidents(self):
        lines = []
        for cell, down in (("A-1", {1, 2}), ("A-2", {2, 3}), ("B-1", {2})):
            lines += [f"{cell},{i*300},{i},{i},{0 if i in down else 300}" for i in range(6)]
        cells = run(lines)["cells"]
        inc = detect.incidents(cells, {"A": [(300, 1200)]}, {})
        self.assertEqual(len(inc), 1)
        self.assertEqual((inc[0]["start"], inc[0]["end"], inc[0]["planned"]), (300, 1200, True))
        self.assertFalse(detect.incidents(cells, {"A": [(600, 1200)]}, {})[0]["planned"])

    def test_missing_row_breaks_run(self):
        cells = run(["A-1,0,1,1,0", "A-1,600,2,1,0"])["cells"]
        self.assertEqual(detect.incidents(cells, {}, {}), [])


if __name__ == "__main__":
    unittest.main()

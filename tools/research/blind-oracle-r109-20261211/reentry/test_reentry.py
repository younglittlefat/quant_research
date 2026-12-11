"""Focused counterexamples for the only changed investment decision."""
import unittest
from reentry import VARIANTS, apply_reentry


class StateTests(unittest.TestCase):
    def inputs(self):
        parent = {'01': {'A': .8}, '02': {}, '03': {}, '04': {'A': .7},
                  '05': {'B': .9}, '06': {'B': .8}, '07': {}, '08': {'B': .6},
                  '09': {'C': 1.}}
        q = {d: {'A': 2., 'B': 3., 'C': 4.} for d in parent}
        q['04']['A'] = 1.
        return parent, q

    def test_no_exit_and_identity(self):
        p = {'01': {}, '02': {'A': .8}, '03': {'B': .7}}
        q = {d: {} for d in p}
        for v in VARIANTS:
            self.assertEqual(apply_reentry(p, q, v)[0], p)

    def test_empty_and_parent_identity_not_candidate(self):
        p, q = self.inputs()
        out, rows = apply_reentry(p, q, 'R01')
        self.assertEqual(list(out), list(p))
        self.assertEqual(rows[2]['last_pre_exit_leader'], 'A')
        self.assertEqual(rows[6]['last_pre_exit_leader'], 'B')
        self.assertEqual(out['07'], {})
        self.assertEqual(out['08'], p['08'])

    def test_five_semantics(self):
        p, q = self.inputs()
        expected = {'R01': ['04', '08'], 'R02': ['05', '09'], 'R03': ['05', '08'],
                    'R04': ['04', '08'], 'R05': ['06', '08'], 'R06': ['04', '08']}
        for v in VARIANTS:
            out, rows = apply_reentry(p, q, v)
            self.assertEqual([r['day'] for r in rows if r['admitted']], expected[v])
            self.assertTrue(all(out[d] in ({}, p[d]) for d in p))

    def test_missing_does_not_prove_reclaim(self):
        p = {'01': {'A': 1.}, '02': {}, '03': {'A': 1.}}
        for missing in (None, float('nan')):
            q = {'01': {'A': 2.}, '02': {}, '03': {'A': missing}}
            self.assertEqual(apply_reentry(p, q, 'R03')[0]['03'], {})

    def test_tie_empty_breaks_confirmation(self):
        # The existing max-rank top1 adapter emits {} for a tied first rank.
        p = {'01': {'A': 1.}, '02': {}, '03': {'B': 1.}, '04': {}, '05': {'B': 1.}}
        q = {d: {'A': 1., 'B': 2.} for d in p}
        _, rows = apply_reentry(p, q, 'R04')
        self.assertFalse(rows[-1]['consecutive_open_leader'])
        self.assertEqual(rows[-1]['last_pre_exit_leader'], 'B')

    def test_prefix_future_perturbation(self):
        p, q = self.inputs()
        for v in VARIANTS:
            full = apply_reentry(p, q, v)
            for n in range(1, len(p)+1):
                days = list(p)[:n]
                short = apply_reentry({d:p[d] for d in days}, {d:q[d] for d in days}, v)
                self.assertEqual(short, ({d:full[0][d] for d in days}, full[1][:n]))

    def test_renaming_and_calendar_shift(self):
        p, q = self.inputs()
        rename = lambda w: {'renamed_'+s:x for s,x in w.items()}
        for v in VARIANTS:
            expected = {'shift_'+d:rename(w) for d,w in apply_reentry(p, q, v)[0].items()}
            actual = apply_reentry({'shift_'+d:rename(w) for d,w in p.items()},
                                   {'shift_'+d:rename(w) for d,w in q.items()}, v)[0]
            self.assertEqual(expected, actual)

    def test_no_future_fills_or_same_day_execution(self):
        p, q = self.inputs()
        out, _ = apply_reentry(p, q, 'R02')
        sessions = list(p)
        # Target event remains at close. Execution mapping, never signal state, shifts.
        normal = {sessions[i+1]:out[d] for i,d in enumerate(sessions[:-1])}
        delay = {sessions[i+2]:out[d] for i,d in enumerate(sessions[:-2])}
        self.assertEqual(normal['06'], p['05'])
        self.assertEqual(delay['07'], p['05'])
        self.assertEqual(out['07'], {})

    def test_successor_wait_then_zero_then_latch(self):
        p = {'01': {'A': 1.}, '02': {}, '03': {'B': .8}, '04': {'C': .9},
             '05': {'B': 1.}, '06': {}, '07': {'A': .7}}
        q = {d: {'A': 1., 'B': 2., 'C': 3.} for d in p}
        q['04']['A'] = 0.
        out, rows = apply_reentry(p, q, 'R06')
        self.assertEqual(out['03'], {})
        self.assertEqual(out['04'], p['04'])
        # Once restarted, do not introduce a new exit when old q recovers.
        self.assertEqual(out['05'], p['05'])
        # New D3 exit resets old identity to B, not last candidate entry C.
        self.assertEqual(rows[5]['last_pre_exit_leader'], 'B')
        self.assertEqual(out['07'], {})

    def test_successor_missing_sentinel_and_continuous_cash(self):
        p = {'01': {'A': 1.}, '02': {}, '03': {}, '04': {'B': 1.}, '05': {'B': .9}}
        for missing in (None, float('nan'), -999., float('inf'), .00000001):
            q = {d: {'A': missing, 'B': 2.} for d in p}
            q['01']['A'] = 1.
            out, rows = apply_reentry(p, q, 'R06')
            self.assertEqual(out['04'], {})
            self.assertEqual(out['05'], {})
            self.assertEqual(rows[-1]['last_pre_exit_leader'], 'A')
        for eligible in (0., -0.00000001, -1.):
            q = {d: {'A': eligible, 'B': 2.} for d in p}
            q['01']['A'] = 1.
            self.assertEqual(apply_reentry(p, q, 'R06')[0]['04'], p['04'])


if __name__ == '__main__':
    unittest.main()

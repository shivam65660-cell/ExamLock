import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.event_policy import evaluate_event


class MobileEventPolicyTests(unittest.TestCase):
    def test_mobile_background_counts_as_violation(self):
        count, status = evaluate_event('threshold', 3, 0, 'mobile_background')
        self.assertEqual(count, 1)
        self.assertEqual(status, 'in_progress')

    def test_mobile_background_immediate_policy_terminates(self):
        count, status = evaluate_event('immediate', 3, 0, 'mobile_background')
        self.assertEqual(count, 1)
        self.assertEqual(status, 'terminated')

    def test_mobile_resume_is_logged_without_incrementing_violation_count(self):
        count, status = evaluate_event('immediate', 3, 1, 'mobile_resume')
        self.assertEqual(count, 1)
        self.assertEqual(status, 'in_progress')

    def test_threshold_reached_terminates(self):
        count, status = evaluate_event('threshold', 2, 1, 'visibility_hidden')
        self.assertEqual(count, 2)
        self.assertEqual(status, 'terminated')

    def test_time_expired_completes(self):
        count, status = evaluate_event('immediate', 3, 0, 'time_expired')
        self.assertEqual(count, 1)
        self.assertEqual(status, 'completed')

    def test_window_blur_is_logged_without_incrementing_violation_count(self):
        count, status = evaluate_event('immediate', 3, 0, 'window_blur')
        self.assertEqual(count, 0)
        self.assertEqual(status, 'in_progress')

    def test_context_menu_remains_a_violation(self):
        count, status = evaluate_event('immediate', 3, 0, 'context_menu')
        self.assertEqual(count, 1)
        self.assertEqual(status, 'terminated')

    def test_actual_hidden_tab_still_terminates_under_immediate_policy(self):
        count, status = evaluate_event('immediate', 3, 0, 'visibility_hidden')
        self.assertEqual(count, 1)
        self.assertEqual(status, 'terminated')


if __name__ == '__main__':
    unittest.main(verbosity=2)

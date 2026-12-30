import io
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from triage_queue import EmptyQueueError, Patient, TriageCLI, TriageQueue

NOON = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def names(patients):
    return [patient.name for patient in patients]


class PatientTests(unittest.TestCase):
    def test_rejects_invalid_levels(self):
        for level in (0, 4, "1", None, True, 1.0):
            with self.subTest(level=level), self.assertRaises(ValueError):
                Patient("Ana", level)

    def test_rejects_blank_name(self):
        with self.assertRaises(ValueError):
            Patient("   ", 1)

    def test_records_arrival_time(self):
        self.assertIsInstance(Patient("Ana", 1).arrived_at, datetime)


class TriageQueueTests(unittest.TestCase):
    def setUp(self):
        self.queue = TriageQueue()

    def add(self, *patients):
        for name, level in patients:
            self.queue.enqueue(Patient(name, level))

    def test_new_critical_patient_goes_ahead(self):
        self.add(("Ben", 2), ("Cara", 3), ("Ana", 1))
        self.assertEqual(names(self.queue.list_queue()), ["Ana", "Ben", "Cara"])

    def test_critical_arrival_while_queue_is_being_processed(self):
        self.add(("Ben", 2), ("Cara", 3), ("Dan", 2))
        self.assertEqual(self.queue.dequeue().name, "Ben")
        self.add(("Ana", 1))
        self.assertEqual(self.queue.dequeue().name, "Ana")
        self.assertEqual(self.queue.dequeue().name, "Dan")

    def test_same_level_is_fifo_even_with_equal_timestamps(self):
        expected = [f"P{number}" for number in range(50)]
        for name in expected:
            self.queue.enqueue(Patient(name, 2, NOON))
        self.assertEqual([self.queue.dequeue().name for _ in expected], expected)

    def test_earlier_arrival_goes_first_if_registered_late(self):
        self.queue.enqueue(Patient("Second", 2, NOON + timedelta(minutes=5)))
        self.queue.enqueue(Patient("First", 2, NOON))
        self.assertEqual(self.queue.peek().name, "First")

    def test_mixes_timestamps_with_and_without_timezone(self):
        self.queue.enqueue(Patient("Ana", 1, datetime(2026, 1, 1)))
        self.queue.enqueue(Patient("Ben", 1))
        self.assertEqual(names(self.queue.list_queue()), ["Ana", "Ben"])

    def test_peek_and_list_do_not_remove(self):
        self.add(("Ana", 1), ("Ben", 2))
        self.queue.peek()
        self.queue.list_queue()
        self.assertEqual(len(self.queue), 2)

    def test_empty_queue(self):
        with self.assertRaises(EmptyQueueError):
            self.queue.dequeue()
        with self.assertRaises(EmptyQueueError):
            self.queue.peek()
        self.assertEqual(self.queue.list_queue(), [])
        self.assertEqual(self.queue.stats(), {1: 0, 2: 0, 3: 0})

    def test_stats(self):
        self.add(("Ana", 1), ("Ben", 3), ("Cara", 3))
        self.assertEqual(self.queue.stats(), {1: 1, 2: 0, 3: 2})
        self.queue.dequeue()
        self.assertEqual(self.queue.stats(), {1: 0, 2: 0, 3: 2})

    def test_many_workers_never_get_the_same_patient(self):
        for number in range(500):
            self.queue.enqueue(Patient(f"P{number}", number % 3 + 1))
        with ThreadPoolExecutor(max_workers=8) as workers:
            called = list(workers.map(lambda _: self.queue.dequeue().name, range(500)))
        self.assertEqual(len(set(called)), 500)


class CLITests(unittest.TestCase):
    def run_cli(self, *answers):
        output = io.StringIO()
        with patch("builtins.input", side_effect=answers), redirect_stdout(output):
            TriageCLI(TriageQueue()).run()
        return output.getvalue()

    def test_full_flow(self):
        output = self.run_cli("1", "Ben", "3", "1", "Ana", "1", "4", "5", "2", "6")
        self.assertLess(output.index("1. Ana"), output.index("2. Ben"))
        self.assertIn("Total waiting: 2", output)
        self.assertIn("Now attending: Ana", output)

    def test_invalid_input_does_not_crash(self):
        output = self.run_cli("abc", "", "1", "", "Ana", "9", "x", "2", "6")
        self.assertIn("Invalid option", output)
        self.assertIn("name cannot be empty", output)
        self.assertIn("Enter 1, 2 or 3", output)
        self.assertIn("Added: Ana", output)

    def test_empty_queue_shows_a_message(self):
        output = self.run_cli("2", "3", "4", "6")
        self.assertEqual(output.count("No patients are waiting."), 3)

    def test_closed_input_exits_cleanly(self):
        self.assertIn("Goodbye", self.run_cli("1", EOFError()))


if __name__ == "__main__":
    unittest.main()

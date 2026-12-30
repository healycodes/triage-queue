"""Triage queue for a hospital emergency unit.

Patients are attended by triage level first (1 = critical, 2 = urgent,
3 = standard) and by arrival time inside the same level.

Run it with: python triage_queue.py
"""

import heapq
from dataclasses import dataclass, field
from datetime import datetime, timezone
from itertools import count
from threading import Lock

TRIAGE_LEVELS = {1: "critical", 2: "urgent", 3: "standard"}


class EmptyQueueError(Exception):
    """Raised when we ask for a patient and nobody is waiting."""


@dataclass
class Patient:
    name: str
    triage_level: int
    arrived_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self):
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("Patient name cannot be empty.")
        if type(self.triage_level) is not int or self.triage_level not in TRIAGE_LEVELS:
            raise ValueError("Triage level must be 1, 2 or 3.")
        # Keep every timestamp in UTC so any two can always be compared.
        self.arrived_at = self.arrived_at.astimezone(timezone.utc)


class TriageQueue:
    """Priority queue built on a heap.

    Each heap entry is (triage_level, arrived_at, ticket, patient). Python
    compares tuples from left to right, so the smallest entry is always the
    next patient. The ticket is a counter that breaks ties when two patients
    have the same level and the same timestamp.
    """

    def __init__(self):
        self._heap = []
        self._tickets = count()
        self._lock = Lock()

    def __len__(self):
        with self._lock:
            return len(self._heap)

    def enqueue(self, patient):
        """Add a patient in the right position. O(log n)."""
        with self._lock:
            entry = (
                patient.triage_level,
                patient.arrived_at,
                next(self._tickets),
                patient,
            )
            heapq.heappush(self._heap, entry)

    def dequeue(self):
        """Remove and return the next patient. O(log n)."""
        with self._lock:
            if not self._heap:
                raise EmptyQueueError("No patients are waiting.")
            return heapq.heappop(self._heap)[-1]

    def peek(self):
        """Return the next patient without removing them. O(1)."""
        with self._lock:
            if not self._heap:
                raise EmptyQueueError("No patients are waiting.")
            return self._heap[0][-1]

    def list_queue(self):
        """Return everyone waiting, in the order they will be attended."""
        with self._lock:
            return [entry[-1] for entry in sorted(self._heap)]

    def stats(self):
        """Return how many patients are waiting at each triage level."""
        with self._lock:
            totals = {level: 0 for level in TRIAGE_LEVELS}
            for entry in self._heap:
                totals[entry[0]] += 1
            return totals


class TriageCLI:
    """Text menu. It only handles input and output, never queue logic."""

    MENU = """
=== Emergency Triage Queue ===
1. Add a new patient
2. Call the next patient
3. See who is next
4. View the current queue
5. See queue stats
6. Exit"""

    def __init__(self, queue):
        self.queue = queue
        self.actions = {
            "1": self.add_patient,
            "2": self.call_next,
            "3": self.show_next,
            "4": self.show_queue,
            "5": self.show_stats,
        }

    def run(self):
        while True:
            print(self.MENU)
            try:
                choice = input("Choose an option: ").strip()
                if choice == "6":
                    print("Goodbye.")
                    return
                action = self.actions.get(choice)
                if action is None:
                    print("Invalid option. Enter a number from 1 to 6.")
                    continue
                action()
            except EmptyQueueError as error:
                print(error)
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye.")
                return

    def add_patient(self):
        name = self.ask_name()
        level = self.ask_level()
        patient = Patient(name, level)
        self.queue.enqueue(patient)
        print(f"Added: {self.describe(patient)}")

    def call_next(self):
        print(f"Now attending: {self.describe(self.queue.dequeue())}")

    def show_next(self):
        print(f"Next: {self.describe(self.queue.peek())}")

    def show_queue(self):
        patients = self.queue.list_queue()
        if not patients:
            print("No patients are waiting.")
        for position, patient in enumerate(patients, start=1):
            print(f"{position}. {self.describe(patient)}")

    def show_stats(self):
        totals = self.queue.stats()
        for level, total in totals.items():
            print(f"Level {level} ({TRIAGE_LEVELS[level]}): {total}")
        print(f"Total waiting: {sum(totals.values())}")

    @staticmethod
    def ask_name():
        while True:
            name = input("Patient name: ").strip()
            if name:
                return name
            print("The name cannot be empty.")

    @staticmethod
    def ask_level():
        while True:
            answer = input("Triage level (1 critical, 2 urgent, 3 standard): ").strip()
            if answer in ("1", "2", "3"):
                return int(answer)
            print("Enter 1, 2 or 3.")

    @staticmethod
    def describe(patient):
        label = TRIAGE_LEVELS[patient.triage_level]
        arrived = patient.arrived_at.astimezone().strftime("%H:%M:%S")
        return f"{patient.name} - level {patient.triage_level} ({label}), arrived {arrived}"


def main():
    TriageCLI(TriageQueue()).run()


if __name__ == "__main__":
    main()

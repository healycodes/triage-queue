# Triage Queue

A priority queue manager for a hospital emergency unit. It runs in the terminal and uses only Python's standard library.

- Level 1 (critical) goes before level 2 (urgent), and level 2 before level 3 (standard).
- Patients with the same level are attended in arrival order.

## Run it

Needs Python 3.9 or newer.

```bash
python3 triage_queue.py
```

The menu lets you add a patient, call the next one, see who is next, view the queue and see the count per level.

## Run the tests

```bash
python3 -m unittest -v
```

## Use it from code

```python
from triage_queue import Patient, TriageQueue

queue = TriageQueue()
queue.enqueue(Patient("Ben", 3))
queue.enqueue(Patient("Ana", 1))

queue.peek().name      # "Ana"
queue.stats()          # {1: 1, 2: 0, 3: 1}
queue.dequeue().name   # "Ana"
```

## Files

| File | What it has |
|---|---|
| `triage_queue.py` | `Patient`, `TriageQueue` and the text menu |
| `test_triage_queue.py` | Tests for the queue, the edge cases and the menu |
| `DESIGN.md` | Why I used a heap, and how two workers can use the queue safely |

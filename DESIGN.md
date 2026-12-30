# Design notes

## Why a heap

`TriageQueue` stores its patients in a `heapq` heap. Each entry is a tuple:

```
(triage_level, arrived_at, ticket, patient)
```

Python compares tuples from left to right, so level 1 sorts before level 2, and an earlier arrival sorts first inside the same level. `ticket` is a counter that goes up by one per patient. It keeps the order FIFO when two timestamps are identical, and it means Python never has to compare two `Patient` objects.

A new critical patient moves to the front in O(log n) steps, without re-sorting the queue.

| Option | Add | Call next | Why not |
|---|---|---|---|
| **Heap (chosen)** | O(log n) | O(log n) | |
| One `deque` | O(n) | O(1) | FIFO only. A critical patient needs a scan to find the right position. |
| Sorted list | O(n) | O(n) from the front | Adding or removing near the front shifts the other items. |
| Three `deque`s | O(1) | O(1) | Fast, and a good choice for three fixed levels. But every operation has to loop over three queues, and a patient registered late would lose their real arrival position. |

The cost of a heap is that its internal list is not fully sorted. `list_queue()` sorts a copy, which is O(n log n). That is fine because staff view the list far less often than the program needs to stay correct on every arrival.

## Two workers at the same moment

**The scenario:** worker A calls the next patient while worker B adds a new critical patient.

Without protection, A could read the first patient, B could change the heap, and A could then remove a different patient from the one it read. Two workers calling at once could also both read the same patient.

**The solution:** each operation holds one `Lock` from start to finish, so only one worker touches the heap at a time. The order inside `dequeue()` is:

1. Take the lock.
2. Check that someone is waiting.
3. Remove the patient from the heap.
4. Release the lock.
5. Return the patient to the worker, who starts attending them.

The patient is **removed before being attended**, so no other worker can get them. This is what prevents double-processing.

There are two valid results, depending on who takes the lock first:

- **B first:** the critical patient is in the heap, so A receives them.
- **A first:** A receives the patient who was next at that moment, and the critical patient is first for the next call.

Calling `peek()` and then `dequeue()` is two separate steps, so the patient can change in between. Workers should use the patient that `dequeue()` returns.

**Limit:** the lock works for threads in one program. With several servers, the queue would live in a database. A worker would claim a patient in one transaction by changing the status from `waiting` to `in_progress`, for example with `SELECT ... FOR UPDATE SKIP LOCKED` in PostgreSQL.

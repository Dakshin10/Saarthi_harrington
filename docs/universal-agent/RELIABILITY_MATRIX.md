# Reliability matrix

"Replay" is the saved screens and answers of 187 runs. "Phone" is empty until the owner allows a run.
An empty cell is not a pass.

| Situation | Unit tests | Replay | Phone |
|---|---|---|---|
| Permission or location dialog appears | pass | asks the user (was pressed before) | |
| Ride page without fares | pass | waits (was handed over before) | |
| "Done" without proof | pass | 6 runs no longer end at once as "done" | |
| Empty page | pass | 2 model calls replaced by a wait | |
| Press without effect | pass | no change | |
| Counter pressed several times | pass | not in the traces | |
| Guide: user is stuck | pass | not in the traces | |
| Guide: other words typed | pass | not in the traces | |
| Notification over the target | pass | not possible | |
| Slow page | pass | not possible | |
| Connection breaks once | pass | not possible | |
| Speech to text fails on the server | **no test** | not possible | |

Phone runs to do, without payments, orders, calls or messages to real people: Settings switch,
Settings page that is greyed out, clock alarm, search in an unknown app, ride up to the fares, food
search up to the cart, notes, a form with two fields; each in Action and Guide, three times.

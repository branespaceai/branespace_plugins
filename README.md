# Local Scheduler

A registration-only Branespace calendar provider. Core owns schedules, occurrence
admission, profiles and approvals. Calendar calculations are local and receive
no prompts or credentials. Requires the `schedule.next.v1` Core contract.

Supports once, hourly, daily, weekly and monthly recurrences with IANA timezones.
Nonexistent wall times and invalid monthly dates are skipped; repeated local
times run on the first fold only. Core skips times missed while stopped/asleep.

Run tests with the Branespace Python environment and both source roots on
`PYTHONPATH`: `python -m unittest discover -s tests -v`.

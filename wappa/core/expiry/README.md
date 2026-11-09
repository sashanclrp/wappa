# Expiry

Expiry listens for Redis keyspace notifications and dispatches scheduled work. Read [CONTEXT.md](CONTEXT.md), then [ARCHITECTURE.md](ARCHITECTURE.md) and the scheduled-work decision in [ADR-0030](../../../docs/adr/0030-scheduled-work-dispatch.md).

Trace [listener.py](listener.py) through [parser.py](parser.py) and [dispatcher.py](dispatcher.py); inspect [recovery.py](recovery.py) for restart behavior. Check [expiry recovery](../../../tests/test_expiry_recovery.py) and [scheduled expiry](../../../tests/test_scheduled_expiry_redis.py) for the affected path.

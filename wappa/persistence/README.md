# Persistence

Persistence scopes cache backends and stores Inbox Directory tables. Read [CONTEXT.md](CONTEXT.md), then [ARCHITECTURE.md](ARCHITECTURE.md) for scope and backend rules.

Start with [cache_factory.py](cache_factory.py) and [scope.py](scope.py), then follow the affected [memory](memory/), [JSON](json/) or [Redis](redis/) backend. For table or directory changes inspect [tables](tables/) and [inbox_directory](inbox_directory/), and check [backend contracts](../../tests/test_cache_backends_contracts.py) and [Inbox directory](../../tests/test_inbox_directory.py).

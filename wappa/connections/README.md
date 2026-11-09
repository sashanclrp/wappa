# Inbox connections

Connectors turn Platform account authorization into Inbox connection data. Read the Inbox Connector in the inherited [shared glossary](../../CONTEXT.md), then [ADR-0026](../../docs/adr/0026-inbox-connection.md) for the connection design and [root architecture](../../ARCHITECTURE.md) for its runtime setting.

Start with [contract.py](contract.py), follow [meta_login.py](meta_login.py) into the [WhatsApp](whatsapp.py) or [Instagram](instagram.py) connector, and check [Instagram connection](../../tests/test_instagram_connection.py) and [Inbox directory](../../tests/test_inbox_directory.py) tests for the affected path.

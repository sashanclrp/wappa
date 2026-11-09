# Platform registry

The registry composes each Platform's inbound and outbound adapters. Read the inherited [shared glossary](../../CONTEXT.md), then the package scaffolding and multi-Platform sections of [root architecture](../../ARCHITECTURE.md) and [ADR-0031](../../docs/adr/0031-platform-adapter-scaffold.md).

Start at [entry.py](entry.py) and compare the [WhatsApp](whatsapp.py) and [Instagram](instagram.py) wiring. Check [registry](../../tests/test_platform_registry.py), [scaffold](../../tests/test_platform_scaffold.py) and [third Platform contract](../../tests/test_third_platform_contract.py) tests when changing the registration contract.

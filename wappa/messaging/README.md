# Messaging

Messaging constructs and delivers outbound messages through Platform adapters. For terminology read [CONTEXT.md](CONTEXT.md), then read [ARCHITECTURE.md](ARCHITECTURE.md), especially its Messenger method change chain and outbound flows. The [shared glossary](../../CONTEXT.md) defines Inbox and Platform identity.

For a Messenger change, follow the architecture's chain from [IMessenger](../domain/interfaces/messaging_interface.py) through both [WhatsApp](whatsapp/README.md) and [Instagram](instagram/README.md) adapters, the [pipeline](../core/messaging/pipeline/) and any affected [HTTP routes](../api/routes/). Check [parity](../../tests/test_messenger_parity.py), [parameter reach](../../tests/test_messenger_parameter_reach.py) and the relevant adapter-to-wire tests; update the [public contract](../../docs/public-contract.md) when Host behavior changes.

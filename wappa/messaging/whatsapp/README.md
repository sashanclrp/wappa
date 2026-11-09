# WhatsApp messaging adapter

This adapter translates Messenger operations into WhatsApp Graph requests. Read the inherited [messaging glossary](../CONTEXT.md), then [messaging architecture](../ARCHITECTURE.md), including its Messenger change chain and template transport flow.

Start at [messenger/adapter.py](messenger/adapter.py), follow the operation into [payloads](payloads/) and [client.py](client.py), and inspect [media rules](media/rules.py) for media changes. The [Platform registry entry](../../platforms/whatsapp.py) wires the adapter. Check [parameter reach](../../../tests/test_messenger_parameter_reach.py) and the relevant WhatsApp tests such as [payload builders](../../../tests/test_whatsapp_payload_builders.py) or [media rules](../../../tests/test_whatsapp_media_rules.py).

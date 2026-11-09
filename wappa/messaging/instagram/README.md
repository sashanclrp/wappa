# Instagram messaging adapter

This adapter translates Messenger operations into Instagram Graph requests. Read the inherited [messaging glossary](../CONTEXT.md), then [messaging architecture](../ARCHITECTURE.md), including its Instagram adapter and Messenger change chain.

Start at [messenger/adapter.py](messenger/adapter.py), follow the operation into [payloads](payloads/) and [client.py](client.py), and inspect [media rules](media/rules.py) for media changes. The [Platform registry entry](../../platforms/instagram.py) wires the adapter. Check [parameter reach](../../../tests/test_messenger_parameter_reach.py) and the relevant Instagram tests such as [text](../../../tests/test_instagram_text.py) or [media emulation](../../../tests/test_instagram_media_emulation.py).

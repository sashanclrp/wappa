# Plugins

Plugins compose framework extensions into the runtime. Read [CONTEXT.md](CONTEXT.md), then [ARCHITECTURE.md](ARCHITECTURE.md) for lifecycle and dependency boundaries.

Start with [wappa_core_plugin.py](wappa_core_plugin.py) and the affected plugin, then follow registration through [factory/plugin.py](../factory/plugin.py). Check the relevant contract, such as [SSE plugin](../../../tests/test_sse_plugin_contract.py) or [rate limit plugin](../../../tests/test_rate_limit_plugin.py).

For Host configuration and operational options, use the [plugin guide](../../../docs/guides/plugins.md). The older overview under README/ is historical; the local architecture above owns current design.

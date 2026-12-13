"""Optional OpenTelemetry demo. Keeps all spans in memory without a collector."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from omniagent.flow import run
from .flow_demo import ControlledAgent, gate


async def smoke():
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    provider = TracerProvider()
    memory = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(memory))
    try:
        with TemporaryDirectory() as directory:
            decision = await run(gate(), ControlledAgent(), store=Path(directory)/'run.db',
                                 task_id='local-trace', tracer=provider.get_tracer('omniagent'))
        names = [s.name for s in memory.get_finished_spans()]
        assert decision['status'] == 'DELIVERED'
        assert 'omniagent.final_verify' in names
        return dict(status=decision['status'], spans=names)
    finally:
        provider.shutdown()


if __name__ == '__main__':
    print(json.dumps(asyncio.run(smoke())))

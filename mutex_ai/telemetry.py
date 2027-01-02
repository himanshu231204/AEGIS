"""Process-local OpenTelemetry and structured, allowlisted operational events."""

import json
import logging
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Literal, TextIO

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter
from opentelemetry.trace import Status, StatusCode

from .config import Settings

Operation = Literal["check", "migrate", "status", "seed"]


class Telemetry:
    def __init__(
        self,
        settings: Settings,
        stream: TextIO | None = None,
        exporter: SpanExporter | None = None,
    ):
        self.zone = settings.zone
        self.provider = TracerProvider(
            resource=Resource({"service.name": "mutex_ai", "mutex_ai.zone": self.zone})
        )
        if exporter is not None:
            self.provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.tracer = self.provider.get_tracer("mutex_ai.bootstrap")
        self.logger = logging.Logger("mutex_ai.bootstrap", level=settings.log_level)
        self.logger.addHandler(logging.StreamHandler(stream or sys.stderr))
        self.logger.propagate = False

    @contextmanager
    def operation(self, name: Operation) -> Iterator[None]:
        if name not in ("check", "migrate", "status", "seed"):
            raise ValueError("unknown operation")
        with self.tracer.start_as_current_span(
            "mutex_ai." + name, record_exception=False, set_status_on_exception=False
        ) as span:
            ctx = span.get_span_context()
            fields = {
                "operation": name,
                "zone": self.zone,
                "trace_id": f"{ctx.trace_id:032x}",
                "span_id": f"{ctx.span_id:016x}",
            }
            try:
                yield
            except Exception:
                span.set_status(Status(StatusCode.ERROR))
                self.logger.error(
                    json.dumps({**fields, "level": "ERROR", "outcome": "failed"})
                )
                raise
            else:
                self.logger.info(
                    json.dumps({**fields, "level": "INFO", "outcome": "ok"})
                )

    def close(self) -> None:
        self.provider.shutdown()

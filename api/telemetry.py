"""OpenTelemetry setup for the Journal API.

Exporters are enabled only when OTEL_EXPORTER_OTLP_ENDPOINT is set, so tests
and offline development do not try to reach a collector.
"""

import logging
import os

from fastapi import FastAPI
from opentelemetry import metrics, trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

_configured = False
_tracer = None
_meter = None
_entries_created = None


def _resource() -> Resource:
    return Resource.create(
        {
            SERVICE_NAME: os.getenv("OTEL_SERVICE_NAME", "journal-api"),
            "deployment.environment": os.getenv("OTEL_ENVIRONMENT", "development"),
        }
    )


def configure_telemetry() -> None:
    """Configure trace, metric, and log providers once per process."""
    global _configured, _tracer, _meter
    if _configured:
        return

    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
    insecure = os.getenv("OTEL_EXPORTER_OTLP_INSECURE", "true").lower() != "false"
    resource = _resource()

    tracer_provider = TracerProvider(resource=resource)
    meter_provider = MeterProvider(resource=resource)
    logger_provider = LoggerProvider(resource=resource)

    if endpoint:
        tracer_provider.add_span_processor(
            BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, insecure=insecure))
        )
        meter_provider = MeterProvider(
            resource=resource,
            metric_readers=[
                PeriodicExportingMetricReader(
                    OTLPMetricExporter(endpoint=endpoint, insecure=insecure),
                    export_interval_millis=5000,
                )
            ],
        )
        logger_provider.add_log_record_processor(
            BatchLogRecordProcessor(OTLPLogExporter(endpoint=endpoint, insecure=insecure))
        )

    trace.set_tracer_provider(tracer_provider)
    metrics.set_meter_provider(meter_provider)
    set_logger_provider(logger_provider)

    logging.getLogger().addHandler(LoggingHandler(logger_provider=logger_provider))
    LoggingInstrumentor().instrument(set_logging_format=True)

    _tracer = trace.get_tracer("journal-api")
    _meter = metrics.get_meter("journal-api")
    _configured = True


def instrument_app(app: FastAPI) -> None:
    FastAPIInstrumentor.instrument_app(app)


def tracer():
    """Return the Journal API tracer, configuring telemetry if needed."""
    configure_telemetry()
    if _tracer is None:
        raise RuntimeError("telemetry was not configured")
    return _tracer


def entries_created_counter():
    """Return the counter for successfully created journal entries."""
    global _entries_created
    configure_telemetry()
    if _entries_created is None:
        if _meter is None:
            raise RuntimeError("telemetry was not configured")
        _entries_created = _meter.create_counter(
            "journal.entries.created",
            unit="1",
            description="Journal entries created successfully",
        )
    return _entries_created

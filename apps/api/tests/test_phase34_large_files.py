"""Fase 34 (ADR-053): archivos de hasta 50 MB y 1 000 000 de filas.

Los topes de la configuración y de los contratos internos suben; el plazo de procesamiento es
configurable hasta 600 s y la lease de cada trabajo cubre el plazo más el margen de publicación.
Los planes guardados antes (lease de 120 s) se siguen leyendo igual.
"""

import pytest
from pydantic import ValidationError

from dataflow.bootstrap.ai import ai_job_config
from dataflow.modules.executions.contracts import LEASE_MARGIN_SECONDS, ProcessingConfig
from dataflow.platform.config import Settings


def test_default_limits_are_fifty_megabytes_and_a_million_rows() -> None:
    settings = Settings()
    assert settings.max_upload_bytes == 50 * 1024 * 1024
    assert settings.max_csv_rows == 1_000_000
    with pytest.raises(ValidationError):
        Settings(max_csv_rows=1_000_001)
    with pytest.raises(ValidationError):
        Settings(max_upload_bytes=50 * 1024 * 1024 + 1)
    assert Settings(processing_timeout_seconds=600).processing_timeout_seconds == 600


def test_the_lease_covers_the_timeout() -> None:
    small = ProcessingConfig(max_rows=1_000_000, max_columns=128, timeout_seconds=45)
    assert small.lease_seconds == 120
    large = ProcessingConfig(max_rows=1_000_000, max_columns=128, timeout_seconds=300)
    assert large.lease_seconds == 300 + LEASE_MARGIN_SECONDS
    assert small.with_timeout(600).lease_seconds == 600 + LEASE_MARGIN_SECONDS
    assert small.with_timeout(60).lease_seconds == 120
    with pytest.raises(ValidationError):
        ProcessingConfig(max_rows=10, max_columns=5, timeout_seconds=300, lease_seconds=120)


def test_plans_saved_before_keep_their_configuration() -> None:
    saved = {"max_rows": 100_000, "max_columns": 128, "timeout_seconds": 100, "lease_seconds": 120}
    config = ProcessingConfig.model_validate(saved)
    assert config.lease_seconds == 120
    # El hash de la configuración de un plan nuevo con los valores de antes no cambia.
    fresh = ProcessingConfig(max_rows=100_000, max_columns=128, timeout_seconds=45)
    assert set(fresh.model_dump()) == set(config.model_dump())


def test_ai_jobs_get_a_lease_that_covers_their_deadline() -> None:
    config = ProcessingConfig(max_rows=1_000_000, max_columns=128, timeout_seconds=300)
    job = ai_job_config(config)
    assert job.timeout_seconds >= 300
    assert job.lease_seconds >= job.timeout_seconds + LEASE_MARGIN_SECONDS

"""Unit tests for app.services.job_service and transaction rollback."""

from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError

from app.models import JobStatus, PipelineJob, Product
from app.services import job_service
from app.services.job_service import (
    JobNotFoundError,
    JobPersistenceError,
    ProductNotFoundError,
)


def test_create_job_success(db_session):
    product = Product(name="Masala Chai", description="Spiced tea")
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)

    job = job_service.create_job(db=db_session, product_id=product.id)
    assert job.id is not None
    assert job.product_id == product.id
    assert job.status == JobStatus.PENDING


def test_create_job_missing_product(db_session):
    with pytest.raises(ProductNotFoundError):
        job_service.create_job(db=db_session, product_id=uuid4())


def test_get_job_success_and_not_found(db_session):
    product = Product(name="Filter Coffee")
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)

    created = job_service.create_job(db=db_session, product_id=product.id)
    fetched = job_service.get_job(db=db_session, job_id=created.id)
    assert fetched.id == created.id
    assert fetched.status == JobStatus.PENDING

    with pytest.raises(JobNotFoundError):
        job_service.get_job(db=db_session, job_id=uuid4())


def test_create_job_commit_failure_rolls_back_and_keeps_session_usable(db_session):
    product = Product(name="Cold Brew")
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)

    with patch.object(
        db_session,
        "commit",
        side_effect=OperationalError("COMMIT", {}, Exception("simulated disk failure")),
    ):
        with pytest.raises(JobPersistenceError):
            job_service.create_job(db=db_session, product_id=product.id)

    # Verify nothing was persisted and session can still query cleanly
    persisted_jobs = db_session.query(PipelineJob).filter(PipelineJob.product_id == product.id).all()
    assert persisted_jobs == []

import random
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django_huey import periodic_task, task
from huey import crontab

from payouts.models import Payout
from payouts.state_machine import InvalidTransition, transition

MAX_ATTEMPTS = 3
STUCK_THRESHOLD_SECONDS = 30


@periodic_task(crontab(minute="*/1"), queue="default")
def process_pending_payouts():
    now = timezone.now()
    pending_ids = list(
        Payout.objects.filter(status=Payout.STATUS_PENDING)
        .filter(Q(next_retry_at__isnull=True) | Q(next_retry_at__lte=now))
        .values_list("id", flat=True)
    )
    for payout_id in pending_ids:
        process_single_payout(payout_id)


@task(queue="default")
def process_single_payout(payout_id):
    with transaction.atomic():
        payout = Payout.objects.select_for_update().get(id=payout_id)
        if payout.status != Payout.STATUS_PENDING:
            return
        if payout.next_retry_at and payout.next_retry_at > timezone.now():
            return
        transition(payout, Payout.STATUS_PROCESSING)
        payout.attempts += 1
        payout.save(update_fields=["attempts", "updated_at"])

    roll = random.random()
    if roll < 0.70:
        _complete_payout(payout_id)
    elif roll < 0.90:
        _fail_payout(payout_id, "Bank rejected payout")
    else:
        retry_stuck_payout.schedule(args=(payout_id,), delay=STUCK_THRESHOLD_SECONDS)


@task(queue="default")
def retry_stuck_payout(payout_id):
    cutoff = timezone.now() - timedelta(seconds=STUCK_THRESHOLD_SECONDS)
    with transaction.atomic():
        payout = Payout.objects.select_for_update().get(id=payout_id)
        if payout.status != Payout.STATUS_PROCESSING:
            return
        if payout.updated_at > cutoff:
            return
        _requeue_or_fail(payout)


@periodic_task(crontab(minute="*/1"), queue="default")
def reap_stuck_payouts():
    cutoff = timezone.now() - timedelta(seconds=STUCK_THRESHOLD_SECONDS)
    stuck_ids = list(
        Payout.objects.filter(
            status=Payout.STATUS_PROCESSING,
            updated_at__lt=cutoff,
        ).values_list("id", flat=True)
    )
    for payout_id in stuck_ids:
        with transaction.atomic():
            payout = Payout.objects.select_for_update().get(id=payout_id)
            if payout.status != Payout.STATUS_PROCESSING:
                continue
            _requeue_or_fail(payout)


def _requeue_or_fail(payout):
    if payout.attempts >= MAX_ATTEMPTS:
        try:
            transition(payout, Payout.STATUS_FAILED)
        except InvalidTransition:
            return
        payout.failure_reason = "Max retries exceeded"
        payout.save(update_fields=["failure_reason", "updated_at"])
        return

    delay_seconds = 2 ** payout.attempts
    payout.next_retry_at = timezone.now() + timedelta(seconds=delay_seconds)
    payout.save(update_fields=["next_retry_at", "updated_at"])
    transition(payout, Payout.STATUS_PENDING)


def _complete_payout(payout_id):
    with transaction.atomic():
        payout = Payout.objects.select_for_update().get(id=payout_id)
        if payout.status != Payout.STATUS_PROCESSING:
            return
        transition(payout, Payout.STATUS_COMPLETED)


def _fail_payout(payout_id, reason):
    with transaction.atomic():
        payout = Payout.objects.select_for_update().get(id=payout_id)
        if payout.status != Payout.STATUS_PROCESSING:
            return
        try:
            transition(payout, Payout.STATUS_FAILED)
        except InvalidTransition:
            return
        payout.failure_reason = reason
        payout.save(update_fields=["failure_reason", "updated_at"])

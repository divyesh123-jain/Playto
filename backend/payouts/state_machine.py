class InvalidTransition(Exception):
    pass


VALID_TRANSITIONS = {
    "pending": ["processing"],
    "processing": ["completed", "failed", "pending"],
    "completed": [],
    "failed": [],
}


def transition(payout, new_status):
    allowed = VALID_TRANSITIONS.get(payout.status, [])
    if new_status not in allowed:
        raise InvalidTransition(
            f"Cannot transition from {payout.status!r} to {new_status!r}."
        )
    payout.status = new_status
    payout.save(update_fields=["status", "updated_at"])
    return payout

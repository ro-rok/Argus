TRUSTED_RESOLUTION_STATUSES = {"human_confirmed", "verified_resolution", "human_corrected"}


def memory_write_policy(resolution_status: str) -> tuple[bool, str]:
    trusted = resolution_status in TRUSTED_RESOLUTION_STATUSES
    return trusted, "high" if trusted else "untrusted"

from concurrent.futures import ThreadPoolExecutor
import logging
import time
from datetime import datetime, timezone


logger = logging.getLogger(__name__)


LOCK1_PURPOSES = {
    "SELLER_DEPOSIT",
    "BUYER_INSPECTION",
}


def validate_physical_command(command, mode):

    if mode not in ("PHYSICAL_TEST", "PHYSICAL"):
        raise RuntimeError("Invalid physical execution mode.")

    if command.get("mode") != mode:
        raise RuntimeError("Command mode mismatch.")

    if command.get("physicalActuation") is not True:
        raise RuntimeError("Physical execution not authorized.")

    purpose = command.get("purpose")

    if purpose in LOCK1_PURPOSES:
        expected = ("1", 1, 10)

    elif purpose == "BUYER_COLLECTION" and mode == "PHYSICAL":
        expected = ("2", 2, 5)

    else:
        raise RuntimeError("Unauthorized access purpose.")

    actual = (
        command.get("command"),
        command.get("lockNumber"),
        command.get("durationSeconds"),
    )

    if actual != expected:
        raise RuntimeError("Invalid command configuration.")

    expiry = datetime.fromisoformat(
        command["expiresAt"].replace("Z", "+00:00")
    )

    if datetime.now(timezone.utc) >= expiry:
        raise RuntimeError("Command expired.")

    return expected[1]


def execute_physical_command(api, bluetooth, command, mode):

    command_id = command["commandId"]
    claim_token = command["claimToken"]

    def report(event):
        result = api.report_command(
            command_id,
            claim_token,
            event,
        )

        if result.get("status") != event:
            raise RuntimeError(
                "Backend rejected execution event."
            )

    def verify_heartbeat():
        heartbeat = api.heartbeat()

        if (
            heartbeat.get("mode") != mode
            or heartbeat.get("physicalActuation") is not True
        ):
            raise RuntimeError("Gateway mode mismatch.")

    try:
        lock_number = validate_physical_command(
            command, mode
        )

        logger.info("Starting physical preflight.")

        bluetooth.connect()

        if bluetooth.ping() != "PONG:UNI_MARKET_LOCKER_V1":
            raise RuntimeError("Firmware identification failed.")

        if bluetooth.get_status() != (
            "STATUS:1=INACTIVE,2=INACTIVE"
        ):
            raise RuntimeError("Relays are not inactive.")

        verify_heartbeat()

        # Recheck expiry after connection and preflight.
        validate_physical_command(command, mode)

        logger.info("Physical preflight passed.")

        acknowledgement = bluetooth.activate_lock(
            lock_number
        )

        if acknowledgement != f"ACK:{lock_number}:ACTIVE":
            raise RuntimeError(
                "Invalid Arduino acknowledgement."
            )

        # Read serial completion concurrently with backend
        # acknowledgement and heartbeat requests.
        with ThreadPoolExecutor(max_workers=1) as executor:

            future = executor.submit(
                bluetooth.wait_for_completion,
                lock_number,
                command["durationSeconds"] + 5,
            )

            report("ACKNOWLEDGED")
            acknowledged_at = time.monotonic()

            verify_heartbeat()

            completion = future.result(
                timeout=command["durationSeconds"] + 7
            )

        if completion != f"EVENT:{lock_number}:INACTIVE":
            raise RuntimeError(
                "Invalid Arduino completion event."
            )

        if bluetooth.get_status() != (
            "STATUS:1=INACTIVE,2=INACTIVE"
        ):
            raise RuntimeError(
                "Final relay status verification failed."
            )

        remaining = (
            command["durationSeconds"] + 0.5
            - (time.monotonic() - acknowledged_at)
        )

        if remaining > 0:
            time.sleep(remaining)

        verify_heartbeat()

        report("COMPLETED")

        logger.info(
            "Physical Lock %s cycle verified.",
            lock_number,
        )

        return "COMPLETED"

    except Exception:

        logger.exception(
            "Physical command execution failed."
        )

        try:
            report("UNCERTAIN")
        except Exception:
            logger.exception(
                "Unable to report uncertain execution."
            )

        logger.warning(
            "Physical command will not be repeated."
        )

        return "UNCERTAIN"

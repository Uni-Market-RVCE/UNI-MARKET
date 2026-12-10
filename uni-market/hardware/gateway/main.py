import logging
import time

from datetime import datetime, timezone

from .config import settings
from .api_client import GatewayAPI, GatewayAPIError


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger("uni-market-gateway")


def validate_configuration(api):

    settings.validate()

    config = api.configuration()
    expected_mode = settings.execution_mode

    if (
        config.get("lockerId") != settings.locker_id
        or config.get("mode") != expected_mode
        or config.get("physicalActuation")
            is not settings.hardware_enabled
    ):
        raise RuntimeError("Unsafe gateway configuration.")

    logger.info("Backend configuration verified.")
    logger.info("Execution mode: %s", expected_mode)

    return expected_mode


def process_command(api, command):

    command_id = command["commandId"]
    claim_token = command["claimToken"]

    def report(event):

        return api.report_command(
            command_id,
            claim_token,
            event,
        )

    try:

        if (
            command.get("mode") != "SIMULATION"
            or command.get("physicalActuation") is not False
            or (
                command.get("purpose"),
                command.get("command"),
                command.get("lockNumber"),
                command.get("durationSeconds"),
            ) not in (
                ("SELLER_DEPOSIT", "1", 1, 10),
                ("BUYER_INSPECTION", "1", 1, 10),
                ("BUYER_COLLECTION", "2", 2, 5),
            )
        ):
            raise RuntimeError(
                "Unsupported command configuration."
            )

        expiry = datetime.fromisoformat(
            command["expiresAt"].replace("Z", "+00:00")
        )

        if datetime.now(timezone.utc) >= expiry:
            raise RuntimeError("Command expired.")

        logger.info(
            "Command claimed: %s",
            command_id,
        )

        result = report("ACKNOWLEDGED")

        if result.get("status") != "ACKNOWLEDGED":
            raise RuntimeError(
                "Acknowledgement was not accepted."
            )

        logger.info(
            "SIMULATION: Lock %s activation started.",
            command["lockNumber"],
        )

        deadline = time.monotonic() + command["durationSeconds"] + 0.5

        while time.monotonic() < deadline:

            api.heartbeat()

            remaining = deadline - time.monotonic()

            if remaining > 0:
                time.sleep(min(2, remaining))

        result = report("COMPLETED")

        if result.get("status") != "COMPLETED":
            raise RuntimeError(
                "Completion was not accepted."
            )

        logger.info(
            "SIMULATION: Lock %s activation completed.",
            command["lockNumber"],
        )

        logger.info(
            "Command completed: %s",
            command_id,
        )

    except Exception as exc:

        logger.error(
            "Command execution interrupted: %s",
            type(exc).__name__,
        )

        try:
            report("UNCERTAIN")

        except GatewayAPIError:
            logger.error(
                "Unable to report uncertain command."
            )

        logger.warning(
            "Command will not be automatically repeated."
        )


def dispatch_command(api, command):

    mode = command.get("mode")
    bluetooth = None

    try:

        validate_configuration(api)

        if mode != settings.execution_mode:
            raise RuntimeError("Command mode mismatch.")

        if (
            mode == "SIMULATION"
            and not settings.hardware_enabled
            and command.get("physicalActuation") is False
        ):
            return process_command(api, command)

        if (
            mode in ("PHYSICAL_TEST", "PHYSICAL")
            and settings.hardware_enabled
            and command.get("physicalActuation") is True
        ):
            from .physical_execution import (
                validate_physical_command,
                execute_physical_command,
            )

            from .bluetooth_client import BluetoothClient

            # Validate before opening Bluetooth.
            validate_physical_command(command, mode)

            bluetooth = BluetoothClient()

            return execute_physical_command(
                api, bluetooth, command, mode
            )

        raise RuntimeError("Unauthorized execution mode.")

    except Exception:

        logger.exception("Command dispatch rejected.")

        try:
            api.report_command(
                command["commandId"],
                command["claimToken"],
                "UNCERTAIN",
            )
        except Exception:
            logger.exception(
                "Unable to report uncertain dispatch."
            )

        return "UNCERTAIN"

    finally:

        if bluetooth is not None:
            bluetooth.disconnect()


def main():

    logger.info("=" * 50)
    logger.info("UNI-MARKET HARDWARE GATEWAY")
    logger.info("=" * 50)

    logger.info("Locker: %s", settings.locker_id)
    logger.info("Backend: %s", settings.backend_url)
    logger.info(
        "Physical actuation requested: %s",
        settings.hardware_enabled,
    )

    api = GatewayAPI()

    try:

        validate_configuration(api)

        logger.info("Gateway polling started.")

        while True:

            try:

                heartbeat = api.heartbeat()

                if (
                    heartbeat.get("mode")
                        != settings.execution_mode
                    or heartbeat.get("physicalActuation")
                        is not settings.hardware_enabled
                ):
                    raise RuntimeError(
                        "Gateway heartbeat mode mismatch."
                    )

                logger.info("Heartbeat accepted.")

                response = api.claim_command()

                command = response.get("command")

                if command is not None:
                    dispatch_command(api, command)

            except GatewayAPIError as exc:

                logger.warning("%s", exc)

            time.sleep(settings.poll_interval)

    except KeyboardInterrupt:

        logger.info("Gateway stopped by operator.")

    finally:

        api.close()


if __name__ == "__main__":
    main()

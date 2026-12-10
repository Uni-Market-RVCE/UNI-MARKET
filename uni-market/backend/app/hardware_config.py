import os


def enabled(name: str) -> bool:

    return (
        os.getenv(name, "false")
        .strip()
        .lower() == "true"
    )


HARDWARE_INTEGRATION_ENABLED = enabled(
    "HARDWARE_INTEGRATION_ENABLED"
)

PHYSICAL_ACTUATION_ENABLED = enabled(
    "PHYSICAL_ACTUATION_ENABLED"
)

LOCKER_WORKFLOW_CONFIRMED = enabled(
    "LOCKER_WORKFLOW_CONFIRMED"
)

PHYSICAL_TESTING_ENABLED = enabled(
    "PHYSICAL_TESTING_ENABLED"
)

PHYSICAL_COMMISSIONING_COMPLETED = enabled(
    "PHYSICAL_COMMISSIONING_COMPLETED"
)


LOCKER_ID = "LOCKER_01"

LOCK_1_COMMAND = "1"

LOCK_2_COMMAND = "2"

LOCK_1_DURATION_SECONDS = 10

# Provisional until confirmed physically
LOCK_2_DURATION_SECONDS = 5

COMMAND_EXPIRY_SECONDS = 30

GATEWAY_HEARTBEAT_TIMEOUT_SECONDS = 15


def validate_hardware_config():

    if PHYSICAL_ACTUATION_ENABLED:

        if not HARDWARE_INTEGRATION_ENABLED:
            raise RuntimeError(
                "Hardware integration must be enabled first."
            )

        if not LOCKER_WORKFLOW_CONFIRMED:
            raise RuntimeError(
                "Physical locker workflow is not confirmed."
            )


validate_hardware_config()

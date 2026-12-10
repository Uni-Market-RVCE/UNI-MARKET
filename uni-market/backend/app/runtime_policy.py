from app.environment import (
    IS_HARDWARE_DEVELOPMENT,
    PAYMENTS_ENABLED,
)

from app.hardware_config import (
    HARDWARE_INTEGRATION_ENABLED,
    PHYSICAL_ACTUATION_ENABLED,
    PHYSICAL_TESTING_ENABLED,
    LOCKER_WORKFLOW_CONFIRMED,
    PHYSICAL_COMMISSIONING_COMPLETED,
)

from app.execution_policy import (
    SIMULATION_POLICY,
    PHYSICAL_TEST_POLICY,
    PHYSICAL_POLICY,
)


def get_execution_policy():

    if not HARDWARE_INTEGRATION_ENABLED:
        raise RuntimeError(
            "Hardware integration disabled."
        )

    if PHYSICAL_TESTING_ENABLED:

        if (
            IS_HARDWARE_DEVELOPMENT
            and not PAYMENTS_ENABLED
            and LOCKER_WORKFLOW_CONFIRMED
            and not PHYSICAL_ACTUATION_ENABLED
        ):
            return PHYSICAL_TEST_POLICY

        raise RuntimeError(
            "Invalid physical testing configuration."
        )

    if PHYSICAL_ACTUATION_ENABLED:

        if (
            not IS_HARDWARE_DEVELOPMENT
            and PAYMENTS_ENABLED
            and LOCKER_WORKFLOW_CONFIRMED
            and PHYSICAL_COMMISSIONING_COMPLETED
        ):
            return PHYSICAL_POLICY

        raise RuntimeError(
            "Payment-linked physical operation "
            "not commissioned."
        )

    if IS_HARDWARE_DEVELOPMENT and not PAYMENTS_ENABLED:
        return SIMULATION_POLICY

    raise RuntimeError(
        "No authorized hardware execution mode."
    )


def require_execution_policy(expected_mode):

    policy = get_execution_policy()

    if policy.mode != expected_mode:
        raise RuntimeError(
            "Execution mode mismatch."
        )

    return policy
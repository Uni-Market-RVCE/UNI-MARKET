from dataclasses import dataclass


@dataclass(frozen=True)
class ExecutionPolicy:
    mode: str
    execution_mode: str
    physical_actuation: bool
    allowed_purposes: frozenset

    def permits(self, purpose):
        return purpose in self.allowed_purposes

    def matches_command(self, command):
        return (
            command.get("executionMode") == self.execution_mode
            and command.get("physicalActuation")
            is self.physical_actuation
            and self.permits(command.get("purpose"))
        )


SIMULATION_POLICY = ExecutionPolicy(
    mode="SIMULATION",
    execution_mode="DEVELOPMENT_ONLY",
    physical_actuation=False,
    allowed_purposes=frozenset({
        "SELLER_DEPOSIT",
        "BUYER_INSPECTION",
        "BUYER_COLLECTION",
    }),
)

PHYSICAL_TEST_POLICY = ExecutionPolicy(
    mode="PHYSICAL_TEST",
    execution_mode="PHYSICAL_TEST_ONLY",
    physical_actuation=True,
    allowed_purposes=frozenset({
        "SELLER_DEPOSIT",
        "BUYER_INSPECTION",
    }),
)

PHYSICAL_POLICY = ExecutionPolicy(
    mode="PHYSICAL",
    execution_mode="PAYMENT_AUTHORIZED_PHYSICAL",
    physical_actuation=True,
    allowed_purposes=frozenset({
        "SELLER_DEPOSIT",
        "BUYER_INSPECTION",
        "BUYER_COLLECTION",
    }),
)

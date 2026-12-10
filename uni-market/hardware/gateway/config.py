import os
from pathlib import Path
from dataclasses import dataclass

from dotenv import load_dotenv


HARDWARE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(HARDWARE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    locker_id: str = os.getenv(
        "LOCKER_ID", "LOCKER_01"
    )

    hardware_enabled: bool = (
        os.getenv("HARDWARE_ENABLED", "false")
        .strip()
        .lower() == "true"
    )
    
    bluetooth_diagnostics_enabled: bool = (
        os.getenv("BLUETOOTH_DIAGNOSTICS_ENABLED", "false")
        .strip()
        .lower() == "true"
    )

    execution_mode: str = os.getenv(
        "GATEWAY_EXECUTION_MODE", "SIMULATION"
    ).strip().upper()

    commissioning_completed: bool = (
        os.getenv(
            "GATEWAY_COMMISSIONING_COMPLETED", "false"
        ).strip().lower() == "true"
    )

    bluetooth_port: str = os.getenv(
        "BLUETOOTH_PORT", ""
    ).strip()

    baud_rate: int = int(
        os.getenv("BLUETOOTH_BAUD_RATE", "9600")
    )

    read_timeout: float = float(
        os.getenv("SERIAL_READ_TIMEOUT", "0.5")
    )

    command_timeout: float = float(
        os.getenv("COMMAND_TIMEOUT", "3")
    )

    backend_url: str = os.getenv(
        "BACKEND_URL", "http://localhost:8000"
    ).rstrip("/")

    gateway_token: str = os.getenv(
        "GATEWAY_TOKEN", ""
    )

    poll_interval: float = float(
        os.getenv("POLL_INTERVAL", "2")
    )

    def validate(self):

        if self.execution_mode not in (
            "SIMULATION", "PHYSICAL_TEST", "PHYSICAL"
        ):
            raise ValueError("Unsupported execution mode.")

        if self.hardware_enabled != (
            self.execution_mode != "SIMULATION"
        ):
            raise ValueError("Conflicting hardware settings.")

        if (
            self.execution_mode == "PHYSICAL"
            and not self.commissioning_completed
        ):
            raise ValueError(
                "Physical gateway is not commissioned."
            )

        if (
            self.hardware_enabled
            and self.bluetooth_diagnostics_enabled
        ):
            raise ValueError(
                "Diagnostics and actuation cannot run together."
            )

        if self.hardware_enabled:
            if self.backend_url != "http://127.0.0.1:8000":
                raise ValueError("Local backend required.")

            if self.bluetooth_port.upper() != "COM4":
                raise ValueError("Unexpected Bluetooth port.")

        if self.hardware_enabled and not self.bluetooth_port:
            raise ValueError(
                "Bluetooth COM port is required "
                "when hardware is enabled."
            )

        if self.baud_rate <= 0:
            raise ValueError("Invalid baud rate.")

        if self.read_timeout <= 0:
            raise ValueError("Invalid read timeout.")

        if self.command_timeout <= 0:
            raise ValueError("Invalid command timeout.")

        if self.poll_interval <= 0:
            raise ValueError("Invalid poll interval.")


settings = Settings()
settings.validate()

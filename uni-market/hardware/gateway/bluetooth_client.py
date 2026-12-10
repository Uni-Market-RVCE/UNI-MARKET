import logging
import threading
import time

import serial
from serial.tools import list_ports

from .config import settings


logger = logging.getLogger(__name__)


class HardwareError(RuntimeError):
    pass


class HardwareDisabledError(HardwareError):
    pass


class CommandUncertainError(HardwareError):
    pass


class BluetoothClient:

    def __init__(self):
        self.connection = None
        self._mutex = threading.RLock()

    @staticmethod
    def available_ports():
        return [
            {
                "device": port.device,
                "description": port.description,
                "hwid": port.hwid,
            }
            for port in list_ports.comports()
        ]

    @property
    def connected(self):
        return (
            self.connection is not None
            and self.connection.is_open
        )

    def connect(self):
        with self._mutex:

            if not (
                settings.hardware_enabled
                or settings.bluetooth_diagnostics_enabled
            ):
                raise HardwareDisabledError(
                    "Hardware and Bluetooth diagnostics are disabled."
                )

            if self.connected:
                return

            try:
                self.connection = serial.Serial(
                    port=settings.bluetooth_port,
                    baudrate=settings.baud_rate,
                    timeout=settings.read_timeout,
                    write_timeout=settings.command_timeout,
                )

                logger.info(
                    "Connected to serial port %s",
                    settings.bluetooth_port,
                )

            except (serial.SerialException, OSError) as exc:
                self.connection = None

                raise HardwareError(
                    "Unable to establish Bluetooth connection."
                ) from exc

    def disconnect(self):
        with self._mutex:
            try:
                if self.connection is not None:
                    self.connection.close()
            finally:
                self.connection = None

    def _exchange(self, command, expected_prefix):

        if command not in {"P", "S", "1", "2"}:
            raise ValueError("Unsupported hardware command.")
        if command in {"1", "2"} and not settings.hardware_enabled:
            raise HardwareDisabledError(
                "Physical lock activation is disabled."
            )

        with self._mutex:

            if not self.connected:
                self.connect()

            try:
                self.connection.reset_input_buffer()

                self.connection.write(
                    command.encode("ascii")
                )

                self.connection.flush()

                deadline = (
                    time.monotonic()
                    + settings.command_timeout
                )

                while time.monotonic() < deadline:

                    raw = self.connection.readline()

                    if not raw:
                        continue

                    response = raw.decode(
                        "ascii",
                        errors="replace"
                    ).strip()

                    logger.info(
                        "Arduino response: %s",
                        response
                    )

                    if response.startswith("ERROR:"):
                        raise HardwareError(response)

                    if response.startswith(expected_prefix):
                        return response

                raise CommandUncertainError(
                    f"No acknowledgement for command {command}. "
                    "Do not automatically repeat the command."
                )

            except (serial.SerialException, OSError) as exc:
                self.disconnect()

                raise CommandUncertainError(
                    "Communication interrupted. "
                    "Command execution is uncertain."
                ) from exc

    def ping(self):
        return self._exchange(
            "P",
            "PONG:UNI_MARKET_LOCKER_V1"
        )

    def get_status(self):
        return self._exchange(
            "S",
            "STATUS:"
        )

    def activate_lock(self, lock_number):

        if type(lock_number) is not int:
            raise ValueError("Lock number must be an integer.")

        if lock_number not in (1, 2):
            raise ValueError("Only locks 1 and 2 exist.")

        return self._exchange(
            str(lock_number),
            f"ACK:{lock_number}:ACTIVE"
        )


    def wait_for_completion(self, lock_number, timeout):

        if not settings.hardware_enabled:
            raise HardwareDisabledError(
                "Physical hardware is disabled."
            )

        if type(lock_number) is not int or lock_number not in (1, 2):
            raise ValueError("Invalid lock number.")

        if timeout <= 0:
            raise ValueError("Invalid completion timeout.")

        expected = f"EVENT:{lock_number}:INACTIVE"

        with self._mutex:

            if not self.connected:
                raise CommandUncertainError(
                    "Bluetooth connection unavailable."
                )

            deadline = time.monotonic() + timeout
            buffer = bytearray()

            logger.info(
                "Waiting for Arduino event: %s",
                expected,
            )

            try:

                while time.monotonic() < deadline:

                    raw = self.connection.readline()

                    if not raw:
                        continue

                    logger.info(
                        "Arduino completion bytes: %r",
                        raw,
                    )

                    buffer.extend(raw)

                    if len(buffer) > 4096:
                        raise CommandUncertainError(
                            "Unexpected serial response size."
                        )

                    while b"\n" in buffer:

                        line, _, remaining = buffer.partition(b"\n")
                        buffer = bytearray(remaining)

                        response = line.decode(
                            "ascii",
                            errors="replace",
                        ).strip()

                        logger.info(
                            "Arduino completion response: %s",
                            response,
                        )

                        if response == expected:

                            logger.info(
                                "Lock %s completion verified.",
                                lock_number,
                            )

                            return response

                        if response.startswith("ERROR:"):
                            raise CommandUncertainError(response)

                logger.error(
                    "Expected event missing: %s; partial data: %r",
                    expected,
                    bytes(buffer),
                )

                raise CommandUncertainError(
                    "Completion event missing. Do not retry."
                )

            except (serial.SerialException, OSError) as exc:

                self.disconnect()

                raise CommandUncertainError(
                    "Connection lost during execution."
                ) from exc
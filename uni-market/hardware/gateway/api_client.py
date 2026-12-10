import requests

from .config import settings


class GatewayAPIError(RuntimeError):
    pass


class GatewayAPI:

    def __init__(self):

        if not settings.gateway_token:
            raise GatewayAPIError(
                "Gateway authentication token is missing."
            )

        self.session = requests.Session()

        self.session.headers.update({
            "Authorization":
                f"Bearer {settings.gateway_token}",
            "Content-Type": "application/json",
        })

    def _request(self, method, path, payload=None):

        url = f"{settings.backend_url}{path}"

        try:
            response = self.session.request(
                method=method,
                url=url,
                json=payload,
                timeout=(3, 10),
                allow_redirects=False,
            )

            if response.status_code != 200:
                raise GatewayAPIError(
                    f"{method} {path}: "
                    f"HTTP {response.status_code}"
                )

            return response.json()

        except (requests.RequestException, ValueError) as exc:

            raise GatewayAPIError(
                f"Gateway communication failed: {path}"
            ) from exc

    def configuration(self):

        return self._request(
            "GET",
            "/hardware/configuration",
        )

    def heartbeat(self):

        return self._request(
            "POST",
            "/hardware/heartbeat",
        )

    def claim_command(self):

        return self._request(
            "POST",
            "/hardware/commands/claim",
        )

    def report_command(
        self,
        command_id,
        claim_token,
        event,
    ):

        return self._request(
            "POST",
            "/hardware/commands/report",
            {
                "command_id": command_id,
                "claim_token": claim_token,
                "event": event,
            },
        )

    def close(self):

        self.session.close()

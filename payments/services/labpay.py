import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

from django.conf import settings


class LabPayError(Exception):
    pass


class LabPayConfigurationError(LabPayError):
    pass


class LabPayConnectionError(LabPayError):
    pass


class LabPayResponseError(LabPayError):
    pass


class LabPayAPIError(LabPayError):
    def __init__(self, status_code, code, message, *, data=None, errors=None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.data = data
        self.errors = errors or {}


class LabPayClient:
    def __init__(self, *, api_key=None, base_url=None, mode=None, timeout=15):
        self.api_key = api_key if api_key is not None else settings.LABPAY_API_KEY
        self.base_url = (
            base_url if base_url is not None else settings.LABPAY_BASE_URL
        ).rstrip("/")
        self.mode = mode if mode is not None else settings.LABPAY_MODE
        self.timeout = timeout

        parsed_base_url = urlsplit(self.base_url)
        if (
            parsed_base_url.scheme != "https"
            or parsed_base_url.hostname != "api.labyrinthe-rdc.com"
            or parsed_base_url.path.rstrip("/") != "/api"
            or parsed_base_url.query
            or parsed_base_url.fragment
        ):
            raise LabPayConfigurationError(
                "LABPAY_BASE_URL doit être https://api.labyrinthe-rdc.com/api."
            )
        if not self.api_key:
            raise LabPayConfigurationError(
                "Configurez LABPAY_API_KEY dans le fichier .env."
            )
        if self.mode not in {"test", "live"}:
            raise LabPayConfigurationError(
                "LABPAY_MODE doit être « test » ou « live »."
            )
        if self.mode == "test" and not self.api_key.startswith("test_"):
            raise LabPayConfigurationError(
                "Le mode test exige une clé LabPay commençant par test_."
            )
        if self.mode == "live" and (
            self.api_key.startswith("test_")
            or settings.DEBUG
            or not settings.PAYMENTS_LIVE_ENABLED
        ):
            raise LabPayConfigurationError(
                "Le mode réel exige un token réel, DEBUG=False et PAYMENTS_LIVE_ENABLED=True."
            )

    def _request(self, method, path, *, payload=None, query=None):
        url = f"{self.base_url}/V2/{path.lstrip('/')}"
        if query:
            url = f"{url}?{urlencode(query)}"

        body = None
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
        }
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        request = Request(url, data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=self.timeout) as response:
                response_body = response.read()
                status_code = response.status
        except HTTPError as error:
            response_body = error.read()
            status_code = error.code
        except (TimeoutError, URLError, OSError) as error:
            raise LabPayConnectionError(
                "LabPay n'a pas pu être joint. Le résultat du paiement est inconnu."
            ) from error

        try:
            result = json.loads(response_body)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise LabPayResponseError(
                "LabPay a renvoyé une réponse JSON illisible."
            ) from error

        if not isinstance(result, dict):
            raise LabPayResponseError(
                "LabPay a renvoyé une réponse inattendue."
            )

        if status_code >= 400:
            data = result.get("data")
            if status_code == 422 and isinstance(data, dict):
                return result
            raise LabPayAPIError(
                status_code,
                str(result.get("code", "UNKNOWN_ERROR")),
                str(result.get("message", "La requête LabPay a échoué.")),
                data=data,
                errors=result.get("errors"),
            )
        return result

    @staticmethod
    def _data(response):
        data = response.get("data")
        if not isinstance(data, (dict, list)):
            raise LabPayResponseError(
                "La réponse LabPay ne contient pas de données exploitables."
            )
        return data

    def list_providers(self, *, country="COD", operation="deposit"):
        response = self._request(
            "GET",
            "providers",
            query={"country": country, "operation": operation},
        )
        data = self._data(response)
        if not isinstance(data, list):
            raise LabPayResponseError(
                "LabPay n'a pas renvoyé une liste d'opérateurs."
            )
        return data

    def create_deposit(self, *, amount, currency, phone, provider, reference,
                       callback_url, customer_message, metadata):
        return self._request(
            "POST",
            "deposits",
            payload={
                "amount": amount,
                "currency": currency,
                "phone": phone,
                "country": "COD",
                "provider": provider,
                "reference": reference,
                "callback_url": callback_url,
                "customer_message": customer_message,
                "metadata": metadata,
            },
        )

    def get_payment(self, payment_id):
        response = self._request(
            "GET",
            f"payments/{quote(payment_id, safe='')}",
        )
        data = self._data(response)
        if not isinstance(data, dict):
            raise LabPayResponseError(
                "LabPay n'a pas renvoyé le détail du paiement."
            )
        return data

    def sync_payment(self, payment_id):
        response = self._request(
            "POST",
            f"payments/{quote(payment_id, safe='')}/sync",
        )
        data = self._data(response)
        if not isinstance(data, dict):
            raise LabPayResponseError(
                "LabPay n'a pas renvoyé le statut synchronisé."
            )
        return data

    def find_payment_by_reference(self, reference):
        response = self._request(
            "GET",
            "payments",
            query={"reference": reference, "per_page": 1},
        )
        data = self._data(response)
        if not isinstance(data, list):
            raise LabPayResponseError(
                "LabPay n'a pas renvoyé la liste des paiements."
            )
        return data[0] if data else None

    def create_refund(self, *, payment_id, amount, reference, callback_url):
        return self._request(
            "POST",
            "refunds",
            payload={
                "payment_id": payment_id,
                "amount": amount,
                "reference": reference,
                "callback_url": callback_url,
            },
        )

    def find_refund_by_reference(self, reference):
        response = self._request(
            "GET",
            "payments",
            query={"reference": reference, "per_page": 1},
        )
        data = self._data(response)
        if not isinstance(data, list):
            raise LabPayResponseError(
                "LabPay n'a pas renvoyé la liste des paiements."
            )
        return data[0] if data else None

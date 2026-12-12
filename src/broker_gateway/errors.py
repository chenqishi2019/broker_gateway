"""Safe, credential-free error categories for user interfaces and protocol events."""


class GatewayError(Exception):
    pass


class AuthenticationRequired(GatewayError):
    pass


class BrokerRejected(GatewayError):
    pass


class UnknownOrder(GatewayError):
    pass

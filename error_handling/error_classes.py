class EacsaException(Exception):
    """
    Base Exception for EACSA.
    """

    pass


class ResolvingDataServicesError(EacsaException):
    """
    Raised when there is an error resolving ticker data.
    """

    pass


class AIExecutionError(EacsaException):
    """
    Base exceptions for AI execution.
    """

    pass


class APIFinancialError(EacsaException):
    """
    Base exception for API calls to financial endpoints.
    """

    pass


class APIFinancialFetchError(APIFinancialError):
    """
    Raised when the API call to a
    financial service fails.
    """

    pass

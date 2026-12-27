# =======================================================
# Base Exception for EACSA APP
# =======================================================
class EacsaException(Exception):
    """
    Base Exception for EACSA.
    """
    pass


# =======================================================
# Ticker operations
# =======================================================

class TickerOperationException(EacsaException):
    """
    Base exception for ticker operations.
    """
    pass

class ResolvingTickerError(TickerOperationException):
    """
    Raised when there is an error resolving ticker data.
    """
    pass

class FetchFinDataError(TickerOperationException):
    """
    Raised when there is an error fetching financial ticker data.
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

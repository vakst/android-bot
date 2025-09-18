import logging
import colorlog

class LogHandler:
    """Singleton-style logger with colorlog"""

    _logger = None  # class-level shared logger instance

    @classmethod
    def get_logger(cls):
        if cls._logger is None:
            # Configure handler with colorlog
            handler = colorlog.StreamHandler()
            formatter = colorlog.ColoredFormatter(
                "%(log_color)s%(asctime)s.%(msecs)03d [%(threadName)s] %(levelname)s {%(module)s} [%(funcName)s] %(message)s",
                log_colors={
                    "DEBUG": "cyan",
                    "INFO": "green",
                    "WARNING": "yellow",
                    "ERROR": "red",
                    "CRITICAL": "bold_red",
                },
                datefmt='%Y-%m-%d,%H:%M:%S'
            )

            handler.setFormatter(formatter)

            # Create logger
            cls._logger = logging.getLogger()
            cls._logger.setLevel(logging.DEBUG)

            if not cls._logger.handlers:
                cls._logger.addHandler(handler)

        return cls._logger

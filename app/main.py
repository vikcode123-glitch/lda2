from app.core.config import config
from app.core.logging import (
    setup_logging,
    get_logger,
)
from app.core.observability import observer


def main():
    setup_logging()

    logger = get_logger(__name__)

    with observer.track("application_start") as run_id:
        logger.info("Application started")

        print(
            "Application:",
            config.settings.app_name,
        )

        print(
            "Data directory:",
            config.settings.data_dir,
        )

        print("Run ID:", run_id)


if __name__ == "__main__":
    main()
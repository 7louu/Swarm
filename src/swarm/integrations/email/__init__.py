"""Email integration package."""

from swarm.integrations.email.config import EmailConfig, get_email_config
from swarm.integrations.email.service import EmailService

__all__ = ["EmailConfig", "EmailService", "get_email_config"]

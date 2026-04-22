"""EmailService: sends transactional emails over SMTP, falls back to logging in dev."""

import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage

from swarm.integrations.email.config import EmailConfig

logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self, config: EmailConfig):
        self._config = config

    @property
    def is_configured(self) -> bool:
        return self._config.is_smtp_configured

    async def send_verification_email(self, to_address: str, verification_url: str) -> None:
        subject = "Verify your Swarm email address"
        text_body = (
            "Welcome to Swarm.\n\n"
            f"Click the link below to verify your email address:\n\n{verification_url}\n\n"
            "This link expires in 24 hours. If you did not request this, you can ignore this email."
        )
        html_body = (
            "<p>Welcome to Swarm.</p>"
            f"<p>Click the link below to verify your email address:</p>"
            f'<p><a href="{verification_url}">{verification_url}</a></p>'
            "<p>This link expires in 24 hours. "
            "If you did not request this, you can ignore this email.</p>"
        )
        await self._send(to_address, subject, text_body, html_body)

    async def _send(self, to_address: str, subject: str, text_body: str, html_body: str) -> None:
        if not self._config.is_smtp_configured:
            logger.info(
                "[EmailService: dev mode] to=%s subject=%s body=%s",
                to_address,
                subject,
                text_body,
            )
            return

        message = EmailMessage()
        message["From"] = f"{self._config.from_name} <{self._config.from_address}>"
        message["To"] = to_address
        message["Subject"] = subject
        message.set_content(text_body)
        message.add_alternative(html_body, subtype="html")

        await asyncio.to_thread(self._send_smtp_sync, message)

    def _send_smtp_sync(self, message: EmailMessage) -> None:
        cfg = self._config
        context = ssl.create_default_context()
        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=15) as server:
            server.ehlo()
            if cfg.smtp_use_tls:
                server.starttls(context=context)
                server.ehlo()
            if cfg.smtp_username and cfg.smtp_password:
                server.login(cfg.smtp_username, cfg.smtp_password)
            server.send_message(message)

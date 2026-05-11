import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import make_msgid
from importlib import resources

from swarm.integrations.email.config import EmailConfig

logger = logging.getLogger(__name__)


def _load_verification_template() -> str:
    return (
        resources.files("swarm.integrations.email.templates").joinpath("verification.html").read_text(encoding="utf-8")
    )


_VERIFICATION_TEMPLATE: str = _load_verification_template()


def _render_verification_html(verification_url: str, from_name: str) -> str:
    return _VERIFICATION_TEMPLATE.replace("{{verification_url}}", verification_url).replace("{{from_name}}", from_name)


def _render_verification_text(verification_url: str, from_name: str) -> str:
    return (
        f"Welcome to {from_name}.\n\n"
        f"Click the link below to verify your email address:\n\n{verification_url}\n\n"
        "This link expires in 24 hours. If you did not request this, you can ignore this email."
    )


class EmailService:
    def __init__(self, config: EmailConfig):
        self._config = config

    @property
    def is_configured(self) -> bool:
        return self._config.is_smtp_configured

    async def send_verification_email(self, to_address: str, verification_url: str) -> None:
        subject = f"Verify your {self._config.from_name} email address"
        text_body = _render_verification_text(verification_url, self._config.from_name)
        html_body = _render_verification_html(verification_url, self._config.from_name)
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

        from_address = self._config.from_address
        message = EmailMessage()
        message["From"] = f"{self._config.from_name} <{from_address}>"
        message["To"] = to_address
        message["Subject"] = subject
        message["Message-ID"] = make_msgid(domain=from_address.split("@")[-1])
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

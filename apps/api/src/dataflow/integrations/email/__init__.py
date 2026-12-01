"""Envío de correos (Fase 35, ADR-054): puerto, SMTP de la biblioteca estándar y buzón de pruebas.

Sin dependencias nuevas. La contraseña del servidor SMTP nunca se registra: llega desde la
configuración (variable o secreto de Docker) sólo al conectar.
"""

from dataflow.integrations.email.port import EmailMessage, Mailer, MailerError

__all__ = ["EmailMessage", "Mailer", "MailerError"]

#!/usr/bin/env python3
"""
mailer.py — Envio de correos por SMTP (stdlib, sin dependencias).

Configuracion por variables de entorno (todas opcionales):
  SMTP_HOST   si no esta definido, el envio queda DESACTIVADO (no-op)
  SMTP_PORT   defecto 587
  SMTP_USER / SMTP_PASS  credenciales
  SMTP_FROM   remitente (defecto SMTP_USER)
  SMTP_TLS    "true" (defecto) -> STARTTLS
  PUBLIC_URL  base para el enlace de login (defecto http://localhost:4200)

Si el envio esta desactivado o falla, las funciones devuelven False y el
admin puede copiar las credenciales a mano (el panel ya las muestra).
"""

import html
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

NOMBRE_REMITENTE = "VozLab"


def _config() -> dict | None:
    host = os.getenv("SMTP_HOST")
    if not host:
        return None
    usuario = os.getenv("SMTP_USER", "")
    return {
        "host": host,
        "port": int(os.getenv("SMTP_PORT", "587")),
        "user": usuario,
        "pw": os.getenv("SMTP_PASS", ""),
        "from": os.getenv("SMTP_FROM", "") or usuario,
        "tls": os.getenv("SMTP_TLS", "true").lower() in ("1", "true", "yes"),
        "insecure": os.getenv("SMTP_INSECURE", "false").lower() in ("1", "true", "yes"),
    }


def disponible() -> bool:
    return _config() is not None


def enviar_para(destinatario: str, asunto: str, texto: str, html_body: str | None = None) -> bool:
    """Envia un correo. Devuelve True si se envio, False si esta desactivado."""
    cfg = _config()
    if not cfg:
        return False

    msg = EmailMessage()
    msg["From"] = formataddr((NOMBRE_REMITENTE, cfg["from"]))
    msg["To"] = destinatario
    msg["Subject"] = asunto
    msg.set_content(texto)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    with smtplib.SMTP(cfg["host"], cfg["port"], timeout=20) as smtp:
        if cfg["tls"]:
            if cfg["insecure"]:
                smtp.starttls(context=ssl._create_unverified_context())
            else:
                smtp.starttls()
        if cfg["user"]:
            smtp.login(cfg["user"], cfg["pw"])
        smtp.send_message(msg)
    return True


def _url_login() -> str:
    base = os.getenv("PUBLIC_URL", "http://localhost:4200").rstrip("/")
    return f"{base}/login"


def notificar_alta(email: str, name: str, password: str, api_key: str) -> bool:
    """Correo de bienvenida con las credenciales de acceso."""
    url = _url_login()
    nombre = html.escape(name or email)

    texto = (
        f"Hola {name or ''},\n\n"
        f"Ya tienes cuenta en VozLab. Estos son tus datos de acceso:\n\n"
        f"  Email:        {email}\n"
        f"  Contrasena:   {password}\n\n"
        f"Entra aqui: {url}\n\n"
        f"Si quieres usar la API de forma programatica, esta es tu clave "
        f"(cabecera 'x-api-key'):\n  {api_key}\n\n"
        f"Te recomendamos cambiar la contrasena desde 'Mi cuenta' al entrar.\n\n"
        f"— VozLab"
    )

    html_body = (
        f"<p>Hola <b>{nombre}</b>,</p>"
        f"<p>Ya tienes cuenta en <b>VozLab</b>. Estos son tus datos de acceso:</p>"
        f"<table cellpadding=6 cellspacing=0 style='border-collapse:collapse'>"
        f"<tr><td>Email</td><td><code>{html.escape(email)}</code></td></tr>"
        f"<tr><td>Contrasena</td><td><code>{html.escape(password)}</code></td></tr>"
        f"</table>"
        f"<p><a href=\"{url}\">Entrar en VozLab</a></p>"
        f"<p>Tu clave de API (cabecera <code>x-api-key</code>):</p>"
        f"<p><code>{html.escape(api_key)}</code></p>"
        f"<p style='color:#888'>Te recomendamos cambiar la contrasena desde "
        f"<b>Mi cuenta</b> al entrar.</p>"
    )

    return enviar_para(email, "Tu cuenta en VozLab", texto, html_body)

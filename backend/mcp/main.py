import logging
import os
import secrets
from typing import Annotated

import psycopg2
import uvicorn
from mcp.server.mcpserver import MCPServer
from pydantic import Field
from starlette.responses import JSONResponse

log = logging.getLogger("uvicorn.error")

MCP_TOKEN = os.environ["MCP_TOKEN"]
DB_PARAMS = {
    "dbname": "fraud_db",
    "user": "admin",
    "password": os.environ["POSTGRES_PASSWORD"],
    "host": os.getenv("DB_HOST", "postgres"),
    "port": os.getenv("DB_PORT", "5432"),
    "connect_timeout": 5,
    # Yapay zeka araçları yalnızca okuyabilir.
    "options": "-c default_transaction_read_only=on",
}
DB_ERROR = "Veritabanına şu an ulaşılamıyor."

mcp = MCPServer("Fraud Detection MCP")


def query(sql: str, params: tuple):
    connection = psycopg2.connect(**DB_PARAMS)
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()
    finally:
        connection.close()


@mcp.tool()
def get_recent_frauds(hours: Annotated[int, Field(ge=1, le=720)] = 24) -> str:
    """Son saatlerde fraud olarak işaretlenen işlemleri listeler (en yeni 100 kayıt)."""
    try:
        rows = query(
            "SELECT user_id, amount, location, timestamp, reasons FROM transactions"
            " WHERE is_fraud AND timestamp >= NOW() - make_interval(hours => %s)"
            " ORDER BY timestamp DESC LIMIT 100",
            (hours,),
        )
    except psycopg2.Error as exc:
        log.error("Veritabanı hatası: %s", exc)
        return DB_ERROR

    if not rows:
        return f"Son {hours} saat içinde fraud işlemi bulunamadı."

    lines = [f"Son {hours} saat içindeki fraud işlemleri:"]
    for user_id, amount, location, timestamp, reasons in rows:
        lines.append(f"- User: {user_id} | Tutar: {amount} TRY | Konum: {location}\n"
                     f"  Zaman: {timestamp:%Y-%m-%d %H:%M:%S %Z}\n  Neden: {reasons}")
    return "\n".join(lines)


@mcp.tool()
def check_user_status(user_id: str) -> str:
    """Bir kullanıcının son 10 işlemini ve bunların kaçının fraud olduğunu gösterir."""
    try:
        rows = query(
            "SELECT amount, location, timestamp, is_fraud FROM transactions"
            " WHERE user_id = %s ORDER BY timestamp DESC LIMIT 10",
            (user_id.replace("\x00", ""),),
        )
    except psycopg2.Error as exc:
        log.error("Veritabanı hatası: %s", exc)
        return DB_ERROR

    if not rows:
        return f"{user_id} kullanıcısı için işlem geçmişi bulunamadı."

    fraud_count = sum(is_fraud for *_, is_fraud in rows)
    lines = [f"Kullanıcı: {user_id}", f"Son {len(rows)} işlemin {fraud_count} tanesi fraud olarak işaretlendi.", ""]
    for amount, location, timestamp, is_fraud in rows:
        lines.append(f"- {timestamp:%Y-%m-%d %H:%M:%S %Z} | {location} | {amount} TRY | {'FRAUD' if is_fraud else 'TEMİZ'}")
    return "\n".join(lines)


class RequireToken:
    """'Authorization: Bearer <MCP_TOKEN>' başlığı olmayan istekleri reddeder."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            header = dict(scope["headers"]).get(b"authorization", b"")
            if not secrets.compare_digest(header, f"Bearer {MCP_TOKEN}".encode()):
                await JSONResponse({"error": "Unauthorized"}, status_code=401)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def create_app():
    # Varsayılan ayar, tarayıcı saldırılarına karşı yalnızca localhost adresini kabul eder.
    return RequireToken(mcp.streamable_http_app(stateless_http=True, json_response=True))


if __name__ == "__main__":
    uvicorn.run(create_app(), host="0.0.0.0", port=8001)

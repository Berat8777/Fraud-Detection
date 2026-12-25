from mcp.server.fastmcp import FastMCP
import psycopg2
import os
from datetime import datetime, timedelta


DB_HOST = os.getenv("DB_HOST", "localhost")

DB_PARAMS = {
    "dbname": "fraud_db",
    "user": "admin",
    "password": os.environ["POSTGRES_PASSWORD"],
    "host": DB_HOST
}

def get_db_connection():
    return psycopg2.connect(**DB_PARAMS)


mcp = FastMCP("Fraud Detection MCP")

@mcp.tool()
def get_recent_frauds(hours: int = 24) -> str:
    
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        
        cur.execute("""
            SELECT user_id, amount, location, timestamp, reasons 
            FROM transactions 
            WHERE is_fraud = TRUE 
            AND timestamp >= NOW() - INTERVAL '%s hours'
            ORDER BY timestamp DESC
        """, (hours,))
        
        rows = cur.fetchall()
        conn.close()
        
        if not rows:
            return f"Son {hours} saat içinde fraud işlemi bulunamadı. Sistem temiz."
            
        result = f"🚨 Son {hours} Saat İçindeki Fraud Raporu:\n\n"
        for r in rows:
            result += f"- User: {r[0]} | Tutar: {r[1]} TRY | Konum: {r[2]}\n  Zaman: {r[3]}\n  Neden: {r[4]}\n\n"
        return result
    except Exception as e:
        return f"Veritabanı hatası oluştu: {str(e)}"


@mcp.tool()
def check_user_status(user_id: str) -> str:
    
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        
        cur.execute("""
            SELECT amount, location, timestamp, is_fraud 
            FROM transactions 
            WHERE user_id = %s 
            ORDER BY timestamp DESC LIMIT 10
        """, (user_id,))
        
        rows = cur.fetchall()
        conn.close()
        
        if not rows:
            return f"Sistemde {user_id} kullanıcısı için hiçbir işlem geçmişi bulunamadı."
            
        
        fraud_count = sum(1 for r in rows if r[3] is True)
        risk_status = "🔴 YÜKSEK RİSK (İnceleme Gerekli)" if fraud_count > 0 else "🟢 GÜVENLİ"
        
        result = f"👤 Kullanıcı Profili: {user_id}\n🛡️ Risk Durumu: {risk_status}\n\nSon İşlem Geçmişi:\n"
        for r in rows:
            durum = "FRAUD" if r[3] else "TEMİZ"
            result += f"- {r[2]} bölgesinden {r[0]} TRY harcama. ({r[3]}) -> Durum: {durum}\n"
        return result
    except Exception as e:
        return f"Veritabanı hatası oluştu: {str(e)}"

if __name__ == "__main__":
    
    mcp.run(transport='sse')

from http.server import BaseHTTPRequestHandler
import json, os, urllib.request

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")

def save_message(lead_id, talk_id, sender, text, msg_id, origin):
    url  = f"{SUPABASE_URL}/rest/v1/messages"
    data = json.dumps({
        "lead_id": int(lead_id),
        "talk_id": int(talk_id),
        "msg_id":  str(msg_id),
        "sender":  sender,
        "text":    str(text)[:2000],
        "origin":  origin,
    }).encode()
    req = urllib.request.Request(url, data=data, method="POST", headers={
        "Content-Type":  "application/json",
        "apikey":        SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Prefer":        "resolution=ignore-duplicates",
    })
    try:
        urllib.request.urlopen(req, timeout=5)
        return True
    except Exception as e:
        print(f"Supabase error: {e}")
        return False

def process_event(event):
    etype = event.get("type", "")
    if etype not in ("incoming_chat_message", "outgoing_chat_message"):
        return False
    entity  = event.get("_embedded", {}).get("entity", {})
    lead_id = entity.get("id")
    if not lead_id:
        return False
    val     = (event.get("value_after") or [{}])[0]
    msg     = val.get("message", {})
    talk_id = msg.get("talk_id")
    msg_id  = msg.get("id", "")
    origin  = msg.get("origin", "unknown")
    text    = msg.get("text") or msg.get("content") or ""
    if isinstance(text, dict):
        text = text.get("text", "")
    text = str(text).strip()
    if not text or not talk_id:
        return False
    sender = "cliente" if etype == "incoming_chat_message" else "equipo"
    return save_message(lead_id, talk_id, sender, text, msg_id, origin)

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"status":"ok","service":"sisercom-webhook"}')

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body   = self.rfile.read(length)
        try:
            payload = json.loads(body)
        except Exception:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'{"error":"invalid json"}')
            return
        events = payload if isinstance(payload, list) else [payload]
        saved  = sum(1 for e in events if process_event(e))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"ok": True, "saved": saved}).encode())

    def log_message(self, format, *args):
        print(format % args)

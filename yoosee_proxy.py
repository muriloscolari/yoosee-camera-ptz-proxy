# onvif_ptz_bridge.py
from flask import Flask, request
import requests
import hashlib
import base64
from datetime import datetime, timezone
from xml.etree import ElementTree as ET
import os

app = Flask(__name__)

# === CONFIGURAÇÕES ===
CAM_IP = os.getenv('CAM_IP', '192.168.1.100')
CAM_PORT = os.getenv('CAM_PORT', '5000')
CAM_USER = os.getenv('CAM_USER', 'admin')
CAM_PASS = os.getenv('CAM_PASS', 'password')
PROXY_PORT = int(os.getenv('PROXY_PORT', '5050'))

profile_token = None

def generate_wss_header():
    """Gera cabeçalho WS-Security para autenticação ONVIF"""
    nonce_bytes = os.urandom(16)
    nonce_b64 = base64.b64encode(nonce_bytes).decode('utf-8')
    created = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
    
    digest_input = nonce_bytes + created.encode('utf-8') + CAM_PASS.encode('utf-8')
    digest_hash = hashlib.sha1(digest_input).digest()
    password_digest = base64.b64encode(digest_hash).decode('utf-8')

    return f'''<s:Header>
    <Security s:mustUnderstand="1" xmlns="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
      <UsernameToken>
        <Username>{CAM_USER}</Username>
        <Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">{password_digest}</Password>
        <Nonce EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">{nonce_b64}</Nonce>
        <Created xmlns="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">{created}</Created>
      </UsernameToken>
    </Security>
  </s:Header>'''

def get_profile_token():
    """Obtém o profile token da câmera ONVIF"""
    global profile_token
    if profile_token:
        return profile_token
    
    body = '<trt:GetProfiles xmlns:trt="http://www.onvif.org/ver10/media/wsdl"/>'
    payload = f'''<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">
  {generate_wss_header()}
  <s:Body>{body}</s:Body>
</s:Envelope>'''
    
    try:
        url = f"http://{CAM_IP}:{CAM_PORT}/onvif/media_service"
        resp = requests.post(url, data=payload, headers={'Content-Type': 'application/soap+xml'}, timeout=5)
        
        root = ET.fromstring(resp.text)
        for elem in root.iter():
            if 'token' in elem.attrib:
                profile_token = elem.attrib['token']
                print(f"[ONVIF] Profile token obtido: {profile_token}")
                return profile_token
    except Exception as e:
        print(f"[ERRO] Falha ao obter profile token: {e}")
    
    profile_token = "Profile_1"
    return profile_token

def send_onvif_ptz(pan, tilt, zoom):
    """Envia comando PTZ ContinuousMove via ONVIF"""
    token = get_profile_token()
    
    body = f'''<tptz:ContinuousMove xmlns:tptz="http://www.onvif.org/ver20/ptz/wsdl">
      <tptz:ProfileToken>{token}</tptz:ProfileToken>
      <tptz:Velocity>
        <tt:PanTilt x="{pan}" y="{tilt}" xmlns:tt="http://www.onvif.org/ver10/schema"/>
        <tt:Zoom x="{zoom}" xmlns:tt="http://www.onvif.org/ver10/schema"/>
      </tptz:Velocity>
    </tptz:ContinuousMove>'''
    
    payload = f'''<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">
  {generate_wss_header()}
  <s:Body>{body}</s:Body>
</s:Envelope>'''
    
    try:
        url = f"http://{CAM_IP}:{CAM_PORT}/onvif/ptz_service"
        resp = requests.post(url, data=payload, headers={'Content-Type': 'application/soap+xml'}, timeout=2)
        return resp.status_code == 200
    except Exception as e:
        print(f"[ERRO] Falha ao enviar comando PTZ: {e}")
        return False

def send_onvif_stop():
    """Para movimento PTZ via ONVIF"""
    token = get_profile_token()
    
    body = f'''<tptz:Stop xmlns:tptz="http://www.onvif.org/ver20/ptz/wsdl">
      <tptz:ProfileToken>{token}</tptz:ProfileToken>
      <tptz:PanTilt>true</tptz:PanTilt>
      <tptz:Zoom>true</tptz:Zoom>
    </tptz:Stop>'''
    
    payload = f'''<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">
  {generate_wss_header()}
  <s:Body>{body}</s:Body>
</s:Envelope>'''
    
    try:
        url = f"http://{CAM_IP}:{CAM_PORT}/onvif/ptz_service"
        resp = requests.post(url, data=payload, headers={'Content-Type': 'application/soap+xml'}, timeout=2)
        return resp.status_code == 200
    except Exception as e:
        print(f"[ERRO] Falha ao enviar comando Stop: {e}")
        return False

@app.route('/decoder_control.cgi', methods=['GET'])
def decoder_control():
    """Endpoint compatível com Foscam/Amcrest"""
    cmd = request.args.get('command', '')
    
    print(f"[PTZ] Comando recebido: {cmd}")
    
    # Mapeamento de comandos CGI para movimentos PTZ
    commands = {
        '0': (0, 0.5, 0),      # Up
        '2': (0, -0.5, 0),     # Down
        '4': (0.5, 0, 0),      # Left
        '6': (-0.5, 0, 0),     # Right
        '90': (0.5, 0.5, 0),   # Up Left
        '91': (0, 0, 0),       # Stop vertical
        '92': (-0.5, 0.5, 0),  # Up Right
        '93': (0, 0, 0),       # Stop horizontal
        '94': (0.5, -0.5, 0),  # Down Left
        '95': (0, 0, 0),       # Stop
        '96': (-0.5, -0.5, 0), # Down Right
    }
    
    if cmd in commands:
        pan, tilt, zoom = commands[cmd]
        if pan == 0 and tilt == 0 and zoom == 0:
            send_onvif_stop()
        else:
            send_onvif_ptz(pan, tilt, zoom)
    
    return "ok"

@app.route('/cgi-bin/CGIProxy.fcgi', methods=['GET'])
def cgi_proxy():
    """Endpoint compatível com Amcrest"""
    cmd = request.args.get('cmd', '')
    
    print(f"[PTZ Amcrest] Comando: {cmd}")
    
    if 'PtzCtrl' in cmd:
        if 'Up' in cmd:
            send_onvif_ptz(0, 0.5, 0)
        elif 'Down' in cmd:
            send_onvif_ptz(0, -0.5, 0)
        elif 'Left' in cmd:
            send_onvif_ptz(0.5, 0, 0)
        elif 'Right' in cmd:
            send_onvif_ptz(-0.5, 0, 0)
        elif 'Stop' in cmd:
            send_onvif_stop()
    
    return "OK"

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return {"status": "ok", "camera": f"{CAM_IP}:{CAM_PORT}"}

if __name__ == '__main__':
    print("\n" + "╔" + "="*60 + "╗")
    print("║" + " "*60 + "║")
    print("║" + "  🎥 ONVIF PTZ Bridge".center(60) + "║")
    print("║" + "  Foscam/Amcrest CGI → ONVIF PTZ Controller".center(60) + "║")
    print("║" + " "*60 + "║")
    print("╠" + "="*60 + "╣")
    print(f"║  Câmera ONVIF: {CAM_IP}:{CAM_PORT}".ljust(61) + "║")
    print(f"║  Proxy rodando em: 0.0.0.0:{PROXY_PORT}".ljust(61) + "║")
    print("╠" + "="*60 + "╣")
    print("║  Endpoints disponíveis:".ljust(61) + "║")
    print("║    GET /decoder_control.cgi?command=<cmd>".ljust(61) + "║")
    print("║    GET /cgi-bin/CGIProxy.fcgi?cmd=<action>".ljust(61) + "║")
    print("║    GET /health".ljust(61) + "║")
    print("╚" + "="*60 + "╝\n")
    
    app.run(host='0.0.0.0', port=PROXY_PORT, debug=False, threaded=True)

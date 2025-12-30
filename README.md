ONVIF PTZ Bridge (Foscam/Amcrest CGI → ONVIF PTZ)

Descrição
---------
Este projeto é um pequeno servidor HTTP em Python que atua como bridge de comandos PTZ, recebendo comandos no formato CGI usado por câmeras Foscam/Amcrest (decoder_control.cgi / CGIProxy.fcgi) e convertendo-os em comandos ONVIF PTZ (ContinuousMove/Stop) com autenticação WS-Security.

O objetivo principal é resolver o problema de câmeras que não funcionam corretamente com PTZ via ONVIF em softwares como AgentDVR, em especial câmeras baseadas em firmware Yoosee onde o cliente ONVIF nativo do AgentDVR falha ou se comporta de forma inconsistente. Neste cenário, o software fala “Foscam/Amcrest CGI” com o bridge, e o bridge traduz para ONVIF em um formato que a câmera Yoosee compreende. 

Em outras palavras:
- AgentDVR (ou outro software) envia comandos PTZ CGI (Foscam/Amcrest).
- O bridge traduz esses comandos para SOAP/ONVIF com WS-Security.
- A câmera Yoosee recebe comandos ONVIF válidos e executa o movimento PTZ.

Principais características
--------------------------
- Converte comandos CGI Foscam/Amcrest em ONVIF PTZ (ContinuousMove e Stop).
- Suporta movimentos de Pan, Tilt e Zoom.
- Implementa autenticação WS-Security (UsernameToken + PasswordDigest).
- Descobre automaticamente o Profile Token via GetProfiles. 
- Configurável via variáveis de ambiente (IP, porta, usuário, senha).
- Focado em câmeras Yoosee onde o PTZ ONVIF nativo do AgentDVR não funciona.
- Compatível com AgentDVR e qualquer cliente que fale protocolo Foscam/Amcrest CGI. 

Arquitetura
-----------
Fluxo de operação:

1) O cliente (ex: AgentDVR) envia um comando PTZ usando um dos formatos:
   - /decoder_control.cgi?command=...
   - /cgi-bin/CGIProxy.fcgi?cmd=...

2) O bridge:
   - Decodifica o comando CGI (ex: 0 = Up, 4 = Left, etc.).
   - Mapeia para valores de velocidade: pan, tilt, zoom (entre -1.0 e 1.0).
   - Obtém (ou reutiliza) o Profile Token da câmera via ONVIF GetProfiles.
   - Monta uma mensagem SOAP com cabeçalho WS-Security.
   - Envia ContinuousMove ou Stop para a câmera ONVIF.

3) A câmera Yoosee recebe o comando ONVIF, interpreta corretamente e move o PTZ.

Este padrão é especialmente útil quando:
- O ONVIF do AgentDVR não autentica corretamente na câmera Yoosee.
- O AgentDVR obtém RTSP mas falha em PTZ via ONVIF.
- Deseja-se usar o “driver” Foscam/Amcrest já suportado pelo AgentDVR. 

Requisitos
----------
- Python 3.7 ou superior.
- Bibliotecas Python:
  - Flask.
  - requests.

Instalação
----------
1) Clonar o repositório:
   git clone https://github.com/seu-usuario/onvif-ptz-bridge.git
   cd onvif-ptz-bridge

2) Criar e ativar um ambiente virtual (opcional, mas recomendado):
   python -m venv venv
   source venv/bin/activate       (Linux/Mac)
   venv\Scripts\activate          (Windows)

3) Instalar dependências:
   pip install flask requests

Configuração
------------
O bridge é configurado via variáveis de ambiente ou edição direta do código:

- CAM_IP     : IP da câmera ONVIF (ex: 192.168.1.100)
- CAM_PORT   : Porta do serviço ONVIF (ex: 5000)
- CAM_USER   : Usuário da câmera
- CAM_PASS   : Senha da câmera
- PROXY_PORT : Porta do bridge (padrão 5050)

Exemplo de configuração (Linux):

   export CAM_IP="192.168.1.100"
   export CAM_PORT="5000"
   export CAM_USER="admin"
   export CAM_PASS="password"
   export PROXY_PORT="5050"

Uso
---
1) Iniciar o servidor:

   python onvif_ptz_bridge.py

   O bridge ficará escutando em:
   http://0.0.0.0:5050

2) Configurar o vídeo normalmente via RTSP diretamente na câmera Yoosee:
   - Live URL: rtsp://SEU_IP_CAMERA:554/onvif1
   - Usuário/senha: os mesmos da câmera.

3) Configuração no AgentDVR:

   - Video Source:
     - Source Type: RTSP.
     - Live URL: rtsp://SEU_IP_CAMERA:554/onvif1.
   - PTZ Settings:
     - Controller: Network Camera.
     - Model: selecione um modelo que usa CGI Foscam/Amcrest (por exemplo,
       “Foscam FI8918W” ou um modelo Amcrest suportado). 
     - PTZ URL: http://IP_DO_BRIDGE:5050
     - Port: 5050

Assim:
- AgentDVR manda comandos Foscam/Amcrest para http://IP_DO_BRIDGE:5050.
- O bridge converte esses comandos para ONVIF.
- A câmera Yoosee recebe ONVIF PTZ válido e se move corretamente.

Endpoints implementados
-----------------------
1) /decoder_control.cgi (estilo Foscam)

   Exemplo:
   http://IP_BRIDGE:5050/decoder_control.cgi?command=0

   Comandos suportados (parâmetro command):
   - 0  : Up
   - 2  : Down
   - 4  : Left
   - 6  : Right
   - 90 : Up Left
   - 92 : Up Right
   - 94 : Down Left
   - 96 : Down Right
   - 91, 93, 95 : Stop (vertical/horizontal/geral)

   Cada comando é convertido em chamada ContinuousMove ou Stop no ONVIF.

2) /cgi-bin/CGIProxy.fcgi (estilo Amcrest)

   Exemplo:
   http://IP_BRIDGE:5050/cgi-bin/CGIProxy.fcgi?cmd=PtzCtrlUp

   Comandos suportados (parâmetro cmd contendo):
   - PtzCtrlUp
   - PtzCtrlDown
   - PtzCtrlLeft
   - PtzCtrlRight
   - PtzCtrlStop. 
3) /health

   Endpoint simples para verificação:
   http://IP_BRIDGE:5050/health

Detalhes de implementação
-------------------------
- WS-Security:
  - Usa UsernameToken com PasswordDigest:
    PasswordDigest = Base64( SHA1( Nonce + Created + Password ) ).
  - Nonce é gerado com 16 bytes aleatórios.
  - Created segue formato ISO8601 UTC com milissegundos (YYYY-MM-DDTHH:MM:SS.mmmZ). 

- Descoberta de Profile Token:
  - Chama GetProfiles no serviço media_service.
  - Extrai o atributo token do primeiro profile encontrado.
  - Token é cacheado em memória para evitar chamadas repetidas. 
- PTZ:
  - ContinuousMove é usado para iniciar o movimento.
  - Stop é usado para parar Pan/Tilt/Zoom.
  - Valores de pan/tilt/zoom são floats entre -1.0 e 1.0.
  - Mapeamento de comandos CGI foi ajustado para que esquerda/direita não fiquem invertidas.

Foco em câmeras Yoosee
----------------------
Muitas câmeras baseadas em plataforma Yoosee expõem serviços ONVIF, mas:
- Podem rejeitar cabeçalhos WS-Security de alguns clientes.
- Podem retornar URLs RTSP inconsistentes.
- Frequentemente não respondem corretamente ao PTZ via ONVIF em clientes como AgentDVR.

Este bridge contorna essas limitações ao:
- Implementar WS-Security de forma compatível com a câmera.
- Separar vídeo (RTSP direto) de controle (CGI → ONVIF).
- Permitir que o AgentDVR use um “driver” Foscam/Amcrest estável enquanto a câmera Yoosee recebe comandos ONVIF nativos.

De forma técnica:
- O AgentDVR continua falando protocolo CGI Foscam/Amcrest.
- O bridge atua como tradutor entre CGI e ONVIF PTZ.
- A câmera Yoosee enxerga apenas comandos ONVIF SOAP com WS-Security válidos.

Troubleshooting
---------------
1) PTZ não se move:
   - Verificar CAM_IP, CAM_PORT, CAM_USER e CAM_PASS.
   - Testar o serviço ONVIF da câmera:
     http://CAM_IP:CAM_PORT/onvif/device_service.
   - Conferir logs do bridge; se não aparecer “[PTZ] Comando recebido”,
     o cliente não está apontando para IP/porta corretos.

2) Direções invertidas:
   - Ajustar sinais de pan/tilt no dicionário de comandos no código.
   - Pan positivo costuma representar movimento para a direita.

3) Vários perfis ONVIF:
   - O bridge usa o primeiro profile retornado pelo GetProfiles.
   - Se necessário, adaptar get_profile_token() para escolher outro profile.

Segurança
---------
- Projeto pensado para uso em rede local.
- Não exponha a porta do bridge diretamente na internet.

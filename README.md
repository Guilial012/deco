# 🔍 DECO Network Monitor

Sistema de monitoramento de rede doméstica com dashboard em tempo real.

## 🚀 Funcionalidades

- 📡 Monitoramento de status da rede (online, latência, perda)
- ⚡ Teste de velocidade (download, upload, ping)
- 📱 Detecção de dispositivos conectados
- 🧠 Identificação inteligente (mDNS + fabricante)
- 🔔 Alertas em tempo real (entrada/saída de dispositivos)
- 🕓 Histórico de eventos

## 🧱 Arquitetura

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python (Flask + SocketIO)
- **Descoberta de dispositivos:** ARP + Ping + mDNS (Zeroconf)

## 📦 Instalação

```bash
git clone https://github.com/seu-usuario/deco-monitor.git
cd deco-monitor/backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

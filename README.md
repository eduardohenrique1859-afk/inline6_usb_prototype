# INLINE6 USB Prototype (Linux/Ubuntu) — pyusb + libusb

Este é um **protótipo funcional em Python** para validar a comunicação USB de baixo nível com o **Cummins INLINE6** no Linux (Ubuntu).  
Foco: **detectar o dispositivo (VID 0x0AFE, PID 0x0004), abrir, configurar, descobrir endpoints bulk e realizar leituras/transferências** com timeouts e *retry* seguro.

> ⚠️ **Atenção**: operações de **escrita** podem alterar o estado do dispositivo. Use `read`/`loop-read` para validação inicial. Execute `write` **somente** se você souber exatamente o comando/protocolo esperado pelo hardware.

---

## ✅ Requisitos

- Ubuntu 22.04+
- Python 3.11+
- libusb 1.0 e headers de desenvolvimento
- Permissões udev para acesso não-root

```bash
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3-pip libusb-1.0-0 libusb-1.0-0-dev
```

## 🔧 Instalação

```bash
cd meu-novo-projeto
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 🔐 Permissões (udev)

Regra para permitir acesso ao dispositivo (VID 0x0AFE, PID 0x0004) sem sudo:

```bash
sudo cp udev/99-cummins-inline6.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
sudo usermod -a -G plugdev $USER
# Replug o INLINE6 e faça logout/login (ou reinicie)
```

Verifique com:

```bash
lsusb | grep -Ei "0afe:0004|cummins|inline"
```

## ▶️ Uso

Liste dispositivos detectados:

```bash
python -m src.cli list
```

Info detalhada (produto, fabricante, serial, endpoints):

```bash
python -m src.cli info --index 0
```

Leitura única (tenta ler até N bytes, timeout ms):

```bash
python -m src.cli read --index 0 --size 512 --timeout 200
```

Leitura contínua (Ctrl+C para sair):

```bash
python -m src.cli loop-read --index 0 --size 64 --timeout 100
```

Escrita (hex string; use com cautela):

```bash
python -m src.cli write --index 0 --hex "01 02 03 04"
```

## 📁 Estrutura

```
meu-novo-projeto/
├─ README.md
├─ requirements.txt
├─ udev/
│  └─ 99-cummins-inline6.rules
├─ src/
│  ├─ __init__.py
│  ├─ util.py
│  ├─ inline6_usb.py
│  └─ cli.py
└─ tests/
   └─ smoke_usb.py
```

## 🧪 Dica de teste rápido

Sem enviar comandos, use apenas leituras: muitos adaptadores expõem eventos/heartbeats no endpoint interrupt ou bulk IN.
Se read esgotar o timeout, o caminho USB ainda foi validado.

## 🛡️ Segurança

- Não reflasheie/alterne modos sem documentação oficial.
- Use cabo e alimentação estáveis (evita quedas durante operações críticas).
- Para logs detalhados, exporte INLINE6_LOG=1 para ativar DEBUG.

## 📜 Licença

MIT — use e modifique à vontade.

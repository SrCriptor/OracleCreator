<div align="center">

# ☁️ OracleCreator

Automação e painel web para gerenciamento e execução de stacks na **Oracle Cloud Infrastructure (OCI)** com notificações integradas via **Discord Webhook**.

</div>

---

## 📂 Estrutura do Projeto

| Arquivo / Pasta | Descrição |
| :--- | :--- |
| 🐍&nbsp;[`oracle_bot.py`](./oracle_bot.py) | Núcleo do bot responsável pela comunicação com a API da Oracle (OCI), controle de filas/stacks e envio de logs via Discord. |
| 🌐&nbsp;[`app.py`](./app.py) | Servidor web (Flask/Dashboard) para controle de status, interface visual e monitoramento em tempo real. |
| 📁&nbsp;[`templates/`](./templates) | Arquivos HTML da interface web do painel de controle. |
| 🐳&nbsp;[`Dockerfile`](./Dockerfile) | Configuração de container para deploy contínuo em plataformas como Render ou VPS. |
| 📦&nbsp;[`requirements.txt`](./requirements.txt) | Lista de dependências Python necessárias para rodar o projeto. |

---

## ⚙️ Configuração e Credenciais

Para manter suas credenciais seguras, o sistema utiliza variáveis de ambiente ou arquivo de configuração seguro seguindo esta estrutura JSON:

```json
{
  "ADMIN_USER": "seu_usuario_admin",
  "ADMIN_PASSWORD": "sua_senha_segura",
  "ORACLE_WEBHOOK": "https://discord.com/api/webhooks/SEU_ID/SEU_TOKEN",
  "OCI_FINGERPRINT": "aa:bb:cc:dd:ee:ff:00:11:22:33:44:55:66:77:88:99",
  "OCI_PRIVATE_KEY": "-----BEGIN PRIVATE KEY-----\nSUA_CHAVE_PRIVADA_AQUI\n-----END PRIVATE KEY-----",
  "OCI_USER_OCID": "ocid1.user.oc1..xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "OCI_TENANCY_OCID": "ocid1.tenancy.oc1..xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "OCI_REGION": "sa-saopaulo-1",
  "OCI_SUBNET_ID": "ocid1.subnet.oc1.sa-saopaulo-1.xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "OCI_SSH_KEY": "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQC... sua-chave-publica",
  "OCI_OCPUS": 4,
  "OCI_MEMORY_GB": 24
}
```

`ADMIN_USER e ADMIN_PASSWORD` são obrigatórios para acessar o painel. Se não estiver configurado no arquivo ou nas variáveis de ambiente, o acesso administrativo é bloqueado. Valores ausentes no arquivo de configuração usam as variáveis de ambiente como fallback.

---

## 🚀 Como Executar

1. Instale as dependências:
   ```bash
   pip install -r requirements.txt
   ```
2. Configure as credenciais e variáveis de ambiente conforme o modelo acima.
3. Inicie a aplicação:
   ```bash
   python app.py
   ```

---

## ⚖️ Disclaimer / Aviso Legal

- Este projeto tem fins educacionais e de automação pessoal. Nunca exponha suas chaves privadas, OCIDs sensíveis ou URLs de Webhook em repositórios públicos.

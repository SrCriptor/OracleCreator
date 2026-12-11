import oci, threading, time, os, urllib.request, json, ssl
from datetime import datetime, timezone

CONFIG_FILE = "oracle_config.json"
STATUS_FILE = "bot_status.json"
historico_logs = []
lock_bot = threading.Lock()

def carregar_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            adicionar_log(f"❌ Erro ao ler {CONFIG_FILE}: {e}")
    return {}

def salvar_estado(rodando):
    try:
        with open(STATUS_FILE, "w", encoding="utf-8") as f:
            json.dump({"rodando": rodando}, f)
    except Exception:
        pass

def ler_estado():
    if os.path.exists(STATUS_FILE):
        try:
            with open(STATUS_FILE, "r", encoding="utf-8") as f:
                return json.load(f).get("rodando", False)
        except Exception:
            return False
    dados = carregar_config()
    return bool(dados.get("ORACLE_WEBHOOK") or os.environ.get("ORACLE_WEBHOOK"))

def adicionar_log(texto):
    linha = f"[{datetime.now().strftime('%H:%M:%S')}] {texto}"
    historico_logs.append(linha)
    if len(historico_logs) > 40:
        historico_logs.pop(0)

def atualizar_ultima_linha_log(texto):
    linha = f"[{datetime.now().strftime('%H:%M:%S')}] {texto}"
    if historico_logs:
        historico_logs[-1] = linha
    else:
        historico_logs.append(linha)

def montar_embed_discord(titulo, descricao, cor, campos):
    return {
        "title": titulo,
        "description": descricao,
        "color": cor,
        "author": {"name": "OracleCreator OCI"},
        "fields": campos,
        "footer": {"text": "OracleCreator"},
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

def contagem_regressiva_vermelha(segundos, prefixo):
    estilo = "color: #FF0000; font-weight: bold; text-shadow: 0 0 8px rgba(255, 0, 0, 0.6);"
    adicionar_log(f"<span style='{estilo}'>⏱️ {prefixo}: {segundos}s restantes...</span>")
    for i in range(segundos - 1, 0, -1):
        if not ler_estado():
            break
        time.sleep(1)
        atualizar_ultima_linha_log(f"<span style='{estilo}'>⏱️ {prefixo}: {i}s restantes...</span>")
    time.sleep(1)
    if historico_logs:
        historico_logs.pop(-1)

def pegar_logs():
    return "\n".join(historico_logs) if historico_logs else "[SISTEMA] Aguardando comando..."

def enviar_discord_embed(webhook_url, payload):
    if not webhook_url:
        return
    def _post():
        ctx = ssl._create_unverified_context()
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
        for url in (webhook_url, webhook_url.replace("discord.com", "discordapp.com")):
            try:
                req = urllib.request.Request(url, data=data, headers=headers)
                with urllib.request.urlopen(req, timeout=5, context=ctx):
                    return
            except Exception:
                pass
    threading.Thread(target=_post, daemon=True).start()

def validar_e_montar_config(dados):
    adicionar_log("[🔎 DIAGNÓSTICO] Verificando credenciais OCI...")
    fpt = dados.get("OCI_FINGERPRINT", "").strip()
    key = dados.get("OCI_PRIVATE_KEY", "").strip()
    user = dados.get("OCI_USER_OCID", "").strip()
    tenancy = dados.get("OCI_TENANCY_OCID", "").strip()
    region = dados.get("OCI_REGION", "us-ashburn-1").strip()

    if not all([fpt, key, user, tenancy]):
        adicionar_log("❌ [CRÍTICO] Credenciais incompletas no oracle_config.json!")
        return None

    key = key.replace("\\n", "\n")
    if "-----BEGIN" not in key:
        adicionar_log("❌ [CRÍTICO] Cabeçalho da chave privada inválido!")
        return None

    config = {
        "user": user,
        "fingerprint": fpt,
        "key_content": key,
        "tenancy": tenancy,
        "region": region
    }

    try:
        oci.config.validate_config(config)
        adicionar_log("✅ [DIAGNÓSTICO] Credenciais aprovadas!")
        return config
    except Exception as e:
        adicionar_log(f"❌ [CRÍTICO] Configuração inválida: {e}")
        return None

def buscar_imagem_ubuntu_arm(compute_client, comp_id):
    imagens = compute_client.list_images(
        compartment_id=comp_id,
        operating_system="Canonical Ubuntu",
        operating_system_version="24.04",
        shape="VM.Standard.A1.Flex",
        sort_by="TIMECREATED",
        sort_order="DESC"
    ).data
    for img in imagens:
        if "Minimal" not in img.display_name:
            return img.id, img.display_name
    if imagens:
        return imagens[0].id, imagens[0].display_name
    return None, None

def loop_automacao_oracle():
    if not ler_estado():
        return

    dados = carregar_config()
    webhook = dados.get("ORACLE_WEBHOOK", "").strip()
    subnet_id = dados.get("OCI_SUBNET_ID", "").strip()
    ssh_key = dados.get("OCI_SSH_KEY", "").strip()
    ocpus = float(dados.get("OCI_OCPUS", 4))
    memory_gb = float(dados.get("OCI_MEMORY_GB", 24))

    if not all([subnet_id, ssh_key]):
        adicionar_log("❌ [CRÍTICO] Faltam OCI_SUBNET_ID ou OCI_SSH_KEY no oracle_config.json!")
        salvar_estado(False)
        return

    cfg = validar_e_montar_config(dados)
    if not cfg:
        salvar_estado(False)
        return

    while ler_estado():
        try:
            compute_client = oci.core.ComputeClient(cfg)
            identity_client = oci.identity.IdentityClient(cfg)
            comp_id = dados.get("OCI_COMPARTMENT_ID") or cfg["tenancy"]
            ads = [ad.name for ad in identity_client.list_availability_domains(comp_id).data]
            image_id = dados.get("OCI_IMAGE_ID", "").strip()
            img_nome = image_id or "Ubuntu 24.04 ARM"
            if not image_id:
                adicionar_log("[🔎 IMAGEM] Buscando Ubuntu 24.04 ARM oficial...")
                image_id, nome_imagem_encontrada = buscar_imagem_ubuntu_arm(compute_client, comp_id)
                if not image_id:
                    adicionar_log("⚠️ Imagem Ubuntu ARM não encontrada. Tentando novamente em 30s...")
                    contagem_regressiva_vermelha(30, "Buscando imagem ARM novamente")
                    continue
                img_nome = nome_imagem_encontrada
                adicionar_log(f"✅ [IMAGEM] Selecionada: {img_nome}")
            break
        except Exception as e:
            adicionar_log(f"⚠️ Falha ao conectar na API OCI: {e}. Tentando novamente em 30s...")
            contagem_regressiva_vermelha(30, "Reconectando na Oracle")

    if not ler_estado():
        return

    adicionar_log("[🛡️ TRAVA] Verificando instâncias ARM existentes...")
    try:
        for vm in compute_client.list_instances(compartment_id=comp_id).data:
            if vm.shape == "VM.Standard.A1.Flex" and vm.lifecycle_state not in ["TERMINATED", "TERMINATING"]:
                adicionar_log(f"🛑 [BLOQUEADO] VPS ARM já existe: '{vm.display_name}'.")
                shape_config = getattr(vm, "shape_config", None)
                vm_ocpus = getattr(shape_config, "ocpus", None)
                vm_memory = getattr(shape_config, "memory_in_gbs", None)
                vm_compute = (
                    f"{vm_ocpus:g} OCPU\n{vm_memory:g} GB RAM"
                    if vm_ocpus is not None and vm_memory is not None
                    else "Configuração não informada"
                )
                enviar_discord_embed(webhook, {
                    "embeds": [montar_embed_discord(
                        "🛡️ Provisionamento pausado: instância ARM existente",
                        "Uma instância ARM ativa já existe. O provisionamento foi pausado para evitar duplicidade.",
                        0xED4245,
                        [
                            {"name": "Instância", "value": f"`{vm.display_name}`", "inline": False},
                            {"name": "Estado", "value": f"`{vm.lifecycle_state}`", "inline": True},
                            {"name": "Compute", "value": vm_compute, "inline": True},
                            {
                                "name": "Domínio de disponibilidade",
                                "value": f"`{vm.availability_domain}`",
                                "inline": True
                            },
                            {"name": "Região", "value": f"`{cfg['region']}`", "inline": True},
                            {"name": "OCID da instância", "value": f"`{vm.id}`", "inline": False}
                        ]
                    )]
                })
                salvar_estado(False)
                return
    except Exception as e:
        adicionar_log(f"[🛡️ TRAVA] Aviso na checagem: {e}")

    enviar_discord_embed(webhook, {
        "embeds": [montar_embed_discord(
            "⚙️ Monitoramento OCI iniciado",
            "Procurando capacidade para criar uma instância ARM na região configurada.",
            0x5865F2,
            [
                {"name": "Shape", "value": "VM.Standard.A1.Flex", "inline": True},
                {"name": "Recursos", "value": f"{ocpus:g} OCPU\n{memory_gb:g} GB RAM", "inline": True},
                {"name": "Disco", "value": "100 GB", "inline": True},
                {"name": "Região", "value": cfg["region"], "inline": True},
                {"name": "Domínios", "value": str(len(ads)), "inline": True},
                {
                    "name": "Imagem",
                    "value": "Personalizada" if dados.get("OCI_IMAGE_ID", "").strip() else "Ubuntu 24.04 ARM",
                    "inline": True
                },
            ]
        )]
    })

    adicionar_log(f"[SISTEMA 🟢] Modo Turbo liberado ({len(ads)} ADs). Iniciando...")
    tentativa, esp_padrao, esp_erro = 1, 75, 75

    while ler_estado():
        idx = (tentativa - 1) % len(ads)
        ad_name = ads[idx]
        ad_num = idx + 1
        adicionar_log(f"⚡ Tentativa #{tentativa} | AD-{ad_num} (Compute Direto)")

        instance_details = oci.core.models.LaunchInstanceDetails(
            availability_domain=ad_name,
            compartment_id=comp_id,
            shape="VM.Standard.A1.Flex",
            display_name="VPS-ARM-AlwaysFree",
            shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(
                ocpus=ocpus,
                memory_in_gbs=memory_gb
            ),
            source_details=oci.core.models.InstanceSourceViaImageDetails(
                source_type="image",
                image_id=image_id,
                boot_volume_size_in_gbs=100
            ),
            create_vnic_details=oci.core.models.CreateVnicDetails(
                subnet_id=subnet_id,
                assign_public_ip=True
            ),
            metadata={"ssh_authorized_keys": ssh_key}
        )

        try:
            resp = compute_client.launch_instance(instance_details)
            vm_id = resp.data.id
            adicionar_log(f"🎉 SUCESSO ABSOLUTO! VPS criada no AD-{ad_num} (ID: {vm_id[-8:]})!")
            enviar_discord_embed(webhook, {
                "content": "@everyone 🎉 **A MÁQUINA ARM FOI CRIADA!**",
                "embeds": [montar_embed_discord(
                    "✅ Instância ARM provisionada com sucesso",
                    "A Oracle Cloud criou a máquina. Dados para localizá-la:",
                    0x57F287,
                    [
                        {"name": "Nome", "value": f"`{resp.data.display_name}`", "inline": True},
                        {"name": "Estado", "value": f"`{resp.data.lifecycle_state}`", "inline": True},
                        {"name": "Tentativas", "value": f"`{tentativa}`", "inline": True},
                        {"name": "Recursos", "value": f"`{ocpus:g} OCPU\n{memory_gb:g} GB RAM`", "inline": True},
                        {"name": "Região", "value": f"`{cfg['region']}`", "inline": True},
                        {
                            "name": "Domínio de disponibilidade",
                            "value": f"`{resp.data.availability_domain}`",
                            "inline": True
                        },
                        {"name": "OCID da instância", "value": f"`{vm_id}`", "inline": False}
                    ]
                )]
            })
            salvar_estado(False)
            return

        except oci.exceptions.ServiceError as e:
            msg = str(e.message)
            if "Out of host capacity" in msg or "Out of capacity" in msg:
                esp_erro = esp_padrao
                adicionar_log(f"❌ Sem capacidade no AD-{ad_num} (Out of host capacity).")
                contagem_regressiva_vermelha(esp_padrao, f"Aguardando próxima tentativa (AD-{(ad_num % len(ads)) + 1})")
            elif e.status == 429 or "TooManyRequests" in str(e.code) or "Too many requests" in msg:
                esp_erro = min(esp_erro * 2, 600)
                adicionar_log(f"⚠️ Limite da API (429). Recuando por {esp_erro}s...")
                contagem_regressiva_vermelha(esp_erro, "⚠️ RECUANDO: Proteção Too Many Requests")
            else:
                adicionar_log(f"❌ Erro OCI ({e.status}): {msg}")
                contagem_regressiva_vermelha(120, "⚠️ Pausa de segurança após erro")
            tentativa += 1

        except Exception as e:
            adicionar_log(f"⚠️ Erro inesperado: {e}")
            contagem_regressiva_vermelha(60, "⚠️ Pausa de emergência")
            tentativa += 1

def reiniciar_bot_oracle():
    with lock_bot:
        historico_logs.clear()
        adicionar_log("[🔄 REBOOT] Reiniciando sistema...")
        salvar_estado(True)
        threading.Thread(target=loop_automacao_oracle, daemon=True).start()
    return "Sistema reiniciado com sucesso!"

def ligar_bot_oracle():
    with lock_bot:
        if not ler_estado():
            salvar_estado(True)
            threading.Thread(target=loop_automacao_oracle, daemon=True).start()

def parar_bot_oracle():
    with lock_bot:
        salvar_estado(False)
        adicionar_log("🛑 [SISTEMA] Parada solicitada.")
    return "Bot parado com sucesso!"

if ler_estado():
    threading.Thread(target=loop_automacao_oracle, daemon=True).start()

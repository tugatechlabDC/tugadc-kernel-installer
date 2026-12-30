"""Textos das mensagens do programa de administrador e do compilador."""
from .i18n import t

HELPER = "/usr/lib/tugadc-kernel-installer/helper"


def step(key, detail=""):
    d = {
        "update": t("A atualizar a lista de pacotes…"), "repo-add": t("A adicionar o repositório oficial {0}…"),
        "repo-remove": t("A retirar o repositório {0}…"), "install": t("A instalar o kernel…"),
        "remove": t("A remover o kernel…"), "bootloader": t("A atualizar o menu de arranque…"),
        "initramfs": t("A criar a imagem de arranque…"), "dkms-tools": t("A instalar as ferramentas para os drivers (DKMS)…"),
        "dkms-check": t("A confirmar os drivers para {0}…"), "dkms-build": t("A compilar os drivers para {0}…"),
        "headers": t("A instalar os cabeçalhos do kernel…"), "default": t("A mudar o kernel predefinido…"),
        "tools": t("A instalar as ferramentas necessárias…"), "mok-create": t("A criar a chave deste computador…"),
        "mok-import": t("A pedir ao firmware para confiar na chave…"), "sign": t("A assinar os kernels…"),
        "done": t("Concluído"), "nvidia-patch": t("A preparar o driver NVIDIA para o kernel novo…"),
        "x3d": t("A mudar os núcleos preferidos…"),
        "bore": t("A procurar o patch BORE…"), "download": t("A descarregar o código do kernel…"),
        "verify": t("A verificar o ficheiro descarregado…"), "extract": t("A extrair o código…"),
        "patch": t("A aplicar o patch BORE…"), "configure": t("A configurar o kernel…"),
        "compile": t("A compilar o kernel (pode demorar mais de uma hora)…"), "package": t("A criar os pacotes .deb…"),
    }
    return d.get(key, key).format(detail)


def warn(key, detail=""):
    d = {
        "dkms-failed": t("Estes drivers não ficaram prontos para o kernel novo: {0}. Se for o driver NVIDIA, não reinicie para este kernel: pode ficar sem ambiente gráfico. O kernel anterior continua a funcionar e pode escolhê-lo como predefinido na página Instalados."),
        "no-hash": t("As versões de teste (rc) não têm soma de verificação publicada: o ficheiro não foi verificado."),
        "config-lost": t("Esta versão do kernel não aceitou estas opções: {0}"),
    }
    return d.get(key, key).format(detail)


def error(key, detail=""):
    d = {
        "generic": t("Ocorreu um erro: {0}"), "root": t("Faltam permissões de administrador."),
        "bad-args": t("O pedido não é válido: {0}"),
        "apt-update": t("Não foi possível atualizar a lista de pacotes. Confirme a ligação à Internet."),
        "apt-install": t("A instalação falhou ({0}). Veja os detalhes no registo."),
        "apt-remove": t("A remoção falhou. Veja os detalhes no registo."),
        "repo-key": t("Não foi possível obter a chave do repositório {0}."),
        "repo-read": t("O repositório {0} não respondeu para esta versão do Debian e foi retirado. O sistema ficou como estava."),
        "no-package": t("Os repositórios deste computador não têm: {0}"),
        "cpu-level": t("Este ramo não é compatível com o seu processador."),
        "remove-running": t("O kernel {0} está em uso. Arranque com outro kernel e tente de novo."),
        "remove-last": t("Não é possível remover o único kernel do sistema."),
        "remove-unsafe": t("Remover este kernel também removeria outros programas ({0}). Nada foi alterado."),
        "remove-foreign": t("O kernel {0} não foi instalado por um pacote e não pode ser removido por aqui."),
        "no-grub": t("O computador não usa o GRUB: não é possível mudar o kernel predefinido por aqui."),
        "grub-entry": t("Não encontrei o kernel {0} no menu do GRUB. Ficou tudo no modo automático."),
        "no-debs": t("Não encontrei os pacotes compilados."), "no-dkms": t("O DKMS não está instalado."),
        "dkms-failed": t("Estes drivers não compilaram: {0}"),
        "mok-password": t("A palavra-passe tem de ter entre 8 e 64 caracteres, sem acentos."),
        "mok-create": t("Não foi possível criar a chave."), "mok-import": t("O firmware não aceitou o pedido da chave."),
        "mok-none": t("Ainda não existe uma chave neste computador."), "sign": t("Não foi possível assinar: {0}"),
        "x3d-none": t("Este processador ou kernel não permite escolher os núcleos."),
        "space": t("Não há espaço livre suficiente para compilar: {0}"),
        "bore-net": t("Não foi possível obter o patch BORE. Confirme a ligação ou desligue a opção."),
        "bore-none": t("Não há um patch BORE que sirva para o kernel {0}. Desligue a opção ou escolha outra versão."),
        "download": t("O descarregamento falhou: {0}"),
        "verify-net": t("Não foi possível obter a soma de verificação do kernel.org."),
        "verify": t("O ficheiro descarregado não corresponde ao original do kernel.org e foi apagado."),
        "extract": t("Não foi possível extrair o código do kernel."), "config": t("Não foi possível configurar o kernel."),
        "compile": t("A compilação falhou. {0}"),
    }
    return d.get(key, key).format(detail).strip()

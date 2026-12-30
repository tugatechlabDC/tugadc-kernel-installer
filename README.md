<div align="center">

<img src="data/icons/256.png" alt="Logótipo do TUGADC Kernel Installer" width="160">

# TUGADC Kernel Installer

**Instala, compila e gere kernels Linux em Debian com KDE Plasma**

**Versão 1.1.0** · **Licença GPL-3.0 ou posterior** · **Criador: David Caixinha**

[Descarregar](https://github.com/tugatechlabDC/tugadc-kernel-installer/releases/latest) · [Alterações](CHANGELOG.md) · [Licença](LICENSE)

<img src="docs/kernels-escuro.png" alt="Página Kernels no modo escuro" width="720">

</div>

## O que é

O TUGADC Kernel Installer é a aplicação de kernels da distribuição **TUGADC Linux**, com base Debian Testing e KDE Plasma. Funciona também noutros sistemas Debian com KDE Plasma.

## Capturas de ecrã

| Kernels (claro) | Compilar (claro) |
|:---:|:---:|
| <img src="docs/kernels-claro.png" width="400" alt="Página Kernels no modo claro"> | <img src="docs/compilar-claro.png" width="400" alt="Página Compilar no modo claro"> |
| **Compilar (escuro)** | **Kernels instalados** |
| <img src="docs/compilar-escuro.png" width="400" alt="Página Compilar no modo escuro"> | <img src="docs/instalados-escuro.png" width="400" alt="Página Instalados"> |
| **Drivers, Ryzen X3D e Secure Boot** | **Kernel recomendado** |
| <img src="docs/drivers-escuro.png" width="400" alt="Página Drivers e Secure Boot"> | <img src="docs/recomendado-claro.png" width="400" alt="Janela Kernel recomendado"> |

## Kernels disponíveis

| Kernel | Pacote | Indicado para |
|---|---|---|
| Debian padrão | `linux-image-amd64` | Uso geral. É o mais estável. |
| Debian RT | `linux-image-rt-amd64` | Áudio e baixa latência |
| Liquorix | `linux-image-liquorix-amd64` | Ambiente de trabalho, multimédia e jogos |
| XanMod (MAIN, LTS e RT) | `linux-xanmod-*` | Desempenho, jogos e hardware recente |

Os repositórios oficiais do Liquorix e do XanMod só são adicionados quando os instala, e são retirados quando os remove.

## Funcionalidades

- **Kernel recomendado:** testa o computador e sugere o kernel mais indicado.
- **Compilar um kernel à medida:** descarrega o código do kernel.org, verifica o SHA-256 das versões finais e cria pacotes `.deb`.
  - Quatro perfis: jogos, áudio e vídeo, mínimo e escritório, otimizado para o hardware.
  - Agendador BORE, NTSYNC para Wine e Proton, baixa latência a 1000 Hz.
  - Deteção do nível do processador (x86-64-v1 a v4).
  - Registo em tempo real, com tempo, processador, memória e temperatura.
- **Kernels instalados:** remove vários de uma vez e escolhe o que arranca por predefinição (GRUB). Nunca remove o kernel em uso nem o último.
- **Driver NVIDIA (DKMS):** corrige o código do driver (550, 580, 590, 610 e 620) para os kernels 7.x antes de cada compilação, também nas atualizações do sistema. No fim confirma se o driver ficou pronto e avisa se falhou.
- **AMD Ryzen X3D:** nos processadores com dois blocos de núcleos, escolhe entre mais cache (jogos) e mais velocidade (trabalho).
- **Secure Boot:** cria uma chave própria, regista-a e assina os kernels.
- **Aspeto:** modo claro, escuro e automático.
- **Línguas:** português, português do Brasil, espanhol, francês, italiano, alemão e inglês.

## NVIDIA e Secure Boot

- Com os kernels de terceiros, o driver NVIDIA tem de voltar a compilar em cada atualização. **Mantenha sempre um kernel do Debian instalado**, para poder voltar a ele.
- Os kernels do Debian funcionam com o Secure Boot ligado. Os de terceiros e os compilados exigem desligá-lo ou assinar os kernels na página *Drivers e Secure Boot* (com GRUB e o shim do Debian).

## Requisitos

- Debian 13 ou mais recente (recomendado: Testing), 64 bits (amd64)
- KDE Plasma 6 e Python 3.11 ou mais recente
- 25 GB livres para compilar um kernel. As ferramentas são instaladas pela aplicação quando são precisas.

## Instalar

Descarregue o ficheiro `.deb` da [última versão](https://github.com/tugatechlabDC/tugadc-kernel-installer/releases/latest) e corra, na pasta onde ficou:

```bash
sudo apt install ./tugadc-kernel-installer_1.1.0_all.deb
```

O pacote junta o repositório APT desta aplicação ao sistema. A partir daí, **as atualizações aparecem no Discover** e no `apt`.

### Só pelo repositório APT

Para uma ISO ou para instalar sem descarregar o `.deb`:

```bash
sudo curl -fsSLo /usr/share/keyrings/tugadc-kernel-installer.gpg https://tugatechlabdc.github.io/tugadc-kernel-installer/tugadc.gpg
sudo curl -fsSLo /etc/apt/sources.list.d/tugadc-kernel-installer.sources https://tugatechlabdc.github.io/tugadc-kernel-installer/tugadc-kernel-installer.sources
sudo apt update && sudo apt install tugadc-kernel-installer
```

## Remover

```bash
sudo apt purge tugadc-kernel-installer
```

Os kernels que instalou ficam no sistema.

## Atalhos

| Tecla | Ação |
|---|---|
| Ctrl+1 a Ctrl+4 | Mudar de página |
| Ctrl+R | Kernel recomendado |
| F5 | Procurar versões de novo |
| F1 | Sobre |
| Ctrl+Q | Sair |

## Segurança

A janela nunca corre como root. O que precisa de administrador passa por um programa próprio (`/usr/lib/tugadc-kernel-installer/helper`), através do polkit. Esse programa só aceita uma lista fechada de operações e volta a validar cada pedido.

## Para programadores

```bash
./packaging/build-deb.sh        # cria o pacote em dist/
```

| Pasta | Conteúdo |
|---|---|
| `src/tugadc_kernel/` | Aplicação (Python e PyQt6) |
| `src/helper.py` | Programa de administrador |
| `nvidia-patches/` | Correções do driver NVIDIA, com licença própria (MIT) |
| `packaging/` | Criação do DEB e do repositório APT |
| `tests/` | Testes e capturas de ecrã |

### Publicar uma versão nova

A cada release (etiqueta `1.1.0` ou `v1.1.0`), o GitHub Actions cria o DEB, junta-o à release e publica-o no repositório APT (ramo `gh-pages`). Para o repositório APT é preciso criar uma vez, em *Settings → Secrets and variables → Actions*, o segredo `GPG_PRIVATE_KEY` com a chave privada do repositório. O `GPG_PASSPHRASE` só é preciso se a chave tiver palavra-passe.

## Licença

Software livre, com licença [GPL-3.0 ou posterior](LICENSE). Os ficheiros de `nvidia-patches/` têm a sua própria [licença MIT](nvidia-patches/LICENSE).

O Debian, o Liquorix, o XanMod, o BORE e a NVIDIA são projetos e marcas independentes.

<div align="center">

**Criador: David Caixinha**

</div>

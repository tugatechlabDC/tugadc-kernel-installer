#!/bin/bash
# Cria em public/ um repositorio APT assinado com os .deb de dist/ (e os que ja la estiverem).
# Usa a chave GPG secreta que estiver no porta-chaves. GPG_PASSPHRASE e opcional.
set -euo pipefail
cd "$(dirname "$0")/.."
S=stable; O=public
mkdir -p "$O/pool/main" "$O/dists/$S/main/binary-amd64" "$O/dists/$S/main/binary-all"
cp dist/*.deb "$O/pool/main/"
cd "$O"
for a in amd64 all; do
    apt-ftparchive --arch "$a" packages pool > "dists/$S/main/binary-$a/Packages"
    gzip -9nkf "dists/$S/main/binary-$a/Packages"
done
rm -f "dists/$S/Release" "dists/$S/Release.gpg" "dists/$S/InRelease"
R="$(mktemp)"
apt-ftparchive -o APT::FTPArchive::Release::Origin=TUGADC -o APT::FTPArchive::Release::Label=TUGADC \
    -o APT::FTPArchive::Release::Suite=$S -o APT::FTPArchive::Release::Codename=$S \
    -o APT::FTPArchive::Release::Architectures="amd64 all" -o APT::FTPArchive::Release::Components=main release "dists/$S" > "$R"
install -m644 "$R" "dists/$S/Release"; rm -f "$R"
K="$(gpg --batch --list-secret-keys --with-colons | awk -F: '$1=="fpr"{print $10; exit}')"
[ -n "$K" ] || { echo "Falta a chave GPG secreta" >&2; exit 1; }
sign() { gpg --batch --yes --pinentry-mode loopback --passphrase-fd 0 --local-user "$K" --digest-algo SHA512 "$@" <<< "${GPG_PASSPHRASE:-}"; }
sign --armor --detach-sign -o "dists/$S/Release.gpg" "dists/$S/Release"
sign --clearsign -o "dists/$S/InRelease" "dists/$S/Release"
gpg --batch --yes --export "$K" > tugadc.gpg
cp ../data/tugadc-kernel-installer.sources .
touch .nojekyll
echo "Repositorio pronto em $O/"

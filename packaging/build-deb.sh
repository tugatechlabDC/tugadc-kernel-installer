#!/bin/bash
# Cria dist/tugadc-kernel-installer_<versao>_all.deb
set -euo pipefail
export SOURCE_DATE_EPOCH="$(date -d "$(sed -n "s/^ -- .*>  //p" "$(dirname "$0")/deb/changelog" | head -1)" +%s)"  # data da versao: o mesmo codigo da sempre o mesmo ficheiro
R="$(cd "$(dirname "$0")/.." && pwd)"; P=tugadc-kernel-installer; ID=org.tugadc.KernelInstaller
V="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$R/src/tugadc_kernel/__init__.py")"
B="$(mktemp -d)"; trap 'rm -rf "$B"' EXIT; chmod 755 "$B"; umask 022
install -Dm755 "$R/bin/$P" "$B/usr/bin/$P"
install -Dm755 "$R/src/helper.py" "$B/usr/lib/$P/helper"
mkdir -p "$B/usr/share/$P/tugadc_kernel/icons"
install -m644 "$R"/src/tugadc_kernel/*.py "$R/src/tugadc_kernel/i18n.tsv" "$B/usr/share/$P/tugadc_kernel/"
install -m644 "$R"/src/tugadc_kernel/icons/*.svg "$B/usr/share/$P/tugadc_kernel/icons/"
install -Dm644 "$R/data/$ID.desktop" "$B/usr/share/applications/$ID.desktop"
install -Dm644 "$R/data/$ID.policy" "$B/usr/share/polkit-1/actions/$ID.policy"
install -Dm644 "$R/data/$ID.metainfo.xml" "$B/usr/share/metainfo/$ID.metainfo.xml"
install -Dm644 "$R/data/copyright" "$B/usr/share/doc/$P/copyright"
install -Dm644 "$R/src/tugadc_kernel/icons/logo.svg" "$B/usr/share/icons/hicolor/scalable/apps/$P.svg"
for f in "$R"/data/icons/*.png; do s="$(basename "$f" .png)"; install -Dm644 "$f" "$B/usr/share/icons/hicolor/${s}x${s}/apps/$P.png"; done
mkdir -p "$B/usr/share/$P/nvidia-patches"
install -m644 "$R"/nvidia-patches/*.patch "$B/usr/share/$P/nvidia-patches/"
for d in postinst.d header_postinst.d; do install -Dm755 "$R/data/00-tugadc-nvidia" "$B/etc/kernel/$d/00-tugadc-nvidia"; done
install -Dm644 "$R/data/$P.sources" "$B/etc/apt/sources.list.d/$P.sources"
install -Dm644 "$R/data/$P.gpg" "$B/usr/share/keyrings/$P.gpg"
gzip -9nc "$R/packaging/deb/changelog" > "$B/usr/share/doc/$P/changelog.gz"; chmod 644 "$B/usr/share/doc/$P/changelog.gz"
mkdir -p "$B/DEBIAN"
sed "s/@VERSION@/$V/; s/@SIZE@/$(du -sk --exclude=DEBIAN "$B" | cut -f1)/" "$R/packaging/deb/control" > "$B/DEBIAN/control"
(cd "$B" && find etc -type f | sort | sed 's#^#/#') > "$B/DEBIAN/conffiles"
install -m755 "$R/packaging/deb/postrm" "$B/DEBIAN/postrm"
(cd "$B" && find usr etc -type f -print0 | sort -z | xargs -0 md5sum > DEBIAN/md5sums)
mkdir -p "$R/dist"
dpkg-deb --root-owner-group -Zxz --build "$B" "$R/dist/${P}_${V}_all.deb"

#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ "$(uname -sm)" != "Darwin arm64" ]]; then echo 'Bitte auf einem Apple-Silicon-Mac starten.'; exit 1; fi
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt pyinstaller==6.16.0 certifi
python prepare.py
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
mkdir -p build
xcrun swiftc -target arm64-apple-macos13.0 -O Vision.swift -o build/WerkblattVision
python -m PyInstaller --clean --noconfirm --windowed --name Werkblatt --target-arch arm64 --osx-bundle-identifier ch.werkblatt.import --add-binary "build/WerkblattVision:." --add-data 'tessdata:tessdata' app.py
version=$(python -c 'from updates import VERSION; print(VERSION)')
plutil -replace CFBundleShortVersionString -string "$version" dist/Werkblatt.app/Contents/Info.plist
plutil -replace CFBundleVersion -string "$version" dist/Werkblatt.app/Contents/Info.plist
codesign --force --sign - dist/Werkblatt.app
codesign --verify --deep --strict dist/Werkblatt.app
QT_QPA_PLATFORM=offscreen dist/Werkblatt.app/Contents/MacOS/Werkblatt --self-test
mkdir -p build/Installer
ditto dist/Werkblatt.app build/Installer/Werkblatt.app
ln -sfn /Applications build/Installer/Programme
hdiutil create -ov -format UDZO -volname Werkblatt -srcfolder build/Installer dist/Werkblatt.dmg

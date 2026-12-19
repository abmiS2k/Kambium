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
python notices.py
xcrun swiftc -target arm64-apple-macos13.0 -O Vision.swift -o build/KambiumVision
QT_QPA_PLATFORM=offscreen python brand.py
iconutil -c icns build/Kambium.iconset -o build/Kambium.icns
extra=()
sdk=$(xcrun --sdk macosx --show-sdk-version)
if [[ "${sdk%%.*}" -ge 26 ]]; then
    xcrun swiftc -parse-as-library -target arm64-apple-macos26.0 -O SystemModel.swift -o build/KambiumSystemModel
    extra=(--add-binary "build/KambiumSystemModel:.")
elif [[ "${GITHUB_ACTIONS:-}" == true ]]; then
    echo "macOS SDK 26 fehlt" >&2
    exit 1
fi
python -m PyInstaller --exclude-module pymupdf --exclude-module fitz --collect-data pypdfium2 --collect-all pypdfium2_raw --add-data 'build/Licenses:Licenses' ${extra[@]+"${extra[@]}"} --clean --noconfirm --windowed --name Kambium --icon build/Kambium.icns --target-arch arm64 --osx-bundle-identifier ch.werkblatt.import --add-binary "build/KambiumVision:." --add-data 'tessdata:tessdata' app.py
test -n "$(find dist/Kambium.app -name libpdfium.dylib -print -quit)"
test -z "$(find dist/Kambium.app -iname '*mupdf*' -print -quit)"
test -f dist/Kambium.app/Contents/Resources/Licenses/README.txt
version=$(python -c 'from updates import VERSION; print(VERSION)')
plutil -replace LSMinimumSystemVersion -string "15.0" dist/Kambium.app/Contents/Info.plist
plutil -replace CFBundleShortVersionString -string "$version" dist/Kambium.app/Contents/Info.plist
plutil -replace CFBundleVersion -string "$version" dist/Kambium.app/Contents/Info.plist
codesign --force --sign - dist/Kambium.app
codesign --verify --deep --strict dist/Kambium.app
QT_QPA_PLATFORM=offscreen dist/Kambium.app/Contents/MacOS/Kambium --self-test
if [[ "${KAMBIUM_LOCAL_BUILD:-0}" == 1 ]]; then exit 0; fi
stage=$(mktemp -d build/KambiumInstaller.XXXXXXXX)
ditto dist/Kambium.app "$stage/Kambium.app"
ln -s /Applications "$stage/Programme"
hdiutil create -ov -format UDZO -volname Kambium -srcfolder "$stage" dist/Kambium.dmg

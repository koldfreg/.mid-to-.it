#!/bin/bash
set -e

echo "Building MID2IT AppImage..."

# Check if appimagetool is available
if ! command -v appimagetool &> /dev/null; then
    echo "appimagetool not found. Please install it first:"
    echo "  wget https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage"
    echo "  chmod +x appimagetool-x86_64.AppImage"
    echo "  sudo mv appimagetool-x86_64.AppImage /usr/local/bin/appimagetool"
    exit 1
fi

# Build the Linux binary first if not already built
if [ ! -d "dist/MID2IT" ]; then
    echo "Building Linux binary first..."
    pyinstaller MID2IT.spec
fi

# Create AppDir structure
rm -rf AppDir
mkdir -p AppDir/usr/bin
mkdir -p AppDir/usr/lib
mkdir -p AppDir/usr/share/applications
mkdir -p AppDir/usr/share/icons/hicolor/64x64/apps
mkdir -p AppDir/usr/share/icons/hicolor/128x128/apps
mkdir -p AppDir/usr/share/icons/hicolor/256x256/apps

# Copy binary and assets
cp -r dist/MID2IT/* AppDir/usr/bin/
cp MID2IT.desktop AppDir/usr/share/applications/
cp MID2IT_logo.png AppDir/usr/share/icons/hicolor/256x256/apps/MID2IT_logo.png

# Create AppRun
cat > AppDir/AppRun << 'EOF'
#!/bin/bash
SELF=$(readlink -f "$0")
APPDIR="${SELF%/*}"
export PATH="${APPDIR}/usr/bin:${PATH}"
export LD_LIBRARY_PATH="${APPDIR}/usr/lib:${LD_LIBRARY_PATH}"
exec "${APPDIR}/usr/bin/MID2IT" "$@"
EOF
chmod +x AppDir/AppRun

# Copy desktop file to root
cp MID2IT.desktop AppDir/

# Build AppImage
appimagetool AppDir/

echo "AppImage build complete! Check the current directory for MID2IT-x86_64.AppImage"

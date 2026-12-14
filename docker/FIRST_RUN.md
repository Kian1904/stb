# First dissection walkthrough — reproduce inside the toolbox container
#
# Assumes: `docker compose up -d` is running, you're inside
# `docker compose exec stb bash`, and an APK is at /work/target.apk
# (any APK works; this example uses a F-Droid-style package).

set -x

# 1. Connect STB to the emulator
adb connect redroid:5555
adb devices                          # should list redroid:5555  device

# 2. Install the target app
adb install /work/target.apk
adb shell pm list packages | grep <your-package>

# 3. See — canvas traversal (works on ANY app incl. games/GL)
stb-canvas <your-package> --max-taps 40 --out /work/uimap.json
#    or, for apps with a real accessibility tree:
#    stb-traverse <your-package> --max-screens 20 --max-taps 40 \
#        --out /work/uimap.json

# 4. Think — (optional) bridge to decompiled code for precise evidence
#    jadx the APK somewhere under /work/decompiled, then:
#    stb-think /work/uimap.json /work/decompiled --out /work/bridge.json

# 5. Map
stb-appmap /work/uimap.json /work/bridge.json \
    --traversal-log /work/uimap_traversal.log \
    --out /work/appmap.json

# 6. Build a clone APK
stb-scaffold /work/appmap.json --target android \
    --app-id org.example.clone --out-dir /work/clone
cd /work/clone
gradle assembleDebug --no-daemon -q
adb install app/build/outputs/apk/debug/app-debug.apk

# 7. Watch the clone run
adb shell am start -n org.example.clone/.MainActivity

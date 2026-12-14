# STB toolbox — every STB CLI tool + dissect/build dependencies
#
# Layers: ubuntu base -> system deps (adb, tesseract, JDK, Android SDK,
# gradle, GTK/AT-SPI for desktop clone builds) -> STB from source.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
ENV ANDROID_HOME=/opt/android-sdk
ENV PATH="${ANDROID_HOME}/cmdline-tools/latest/bin:${ANDROID_HOME}/platform-tools:${ANDROID_HOME}/build-tools/34.0.0:${PATH}"

# ---- system deps ----
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-pip python3-venv \
        adb \
        tesseract-ocr \
        openjdk-17-jdk-headless \
        wget unzip ca-certificates \
        # desktop clone build (GTK scaffold): meson/ninja + GTK3 + AT-SPI
        meson ninja-build build-essential pkg-config \
        libgtk-3-dev libglib2.0-dev \
        at-spi2-core libatk1.0-0t64 libatk-bridge2.0-0t64 \
        # STB python deps that need system libs
        libglib2.0-0t64 \
    && rm -rf /var/lib/apt/lists/*

# ---- Android SDK (cmdline-tools, platform 34, build-tools 34) ----
RUN mkdir -p ${ANDROID_HOME}/cmdline-tools \
    && wget -q https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip \
       -O /tmp/clt.zip \
    && unzip -q /tmp/clt.zip -d ${ANDROID_HOME}/cmdline-tools \
    && mv ${ANDROID_HOME}/cmdline-tools/cmdline-tools ${ANDROID_HOME}/cmdline-tools/latest \
    && rm /tmp/clt.zip \
    && yes | ${ANDROID_HOME}/cmdline-tools/latest/bin/sdkmanager --licenses > /dev/null \
    && ${ANDROID_HOME}/cmdline-tools/latest/bin/sdkmanager \
         "platforms;android-34" "build-tools;34.0.0" "platform-tools" > /dev/null

# ---- gradle (standalone, no daemon by default inside containers) ----
RUN wget -q https://services.gradle.org/distributions/gradle-8.7-bin.zip \
      -O /tmp/gradle.zip \
    && unzip -q /tmp/gradle.zip -d /opt \
    && ln -s /opt/gradle-8.7/bin/gradle /usr/local/bin/gradle \
    && rm /tmp/gradle.zip
ENV GRADLE_OPTS="-Dorg.gradle.daemon=false"

# ---- STB ----
WORKDIR /opt/stb
COPY stb/ ./stb/
COPY pyproject.toml README.md LICENSE ./
COPY stb_traverse.py stb_validate.py stb_bridge.py stb_report.py stb_server.py ./
# stb_server.py scripts (stb_traverse/bridge/report/validate) live in STB_DIR
ENV STB_DIR=/opt/stb
RUN pip3 install --break-system-packages --no-cache-dir . pillow

# ---- workspace volume: uimaps, appmaps, clones survive restarts ----
WORKDIR /work

# smoke test at build time — fail fast if the image is broken
RUN python3 -c "import stb.canvas_mode, stb.enrich_labels, stb.scaffold, stb.appmap, stb.cli; print('stb imports ok')" \
    && stb-scan --help > /dev/null \
    && adb version | head -1 \
    && tesseract --version | head -1 \
    && gradle --version | grep Gradle \
    && echo "toolbox image OK"

CMD ["sleep", "infinity"]

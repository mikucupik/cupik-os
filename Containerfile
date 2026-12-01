ARG FEDORA_RELEASE=44
ARG BASE_IMAGE=ghcr.io/ublue-os/silverblue-main:44
FROM registry.fedoraproject.org/fedora:${FEDORA_RELEASE} AS builder
RUN dnf -y install cargo gcc && dnf clean all
WORKDIR /src
COPY Cargo.toml .
COPY crates/ crates/
RUN cargo test --workspace && cargo build --workspace --release --locked

FROM scratch AS ctx
COPY build_files/ /

FROM ${BASE_IMAGE}
ARG CUPIK_VERSION=0.3.0-dev
LABEL org.opencontainers.image.version="$CUPIK_VERSION" \
      org.opencontainers.image.title="CUPIK OS" \
      org.opencontainers.image.description="Fedora Atomic desktop with local update diagnostics"
ARG ZENITY_RPM_URL
# System configuration follows the Universal Blue image-template build stage.
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,target=/var/cache \
    --mount=type=cache,target=/var/log \
    --mount=type=tmpfs,target=/tmp \
    bash /ctx/build.sh
COPY --from=builder /src/target/release/cupik-reliabilityd /usr/bin/cupik-reliabilityd
COPY os/cupik-update-check /usr/bin/cupik-update-check
COPY os/org.cupik.UpdateCheck.desktop /usr/share/applications/org.cupik.UpdateCheck.desktop
COPY os/cupik-support os/cupik-windows-apps os/cupik-essentials os/cupik_locale.py os/cupik-locales.json os/cupik_audio.py os/cupik-boot-health /usr/bin/
COPY os/cupik-greenboot /etc/greenboot/check/wanted.d/50-cupik-network.sh
COPY os/org.cupik.Support.desktop os/org.cupik.WindowsApps.desktop os/org.cupik.Essentials.desktop /usr/share/applications/
COPY os/cupik-audio-observe.service os/cupik-audio-observe.timer os/cupik-boot-health.service os/cupik-boot-health.timer /usr/lib/systemd/user/
COPY os/90-cupik-splash.toml /usr/lib/bootc/kargs.d/90-cupik-splash.toml
COPY os/cupik-identity /tmp/cupik-identity
RUN python3 /tmp/cupik-identity /usr/lib/os-release "$CUPIK_VERSION" \
    && rm /tmp/cupik-identity \
    && chmod 0755 /usr/bin/cupik-update-check /usr/bin/cupik-support /usr/bin/cupik-windows-apps /usr/bin/cupik-essentials \
    && install -d /usr/lib/systemd/user/graphical-session.target.wants \
    && ln -s ../cupik-audio-observe.timer /usr/lib/systemd/user/graphical-session.target.wants/cupik-audio-observe.timer \
    && ln -s ../cupik-boot-health.timer /usr/lib/systemd/user/graphical-session.target.wants/cupik-boot-health.timer \
    && systemctl enable greenboot-healthcheck.service \
    && bootc container lint

FROM docker.io/library/alpine:3.20 AS prep
COPY imageroot /imageroot
RUN find /imageroot -name "__pycache__" -type d -exec rm -rf {} + && \
    find /imageroot -name "*.pyc" -delete && \
    find /imageroot -type f -exec sed -i 's/\r$//' {} + && \
    chmod +x /imageroot/actions/*/[0-9]* /imageroot/update-module.d/* /imageroot/bin/*

FROM scratch
ARG APP_IMAGE=ghcr.io/generablack/vrvideo-app:1.2.0
COPY --from=prep /imageroot /imageroot
COPY ui/dist /ui

LABEL org.nethserver.authorizations="traefik@node:routeadm" \
      org.nethserver.tcp-ports-demand="1" \
      org.nethserver.rootfull="0" \
      org.nethserver.min-core="3.0.0" \
      org.nethserver.images="${APP_IMAGE}"

ENTRYPOINT ["/"]

FROM busybox:1.37.0@sha256:5b0da975d434fb4475a57a353c505122dffbe8b066b7414a3a4391e20bc41028
# Browsers require a JavaScript MIME type for every ES module.
COPY <<EOF /etc/httpd.conf
.mjs:application/javascript
.json:application/json
.webmanifest:application/manifest+json
.woff2:font/woff2
EOF
WORKDIR /srv
COPY --chmod=u=rwX,go=rX site/ ./
USER 65532:65532
EXPOSE 8780
CMD ["httpd", "-f", "-c", "/etc/httpd.conf", "-p", "0.0.0.0:8780", "-h", "/srv"]

# ADR 0021 — Serve the synthetic demo from a static container

Status: Proposed for #360

## Context

A local Reader demonstration needs to work without network access after the
image is built. Packaging the working checkout could include local settings.
Running a live vault server would also require a writable vault and a Python
environment.

## Decision

Generate a new build directory with the existing static demo exporter. The
helper always requests a fresh temporary demo vault, with semantic downloads
disabled. It copies the Dockerfile only after export succeeds. Docker receives
the site and recipe alone.

The image runs BusyBox httpd as UID and GID 65532 on TCP port 8780. It serves
ES modules with the JavaScript MIME type. Publish to host loopback for local
browsing. No mount, writable filesystem, model or background service is needed.

## Consequences

The [static demo limitations](../demo.md#static-web-demo) apply. Changes
stay in the browser. Refreshing the synthetic content requires a new export
and image build. The build machine needs Reader's locked dependencies and
access to the pinned base image. The coding job image is independent.

See [build and verification](../demo.md#offline-demo-image).

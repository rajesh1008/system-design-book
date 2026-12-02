# Trust-deployment runbook

The loopback suite (`python3 -m trust_deployment verify`) starts six subprocesses on one host user. It does not validate a container topology.

The Compose file `compose.yml` is an unexecuted gate. It names distinct service users, read-only root filesystems, dropped capabilities, resource limits and two internal networks. No Docker or Podman runtime is required to read it, and running the loopback suite inside one container does not exercise it.

Before treating the topology as tested:

1. Build an image and pin it by digest. The input is `image: trust-deployment@sha256:<digest>`, not a floating tag.
2. Generate a credential per role. The fixture HMAC in `serve.py` is public teaching material. Replace it before any shared environment.
3. `docker compose -f trust_deployment/compose.yml up -d` from `companion/`.
4. Probe the internal networks by direct IP. A name that resolves inside the wrong network is a failure.
5. Inspect each container's mounts and confirm a role cannot read another role's state directory.
6. Repeat an allowed call and a denied call as each role.
7. Restart the control service and reconcile the original supplier receipt.

Record the digest, the probe results and the restart reconciliation. Leave the capstone manifest at `not_integrated_or_deployed` until those notes exist.

# Hermes source and image update

Status: final Hermes image and project restart verified; Schema code fix and targeted regression are complete; Astra's independent run acceptance is pending.

## Locked source and image

- Repository: `https://github.com/NousResearch/hermes-agent.git`
- Ref: `main`, fetched on 2026-10-10
- Commit: `f925b01791fe052e7d55dc975750c0bd985aff91`
- Project version: `0.0.0` (unreleased main). CLI reports `Hermes Agent vunknown (2026.9.24)`.
- License: MIT; `LICENSE` SHA-256 `821556e6336796450ab852d375117b48a4887e71d255794fd6318d99982a5ab6`
- `pyproject.toml` SHA-256: `865992a77dd7be18ce8b2e63c87d2c6bd66a76cb0babaa84ad3de061f5bb5af8`
- `uv.lock` SHA-256: `95a3082629ffecdabb1bad0880ccf5a237d47cd8fb67d86094f6d3d331f4eeac`
- Image tag: `zhijuan-hermes:20261010-f925b017`
- Image ID: `sha256:e9493e15ab4440a4dd0b985a48b9f06ca12dd48183040d9a1f14ea4af8740817`
- Image Python: `3.14.8`; Dockerfile uses `python:3.14-slim`.

## Compatibility finding

The first image build used the existing Python 3.12 base. Its Hermes package installation completed, but importing `gateway.platforms.api_server_runs` failed because `ruamel.yaml` was absent. The fetched upstream `pyproject.toml` declares the current runtime dependencies under Python 3.14 markers and states that 3.14 is the supported runtime, so the Dockerfile was changed to Python 3.14. The first 3.14 candidate then failed at the project's default start command because the local startup script imported PyYAML (`yaml`), which Hermes no longer installs. The startup script now uses the already-installed `ruamel.yaml` safe loader/dumper. The 3.12 build log is `docker-build.log`; the first 3.14 build is `docker-build-3.14.log`; and the final build is `docker-build-3.14-start-fix.log`.

## Offline image checks

- `import gateway.platforms.api_server_runs`: passed.
- `hermes gateway run --help`: passed; the native gateway entrypoint remains available.
- `hermes --version`: passed and returned the CLI version output above.
- Actual image default `CMD` canary: passed in a temporary container with `--network none`, read-only root, and private tmpfs mounts for `/state`, `/work`, and `/tmp`; fixed canary-only credentials and `DEEPSEEK_BASE_URL=http://127.0.0.1:9` were used.
- Container-internal authenticated `GET /v1/toolsets`: HTTP 200; `enabled=[]`; 27 toolsets listed. No POST/model request was made.
- The canary container was stopped and removed. No existing service container, volume, database, or secret was accessed.

The author and solver service image references in `infra/workflow-acceptance/compose.yaml` and the source lock now point to the final 3.14 image digest. Existing per-role configuration and volumes remain in place.

## Runtime switch and strict Schema path repair

The parent restarted author, solver, and template-parser on the locked image. The deployment receipt binds source commit `f925b01791fe052e7d55dc975750c0bd985aff91` to the image ID above; all three authenticated native `GET /v1/toolsets` checks returned 200 with `enabled_toolsets=[]`. API, worker/scheduler, and frontend restarts are recorded in `project-restart.json`; budget proxy reload after the code fix returned READY/200 in `schema-reload.json`. No model tasks were submitted.

The DEV-09 search receipt found prior Bug `BUG-20261001-025`, which was reopened for this recurrence and retained as the Bug ID. In `/app` layout the selected candidate schema falls back to `/app/contracts/candidate.schema.json`, while the two new role branches used `root/contracts` (resolved to `/contracts`). Both branches now read beside the selected candidate path. The single targeted unittest covers both repository and simulated `/app` layouts for both roles and passes; it does not relax strict-schema validation.

The lock records runtime verification as true based on `runtime-switch.json`. `project-restart.json` and `schema-reload.json` establish service readiness, not product or model-quality acceptance. Roll back by restoring the prior Compose image digest documented in `DEV-029-hermes-update-schema.md`; old containers remain stopped and retained.

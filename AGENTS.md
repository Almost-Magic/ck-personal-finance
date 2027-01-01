## AMTL Port Registry Rule (Mandatory)
- **NEVER invent, guess, or hard-code a TCP port** for any Windows PC or VPS app.
- Always obtain or verify ports via the central AMTL Port Registry (`amtl-port` CLI, backed by PostgreSQL at `https://ports.almostmagic.io` and synced two-way with BenjBoy on `:5695`):
  - Reserve or get a port: `amtl-port get <service> --host <vps|pc>`
  - Verify a port: `amtl-port verify <service> --port <port> --host <vps|pc>`
- Keep `amtl-port.json` updated with the assigned port. Unregistered ports are blocked automatically by VPS systemd `ExecStartPre`, nginx upstream checks, PC launchers, and GitHub Actions CI (`AMTL Port Registry Gate`).

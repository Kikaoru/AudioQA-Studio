# Security

## Secrets

API keys belong in the local credential store under the user AudioQA directory. Do not put a real key in source, logs, git, issues, or the installer.

`scripts/check_secrets.py` looks for obvious secret patterns. It is not a full audit.

## Agent limits

The agent may call registered tools only. Shell, eval, and unrestricted filesystem tools are rejected. High-risk actions need confirmation. Paths that try to escape with `..` are rejected.

## Audio

The realtime callback does not call a model, the network, or Python, and does not write files. Microphone monitoring requires authorization.

## Reports

If you find a vulnerability, report it privately to the project owner. Do not open a public issue that includes a live key or private audio.

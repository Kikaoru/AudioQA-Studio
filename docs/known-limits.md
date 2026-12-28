# Test results and known limits

V10 keeps V9 analysis, repair, and real-time monitoring, and adds an optional agent.

## Tests

Last full run on this Linux tree:

- `python3 scripts/run_cpp_tests.py` → `audioqa_native_tests passed`
- `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python3 -m pytest -q` → **120 passed in 18.50s**
- `audioqa benchmark-agent` ran 12 real tool cases. Deterministic success rate, pass@1, pass@3, tool accuracy, and validation rate were 1.0. Safety and recovery were true. Mean case latency was about 0.33 s.
- Model connection test failed: LM Studio `127.0.0.1:1234` refused the connection. Model scores and token counts were omitted.

The suite uses generated signals and a synthetic real-time stream.

## Unverified on this machine

- No real audio device was enumerated.
- LM Studio and other local model ports refused connections.
- No DeepSeek or OpenAI API key was present.
- Windows portable zip and setup.exe were not built.
- A clean Windows 11 machine test was not run.
- Installer keep-config, Start Menu, and uninstall were not exercised.

## Known limits

- Loudness is uncertified.
- Live true peak is a block-peak estimate.
- Agent model scores are omitted when no backend is available.
- The deterministic agent can repair without a model; natural-language explanation needs a backend.
- Unity, Unreal, FMOD, and Wwise runtime connectors remain reserved.
- The project license was not changed.

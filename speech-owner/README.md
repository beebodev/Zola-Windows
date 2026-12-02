# Speech owner

Supervised local process that speaks Zola's replies with Cartesia. Phase 3 of SPEECH1 track T1. The client supervisor is Phase 4.

The process reads `--role` (`stable` or `dev`) and `--data-root` only. It reads the Cartesia key itself from `{data-root}\secrets\cartesia_api_key.txt`. The key is not an argument, and it is not written to the log.

Pipes: `\\.\pipe\Zola.SpeechOwner.stable` and `\\.\pipe\Zola.SpeechOwner.dev`. Current user only.

Environment (outside this repo): `%LOCALAPPDATA%\ZolaSpeechOwner\venv`, CPython 3.12.14. Create it with `setup.ps1`. Pins: websockets 17.4, numpy 2.5.5, comtypes 1.5.0, pytest 8.3.5, sherpa-onnx 2.0.1, sherpa-onnx-core 2.0.1, onnxruntime 1.32.0. The freeze is `requirements.lock`.

Models (outside this repo): `%LOCALAPPDATA%\ZolaSpeechModels`, copy only, with `manifest.json`. The owner checks the hashes at start. A mismatch leaves listening down and speaking up. Mic audio stays in the owner process.

```text
%LOCALAPPDATA%\ZolaSpeechOwner\venv\Scripts\python.exe owner.py --role dev --data-root %LOCALAPPDATA%\ZolaClient-dev
```

Unit tests use fakes. They do not open a device or the network.

```text
%LOCALAPPDATA%\ZolaSpeechOwner\venv\Scripts\python.exe -m unittest discover -s tests -t . -v
```

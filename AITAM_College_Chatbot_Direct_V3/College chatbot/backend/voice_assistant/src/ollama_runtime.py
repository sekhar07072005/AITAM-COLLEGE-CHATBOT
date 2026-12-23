"""Check local Ollama and start it if needed; never pull models automatically."""
import os
import shutil
import subprocess
import time
from config import OLLAMA_MODEL, EMBEDDING_MODEL

def _list(executable):
    return subprocess.run([executable, "list"], capture_output=True,
                          text=True, timeout=10, check=False)

def ensure_ollama():
    executable = shutil.which("ollama")
    if not executable and os.name == "nt":
        candidate = os.path.join(os.environ.get("LOCALAPPDATA", ""),
                                 "Programs", "Ollama", "ollama.exe")
        if os.path.isfile(candidate):
            executable = candidate
    if not executable:
        raise RuntimeError("Ollama is not installed or not on PATH.")

    result = _list(executable)
    if result.returncode:
        print("Starting local Ollama service...")
        kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
        subprocess.Popen([executable, "serve"], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, **kwargs)
        for _ in range(15):
            time.sleep(1)
            result = _list(executable)
            if result.returncode == 0:
                break
        else:
            raise RuntimeError("Ollama could not start. Open Ollama and retry.")
    names = {line.split()[0] for line in result.stdout.splitlines()[1:] if line.split()}
    def available(name):
        return name in names or (":" not in name and name + ":latest" in names)
    missing = [name for name in (OLLAMA_MODEL, EMBEDDING_MODEL) if not available(name)]
    if missing:
        raise RuntimeError("Missing local Ollama model(s). Run once with internet: "
                           + " ; ".join("ollama pull " + name for name in missing))
    print("Local Ollama and required models are available.")

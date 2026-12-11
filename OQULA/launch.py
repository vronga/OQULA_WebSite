"""Launch in the extracted project directory, avoiding an old server on port 8000."""
import os, socket, sys, subprocess, time, urllib.request, json, webbrowser
from pathlib import Path
root=Path(__file__).resolve().parent
# Keep one origin so that localStorage survives every restart.
port=8007
with socket.socket() as sock:
    try: sock.bind(('127.0.0.1',port))
    except OSError: raise SystemExit('Port 8007 is busy. Close the running OQULA window (Ctrl+C) and restart. Keep the same address to retain local data.')
proc=subprocess.Popen([sys.executable,str(root/'server.py')],cwd=root,env={**os.environ,'OQ_PORT':str(port),'OQ_HOST':'127.0.0.1'})
url=f'http://127.0.0.1:{port}'
try:
    for _ in range(60):
        if proc.poll() is not None: raise SystemExit('Server failed to start. See error above.')
        try:
            with urllib.request.urlopen(url+'/api/ping',timeout=1) as r:
                if json.load(r).get('version')=='9':break
        except (OSError,ValueError):time.sleep(.2)
    else:raise SystemExit('Server did not respond.')
    print('\nOPEN THIS ADDRESS:',url,'\nDo not close this window. Ctrl+C stops the server.',flush=True)
    webbrowser.open(url+'/?v=9')
    proc.wait()
except KeyboardInterrupt:pass
finally:
    if proc.poll() is None:proc.terminate();proc.wait()

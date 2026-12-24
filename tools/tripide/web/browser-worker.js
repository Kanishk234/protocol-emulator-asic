/* Runs the same compiler and model used by the local IDE. */
let runtime;

async function initialize() {
  const directory = new URL("./runtime/", self.location.href);
  importScripts(new URL("pyodide.js", directory).href);
  const python = await loadPyodide({indexURL: directory.href});
  const archive = await fetch(new URL("tripwire.zip", self.location.href));
  if (!archive.ok) throw new Error("Could not load the TRIPWIRE tools bundle.");
  python.unpackArchive(await archive.arrayBuffer(), "zip");
  python.runPython(`
import json
import sys
sys.path.insert(0, "/home/pyodide/tools")
from tripc import TrwError
from tripide.experiments import run

def run_browser_request(payload):
    request = json.loads(payload)
    try:
        return json.dumps(run(request["session"], simulate=request["simulate"]))
    except (ValueError, TrwError) as error:
        return json.dumps({"error": str(error)})
`);
  return python;
}

self.onmessage = async ({data}) => {
  try {
    const python = await (runtime ??= initialize());
    python.globals.set("request_json", JSON.stringify(data));
    const result = python.runPython("run_browser_request(request_json)");
    self.postMessage(JSON.parse(result));
  } catch (error) {
    runtime = undefined;
    self.postMessage({error: error.message});
  }
};

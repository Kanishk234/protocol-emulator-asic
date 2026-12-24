# TRIPWIRE IDE

Edit the same `.trw` files that ship with TRIPWIRE, compile them with
`tripc`, and run scripted peers against the `tripsim` digital model.

[Open the browser IDE](https://tripwire-ide.netlify.app/) or run it locally:

```sh
source .venv/bin/activate
PYTHONPATH=tools python -m tripide
```

Open **http://127.0.0.1:8765**. The editor uses a local process and serves
all assets from this checkout. Stop it with Ctrl-C. Use `--port` if the
default port is busy. **Guide** opens a short introduction inside the IDE.

- **UART multicast** starts with three bytes. Enable **Corrupt one stop
  bit** and run again. The host reports an ERR for the damaged byte,
  while the echo contains only the two valid bytes.
- **SPI controller** sends bytes to a mode-0 peer that replies with
  `a5` followed by the previously received byte. Change the clock
  period and compare the SCK trace.
- **I²C memory target** writes the bytes to the guarded target and
  reads them back after a repeated START. Change the data or the
  seven-bit address and check the returned bytes and ACKs.
- **UART + I²C together** runs the firmware shared with the
  [FPGA demonstration](../../fpga/pynq-z2/RESULTS.md). The UART
  replies with the case of each letter flipped while the I²C
  controller writes and reads a separate bus. Change **I²C period**
  from 130 to 250 and run again to slow SCL. Open `?demo=together`
  on a current IDE deployment to select and run this workspace.

Keep the example's pad mapping and parameter name when editing its
source. The selected experiment drives those pins and tests that
contract. Use **Compile** to inspect a build without driving peer
traffic. **Run** adds the wire trace, host tokens, and
expected and observed results. The waveform records model cycles
on a 50 MHz clock. It is separate from the released FPGA and routed
evidence.

The output dock has separate tabs for the pin trace, checks, host
tokens, and build report. Use the left and right arrow keys to move
between focused tabs. **Focus editor** expands the source pane.
Toggle it with Ctrl+Shift+F, or Command+Shift+F on macOS.

Click a pin trace to inspect all watched levels at that sampled cycle.
With the trace focused, use the arrow keys to move one cycle at a time.
Use **Go to symbol** (Ctrl+Shift+O or Command+Shift+O) to search the
current file's declarations by name or kind and jump to their source.
Use **Find** (Ctrl+F or Command+F) for literal text search. Press Enter
or Shift+Enter to move between matches and Escape to return to editing.

The IDE keeps a draft for each workspace in this browser, including
source and stimulus settings. Switching examples keeps your edits,
and refreshing reopens the last workspace. Overwriting a draft by
opening a file or resetting a workspace asks for confirmation. Use
**Save session** to carry the draft to another browser or computer.

Save a JSON session to keep the edited source and input settings.
Open it again in the IDE or replay it from the terminal:

```sh
PYTHONPATH=tools python -m tripide --replay path/to/tripwire-session.json
```

The source editor highlights TRIPWIRE assembly and shows line numbers
and the cursor position. Click a compiler diagnostic below the editor
to jump to its source line. Press Ctrl+Enter to run or Ctrl+Shift+Enter
to compile. On macOS, use Command in place of Ctrl.

The IDE can export a compiler image, compiler report, and VCD.
The server binds to localhost for single-user development. Each
compile or run has a 40-second worker timeout. On Linux the worker
also has a 512 MiB address-space cap.

## Run your own program

Choose **New program** to start from an empty firmware declaration,
or use **Open file** to load any existing `.trw` source. **Save .trw**
downloads source, and **Save session** also includes the stimulus,
probes, and expected tokens.

Try pasting this program into the editor:

```text
program host_echo
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O0
lane L0:
    slot: when I0 is DATA do MOV O0 <- I0, deq
```

Enter `4 host DATA 0x55` under **Stimulus** and `DATA 0x55` under
**Expected host tokens**, then click **Run**. The result compares the
entire observed output sequence with your expected rows. Leave the
expected field blank to inspect tokens without asserting a sequence.

Stimulus rows use a zero-based clock before the corresponding rising
edge. Use `CLOCK ui BYTE` or `CLOCK uio BYTE` to set all eight input bits,
or `CLOCK host TAG VALUE` to queue a tagged 16-bit token. Numbers can
be decimal or hexadecimal. Pad input values hold until changed.
`ui` starts at zero and undriven `uio` starts high. The model uses the
chip's value on `uio` bits it is driving and the stimulus value on the
other bits. Watch up to eight signals such as `ui0 uo0 uio0 uio_oe0`.
Runs are limited to 20,000 clocks.

## Publish the browser edition

The browser edition uses the same Python compiler, simulator, and
example firmware. The worker loads a bundled WebAssembly runtime.
Source and stimulus stay in the browser. The build can be served at a
site root or under a subdirectory.

From the repository root with the project venv active, build into a
new output directory:

```sh
mkdir -p build/tripide-runtime
npm pack pyodide@0.27.7 --pack-destination build/tripide-runtime
curl -fsSLo build/tripide-runtime/PYODIDE-LICENSE https://raw.githubusercontent.com/pyodide/pyodide/0.27.7/LICENSE
curl -fsSLo build/tripide-runtime/CPYTHON-LICENSE https://raw.githubusercontent.com/python/cpython/v3.12.7/LICENSE
PYTHONPATH=tools python -m tripide.build_site \
  --runtime build/tripide-runtime/pyodide-0.27.7.tgz --out build/tripide-site
(cd build/tripide-site && zip -qr ../tripwire-ide-web.zip .)
```

Upload `build/tripwire-ide-web.zip` as a new static site. Cloudflare
Pages Direct Upload accepts the zip and assigns a public `pages.dev`
URL. A separate GitHub Pages repository can also serve the contents
of `build/tripide-site` at its root. The main project Pages deployment
serves the chip layout viewer. [Cloudflare Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/) ·
[GitHub Pages setup](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site)

Open the host's production URL in a private browser window and run
UART multicast. Confirm **All checks passed** and verify that the VCD
downloads. Open `?demo=together` and check the overlap verdict. Then
point the project README's IDE link at the confirmed
URL and add a link to the competition submission. Suggested copy:

> Try TRIPWIRE IDE in your browser. Run UART, SPI, and I²C examples, or
> write your own firmware and inspect the simulated pin trace. No
> installation or hardware required.

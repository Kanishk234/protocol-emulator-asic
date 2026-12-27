#!/usr/bin/env bash
# Most proofs of whole parts use the solver Bitwuzla. A mistake in it would be in all of them, so this repeats them with solvers
# that other people wrote: Z3 for the lane (about 20 minutes, Yices did not finish it in 15) and Yices for the rest (2 minutes).
# The planted mistakes are not repeated: they show that the properties are strong enough, and that does not depend on the
# solver. The channels and the 7 clocks are proven with ABC and rIC3 (formal_channel_all.py, formal_pin_reaction_busy.py),
# and the netlist with ABC.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[ -n "${VIRTUAL_ENV:-}" ] || source .venv/bin/activate
SOLVER=z3 python scripts/formal_lane_reference.py proofs &
lane=$!
for name in proof_conditions pin_unit_reference host_link pin_rx_reference pin_linked_tx_reference pin_timed_tx_reference \
            bitsync_rx_reference bitsync_tx_reference bitsync_clock_reference; do
  echo "$name, yices"
  SOLVER=yices python "scripts/formal_$name.py" proofs
done
wait $lane
echo "the lane is proven with z3 too"

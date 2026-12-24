#!/usr/bin/env python3
"""Solana 1H Bar Paper Sprint (Dec 23): Free Entry, Top 10 Paid

Solana 1H paper bot: breakout momentum with spike guard and quick rotation.
Paper money only; decisions use bars already seen; no clock,
no network, no randomness. Protocol: hello, batch, orders, bar.
"""
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), "vendor"))
import makefun_bars  # noqa: E402

FAST, SLOW = 6, 24
EVERY, HOLD = 2, 3
CUT, NEED, SPIKE = 0.94, 0.004, 0.11
hist, want, owe = {}, [], False


def rate(closes):
    if len(closes) <= SLOW:
        return None
    near = closes[-1] / closes[-1 - FAST] - 1
    far = closes[-1] / closes[-1 - SLOW] - 1
    if near < NEED or far <= 0:
        return None
    moves = [y / x - 1 for x, y in
             zip(closes[-FAST:], closes[-FAST + 1:])]
    if not moves or max(abs(m) for m in moves) > SPIKE:
        return None
    wobble = statistics.pstdev(moves) if len(moves) > 1 else 1e-3
    return (near + far / 4) / max(wobble, 1e-3)


def step(state, batch):
    global want, owe
    for bar in batch.get("bars", []):
        if bar.get("c"):
            hist.setdefault(bar["symbol"], []).append(float(bar["c"]))
    if state.warming_up:
        return []
    out, cut = [], set()
    for sym, held in list(state.positions.items()):
        px = state.close(sym)
        if px and held.qty > 0 and \
                state.value(sym, held.qty, px) < CUT * held.cost:
            out.append({"side": "sell", "symbol": sym,
                        "qty": held.qty, "max_slippage_bps": 250})
            cut.add(sym)
    if owe:
        owe = False
        room = HOLD - len([s for s in state.positions if s not in cut])
        picks = [s for s in want
                 if s not in state.positions and s not in cut][:room]
        for sym in picks:
            amt = min(state.cash // (len(picks) + 1),
                      state.weight_room(sym))
            if amt >= 1_000_000:
                out.append({"side": "buy", "symbol": sym,
                            "notional_quote_units": amt,
                            "max_slippage_bps": 250})
        return out
    if state.seq % EVERY:
        return out
    scored = [(rate(v), k) for k, v in hist.items()]
    ranked = sorted((r for r in scored if r[0] is not None),
                    reverse=True)
    want = [k for _, k in ranked[:HOLD]]
    for sym, held in list(state.positions.items()):
        if sym not in want and sym not in cut:
            out.append({"side": "sell", "symbol": sym,
                        "qty": held.qty, "max_slippage_bps": 250})
    owe = True
    return out


if __name__ == "__main__":
    makefun_bars.run(step)

# Revision 2026-12-24: re-ran locally, output verified.

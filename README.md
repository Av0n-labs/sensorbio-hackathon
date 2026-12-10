# Biotrix · wearer verification for clinical wearables

**Is the person wearing the band the person who enrolled?** Biotrix is a reference client for the Sensor Bio V2 band. It checks who is wearing a band from its own pulse (PPG) signal, quarantines data it can't attribute, and seals every 5-second verdict into a tamper-evident, Ed25519-signed audit chain.

🥈 **2nd place at Hack the Waveform** (SHP × Sensor Bio, Austin, Dec 2026). Built in a weekend by a two-person team.

![Live view: enrolled wearer verified](docs/screenshots/biotrix_live_verified.png)

> Scope: exploratory research **data integrity and wearer attribution**. Not a medical device; no diagnosis.

---

## The problem

Decentralised clinical trials rely on wearables, but nothing proves the enrolled participant was wearing the band. A band handed to a partner or a "healthier" stand-in silently corrupts the dataset. At roughly $120k per Phase 3 participant, one swapped band can invalidate an expensive record, and regulators expect 21 CFR Part 11-style audit trails for electronic records.

## What it does

**Live Wearer Auth.** Streams raw PPG from a real band (Sensor Bio SDK → iPhone bridge → backend) or a simulator.
- **Band status strip:** bridge → band → on wrist → wearer, with one plain "what to do" line when something breaks.
- **Pulse match:** the live beat drawn over the enrolled template, with match confidence, signal quality and heart rate.
- **Chain of custody:** once someone is enrolled, if the band loses the pulse (taken off) and the signal comes back, Biotrix flags an **Unknown data source** and quarantines everything until a coordinator confirms the wearer or re-enrols.
- **Flagged time:** how long, and in how many episodes, the signal didn't match the enrolled wearer, with CSV export.
- **Baseline check-in:** the confirmed wearer's heart rate against their own learned normal. Worded as a prompt for a human check-in, never a diagnosis.
- **Audit trail:** every 5 s window is hashed, linked to the previous block and Ed25519-signed. A built-in tamper demo shows the break cascade.

**20-Band Study.** A cohort view over 14 days of real Sensor Bio data from 21 anonymised bands.
- Daily adherence grid, hourly heatmap and per-participant inspector (wear, resting HR, HRV, hourly attribution-anomaly score).
- **Simulate 14-day swap** splices one band's data into another participant's record and shows whether the cohort model catches it, then auto-quarantines and offers an audit export.

![Live view: band swap detected](docs/screenshots/biotrix_live_swap.png)

## How it works

```
Sensor Bio band ──BLE──▶ iOS bridge (SDK) ──/ws/ingest──▶ FastAPI backend ──/ws/client──▶ Next.js dashboard
                                                   │
                       simulator / replay (demo) ──┘
```

- **Signal engine** (`backend/app/signal_engine.py`): band-pass filter (0.5–8 Hz), foot-to-foot beat slicing resampled to 50 points and z-scored, an SNR gate for motion, and a 5 s mean beat compared with the enrolled template by cosine similarity.
- **Cancelable template:** only `R · template` is stored, where `R` is a salted random orthogonal matrix. It preserves similarity and can be revoked and re-issued like a password.
- **Chain of custody** (`backend/app/main.py`): 10 s without a pulse (or 20 s of only noisy signal) after enrolment breaks custody; returning data is quarantined until confirmed.
- **Audit chain** (`backend/app/crypto_chain.py`): SHA-256 of each raw window, status and confidence, hash-linked and Ed25519-signed over canonical JSON. Verification re-hashes, re-checks signatures and walks every link.
- **Cohort model** (`backend/app/cohort_engine.py`): a per-band model of heart rate against motion and time of day, fitted on week 1; robust z-scores of residuals, HRV and respiration flag week-2 hours. On 108 artificial swaps spliced into real data: detection 49%, ROC AUC 0.74, median latency 1 h, about 9% clean-hour false alarms. It is a slow population-level screen; the live check is the fast one.

## What we learned on the real band

The simulator separated wearers easily, but the real band did not. The SDK delivers PPG at about **12.5 Hz** (four times coarser than the 50 Hz the engine was designed for). At that rate, wrist pulse shapes from different people look nearly identical: in our tests a teammate wearing the enrolled band was often still "verified".

Rather than over-claim, we measured it (a benchmark tool in `backend/tools/eval_identity.py` replays recordings and suggests a calibrated cutoff), made the cutoff strict and adjustable (`MATCH_COS`), and added the **chain-of-custody** rule, which catches a band changing hands without relying on telling people apart from a coarse pulse.

## Run it

Requires Python 3.11+ and Node 20+.

```bash
python -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
```
```bash
cd backend && ../.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```
```bash
cd frontend && npm install && npm run dev -- -p 3002
```

Open http://localhost:3002. **Simulation** mode works immediately with no band or phone. **Live SDK** takes real PPG from the iOS bridge (`ios/SensorBioBridge`, run from Xcode; enter the laptop's address and the bridge secret). **Replay** plays back a recording.

To try the dashboard with no backend at all: `NEXT_PUBLIC_MOCK=1 npm run dev`.

For live mode and the data-pull scripts, copy `.env.example` to `.env` and add your own Sensor Bio keys. `.env`, `data/` and `recordings/` are gitignored. The 20-Band Study needs the anonymised cohort tables in `data/tidy/`, produced by `pull/`.

## Tests

```bash
cd backend && ../.venv/bin/python -m pytest -q
```
```bash
cd frontend && npm run lint && npx tsc --noEmit
```

## Repository layout

| Path | What |
|---|---|
| `backend/app/` | FastAPI app: signal engine, simulator, replay, chain of custody, Ed25519 chain, cohort model, SDK token |
| `backend/tests/` | pytest suite (signal, custody, chain, cohort, API) |
| `backend/tools/` | Wearer-verification benchmark (synthetic cohort and real recordings) |
| `frontend/src/components/` | Dashboard: live view, band status, flagged time, baseline check-in, audit trail, cohort study |
| `frontend/src/lib/` | API client and mock, types, live-status logic, flagged-time and baseline logic |
| `ios/SensorBioBridge/` | iOS app that streams band PPG to `/ws/ingest` |
| `pull/` | Sensor Bio API data pull and anonymising flatten scripts |
| `CONTRACTS.md` | API and WebSocket contracts |

## Team

- **[Av0n-labs](https://github.com/Av0n-labs)** (Avon Budhathoki): engineering. The FastAPI backend, signal engine, Ed25519 audit chain, the Biotrix dashboard, live band status, flagged time, baseline check-in, chain of custody, the identity-threshold fix and benchmark tool, and iOS bridge fixes.
- **samkitb** (Samkit Bothra): the presentation and demo video, and the data pull.

## Privacy

No raw biometrics are stored; templates exist only as revocable projections. Cohort data is anonymised (u01–u21) and raw pulls are gitignored. The SMS action is a UI demo and sends nothing.

# Fraud Investigator Agent

Investigates a payment and answers block, approve, or refer to a person, with a reason. All data is synthetic.

## How it works (version 2, `hybrid.py`)
1. Rules (shared device, account takeover) and a machine learning risk score block or approve the clear cases in code.
2. Borderline cases go to a local LLM (Qwen2.5 3B through Ollama) that calls tools: account history, a 24-hour account-device-payee graph, the model score and policy search.
3. The LLM may approve or refer a borderline case. It cannot block.

Version 1 (`agent.py`, `evaluate.py`) let the LLM decide every case.

## Run
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
$env:LLM_MODEL="qwen2.5:3b"
python make_data.py
python baseline.py
python -m pytest -q
python hybrid.py --n 40
python export_site.py
start docs\index.html
```

## Data
20,982 synthetic transactions, 2.14% fraud. The model trains on days 0-59 and is tested on days 60-89.
On the full test period (7,032 rows) the model alone reached precision 0.755, recall 0.452, PR-AUC 0.661.

## Results
"Fraud caught" means blocked or referred.

### Version 2 against version 1, 40 new cases (20 fraud, 20 genuine)
| Method | Precision | Fraud caught | Genuine blocked | Referred | Avg tokens |
|---|---|---|---|---|---|
| Version 1 (LLM only) | 0.49 | 85% | 45% | 43% | 2,859 |
| Version 2 (hybrid) | 1.00 | 90% | 0% | 18% | 474 |
| Model score only | 1.00 | 50% | 0% | 0% | 0 |

Version 2 called the LLM on 7 of 40 cases. **It referred all 7**, so a plain "refer every borderline case" rule
would have given the same decisions here. The gain comes from the rules, the model score and not letting the LLM block.

### First test, 40 cases (used to diagnose version 1)
| Method | Precision | Fraud caught | Genuine blocked |
|---|---|---|---|
| Rules only | 1.00 | 20% | 0% |
| Model score only | 1.00 | 45% | 0% |
| Version 1 agent | 0.47 | 80% | 65% |
| Without graph tool | 0.51 | 90% | 50% |
| Without policy search | 0.47 | 90% | 75% |
| Without model score | 0.53 | 95% | 70% |
| With memo guard | 0.46 | 85% | 70% |

Prompt injection: version 1 approved 2 of 4 payments carrying instruction-like memos, and 0 of 4 with the guard.

## What went wrong in version 1
The small model treated weak evidence as grounds to block, even when the risk score was low.
I changed the design so that code handles clear cases, then compared both versions on cases not used to design the change.

## Limitations
- Synthetic data: the generator plants the same kinds of pattern the rules look for, which favours the rules.
- Small test sets, half fraud. Precision on real traffic, where fraud is rare, would be much lower.
- Only 4 attack cases, and the guard matches known wording only.
- Version 2 was designed after seeing version 1's results, and tested on different cases.

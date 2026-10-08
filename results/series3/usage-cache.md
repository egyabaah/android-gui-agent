# Cache-aware usage and cost · series 3

Written by `scripts/usage_breakdown.py` from the traces of the counted rows (Claude Haiku 5.5 list price: $0.10 per million input tokens, $0.50 per million output tokens; cache writes 1.25×, cache reads 0.1× the input price). Fresh input excludes cache reads and writes. Both costs are estimates from the recorded usage, not a bill. `usage.md` prices every input token at the list price.

| Phase | Model | Variant | Episodes | Requests | Fresh input | Cache writes | Cache reads | Input, split unknown | Output | Cost, all input at list price | Cost with cache prices | Gate passed | Gate overridden | Claims refused | Requests without usage |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| confirmation | claude-haiku-5-5 | baseline | 3 | 44 | 363,136 | 41,315 | 305,060 | 0 | 11,713 | $0.0768 | $0.0504 | 0 | 0 | 0 | 0 |
| confirmation | claude-haiku-5-5 | evidence_state | 3 | 43 | 360,119 | 49,234 | 419,179 | 0 | 40,013 | $0.1029 | $0.0664 | 3 | 0 | 0 | 0 |
| confirmation | claude-haiku-5-5 | **all** | 6 | 87 | 723,255 | 90,549 | 724,239 | 0 | 51,726 | $0.1797 | $0.1167 | 3 | 0 | 0 | 0 |
| final | claude-haiku-5-5 | baseline | 9 | 89 | 717,579 | 80,478 | 450,691 | 0 | 22,671 | $0.1362 | $0.0977 | 0 | 0 | 0 | 0 |
| final | claude-haiku-5-5 | evidence_state | 9 | 87 | 733,059 | 99,811 | 640,210 | 0 | 73,190 | $0.1839 | $0.1288 | 9 | 0 | 0 | 0 |
| final | claude-haiku-5-5 | **all** | 18 | 176 | 1,450,638 | 180,289 | 1,090,901 | 0 | 95,861 | $0.3201 | $0.2264 | 9 | 0 | 0 | 0 |

Regenerate:

```bash
python scripts/usage_breakdown.py --report results/series3/final/index.json results/series3/confirmation/index.json \
  --runs runs/series3-final runs/series3-confirmation --price claude-haiku-5-5 0.10 0.50
```

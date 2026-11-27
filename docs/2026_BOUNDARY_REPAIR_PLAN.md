# Future 2025 boundary repair plan

| Approach | Leakage and source risk | Model selection / fit validity | Reproducibility and metric effect | Status |
|---|---|---|---|---|
| A. Use latest eligible prior model | Requires prior model and preprocessing lineage; source vintage may remain assumed | Keep frozen selection policy; verify prior fit precedes each origin | New versioned predictions and metrics; compare on identical keys | Historical simulation only unless actual prior artifact capture is proven |
| B. Reconstruct historically plausible fit | Must enforce source labels and features at every prior fit, with no 2025 outcome selection | Explicit schedule and candidate policy, fit completion; cannot backdate actual creation | Refit is a new experiment; may materially change metrics | Historical simulation |
| C. Exclude unrepairable rows | No added model leakage; retains source-vintage caveat | Does not claim a valid alternative model | Reproducible eligible-subset metrics; smaller sample, including 24 Protocol B horizon-7 station rows | Historical evaluation |

**Recommendation:** use C for the current frozen evaluation and publish no replacement prediction in this phase. In a future version, test A if a valid earlier fitted model and matching preprocessing can be reconstructed with defensible as-of data. Use B only as a separately named sensitivity. Never insert a later-trained model into an earlier origin or overwrite Phase 5–8 outputs.

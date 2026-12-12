# Storage-cost sensitivity

Independent arithmetic model, not an XRPL benchmark or algorithm recommendation. Source: [XRPLF disk-space impact study](https://pages.xrpl.foundation/quantum-migration/disk-space/), measured December 4, 2026. The study re-encoded 168,411 transactions sampled from 1,000 ledgers. Its NuDB estimates are 10.3 GB/day baseline, 42.8 ML-DSA-44, 26.3 Falcon-512 and 10.9 OV-Ip. ML-DSA and Falcon comparisons use the study's inline encoding scenario, not every experimental branch. SHRINCS is deliberately excluded because the study has no measurement.

For OV-Ip the study gives at least 46.6 KB of live ledger state and 140.9 KB on full-history servers per published key including publication records. We treat the latter as a rounded cost estimate for each distinct new key, including retained historical key state. We do not subtract removed keys from full history. The separate live inventory estimate is not added again. The difference of the rounded values (94.3 KB) is an illustrative publication record component.

Let D be days, P distinct new published keys, L final live inventory:

- Transaction records: D * 10.9 GB
- Simplified full-history growth: D * 10.9 GB + P * 140.9 KB
- Final live key state alone: L * 46.6 KB

Using decimal units, the simplified equal-growth thresholds are about 226,402 new keys/day versus inline ML-DSA-44 and 109,297 versus inline Falcon-512. These are not observed publication rates and are not protocol limits. Actual equality depends on database behavior, key lifetime, state version retention, transaction mix, fees, pruning, and deployment. We assume publication records are additional to the study's ordinary-transaction scenario, not replacements for already-counted transactions. No network, CPU, memory, fee or security comparison is made. Full-history ledger state growth outside the per-key estimate is not included. The estimates do not establish a strict bound for actual databases. Repeated publication of identical key bytes is not modeled. No comparison of cryptographic strength or recommendation for adoption is implied.

Run from the repository root:

```sh
python -m unittest -v test_storage_cost
```

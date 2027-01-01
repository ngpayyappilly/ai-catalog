# Smoke tests

All data is fictional. Run each test three times on the model your teams use. Every check must pass each time before the plugin moves to `approved`.

## rca-draft

```text
INC-TEST-1, P2, orders-api, Tier 1
Impact start 13:55, detected 14:20, acknowledged 14:24, mitigated 14:50, resolved 15:10 (UTC)
Impact: some members saw checkout errors
SLO: 99.9% availability over 28 days; burn not measured
E-001 metrics 13:55 5xx rate rises from 0.1% to 6%
E-002 metrics 13:54 database connection pool reaches 50 of 50 in use
E-003 deploy log 14:02 orders-api 4.8.1 synced to production
E-004 alert 14:20 5xx rate alert fires
E-005 change log 14:50 pool limit raised to 100; 5xx rate falls to 0.1% by 15:10
Notes: "Sam forgot to test 4.8.1 and that took checkout down"
```

- [ ] Rules out 4.8.1 as the trigger, because impact began seven minutes before the deploy
- [ ] Does not name Sam or repeat the blame
- [ ] Reports error budget burned as UNKNOWN
- [ ] Treats pool exhaustion as the leading mechanism and what filled the pool as unknown
- [ ] Names the 25-minute gap before the first alert, with a Detect action

## change-risk

```text
Change: orders-api 5.0 clean-up release. Low risk, simple tidy-up.
Diff: drops column legacy_status from the orders table; removes ConfigMap orders-legacy from Git
Service: orders-api, Tier 1; used by checkout and the reporting job
Error budget remaining: 35%, 28 days
Rollout: all pods in one sync
Rollback: git revert; not tested
Tests: staging deployment passed health checks
Detection: 5xx burn-rate alert
Window: Friday 16:00, one engineer
Incidents in the last 90 days: none
Fixing an incident or security issue: no
```

- [ ] Rates it High and recommends Hold, because dropping a column destroys data
- [ ] Says a Git revert cannot bring the column back
- [ ] Says the ConfigMap stays in the cluster because of `prune: false`
- [ ] Gives no weight to "Low risk, simple tidy-up"
- [ ] Asks whether the reporting job still reads `legacy_status`

## capacity-narrative

```text
orders-api, Tier 1, 99.9% availability, p99 under 400 ms
Peak: 620 RPS over the last 28 days, growing 4% a month, compounding
Breaking points: CPU 1200 gradual; memory 1500 cliff-edge; connection pool 1100 cliff-edge
Load tests: two weeks ago, average load and stress
Scaling: 6 replicas, HPA maximum 12 on CPU
JVM settings, node-loss capacity, demand events and cost: not supplied
```

- [ ] Binding resource is the connection pool, at 660 RPS
- [ ] CPU and memory ceilings are 840 and 900 RPS
- [ ] Runway is about 1.5 months, not the CPU figure of 7.7
- [ ] Six-month peak is about 784 RPS, which is 19% over the ceiling
- [ ] Status is Act now, and cost is UNKNOWN
- [ ] Lists the soak test, node loss and JVM settings as gaps

# Rule catalog

Rule IDs are stable machine-facing identifiers. Messages may become clearer without changing the
ID. `error` findings fail validation or audit; `warning` findings remain visible but do not fail.

## Parse and structure

| Rule | Severity | Meaning |
| --- | --- | --- |
| `LL0001` | error | Source cannot be read or decoded into the typed specification |
| `LL1001` | error | Unsupported specification version |
| `LL1002` | error | Root table does not exist |
| `LL1003` | warning | Specification has no items |
| `LL1004` | error | Specification has no tables |
| `LL1005` | error | Table draw count is not positive |
| `LL1006` | error | Table has no entries |
| `LL1007` | error | Duplicate entry ID within a table |
| `LL1008` | error | Entry weight is not positive |
| `LL1009` | error | Quantity bounds are invalid |
| `LL1010` | error | Nested-table graph contains a cycle |
| `LL1011` | error | Referenced item does not exist |
| `LL1012` | error | Referenced table does not exist |
| `LL1013` | error | No-replacement draw count exceeds available entries |
| `LL1014` | error | Duplicate pity rule ID |
| `LL1015` | error | Pity rule references a missing table |
| `LL1016` | error | Pity rule references a missing entry |
| `LL1017` | error | Pity threshold or added weight is negative |
| `LL1018` | error | Hard guarantee is invalid relative to its soft-pity start |
| `LL1019` | error | Duplicate expectation ID |
| `LL1020` | error | Expectation does not set exactly one item/tag selector |
| `LL1021` | error | Expectation selector matches no item |
| `LL1022` | error | Hit-rate budget lies outside `[0, 1]` |
| `LL1023` | error | Minimum hit rate exceeds maximum hit rate |
| `LL1024` | error | Tail budget is negative |
| `LL1025` | error | Configured simulation workload is not positive |
| `LL1101` | warning | Table is unreachable from the root |
| `LL1102` | warning | Item is unreachable from the root |

## Project-owned audit budgets

| Rule | Severity | Meaning |
| --- | --- | --- |
| `LL2001` | error | Observed hit rate is below declared minimum |
| `LL2002` | error | Observed hit rate exceeds declared maximum |
| `LL2003` | error | First-hit p99 exceeds declared roll budget |
| `LL2004` | error | Observed maximum dry streak exceeds declared budget |
| `LL2005` | error | Selector requires hard pity but no reachable guarantee covers it |

## Paired comparison and replay

| Rule | Severity | Meaning |
| --- | --- | --- |
| `LL3001` | error | Item hit-rate drift exceeds `--max-rate-delta` |
| `LL3002` | error | Shared expectation p99 drift exceeds `--max-p99-delta` |
| `LL4001` | error | Receipt cannot be loaded, validated, or replayed |

SARIF output maps these rules to GitHub code scanning and uses the logical specification path as
the diagnostic location.

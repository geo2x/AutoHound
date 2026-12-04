# AutoHound Test Data

Sample BloodHound data for testing AutoHound's attack path analysis.

## Files

- `sample1_kerberoasting.json`: CORP.LOCAL domain with kerberoasting and ACL abuse vectors
- `sample2_delegation.json`: CONTOSO.COM domain with delegation-based attack paths
- `sample3_acl_abuse.json`: MEGACORP.NET domain with ACL chains and GPO abuse
- `HOW_TO_TEST.txt`: testing guide with examples
- `AUTOHOUND_HELP.txt`: full CLI help output

## Quick test

```bash
cd test_data
autohound -i sample1_kerberoasting.json -o ./reports
```

See `HOW_TO_TEST.txt` for all testing scenarios.

## Sample data

### Sample 1: Kerberoasting (CORP.LOCAL)
- 9 objects (users, groups, computers)
- Vectors: SPN-based attacks, GenericAll, WriteDacl, ForceChangePassword
- Difficulty: easy to medium

### Sample 2: Delegation (CONTOSO.COM)
- 9 objects
- Vectors: unconstrained delegation, constrained delegation, RBCD
- Difficulty: medium to hard

### Sample 3: ACL abuse (MEGACORP.NET)
- 12 objects including a GPO
- Vectors: ACL chains, DCSync rights, GPO modification
- Difficulty: hard

## Legal notice

These are synthetic datasets for authorized security testing only. Use AutoHound
only on systems you own or have explicit written permission to test.

Copyright (c) 2026 Gordon Prescott.

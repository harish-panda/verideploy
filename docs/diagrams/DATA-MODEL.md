# Core Entity Relationships

```mermaid
erDiagram
    TENANT ||--o{ MEMBERSHIP : has
    USER ||--o{ MEMBERSHIP : joins
    TENANT ||--o{ PROJECT : owns
    TENANT ||--o{ ENVIRONMENT : owns
    PROJECT ||--o{ WORKLOAD : contains
    WORKLOAD ||--o{ RELEASE : produces
    RELEASE ||--o{ ARTIFACT : binds
    RELEASE ||--o{ EVIDENCE : collects
    POLICY ||--o{ POLICY_VERSION : versions
    POLICY_VERSION ||--o{ RELEASE_DECISION : evaluates
    RELEASE ||--o{ RELEASE_DECISION : receives
    RELEASE_DECISION ||--o{ RULE_RESULT : explains
    RELEASE_DECISION ||--o{ APPROVAL : receives
    RELEASE ||--o{ DEPLOYMENT : deploys
    ENVIRONMENT ||--o{ DEPLOYMENT : targets
    DEPLOYMENT ||--o{ VERIFICATION_RESULT : verifies
    TENANT ||--o{ AUDIT_EVENT : scopes
```


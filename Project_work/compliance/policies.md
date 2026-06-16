# Enterprise Software Engineering Policies & Governance Guidelines

To ensure the safety, stability, and operational vitality of the Django-Oscar e-commerce platform, all proposed code changes must comply with the following compliance policies:

## 1. Concurrency and Database Safeguards (DB-01)
* **Rule**: All operations that write to the `Order` or `Basket` models or perform modifications during checkout placement **MUST** run within a transaction block (`django.db.transaction.atomic`) to prevent partial commits and database locks.
* **Prohibited**: Direct sequential model saves without a transaction manager in checkout flows.

## 2. ORM and SQL Security (SEC-01)
* **Rule**: Developers **MUST** use the standard Django ORM methods for data retrieval and insertion. Raw SQL executions (such as `.raw()` or direct cursor connections) are strictly prohibited to protect the system against SQL Injection vulnerabilities.
* **Prohibited**: Raw cursor execution commands unless authorized by an architectural exception ticket.

## 3. External Service Integration and Resilience (RES-01)
* **Rule**: External network dependencies (e.g., payment gateways, webhook integrations) **MUST** implement retry mechanics with an explicit timeout setting (maximum 5.0 seconds).
* **Prohibited**: Synchronous API calls blocking checkouts indefinitely without timeouts.

## 4. Security Credentials & Secrets Governance (SEC-02)
* **Rule**: Hardcoding credentials, passwords, or API keys in source files or configuration maps is strictly prohibited. All settings must read from system environment variables or secure vault parameters.
* **Prohibited**: Direct string assignments of keys/tokens in services or models files.

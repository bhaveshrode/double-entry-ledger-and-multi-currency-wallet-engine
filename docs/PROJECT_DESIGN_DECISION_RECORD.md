# Project Design Decision Record (PDDR)

**Project:** Double-Entry Ledger & Multi-Currency Wallet Engine  
**Repository:** `double-entry-ledger-and-multi-currency-wallet-engine`  
**Status:** Living Document (Updated incrementally across Phases 1–7)

---

## Part 1: Project Plan Summary

### 1.1 Core Capabilities
- **Multi-Currency Wallets:** Users and merchants hold balances across multiple currencies (`USD`, `EUR`, `INR`, `JPY`, `KWD`, etc.) stored in integer minor units (`BIGINT`) with explicit currency minor-unit exponents.
- **Immutable Double-Entry Ledger:** Every financial movement (deposits, P2P transfers, withdrawals, FX conversions, fees, refunds, hold captures, adjustments, reversals) is recorded through append-only journal transactions containing balanced debit/credit postings.
- **Account Management:** Supports customer wallets, merchant wallets, and internal system accounts across `ASSET`, `LIABILITY`, `EQUITY`, `REVENUE`, and `EXPENSE` account types.
- **Two-Phase Holds:** Supports `ACTIVE` authorizations that reserve `available_balance` (`pending_outgoing`) without mutating `posted_balance`, followed by partial/full `capture`, `release`, `void`, or `expire`.
- **Transaction Reversals:** Posted journal entries are never deleted or edited; corrections create new compensating transactions referencing the original transaction.
- **End-of-Day Reconciliation & Background Processing:** Workers verify materialized balances against journal entries, expire eligible holds, process settlement batches, and detect operational discrepancies.

### 1.2 Tech Stack
- **API & Runtime:** Python 3.12 (`3.12.10`) + FastAPI + Pydantic v2
- **Database:** PostgreSQL (`READ COMMITTED` isolation + deterministic `SELECT ... FOR UPDATE`)
- **ORM / DB Access:** SQLAlchemy 2.x (`asyncio`) + `asyncpg`, Alembic migrations
- **Idempotency & Caching:** PostgreSQL as authoritative idempotency store; Redis as optional fast-path cache/coordination
- **Async Workers:** ARQ or Celery + Redis
- **Quality & Testing:** `pytest`, `pytest-asyncio`, `httpx`, `mypy` (strict mode), `ruff`

### 1.3 Phased Build Roadmap
1. **Phase 1 — Domain Modelling (In Progress):** Pure Python domain exceptions, enums, value objects, entities, domain services, domain events, and unit tests.
2. **Phase 2 — Core Ledger Engine, UoW & Basic Flows:** Ports, SQLAlchemy/asyncpg repositories, deterministic `FOR UPDATE` locking, deferred DB triggers, FastAPI v1 endpoints, and concurrency tests.
3. **Phase 3 — Authoritative Idempotency & Concurrency Hardening:** Postgres `idempotency_keys`, Redis fast-path, `409`/`422`/replay semantics.
4. **Phase 4 — Two-Phase Holds Lifecycle:** `holds` + `hold_operations` persistence, capture/void/expire race tests.
5. **Phase 5 — Multi-Currency & FX Engine:** `fx_quotes`, FX clearing accounts, `ConvertCurrency` use case, property-based tests.
6. **Phase 6 — Background Workers, Outbox & Reconciliation:** ARQ/Celery workers, hold expiration, settlement batches, financial & operational reconciliation, Outbox pattern.
7. **Phase 7 — Security, Limits, Observability & Resilience:** Auth/RBAC, transaction limits, rate limiting, structured logging, fault-injection testing.

### 1.4 Engineering Priority Hierarchy
1. Financial correctness
2. Data consistency and transaction safety
3. Idempotency and concurrency
4. Immutability and auditability
5. Failure recovery and reconciliation
6. Security
7. Scalability and performance

---

## Part 2: Architecture & Implementation Decision Records

### ADR-001: Clean / Hexagonal Architecture & Pure Domain Isolation
- **Phase:** 1 (Architecture Foundation)
- **Status:** Accepted
- **Context:** Financial rules (double-entry balancing, hold conservation, FX rounding, account lifecycles) must be testable, deterministic, and independent of web frameworks, ORMs, or databases.
- **Decision:** Adopt Clean / Hexagonal Architecture with strict dependency inversion. `src/ledger/domain/` has zero imports from FastAPI, SQLAlchemy, PostgreSQL, or Redis.
- **Consequences:** All domain invariants are verified in fast in-memory unit tests (`pytest`) before any database or API wiring exists.

---

### ADR-002: PostgreSQL `READ COMMITTED` + Deterministic `SELECT ... FOR UPDATE`
- **Phase:** 1 (Plan Revision)
- **Status:** Accepted
- **Context:** The initial plan considered `SERIALIZABLE` or `REPEATABLE READ` combined with `SELECT ... FOR UPDATE`. Under contention, `REPEATABLE READ` + `FOR UPDATE` fails with `could not serialize access due to concurrent update` when a locked row changes after snapshot creation, and `SERIALIZABLE` adds SSI predicate-lock overhead and frequent `40001` retries.
- **Decision:** Use PostgreSQL's `READ COMMITTED` isolation paired with deterministic row-level locking: deduplicate and sort involved `account_id` values ascending before executing `SELECT ... ORDER BY id ASC FOR UPDATE`.
- **Consequences:** Competing transactions wait cleanly on row locks and re-read the latest committed state without spurious serialization aborts, while deterministic lock ordering prevents classic opposite-direction transfer deadlocks. Bounded retry handling will still be implemented for rare deadlock/timeout cases.

---

### ADR-003: PostgreSQL as Authoritative Idempotency Store (Redis Optional Fast-Path)
- **Phase:** 1 (Plan Revision)
- **Status:** Accepted
- **Context:** Relying on Redis alone for idempotency risks duplicate financial charges if Redis evicts keys, restarts, or loses data.
- **Decision:** PostgreSQL (`idempotency_keys` with unique constraint on `(idempotency_key, scope)`) is the authoritative source of truth. Redis is used only as an optional fast-path cache and in-flight coordination layer.
- **Consequences:** Financial idempotency is guaranteed by ACID database constraints and committed atomically in the same transaction as journal entries and balance updates.

---

### ADR-004: Five Standard Account Types
- **Phase:** 1 (Plan Revision)
- **Status:** Accepted
- **Context:** The initial design listed `ASSET`, `LIABILITY`, and `REVENUE`, which left no clean classification for system initialization/capital or processor fees and FX rounding losses.
- **Decision:** Support all five standard accounting types in `AccountType`: `ASSET`, `LIABILITY`, `EQUITY`, `REVENUE`, and `EXPENSE`.
- **Consequences:** Every financial event—including system seeding (`EQUITY`) and processor fees/FX dust (`EXPENSE`)—maps cleanly to standard double-entry accounting without ad-hoc workarounds.

---

### ADR-005: Accounting-Signed Balance Convention (Option A)
- **Phase:** 1 (Domain Design)
- **Status:** Accepted
- **Context:** A multi-purpose double-entry engine tracks both user wallets (`LIABILITY`) and internal accounts (`ASSET`, `EQUITY`, `REVENUE`, `EXPENSE`). Storing balances as "positive in normal direction" requires type-dependent delta formulas and complicates system-wide trial balance checks.
- **Decision:** Adopt **Option A (Accounting-Signed Convention)** across all accounts:
  - `posted_balance = Total Debits - Total Credits`
  - Uniform delta formula: `+amount` for `DEBIT`, `-amount` for `CREDIT`.
  - Debit-normal (`ASSET`, `EXPENSE`) have positive normal balances; credit-normal (`LIABILITY`, `EQUITY`, `REVENUE`) have negative normal balances.
  - Wallet-facing spendable balances are derived explicitly from the signed accounting balance.
- **Consequences:** The global Trial Balance invariant per currency is simply $\sum \text{posted\_balance}_c = 0$. Application/domain policy layers must convert accounting-signed balances into positive wallet-facing balances for customer/merchant views and overdraft checks.

---

### ADR-006: Integer Minor Units & Trusted Currency Registry (`Currency`, `Money`)
- **Phase:** 1 (Value Objects)
- **Status:** Accepted & Implemented
- **Context:** Floating-point arithmetic introduces binary rounding errors, and different currencies have different decimal scales (`INR`/`USD`/`EUR` = 2, `JPY` = 0, `KWD` = 3).
- **Decision:**
  - `Currency` is a frozen slotted Value Object backed by an immutable `MappingProxyType` registry (`USD`, `EUR`, `INR`, `JPY`, `KWD`) that enforces valid 3-letter ASCII codes and rejects mismatched exponents or `bool` exponents.
  - `Money` stores `amount: int` in minor units, explicitly rejects `float` and `bool` (since `isinstance(True, int)` is `True` in Python), supports signed accounting values, and raises `CurrencyMismatchError` on cross-currency addition/subtraction.
- **Consequences:** Monetary arithmetic is exact; callers cannot invent arbitrary currency precisions or accidentally mix currencies.

---

### ADR-007: Per-Currency Zero-Sum Invariant & Deferred Constraint Trigger
- **Phase:** 1 (Plan Revision & Journal Design)
- **Status:** Accepted (Domain enforced; DB trigger scheduled for Phase 2)
- **Context:** A single-currency $\sum \text{Debits} = \sum \text{Credits}$ check fails for multi-currency FX transactions, and an immediate `AFTER INSERT` trigger rejects the first row of a multi-row journal transaction before the balancing row is inserted.
- **Decision:**
  - Enforce $\forall c,\ \sum \text{Debits}_c = \sum \text{Credits}_c$ independently per currency both in `JournalTransaction` and at the PostgreSQL layer.
  - Implement the PostgreSQL check as a `CONSTRAINT TRIGGER ... DEFERRABLE INITIALLY DEFERRED` so validation runs at `COMMIT` time.
- **Consequences:** Multi-currency transactions and multi-row inserts work atomically while guaranteeing no unbalanced transaction can ever commit to PostgreSQL.

---

### ADR-008: Multi-Currency FX via Per-Currency Clearing Accounts & Directional `ExchangeRate`
- **Phase:** 1 (FX Design)
- **Status:** Accepted (`ExchangeRate` implemented)
- **Context:** Direct cross-currency postings cannot sum to zero. Additionally, inverting exchange rates implicitly is a common source of 100x/inverse-rate bugs.
- **Decision:**
  - Execute FX conversions through per-currency FX clearing accounts so each currency leg balances to zero independently.
  - `ExchangeRate` uses `Decimal` (rejecting `float`, `NaN`, `Infinity`, `<= 0`, and identical base/quote currencies) and preserves explicit direction (`1 base_currency = rate quote_currency`); inversion is explicit via `.invert()`.
- **Consequences:** Every currency leg obeys the per-currency zero-sum invariant, and rate direction bugs are caught at construction time.

---

### ADR-009: Explicit `RoundingPolicy` & `Decimal` Intermediate Arithmetic
- **Phase:** 1 (Value Objects)
- **Status:** Accepted & Implemented
- **Context:** FX conversions frequently produce fractional minor units. Implicit rounding causes silent reconciliation drift.
- **Decision:** Define `RoundingPolicy(StrEnum)` supporting `HALF_UP`, `HALF_EVEN`, `DOWN`, and `FLOOR` using `decimal` rounding modes, with `Decimal` arithmetic for intermediate FX calculations before converting to integer minor-unit `Money`.
- **Consequences:** Rounding behavior is deterministic, auditable, and controlled by FX business configuration rather than ad-hoc caller choices.

---

### ADR-010: Entity Identity Equality (`eq=False` + UUID-based `__eq__`/`__hash__`)
- **Phase:** 1 (Entities)
- **Status:** Accepted & Implemented across `Account`, `AccountBalance`, `Posting`, `JournalTransaction`, `Hold`, `FXQuote`, `FXConversion`
- **Context:** `@dataclass(frozen=True)` with default `eq=True` generates `__hash__` from all fields. When an entity transitions lifecycle state (e.g. `Account.freeze()` or `Hold.capture()`), its hash would change and break `set`/`dict` membership.
- **Decision:** Use `@dataclass(frozen=True, slots=True, eq=False)` on all entities and implement `__eq__` and `__hash__` strictly on entity identity (`id`, or `account_id` for `AccountBalance`). Lifecycle transitions happen exclusively through validated domain methods.
- **Consequences:** External attribute mutation is blocked while entity identity and hash stability remain intact across state transitions.

---

### ADR-011: Separation of `Account` and `AccountBalance`
- **Phase:** 1 (Entities)
- **Status:** Accepted & Implemented
- **Context:** Mixing account metadata/lifecycle with balance arithmetic bloats the entity and blurs the boundary between policy and materialized projections.
- **Decision:**
  - `Account` owns identity, `account_type`, `currency`, `owner_id`, `status` (`ACTIVE`, `FROZEN`, `CLOSED`), `overdraft_limit: Money | None` (`None` = no overdraft facility configured, never unlimited), and `created_at` (UTC-normalized).
  - `AccountBalance` owns `account_id`, `currency`, signed `posted_balance`, non-negative `pending_outgoing`, and `version` (for optimistic/projection tracking), with atomic mutation methods (`apply_posting`, `increase_pending_outgoing`, `decrease_pending_outgoing`, and capture).
- **Consequences:** Clear separation of concerns. Neither entity enforces cross-entity overdraft rules alone—an explicit domain/application policy combining `(Account, AccountBalance)` will enforce wallet-facing available balance and overdraft limits.

---

### ADR-012: Strict Freeze Policy for Initial Implementation
- **Phase:** 1 (`Account` Lifecycle Assumption)
- **Status:** Accepted (v1 Assumption)
- **Context:** Frozen accounts in production systems can have nuanced rules (e.g., blocking debits while allowing incoming refunds/credits).
- **Decision:** For v1, `AccountStatus.FROZEN` enforces a **Strict Freeze**: `ensure_posting_allowed()` rejects all postings (payments, refunds, and reversals) on frozen accounts.
- **Consequences:** Simpler, safer v1 state machine. When evolving to direction-dependent freezes later, `ensure_posting_allowed` can be parameterized with `EntryDirection`.

---

### ADR-013: `JournalTransaction` Aggregate Root & `Posting` Immutability
- **Phase:** 1 (Journal Models)
- **Status:** Accepted & Implemented
- **Context:** Journal entries must never exist as unbalanced orphan records or be edited after posting.
- **Decision:**
  - `Posting` is an immutable child entity requiring strictly positive `Money` (`require_positive()`).
  - `JournalTransaction` is the aggregate root owning `postings` as an immutable `tuple[Posting, ...]` and enforcing `DRAFT → POSTED` or `DRAFT → VOIDED`.
  - Posting requires `>= 2` postings, unique posting IDs, and per-currency $\sum \text{Debits}_c = \sum \text{Credits}_c$. Once `POSTED` or `VOIDED`, no modifications are permitted.
- **Consequences:** Unbalanced or post-hoc mutated transactions are impossible in the domain layer. *(Note: `reversal_of` linkage for compensating transactions will be wired as reversals are introduced.)*

---

### ADR-014: Two-Phase `Hold` Lifecycle Without Journal Postings on Creation/Release
- **Phase:** 1 (Hold Model)
- **Status:** Accepted & Implemented
- **Context:** Authorizations reserve spendable funds before settlement without moving settled ledger balances.
- **Decision:**
  - `Hold` tracks `authorized_amount`, `captured_amount`, `released_amount`, `status` (`ACTIVE`, `COMPLETED`, `VOIDED`, `EXPIRED`), and optional UTC `expires_at`.
  - `remaining_amount = authorized_amount - captured_amount - released_amount`.
  - Supports partial/full `capture`, partial/full `release`, `void` (strictly before `expires_at`), and `expire` (at or after `expires_at`).
  - Hold creation, release, void, and expiration do **not** create journal postings; only `capture` triggers a journal transaction in the application layer.
- **Consequences:** `AccountBalance.pending_outgoing` stays cleanly separated from `posted_balance`, and over-capture raises `OverCaptureError`.

---

### ADR-015: FX Provenance, Frozen Execution Terms, `FXQuote`, and Immutable `FXConversion`
- **Phase:** 1 (FX Models)
- **Status:** Accepted & Implemented
- **Context:** Quotes must lock in exact commercial terms (rate, source provenance, spread, fee, target amount) and prevent reuse or post-expiry acceptance.
- **Decision:**
  - `RateProvenance` records `source_type` (`RateSourceType`), `source_id`, optional `observation_id`/`observed_at`, and `retrieved_at` (UTC-normalized, `retrieved_at >= observed_at`).
  - `FXExecutionTerms` freezes the quoted source/target currencies, amounts, `ExchangeRate`, spread (`0 <= spread < 1`), fee, `RoundingPolicy`, and `RateProvenance`.
  - `FXQuote` manages `ACTIVE → CONSUMED / EXPIRED`, rejects consumption at `timestamp >= expires_at` (`QuoteExpiredError`) or reuse (`QuoteAlreadyConsumedError`), and provides `FXQuote.reconstitute(...)` for safe hydration from persistence.
  - `FXConversion` is modeled as an **immutable record of a completed execution** (omitting a mutable `FXConversionStatus` state machine), linking `quote_id`, `customer_id`, distinct `source_account_id`/`target_account_id`, `journal_transaction_id`, `execution_terms`, and `completed_at`.
- **Consequences:** Quote terms cannot drift between quote creation and execution, persisted quotes rehydrate safely without bypassing invariants, and completed FX conversions have full audit traceability.

---

## Part 3: Upcoming / Open Decisions Tracker
- **Phase 1 Remaining:** `FXCalculator` domain service, `DomainEvents`, and Domain Glossary / Aggregate Boundaries summary.
- **Phase 2+:**
  - Domain/Application policy combining `(Account, AccountBalance)` for wallet-facing `available_balance` and `overdraft_limit` enforcement.
  - `JournalTransaction.reversal_of` linkage and `AccountStatus.FROZEN` interaction with reversals/refunds if strict freeze is relaxed later.
  - Repository & Unit of Work interfaces (Ports) and PostgreSQL deferred constraint trigger implementation.

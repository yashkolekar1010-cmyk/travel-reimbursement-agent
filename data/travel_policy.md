# Acme Corp — Domestic Travel & Reimbursement Policy (v3.2)

> Mock policy for the GenAI assignment. All amounts are in INR (₹). No real company data.

## 1. Scope & Grades

Employees are mapped to grades that drive entitlement limits:

- **L1** — Junior / Associate
- **L2** — Mid-level Engineer / Executive
- **L3** — Senior / Lead
- **M1** — Manager / Above

## 2. City Tiers

Per-diem and lodging limits depend on the destination city tier.

- **Tier 1**: Mumbai, Delhi, Bengaluru, Hyderabad, Chennai, Pune, Kolkata.
- **Tier 2**: Nagpur, Indore, Jaipur, Coimbatore, Nashik, Surat, Lucknow.
- **Tier 3**: All other cities and towns.

## 3. Lodging (per night)

Lodging is reimbursed against an actual hotel invoice up to the per-night cap for the
employee grade and destination tier. Any amount above the cap is deducted.

| Grade | Tier 1 | Tier 2 | Tier 3 |
|-------|--------|--------|--------|
| L1    | 4000   | 3000   | 2200   |
| L2    | 5500   | 4000   | 3000   |
| L3    | 7000   | 5000   | 3800   |
| M1    | 9000   | 6500   | 5000   |

## 4. Meals & Daily Per-Diem

Meals are reimbursed as a **per-day** allowance (flat, by tier, independent of grade).
The per-diem covers breakfast, lunch, and dinner combined. Claims above the daily
per-diem multiplied by the number of trip days are deducted.

- Tier 1: ₹1200 / day
- Tier 2: ₹900 / day
- Tier 3: ₹700 / day

Alcohol, minibar, and room-service entertainment are **not** reimbursable and must be
excluded from meal claims.

## 5. Local Transport

Local transport (cab, auto, metro) is reimbursed on actuals up to **₹1000 per day**.
A receipt is required for any single ride of **₹500 or more**. Rides below ₹500 may be
claimed without a receipt up to the daily cap.

## 6. Airfare / Long-Distance Travel

- L1 and L2: **Economy class only**.
- L3 and M1: Economy by default; **Premium Economy** permitted only for flights longer
  than 4 hours.
- Business class requires prior written approval and is otherwise **non-reimbursable**.
- Flights must be booked at least 7 days in advance where practical; last-minute
  bookings are allowed but flagged for review when the airfare exceeds ₹15,000.

## 7. Receipt Requirements

- A valid receipt / invoice is **mandatory** for any single line item of **₹500 or more**.
- Lodging and airfare **always** require an invoice regardless of amount.
- Missing mandatory receipts result in that line item being routed to **Manual Review**,
  not auto-rejected, so the employee can supply the document.

## 8. Non-Reimbursable Categories

The following are never reimbursed and are fully deducted:

- Alcohol and minibar.
- Personal entertainment (movies, spa, gym, gaming).
- Fines, penalties, and traffic challans.
- Laundry — **exception**: reimbursable up to ₹500/day for trips longer than 5 days.
- Personal shopping and gifts.

## 9. Approval Matrix (by total approved amount)

- **≤ ₹25,000**: Auto-approve if every line item is within policy and receipts are complete.
- **₹25,001 – ₹75,000**: Requires **Manager** approval → route to **Manual Review**.
- **> ₹75,000**: Requires **Manager + Finance** approval → route to **Manual Review**.

## 10. Duplicate Claims

A line item is treated as a potential duplicate when the same **vendor + amount + date**
appears more than once within a claim, or matches a previously submitted and settled
claim. Suspected duplicates are routed to **Manual Review**.

## 11. Manual Review Triggers (summary)

Route the whole claim to Manual Review when any of the following hold:

1. Total approved amount falls in an approval band above ₹25,000.
2. A mandatory receipt is missing on a non-trivial amount.
3. A suspected duplicate line item is detected.
4. Conflicting or incomplete claim data (e.g., dates missing, totals not reconciling).
5. A policy exception is being requested.
6. The agent's confidence in an automated decision is below 0.60.

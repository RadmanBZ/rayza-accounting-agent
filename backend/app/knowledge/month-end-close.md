# Month-end close and internal controls

RAYZA's recommended close process and control principles.

## Close sequence
1. Import and reconcile all bank accounts. 2. Capture all vendor bills and issue all sales invoices. 3. Post accruals and release prepayments. 4. Run payroll and post SPF contributions. 5. Run depreciation. 6. Review VAT coding. 7. Review the trial balance and key account reconciliations (receivables, payables, VAT, payroll liabilities). 8. Review flux analysis against budget and prior month. 9. Lock the period.

## Segregation of duties
The person who prepares a journal entry should not approve it. In RAYZA, the agent prepares and a human approves every entry that changes the books; approvals are recorded with the approver's name in the audit trail.

## Approval limits
Companies should set an approval matrix: for example accountants approve up to OMR 1,000, finance managers up to OMR 10,000 and the CFO above that. RAYZA's auto-approve limit is off by default.

## Audit trail
Every posting, approval, import and period lock is written to an append-only, hash-chained audit log. Editing or deleting a historical row breaks the chain and is detected by the verifier.

## Fraud red flags
Common red flags include duplicate vendor bills, round-amount manual journals posted on weekends or holidays, new vendors with bank details changed shortly before payment, invoices just below approval limits and unusual payees. RAYZA's anomaly scan checks several of these automatically.

## Cash buffer policy
A minimum cash buffer protects against late customer payments. A common SME rule is to keep at least one to two months of fixed costs (payroll, rent, loan payments) in the bank. Large purchases that push forecast cash below the buffer should be financed or deferred.

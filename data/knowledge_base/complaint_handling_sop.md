# Municipality Complaint Handling — Standard Operating Procedure (SOP)

## 1. Complaint Intake
All complaints submitted via the citizen portal, phone helpline, or in-person
counters must be logged into the Complaint Triage System within 1 hour of
receipt. Each complaint receives a unique Ticket ID in the format
`TCKT-YYYYMMDD-####`.

## 2. Classification
Complaints are classified into one of the following categories: Garbage /
Waste Management, Streetlight / Public Lighting, Road Damage / Potholes,
Water Supply, Sewage / Drainage, Stray Animals, Illegal Construction /
Encroachment, Noise Pollution, or Other.

If the automated classifier's confidence is below 60%, the ticket is flagged
for manual admin review before routing.

## 3. Priority Tagging
- **Critical**: Immediate risk to life, safety, or health (e.g. open
  manholes, live electrical wires, gas leaks, animal bites, sewage entering
  homes). Must be acknowledged within 2 hours.
- **High**: Significant public impact, or affects schools/hospitals, or a
  full loss of an essential service (e.g. no water supply). Must be
  acknowledged within 6 hours.
- **Medium**: Standard civic issues following routine SLA (e.g. garbage not
  collected, streetlight outage). Acknowledged within 24 hours.
- **Low**: Cosmetic or informational issues. Acknowledged within 72 hours.

## 4. Routing
Each category maps to exactly one primary department per the routing table.
If a complaint spans multiple departments (e.g. a pothole caused by a burst
water pipe), the primary department is the one matching the root cause, and
a secondary department is cc'd automatically.

## 5. Escalation
If a High or Critical ticket remains "Open" for more than 48 hours past its
SLA, it is automatically escalated to the Zonal Supervisor and a note is
added to the ticket history.

## 6. Admin Correction Feedback Loop
Admins may override the classifier's suggested category, priority, or
routing at any time before ticket closure. Every correction is logged with:
- original prediction
- corrected value
- admin justification (optional free text)

These corrections are periodically reviewed and used to update the
classifier's few-shot examples and keyword rules, improving accuracy over
time without requiring a full model retrain.

## 7. Closure
A ticket may only be closed once the assigned department marks the
underlying issue resolved and the citizen (if contactable) confirms
satisfaction, or after 3 follow-up attempts over 7 days.

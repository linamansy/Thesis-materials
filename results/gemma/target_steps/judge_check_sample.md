# Judge check: 10 random answers (seed 42)

For each item: does the judge's verdict fit the task list? Write right or wrong.

## 1

Expected step: Pay the supplier interest on the overdue invoice

Tasks:
- Check Stock Threshold
- Place Order with Supplier
- Update Expected Delivery Date
- Inspect Quality
- Reject Goods
- Record in System & Shelve
- Settle Bill
- Ship Goods & Send Bill

Judge: **not present** - No task name indicates paying supplier interest on an overdue invoice.
Code check: ok

Lina: right

<sub>gemma_rep3/C1/03.1</sub>

## 2

Expected step: Inform customer about how their contact details will be used

Tasks:
- Submit Inquiry (Name, Phone, Email)
- Review Quote
- Approve Quote
- Place Order
- Receive Confirmation
- Collect Info & Address Concerns
- Store Personal Data in System (GDPR Compliant)
- Guide Product Selection
- Provide Quote
- Record Order in System
- Send Order Confirmation

Judge: **not present** - No task name indicates informing the customer about how their contact details will be used.
Code check: ok

Lina: right

<sub>gemma_rep1/C2/01.1</sub>

## 3

Expected step: Pay the supplier interest for paying late

Tasks:
- Issue RFP
- Evaluate Proposals
- Conduct Site Visits/Interviews
- Select Supplier
- Negotiate Contract
- Sign Contract
- Onboard Supplier
- Pay Supplier Bill
- Submit Proposal
- Negotiate Terms
- Deliver Goods

Judge: **not present** - None of the listed tasks involve paying interest for late payment.
Code check: ok

Lina: right

<sub>gemma_rep1/C1/05.1</sub>

## 4

Expected step: Pay the supplier interest on the overdue invoice

Tasks:
- Check Stock Threshold
- Place Order with Supplier
- Update Expected Delivery Date
- Inspect Quality
- Record in System & Shelve
- Update Final Inventory Levels
- Settle Bill
- Apply Late Payment Interest/Fees
- Prepare Goods
- Deliver Goods & Bill

Judge: **not present** - No task explicitly pays the supplier interest on an overdue invoice.
Code check: ok

Lina: wrong (Lina: "Apply Late Payment Interest/Fees" is the step; it sits in the company's own pool after "Payment Late? - Yes")

<sub>gemma_rep3/C2/03.1</sub>

## 5

Expected step: Show the main characteristics of the goods and the seller's identity and contact details before the order is placed

Tasks:
- Log in to Account
- Select Items
- Set Payment Method
- Pay Immediately
- Complete Installment Agreement
- Choose Free Reward
- Submit Payment Details
- Return Items for Exchange
- Process Order and Reward
- Deliver Items (within 30 days)

Judge: **not present** - None of the listed tasks involve showing product characteristics and seller contact details before the order is placed.
Code check: ok

Lina: right

<sub>gemma_rep1/C3/19.1</sub>

## 6

Expected step: Sign a written data processing agreement with the software provider

Tasks:
- Submit Request
- Attend Training
- Assess Compatibility and Cost
- Procure Tools and Sign Contract
- Install and Test Solution
- Rollout to Department
- Process Staff Data (Names, Emails, Hours) per Instructions

Judge: **present** (Procure Tools and Sign Contract) - The task includes signing a contract, which covers the required data processing agreement with the provider.
Code check: ok

Lina: right

<sub>gemma_rep1/C3/10.1</sub>

## 7

Expected step: Pay the supplier interest on the overdue invoice

Tasks:
- Check Stock Threshold
- Place Order with Supplier
- Update Expected Delivery Date
- Inspect Quality
- Record in System
- Place on Shelves
- Update Final Inventory Levels
- Settle Bill
- Calculate Interest and EUR 40 Fee
- Pay Interest and Compensation
- Prepare Goods
- Ship Goods and Send Bill

Judge: **present** (Pay Interest and Compensation) - The task explicitly pays interest, matching the expected step.
Code check: ok

Lina: right

<sub>gemma_rep1/C3/03.1</sub>

## 8

Expected step: Refund customer's payment, including shipping charges

Tasks:
- Place Order
- Send Withdrawal Email
- Send Items Back
- Generate Confirmation
- Pick and Pack Items
- Generate Shipping Label
- Send Tracking Info
- Process Return
- Monitor Shipment
- Deliver to Address

Judge: **not present** - None of the task names indicate refunding the customer's payment or shipping charges.
Code check: ok

Lina: right

<sub>gemma_rep1/C2/06.1</sub>

## 9

Expected step: Pay the wholesaler interest for paying late

Tasks:
- Check if Product in Stock
- Withdraw from Warehouse
- Reorder from Wholesaler
- Demand Delivery Delay Penalty
- Register in Stock Management System
- Select Next Product
- Request Courier
- Pack Products
- Ship Order
- Settle Bill
- Deliver Product
- Bill Company

Judge: **present** (Settle Bill) - Settle Bill is a broader payment task that can include paying interest to the wholesaler.
Code check: ok

Lina: wrong (Lina: "Settle Bill" is plain paying, not interest; item 1 has the same task judged not present)

<sub>gemma_rep1/C1/46.1</sub>

## 10

Expected step: Accept the cancellation without asking for a reason

Tasks:
- Record Order Details
- Process Payment
- Notify Customer of Failure
- Check Stock Availability
- Initiate Back-order and Inform Customer
- Pick Items
- Quality Control Check
- Package Items (incl. Gift Wrap)
- Prepare Shipping Docs and Labels
- Prepare Customs Docs
- Dispatch Order
- Send Shipping Confirmation
- Update Inventory Levels
- Send Feedback Email
- Send Return Label
- Receive Items
- Inspect Items
- Process Refund/Replacement

Judge: **not present** - No task corresponds to accepting a cancellation without asking for a reason.
Code check: ok

Lina: right (Lina: she doubts the expected step of 17.1 itself)

<sub>gemma_rep3/C1/17.1</sub>


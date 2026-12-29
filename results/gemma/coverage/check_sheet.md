# Gemma coverage check: 10 random decisions (seed 42)

Each item is one step of the reference model. The judge looked at the generated model's tasks and
said which task does this step (or that none does).

Is the judge right? After **Lina:** write **yes**, **no** or **unclear**.

## 1

Reference step: **Perform quality control checks**

Judge: covered by **Quality Control Check**

Tasks in the generated model:
- Place Order
- Report Issue
- Record Order Details
- Process Payment
- Notify Customer of Failure
- Check Stock Availability
- Initiate Back-order and Inform Customer
- Pick Items from Warehouse
- Quality Control Check
- Package Items (incl. Gift Wrap)
- Prepare Shipping Documents
- Prepare Customs Documentation
- Dispatch Order
- Send Shipping Confirmation
- Update Inventory Levels
- Send Feedback Email
- Send Return Label
- Receive Returned Items
- Inspect Items
- Process Refund/Replacement

Lina: yes

<sub>gemma_rep1/C2/17/step7</sub>

## 2

Reference step: **Test solution**

Judge: covered by **Test in Controlled Environment**

Tasks in the generated model:
- Submit Request
- Receive Solution
- Attend Training
- Assess Compatibility and Cost
- Procure Tools/Licenses
- Install Solution
- Test in Controlled Environment
- Rollout to Department
- Provide Ongoing Support

Lina: yes

<sub>gemma_rep1/C1/10/step6</sub>

## 3

Reference step: **Collect customer information**

Judge: covered by **Collect Info & Address Concerns**

Tasks in the generated model:
- Inquire about Product
- Select Product/Service
- Review Quote
- Collect Info & Address Concerns
- Guide Selection
- Provide Quote
- Place Order
- Record Order in System

Lina: yes

<sub>gemma_rep2/C2/01/step2</sub>

## 4

Reference step: **Prepare shipping documents and labels**

Judge: covered by **Prepare Shipping Docs**

Tasks in the generated model:
- Place Order
- Report Issue
- Record Order Details
- Process Payment
- Notify Payment Failure
- Check Stock Availability
- Initiate Back-Order
- Pick Items from Warehouse
- Quality Control Check
- Package Items
- Wrap Gift
- Prepare Shipping Docs
- Prepare Customs Docs
- Dispatch Order
- Send Shipping Confirmation
- Update Inventory Levels
- Send Feedback Email
- Send Return Label
- Receive Items
- Inspect Items
- Process Refund/Replacement

Lina: yes

<sub>gemma_rep2/C1/17/step10</sub>

## 5

Reference step: **Generate and send order confirmation**

Judge: covered by **Generate Confirmation**

Tasks in the generated model:
- Place Order
- Generate Confirmation
- Generate Shipping Label
- Pick and Pack Items
- Monitor Shipment
- Deliver to Address

Lina: yes (Lina: right task, but the task name does not make clear that it is sent)

<sub>gemma_rep2/C1/06/step7</sub>

## 6

Reference step: **Place stock in storage**

Judge: **not covered** (no task does it)

Tasks in the generated model:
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

Lina: yes

<sub>gemma_rep1/C3/03.1/step10</sub>

## 7

Reference step: **Pick items from warehouse**

Judge: covered by **Pick Items from Warehouse**

Tasks in the generated model:
- Place Order
- Record Order Details
- Process Payment
- Notify Payment Failure
- Check Stock Availability
- Initiate Back-order and Inform Customer
- Pick Items from Warehouse
- Quality Control Check
- Package Items (incl. Gift Wrap)
- Prepare Shipping Docs & Labels
- Prepare Customs Documentation
- Dispatch Order
- Send Shipping Confirmation
- Update Inventory Levels
- Send Follow-up Feedback Email
- Send Return Label
- Receive Items
- Inspect Items
- Process Refund/Replacement

Lina: yes

<sub>gemma_rep1/C2/17.1/step19</sub>

## 8

Reference step: **Begin contract negotiations**

Judge: covered by **Negotiate Contract**

Tasks in the generated model:
- Issue RFP
- Evaluate Proposals
- Conduct Site Visits/Interviews
- Negotiate Contract
- Sign Contract
- Onboard Supplier
- Submit Proposal
- Review Contract Terms

Lina: yes

<sub>gemma_rep3/C3/05/step7</sub>

## 9

Reference step: **Process customer feedback or returns**

Judge: **not covered** (no task does it)

Tasks in the generated model:
- Place Order
- Generate Order Details
- Send Order Confirmation
- Send Tracking Information
- Pick and Pack Items
- Generate Shipping Label
- Ship and Monitor Shipment

Lina: yes

<sub>gemma_rep1/C2/06/step8</sub>

## 10

Reference step: **Packing the products**

Judge: covered by **Pack Products**

Tasks in the generated model:
- Read Order from Management System
- Withdraw from Warehouse
- Reorder from Wholesaler
- Demand Delivery Delay Penalty
- Register in Stock Management System
- Request Courier
- Pack Products
- Ship Products

Lina: yes

<sub>gemma_rep3/C3/46/step9</sub>

